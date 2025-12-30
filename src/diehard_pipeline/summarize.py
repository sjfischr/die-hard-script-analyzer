"""Scene summarization orchestration module.

Handles reading scenes from scenes.jsonl, checking idempotency,
calling the SceneSummaryAgent, and writing validated summary.json files.
"""

import json
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator

from .agents import SceneSummaryAgent
from .config import DEFAULT_MODEL_TIER, DEFAULT_OUTPUT_ROOT, DEFAULT_SCRIPT_NAME, ModelTier
from .validators import ValidationError, validate_summary

if TYPE_CHECKING:
    from .logging import BedrockCallGuard, PipelineLogger


class SceneStatus(Enum):
    """Status of scene processing."""

    SKIP = "SKIP"  # Already processed with same hash
    WRITE = "WRITE"  # Successfully processed and written
    RETRY = "RETRY"  # Required retries but succeeded
    FAIL = "FAIL"  # Failed after all retries


@dataclass
class ProcessingResult:
    """Result of processing a single scene."""

    scene_id: str
    status: SceneStatus
    message: str
    retries: int = 0
    error: str | None = None


def _log(message: str, verbose: bool = True) -> None:
    """Log a message to stderr."""
    if verbose:
        print(message, file=sys.stderr)


def read_scenes_jsonl(jsonl_path: Path) -> list[dict[str, Any]]:
    """Read all scenes from a JSONL file.

    Args:
        jsonl_path: Path to the scenes.jsonl file

    Returns:
        List of scene dictionaries

    Raises:
        FileNotFoundError: If the file doesn't exist
        json.JSONDecodeError: If a line contains invalid JSON
    """
    if not jsonl_path.exists():
        raise FileNotFoundError(f"Scenes file not found: {jsonl_path}")

    scenes = []
    with jsonl_path.open("r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if line:
                try:
                    scenes.append(json.loads(line))
                except json.JSONDecodeError as e:
                    raise json.JSONDecodeError(
                        f"Invalid JSON on line {line_num}: {e.msg}",
                        e.doc,
                        e.pos,
                    )
    return scenes


def get_summary_path(out_dir: Path, scene_id: str) -> Path:
    """Get the path where a scene's summary.json should be written.

    Args:
        out_dir: Base output directory (e.g., processed_files/die-hard-script)
        scene_id: Scene identifier (e.g., "S0001")

    Returns:
        Path to summary.json file
    """
    return out_dir / "scenes" / scene_id / "summary.json"


@dataclass
class IdempotencyResult:
    """Result of idempotency check."""

    should_skip: bool
    reason: str
    previous_hash: str | None = None
    current_hash: str | None = None
    validation_errors: list[str] | None = None


def check_idempotency(summary_path: Path, scene_hash: str) -> IdempotencyResult:
    """Check if a scene has already been processed with the same hash AND valid schema.

    Rules:
    - If summary.json doesn't exist -> REGENERATE (no previous summary)
    - If summary.json exists but has invalid JSON -> REGENERATE (corrupted file)
    - If summary.json exists but fails schema validation -> REGENERATE (schema corruption)
    - If summary.json exists and valid but scene_hash differs -> REGENERATE (text changed)
    - If summary.json exists, valid, and hash matches -> SKIP (already processed)

    Args:
        summary_path: Path to the existing summary.json (may not exist)
        scene_hash: SHA-256 hash of the current scene content

    Returns:
        IdempotencyResult with skip decision and detailed reason
    """
    if not summary_path.exists():
        return IdempotencyResult(
            should_skip=False,
            reason="No existing summary.json",
            current_hash=scene_hash,
        )

    # Try to read and parse JSON
    try:
        existing = json.loads(summary_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return IdempotencyResult(
            should_skip=False,
            reason=f"Invalid JSON in existing summary: {e.msg}",
            current_hash=scene_hash,
        )

    # Validate against schema
    validation_errors = validate_summary(existing)
    if validation_errors:
        return IdempotencyResult(
            should_skip=False,
            reason="Existing summary fails schema validation",
            current_hash=scene_hash,
            validation_errors=validation_errors[:3],  # First 3 errors
        )

    # Extract previous hash
    previous_hash = existing.get("traceability", {}).get("scene_hash", "")

    # Check if hash matches
    if previous_hash != scene_hash:
        return IdempotencyResult(
            should_skip=False,
            reason="Scene text has changed (hash mismatch)",
            previous_hash=previous_hash,
            current_hash=scene_hash,
        )

    # All checks passed - skip
    return IdempotencyResult(
        should_skip=True,
        reason="Valid summary exists with matching scene_hash",
        previous_hash=previous_hash,
        current_hash=scene_hash,
    )


def write_summary(summary_path: Path, summary: dict[str, Any]) -> None:
    """Write a validated summary to disk.

    Args:
        summary_path: Path where to write the summary
        summary: Summary dictionary to write

    Raises:
        ValidationError: If the summary is invalid
    """
    # Validate before writing
    errors = validate_summary(summary)
    if errors:
        raise ValidationError(errors)

    # Ensure directory exists
    summary_path.parent.mkdir(parents=True, exist_ok=True)

    # Write with pretty formatting
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def _log_idempotency(
    scene_id: str,
    idempotency: IdempotencyResult,
    verbose: bool,
) -> None:
    """Log detailed idempotency check results in verbose mode."""
    if not verbose:
        return

    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text

    console = Console(stderr=True)

    content = Text()
    content.append(f"Reason: ", style="bold")
    content.append(f"{idempotency.reason}\n")

    if idempotency.previous_hash or idempotency.current_hash:
        content.append(f"\nHashes:\n", style="bold")
        if idempotency.previous_hash:
            content.append(f"  Previous: {idempotency.previous_hash[:16]}...\n", style="dim")
        if idempotency.current_hash:
            content.append(f"  Current:  {idempotency.current_hash[:16]}...\n", style="cyan")

    if idempotency.validation_errors:
        content.append(f"\nValidation errors:\n", style="bold red")
        for err in idempotency.validation_errors:
            content.append(f"  • {err}\n", style="red")

    action = "SKIP" if idempotency.should_skip else "REGENERATE"
    style = "green" if idempotency.should_skip else "yellow"

    console.print(
        Panel(
            content,
            title=f"[{style}]Idempotency Check: {scene_id} → {action}[/{style}]",
            border_style=style,
        )
    )


def process_scene(
    scene: dict[str, Any],
    out_dir: Path,
    agent: SceneSummaryAgent,
    model_tier: ModelTier = DEFAULT_MODEL_TIER,
    source_file: str = "",
    force: bool = False,
    verbose: bool = False,
    logger: "PipelineLogger | None" = None,
    guard: "BedrockCallGuard | None" = None,
) -> ProcessingResult:
    """Process a single scene and write its summary.

    Args:
        scene: Scene dictionary from scenes.jsonl
        out_dir: Output directory (e.g., processed_files/die-hard-script)
        agent: SceneSummaryAgent instance
        model_tier: Model tier to use
        source_file: Source file name for traceability
        force: If True, skip idempotency check
        verbose: Enable verbose logging
        logger: Optional PipelineLogger for structured logging
        guard: Optional BedrockCallGuard for rate limiting

    Returns:
        ProcessingResult with status and details
    """
    from .logging import Action, Stage

    scene_id = scene.get("scene_id", "UNKNOWN")
    scene_hash = scene.get("scene_hash", "")
    summary_path = get_summary_path(out_dir, scene_id)

    # Check idempotency (returns detailed result)
    idempotency = check_idempotency(summary_path, scene_hash)

    # Log idempotency details in verbose mode
    _log_idempotency(scene_id, idempotency, verbose)

    # Skip if idempotent and not forced
    if not force and idempotency.should_skip:
        if logger:
            logger.log_skip(Stage.SUMMARIZE, scene_id=scene_id, reason=idempotency.reason)
        return ProcessingResult(
            scene_id=scene_id,
            status=SceneStatus.SKIP,
            message=idempotency.reason,
        )

    # Check guardrail before making Bedrock call
    if guard:
        guard.check_and_increment()

    # Add source to scene for traceability
    scene_with_source = {**scene, "source": source_file}

    try:
        # Log the invocation
        if logger:
            from .config import get_model_config
            config = get_model_config(model_tier)
            logger.log_invoke(
                scene_id=scene_id,
                model_tier=model_tier,
                model_id=config.model_id if verbose else None,
                inference_profile_arn=config.inference_profile_arn if verbose else None,
            )

        # Call the agent
        summary = agent.summarize(
            scene=scene_with_source,
            model_tier=model_tier,
            verbose=verbose,
        )

        # Write the summary
        write_summary(summary_path, summary)

        if logger:
            logger.log_write(Stage.SUMMARIZE, scene_id=scene_id, artifact="summary.json")

        return ProcessingResult(
            scene_id=scene_id,
            status=SceneStatus.WRITE,
            message=f"Written to {summary_path.relative_to(out_dir.parent) if out_dir.parent.exists() else summary_path}",
        )

    except ValidationError as e:
        if logger:
            logger.log_fail(Stage.SUMMARIZE, scene_id=scene_id, error="; ".join(e.errors[:3]))
        return ProcessingResult(
            scene_id=scene_id,
            status=SceneStatus.FAIL,
            message="Validation failed after retries",
            error="; ".join(e.errors[:3]),  # First 3 errors
        )

    except Exception as e:
        if logger:
            from .logging import Stage
            logger.log_fail(Stage.SUMMARIZE, scene_id=scene_id, error=str(e))
        return ProcessingResult(
            scene_id=scene_id,
            status=SceneStatus.FAIL,
            message=f"Processing failed: {type(e).__name__}",
            error=str(e),
        )


def process_scenes(
    script_name: str = DEFAULT_SCRIPT_NAME,
    out_root: str = DEFAULT_OUTPUT_ROOT,
    model_tier: ModelTier = DEFAULT_MODEL_TIER,
    scene_ids: list[str] | None = None,
    max_scenes: int | None = None,
    force: bool = False,
    verbose: bool = False,
    logger: "PipelineLogger | None" = None,
    guard: "BedrockCallGuard | None" = None,
) -> Iterator[ProcessingResult]:
    """Process multiple scenes and yield results.

    Args:
        script_name: Name of the script (e.g., "die-hard-script")
        out_root: Root output directory (default: "processed_files")
        model_tier: Model tier to use for summarization
        scene_ids: Optional list of specific scene IDs to process
        max_scenes: Maximum number of scenes to process
        force: If True, reprocess even if already done
        verbose: Enable verbose logging
        logger: Optional PipelineLogger for structured logging
        guard: Optional BedrockCallGuard for rate limiting

    Yields:
        ProcessingResult for each scene processed
    """
    out_dir = Path(out_root) / script_name
    jsonl_path = out_dir / "scenes.jsonl"
    source_file = f"{script_name}.txt"

    # Read scenes
    _log(f"Reading scenes from: {jsonl_path}", verbose)
    scenes = read_scenes_jsonl(jsonl_path)
    _log(f"Found {len(scenes)} scenes", verbose)

    # Filter by scene_ids if specified
    if scene_ids:
        scene_id_set = set(scene_ids)
        scenes = [s for s in scenes if s.get("scene_id") in scene_id_set]
        _log(f"Filtered to {len(scenes)} scenes by ID", verbose)

    # Limit by max_scenes
    if max_scenes is not None and max_scenes > 0:
        scenes = scenes[:max_scenes]
        _log(f"Limited to {len(scenes)} scenes", verbose)

    # Create agent
    agent = SceneSummaryAgent(verbose=verbose)

    # Process each scene
    for scene in scenes:
        result = process_scene(
            scene=scene,
            out_dir=out_dir,
            agent=agent,
            model_tier=model_tier,
            source_file=source_file,
            force=force,
            verbose=verbose,
            logger=logger,
            guard=guard,
        )
        yield result


def summarize_script(
    script_name: str = DEFAULT_SCRIPT_NAME,
    out_root: str = DEFAULT_OUTPUT_ROOT,
    model_tier: ModelTier = DEFAULT_MODEL_TIER,
    scene_id: str | None = None,
    max_scenes: int | None = None,
    force: bool = False,
    verbose: bool = False,
    logger: "PipelineLogger | None" = None,
    guard: "BedrockCallGuard | None" = None,
) -> dict[str, int]:
    """Process all scenes for a script and return summary statistics.

    Args:
        script_name: Name of the script
        out_root: Root output directory
        model_tier: Model tier to use
        scene_id: Optional single scene ID to process
        max_scenes: Maximum scenes to process
        force: If True, reprocess all
        verbose: Enable verbose logging
        logger: Optional PipelineLogger for structured logging
        guard: Optional BedrockCallGuard for rate limiting

    Returns:
        Dictionary with counts per status (SKIP, WRITE, RETRY, FAIL)
    """
    scene_ids = [scene_id] if scene_id else None
    stats = {status.value: 0 for status in SceneStatus}

    for result in process_scenes(
        script_name=script_name,
        out_root=out_root,
        model_tier=model_tier,
        scene_ids=scene_ids,
        max_scenes=max_scenes,
        force=force,
        verbose=verbose,
        logger=logger,
        guard=guard,
    ):
        stats[result.status.value] += 1
        
        # Log result
        status_emoji = {
            SceneStatus.SKIP: "⏭️",
            SceneStatus.WRITE: "✅",
            SceneStatus.RETRY: "🔄",
            SceneStatus.FAIL: "❌",
        }
        emoji = status_emoji.get(result.status, "?")
        _log(f"{emoji} [{result.status.value}] {result.scene_id}: {result.message}", verbose=True)
        
        if result.error:
            _log(f"   Error: {result.error}", verbose=True)

    return stats
