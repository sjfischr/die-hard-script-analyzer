"""Scene Summary Agent - AWS Strands-based agent for generating scene summaries.

This agent uses AWS Bedrock with Claude models to analyze screenplay scenes
and produce structured, evidence-aware summaries with damage assessments.
"""

import json
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

from strands import Agent
from strands.models import BedrockModel

from ..config import (
    AWS_REGION,
    DEFAULT_MODEL_TIER,
    MAX_RETRIES,
    RETRY_DELAY_SECONDS,
    BedrockModelConfig,
    ModelTier,
    get_model_config,
)
from ..validators import ValidationError, validate_summary


@dataclass
class AgentTrace:
    """Trace information for agent execution."""

    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    model_tier: str = ""
    model_id: str = ""
    scene_id: str = ""
    prompt_system: str = ""
    prompt_user: str = ""
    raw_output: str = ""
    parsed_json: dict | None = None
    validation_errors: list[str] = field(default_factory=list)
    retry_count: int = 0
    success: bool = False
    error_message: str = ""
    duration_seconds: float = 0.0


def _truncate_text(text: str, max_chars: int = 2000) -> str:
    """Truncate text for verbose output, preserving start and end."""
    if len(text) <= max_chars:
        return text
    half = max_chars // 2 - 20
    return f"{text[:half]}\n... [{len(text) - max_chars} chars truncated] ...\n{text[-half:]}"


def _print_verbose(title: str, content: str, color: str = "cyan") -> None:
    """Print verbose output with formatting."""
    try:
        from rich.console import Console
        from rich.panel import Panel

        console = Console(stderr=True)
        console.print(Panel(content, title=title, border_style=color))
    except ImportError:
        print(f"\n=== {title} ===", file=sys.stderr)
        print(content, file=sys.stderr)
        print("=" * (len(title) + 8), file=sys.stderr)


def _extract_json(text: str) -> dict[str, Any]:
    """Extract JSON from model output, handling various formats.

    Args:
        text: Raw model output text

    Returns:
        Parsed JSON dictionary

    Raises:
        ValueError: If no valid JSON found
    """
    # Try direct parse first
    text = text.strip()

    # Remove markdown code blocks if present
    if text.startswith("```"):
        # Find the end of the opening fence
        first_newline = text.find("\n")
        if first_newline != -1:
            text = text[first_newline + 1:]
        # Remove closing fence
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()

    # Try to find JSON object
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find JSON within the text
    json_match = re.search(r"\{[\s\S]*\}", text)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass

    raise ValueError(f"Could not extract valid JSON from output: {text[:500]}...")

# System prompt for the scene summary agent
SYSTEM_PROMPT = """You are an expert screenplay analyst specializing in structural damage assessment and scene analysis.

Your task is to analyze a single scene from a screenplay and produce a structured JSON summary.

CRITICAL RULES:
1. ONLY use information explicitly stated in the provided scene text (raw_text field)
2. If a physical claim cannot be supported by the text, mark it as UNKNOWN and add it to vision.look_for
3. Use cautious language - do NOT infer quantities, dimensions, or details not in the text
4. Every claim must be traceable to specific text in the scene
5. Output ONLY valid JSON - no markdown, no explanations, no text before or after the JSON

DAMAGE ASSESSMENT CATEGORIES:
- fire_smoke: Fire, smoke, heat damage indicators
- explosion_blast: Explosion damage, blast effects, debris
- ballistic_damage: Gunfire damage to structures, bullet holes
- egress_blocked: Blocked exits, stairs, elevators
- water_damage: Sprinkler activation, pipe breaks, flooding

DAMAGE LEVELS (use exactly these values):
- none: No evidence of this damage type in the scene
- low: Minor, superficial damage mentioned
- moderate: Significant but contained damage
- high: Major damage affecting multiple areas
- severe: Catastrophic damage with structural implications

CONFIDENCE SCORING:
- 0.0-0.3: Speculative, minimal text support
- 0.4-0.6: Some evidence but incomplete
- 0.7-0.9: Strong text support, high confidence
- 1.0: Explicit and unambiguous in text

OUTPUT FORMAT:
You must output a single JSON object matching this exact structure (no other text):
{
  "scene_id": "S0001",
  "heading": "...",
  "plot_summary": {
    "logline": "One sentence summary",
    "beats": ["beat 1", "beat 2", ...],
    "characters_present": ["Character 1", ...],
    "state_change": {
      "goal_before": "...",
      "goal_after": "...",
      "stakes_change": "..."
    }
  },
  "vision": {
    "needs_vision": true/false,
    "priority": "low|medium|high",
    "why": ["reason 1", ...],
    "look_for": [
      {"target": "what to look for", "details": "specific question to answer"},
      ...
    ]
  },
  "structural_damage": {
    "overall_level": "none|low|moderate|high|severe",
    "confidence": 0.0-1.0,
    "categories": {
      "fire_smoke": {"level": "...", "notes": "..."},
      "explosion_blast": {"level": "...", "notes": "..."},
      "ballistic_damage": {"level": "...", "notes": "..."},
      "egress_blocked": {"level": "...", "notes": "..."},
      "water_damage": {"level": "...", "notes": "..."}
    },
    "estimated_impact": {
      "areas_affected": ["area 1", ...],
      "immediate_hazards": ["hazard 1", ...],
      "follow_on_risks": ["risk 1", ...]
    },
    "evidence": ["quote or paraphrase from text", ...]
  },
  "traceability": {
    "source": "...",
    "char_range": [start, end],
    "scene_hash": "...",
    "key_quotes": [
      {"text": "exact quote (<=25 words)", "reason": "why this quote matters"},
      ...
    ]
  }
}"""


