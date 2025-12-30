"""Central logging utility for pipeline observability.

Provides structured logging with consistent fields across all pipeline stages.
"""

import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, TextIO

from rich.console import Console
from rich.panel import Panel
from rich.table import Table


class Action(str, Enum):
    """Pipeline action types for structured logging."""

    SKIP = "SKIP"  # Idempotency check - already processed
    WRITE = "WRITE"  # Artifact written
    RETRY = "RETRY"  # Retrying after failure
    FAIL = "FAIL"  # Action failed
    START = "START"  # Stage/action started
    COMPLETE = "COMPLETE"  # Stage/action completed
    INVOKE = "INVOKE"  # LLM/agent invocation


class Stage(str, Enum):
    """Pipeline stages for structured logging."""

    SPLIT = "SPLIT"
    FORMAT = "FORMAT"
    SUMMARIZE = "SUMMARIZE"
    ROLLUP = "ROLLUP"
    VISION = "VISION"
    PIPELINE = "PIPELINE"


@dataclass
class LogEntry:
    """Structured log entry for pipeline operations."""

    timestamp: str
    stage: str
    action: str
    scene_id: str | None = None
    model_tier: str | None = None
    model_id: str | None = None
    inference_profile_arn: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    duration_ms: int | None = None
    message: str | None = None
    error: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary, excluding None values."""
        result = {
            "timestamp": self.timestamp,
            "stage": self.stage,
            "action": self.action,
        }
        if self.scene_id is not None:
            result["scene_id"] = self.scene_id
        if self.model_tier is not None:
            result["model_tier"] = self.model_tier
        if self.model_id is not None:
            result["model_id"] = self.model_id
        if self.inference_profile_arn is not None:
            result["inference_profile_arn"] = self.inference_profile_arn
        if self.input_tokens is not None:
            result["input_tokens"] = self.input_tokens
        if self.output_tokens is not None:
            result["output_tokens"] = self.output_tokens
        if self.total_tokens is not None:
            result["total_tokens"] = self.total_tokens
        if self.duration_ms is not None:
            result["duration_ms"] = self.duration_ms
        if self.message is not None:
            result["message"] = self.message
        if self.error is not None:
            result["error"] = self.error
        if self.extra:
            result["extra"] = self.extra
        return result

    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), separators=(",", ":"))


class BedrockCallGuard:
    """Guard to enforce maximum Bedrock API calls per run.

    Raises RuntimeError if the limit is exceeded, enabling fail-fast behavior.
    """

    def __init__(self, max_calls: int | None = None):
        """Initialize the guard.

        Args:
            max_calls: Maximum allowed Bedrock calls. None means unlimited.
        """
        self.max_calls = max_calls
        self.call_count = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0

    def check_and_increment(self) -> None:
        """Check if we can make another call, then increment counter.

        Raises:
            RuntimeError: If max_calls limit would be exceeded.
        """
        if self.max_calls is not None and self.call_count >= self.max_calls:
            raise RuntimeError(
                f"Bedrock call limit exceeded: {self.call_count}/{self.max_calls} calls. "
                "Use --max-bedrock-calls to increase limit or --skip-summarize to skip LLM calls."
            )
        self.call_count += 1

    def record_tokens(self, input_tokens: int, output_tokens: int) -> None:
        """Record token usage from a Bedrock call."""
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens

    @property
    def remaining_calls(self) -> int | None:
        """Return remaining allowed calls, or None if unlimited."""
        if self.max_calls is None:
            return None
        return max(0, self.max_calls - self.call_count)

    def get_stats(self) -> dict[str, Any]:
        """Get current stats."""
        return {
            "call_count": self.call_count,
            "max_calls": self.max_calls,
            "remaining_calls": self.remaining_calls,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_tokens": self.total_input_tokens + self.total_output_tokens,
        }


class PipelineLogger:
    """Central logging utility for pipeline observability.

    Provides structured logging with consistent fields across all stages.
    Supports both human-readable Rich output and JSON structured logs.
    """

    def __init__(
        self,
        verbose: bool = False,
        json_output: bool = False,
        output: TextIO | None = None,
        console: Console | None = None,
    ):
        """Initialize the logger.

        Args:
            verbose: Enable verbose output including model details and tokens.
            json_output: Output logs as JSON lines instead of human-readable.
            output: File-like object for JSON output (default: stderr).
            console: Rich console for human-readable output.
        """
        self.verbose = verbose
        self.json_output = json_output
        self.output = output or sys.stderr
        self.console = console or Console(stderr=True)
        self._entries: list[LogEntry] = []

    def _now(self) -> str:
        """Get current UTC timestamp in ISO format."""
        return datetime.now(timezone.utc).isoformat()

    def _emit(self, entry: LogEntry) -> None:
        """Emit a log entry."""
        self._entries.append(entry)
        if self.json_output:
            print(entry.to_json(), file=self.output)

    def log(
        self,
        stage: Stage,
        action: Action,
        scene_id: str | None = None,
        model_tier: str | None = None,
        model_id: str | None = None,
        inference_profile_arn: str | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        duration_ms: int | None = None,
        message: str | None = None,
        error: str | None = None,
        **extra: Any,
    ) -> LogEntry:
        """Log a pipeline event.

        Args:
            stage: Pipeline stage (SPLIT, FORMAT, SUMMARIZE, etc.)
            action: Action type (SKIP, WRITE, RETRY, FAIL, etc.)
            scene_id: Scene identifier (e.g., "S0001")
            model_tier: Model tier (haiku, sonnet, opus)
            model_id: Bedrock model ID (verbose only)
            inference_profile_arn: Bedrock inference profile ARN (verbose only)
            input_tokens: Input token count (verbose only)
            output_tokens: Output token count (verbose only)
            duration_ms: Operation duration in milliseconds
            message: Human-readable message
            error: Error message if action is FAIL
            **extra: Additional context fields

        Returns:
            The created LogEntry.
        """
        # In non-verbose mode, exclude model details and tokens
        if not self.verbose:
            model_id = None
            inference_profile_arn = None
            input_tokens = None
            output_tokens = None

        total_tokens = None
        if input_tokens is not None and output_tokens is not None:
            total_tokens = input_tokens + output_tokens

        entry = LogEntry(
            timestamp=self._now(),
            stage=stage.value,
            action=action.value,
            scene_id=scene_id,
            model_tier=model_tier,
            model_id=model_id,
            inference_profile_arn=inference_profile_arn,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            duration_ms=duration_ms,
            message=message,
            error=error,
            extra=extra if extra else {},
        )

        self._emit(entry)
        return entry

    def log_skip(
        self,
        stage: Stage,
        scene_id: str | None = None,
        reason: str | None = None,
        **extra: Any,
    ) -> LogEntry:
        """Log a skip action (idempotency check passed)."""
        return self.log(
            stage=stage,
            action=Action.SKIP,
            scene_id=scene_id,
            message=reason or "Skipped (already processed)",
            **extra,
        )

    def log_write(
        self,
        stage: Stage,
        scene_id: str | None = None,
        artifact: str | None = None,
        **extra: Any,
    ) -> LogEntry:
        """Log a write action (artifact written)."""
        return self.log(
            stage=stage,
            action=Action.WRITE,
            scene_id=scene_id,
            message=f"Wrote {artifact}" if artifact else "Artifact written",
            **extra,
        )

    def log_invoke(
        self,
        scene_id: str,
        model_tier: str,
        model_id: str | None = None,
        inference_profile_arn: str | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        duration_ms: int | None = None,
        **extra: Any,
    ) -> LogEntry:
        """Log a Strands/Bedrock invocation."""
        return self.log(
            stage=Stage.SUMMARIZE,
            action=Action.INVOKE,
            scene_id=scene_id,
            model_tier=model_tier,
            model_id=model_id,
            inference_profile_arn=inference_profile_arn,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            duration_ms=duration_ms,
            message="Bedrock invocation",
            **extra,
        )

    def log_retry(
        self,
        stage: Stage,
        scene_id: str | None = None,
        attempt: int = 1,
        max_attempts: int | None = None,
        error: str | None = None,
        **extra: Any,
    ) -> LogEntry:
        """Log a retry action."""
        msg = f"Retry attempt {attempt}"
        if max_attempts:
            msg += f"/{max_attempts}"
        return self.log(
            stage=stage,
            action=Action.RETRY,
            scene_id=scene_id,
            message=msg,
            error=error,
            **extra,
        )

    def log_fail(
        self,
        stage: Stage,
        scene_id: str | None = None,
        error: str | None = None,
        **extra: Any,
    ) -> LogEntry:
        """Log a failure."""
        return self.log(
            stage=stage,
            action=Action.FAIL,
            scene_id=scene_id,
            error=error,
            message="Operation failed",
            **extra,
        )

    def log_stage_start(self, stage: Stage, **extra: Any) -> LogEntry:
        """Log stage start."""
        return self.log(
            stage=stage,
            action=Action.START,
            message=f"Starting {stage.value} stage",
            **extra,
        )

    def log_stage_complete(
        self,
        stage: Stage,
        duration_ms: int | None = None,
        **extra: Any,
    ) -> LogEntry:
        """Log stage completion."""
        return self.log(
            stage=stage,
            action=Action.COMPLETE,
            duration_ms=duration_ms,
            message=f"Completed {stage.value} stage",
            **extra,
        )

    def get_entries(self) -> list[LogEntry]:
        """Get all log entries."""
        return self._entries.copy()

    def get_summary(self) -> dict[str, Any]:
        """Get summary statistics from log entries."""
        actions = {}
        stages = {}
        errors = []

        for entry in self._entries:
            actions[entry.action] = actions.get(entry.action, 0) + 1
            stages[entry.stage] = stages.get(entry.stage, 0) + 1
            if entry.error:
                errors.append({"stage": entry.stage, "error": entry.error})

        return {
            "total_entries": len(self._entries),
            "by_action": actions,
            "by_stage": stages,
            "errors": errors,
        }

    def print_summary_table(self, guard: BedrockCallGuard | None = None) -> None:
        """Print a summary table of log entries."""
        summary = self.get_summary()

        table = Table(title="Pipeline Log Summary")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", justify="right")

        table.add_row("Total Log Entries", str(summary["total_entries"]))

        for action, count in sorted(summary["by_action"].items()):
            style = "green" if action == "COMPLETE" else "yellow" if action == "SKIP" else "red" if action == "FAIL" else ""
            if style:
                table.add_row(f"  {action}", f"[{style}]{count}[/{style}]")
            else:
                table.add_row(f"  {action}", str(count))

        if guard:
            stats = guard.get_stats()
            table.add_row("Bedrock Calls", str(stats["call_count"]))
            if stats["max_calls"]:
                table.add_row("  Max Allowed", str(stats["max_calls"]))
            if self.verbose and stats["total_tokens"] > 0:
                table.add_row("  Input Tokens", f"{stats['total_input_tokens']:,}")
                table.add_row("  Output Tokens", f"{stats['total_output_tokens']:,}")
                table.add_row("  Total Tokens", f"{stats['total_tokens']:,}")

        self.console.print(table)

        if summary["errors"]:
            from rich.markup import escape
            self.console.print(
                Panel(
                    "\n".join(f"[{e['stage']}] {escape(e['error'])}" for e in summary["errors"]),
                    title="[red]Errors[/red]",
                    border_style="red",
                )
            )