REPAIR_PROMPT_TEMPLATE = """The previous JSON output had validation errors:

{errors}

Please output the corrected JSON only. Fix the specific validation errors listed above.
Ensure all required fields are present and values match the allowed enums.
Output ONLY the corrected JSON - no explanations or markdown."""


class SceneSummaryAgent:
    """Agent for generating structured scene summaries using AWS Bedrock.

    This agent analyzes screenplay scenes and produces schema-validated
    summaries including plot analysis, damage assessment, and vision requests.
    """

    def __init__(self, verbose: bool = False):
        """Initialize the scene summary agent.

        Args:
            verbose: If True, print detailed execution traces
        """
        self.verbose = verbose
        self._agents: dict[ModelTier, Agent] = {}

    def _get_agent(self, model_tier: ModelTier) -> Agent:
        """Get or create an Agent for the specified model tier.

        Args:
            model_tier: The model tier to use

        Returns:
            Configured Strands Agent instance
        """
        if model_tier not in self._agents:
            config = get_model_config(model_tier)

            if self.verbose:
                _print_verbose(
                    f"Model Selection: {model_tier.upper()}",
                    f"Model ID: {config.model_id}\n"
                    f"ARN: {config.inference_profile_arn}\n"
                    f"Description: {config.description}\n"
                    f"Max Tokens: {config.max_tokens}\n"
                    f"Temperature: {config.temperature}",
                    color="blue",
                )

            # Create Bedrock model with inference profile
            bedrock_model = BedrockModel(
                model_id=config.inference_profile_arn,
                region_name=AWS_REGION,
                max_tokens=config.max_tokens,
                temperature=config.temperature,
            )

            # Create the agent
            self._agents[model_tier] = Agent(
                model=bedrock_model,
                system_prompt=SYSTEM_PROMPT,
            )

        return self._agents[model_tier]

    def _build_user_prompt(self, scene: dict[str, Any]) -> str:
        """Build the user prompt for scene analysis.

        Args:
            scene: Scene dictionary with scene_id, heading, raw_text, etc.

        Returns:
            Formatted user prompt string
        """
        scene_id = scene.get("scene_id", "UNKNOWN")
        heading = scene.get("heading", "UNKNOWN")
        raw_text = scene.get("raw_text", "")
        source = scene.get("source", "unknown")
        char_start = scene.get("char_start", scene.get("start_char", 0))
        char_end = scene.get("char_end", scene.get("end_char", 0))
        scene_hash = scene.get("scene_hash", "")

        prompt = f"""Analyze this screenplay scene and produce a JSON summary.

SCENE METADATA:
- scene_id: {scene_id}
- heading: {heading}
- source: {source}
- char_range: [{char_start}, {char_end}]
- scene_hash: {scene_hash}

SCENE TEXT (raw_text):
\"\"\"
{raw_text}
\"\"\"

Analyze the scene above and output a single JSON object matching the required schema.
Include the provided metadata (scene_id, heading, source, char_range, scene_hash) in your output.
Remember: Output ONLY valid JSON, no other text."""

        return prompt

    def _call_and_validate(
        self,
        agent: Agent,
        user_prompt: str,
        model_tier: ModelTier,
        trace: AgentTrace,
    ) -> dict[str, Any]:
        """Call the model and validate output with retries.

        Args:
            agent: The Strands agent to use
            user_prompt: The user prompt to send
            model_tier: Model tier for logging
            trace: AgentTrace object to update

        Returns:
            Validated summary dictionary

        Raises:
            ValidationError: If validation fails after all retries
            Exception: If model call fails
        """
        current_prompt = user_prompt
        last_errors: list[str] = []

        for attempt in range(MAX_RETRIES + 1):
            trace.retry_count = attempt

            if self.verbose and attempt > 0:
                _print_verbose(
                    f"Retry Attempt {attempt}/{MAX_RETRIES}",
                    f"Previous errors:\n" + "\n".join(f"  - {e}" for e in last_errors),
                    color="yellow",
                )
                time.sleep(RETRY_DELAY_SECONDS)

            # Call the model
            try:
                if self.verbose:
                    _print_verbose(
                        "User Prompt",
                        _truncate_text(current_prompt, 3000),
                        color="green",
                    )

                response = agent(current_prompt)
                raw_output = str(response)
                trace.raw_output = raw_output

                if self.verbose:
                    _print_verbose(
                        "Raw Model Output",
                        _truncate_text(raw_output, 4000),
                        color="magenta",
                    )

            except Exception as e:
                trace.error_message = f"Model call failed: {str(e)}"
                if self.verbose:
                    _print_verbose("Model Error", str(e), color="red")
                raise

            # Parse JSON
            try:
                parsed = _extract_json(raw_output)
                trace.parsed_json = parsed
            except ValueError as e:
                last_errors = [f"JSON parsing error: {str(e)}"]
                trace.validation_errors = last_errors
                if attempt < MAX_RETRIES:
                    current_prompt = REPAIR_PROMPT_TEMPLATE.format(
                        errors="\n".join(last_errors)
                    )
                    continue
                raise ValidationError(last_errors)

            # Validate against schema
            errors = validate_summary(parsed)
            if not errors:
                trace.success = True
                if self.verbose:
                    _print_verbose(
                        "Validation Success",
                        f"Summary validated successfully on attempt {attempt + 1}",
                        color="green",
                    )
                return parsed

            # Validation failed
            trace.validation_errors = errors
            last_errors = errors

            if self.verbose:
                _print_verbose(
                    "Validation Errors",
                    "\n".join(f"  - {e}" for e in errors),
                    color="red",
                )

            if attempt < MAX_RETRIES:
                current_prompt = REPAIR_PROMPT_TEMPLATE.format(
                    errors="\n".join(errors)
                )

        # All retries exhausted
        raise ValidationError(last_errors)

    def summarize(
        self,
        scene: dict[str, Any],
        model_tier: ModelTier = DEFAULT_MODEL_TIER,
        verbose: bool | None = None,
    ) -> dict[str, Any]:
        """Generate a structured summary for a scene.

        Args:
            scene: Scene dictionary containing:
                - scene_id: Scene identifier (e.g., "S0001")
                - heading: Scene heading
                - raw_text: Full scene text
                - source: Source file name
                - char_start/start_char: Start character position
                - char_end/end_char: End character position
                - scene_hash: SHA-256 hash of scene content
            model_tier: Which model tier to use ('haiku', 'sonnet', 'opus')
            verbose: Override instance verbose setting

        Returns:
            Dictionary matching schemas/summary.schema.json

        Raises:
            ValidationError: If summary fails validation after retries
            Exception: If Bedrock call fails
        """
        # Handle verbose override
        orig_verbose = self.verbose
        if verbose is not None:
            self.verbose = verbose

        start_time = time.time()
        trace = AgentTrace(
            model_tier=model_tier,
            scene_id=scene.get("scene_id", "UNKNOWN"),
        )

        try:
            # Get or create agent for this model tier
            agent = self._get_agent(model_tier)
            config = get_model_config(model_tier)
            trace.model_id = config.model_id
            trace.prompt_system = SYSTEM_PROMPT

            # Build user prompt
            user_prompt = self._build_user_prompt(scene)
            trace.prompt_user = user_prompt

            if self.verbose:
                _print_verbose(
                    f"Processing Scene: {trace.scene_id}",
                    f"Model: {model_tier} ({config.model_id})\n"
                    f"Heading: {scene.get('heading', 'N/A')[:100]}",
                    color="cyan",
                )

            # Call model with validation and retries
            result = self._call_and_validate(agent, user_prompt, model_tier, trace)

            trace.duration_seconds = time.time() - start_time

            if self.verbose:
                _print_verbose(
                    "Summary Complete",
                    f"Scene: {trace.scene_id}\n"
                    f"Duration: {trace.duration_seconds:.2f}s\n"
                    f"Retries: {trace.retry_count}\n"
                    f"Damage Level: {result.get('structural_damage', {}).get('overall_level', 'N/A')}\n"
                    f"Needs Vision: {result.get('vision', {}).get('needs_vision', 'N/A')}",
                    color="green",
                )

            return result

        except Exception as e:
            trace.duration_seconds = time.time() - start_time
            trace.error_message = str(e)
            if self.verbose:
                _print_verbose(
                    "Summarization Failed",
                    f"Scene: {trace.scene_id}\n"
                    f"Error: {str(e)}\n"
                    f"Duration: {trace.duration_seconds:.2f}s",
                    color="red",
                )
            raise

        finally:
            self.verbose = orig_verbose
