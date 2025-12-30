"""Scene summarizer - generate structured summaries using LLM."""

from dataclasses import dataclass
from typing import Any

from src.diehard_pipeline.splitter import SceneRecord


@dataclass
class DamageCategory:
    """A specific damage category assessment."""

    level: str  # none, low, moderate, high, severe
    notes: str


@dataclass
class StructuralDamage:
    """Structural damage assessment for a scene."""

    overall_level: str
    confidence: float
    categories: dict[str, DamageCategory]
    areas_affected: list[str]
    immediate_hazards: list[str]
    follow_on_risks: list[str]
    evidence: list[str]


@dataclass
class VisionRequest:
    """Request for visual verification."""

    needs_vision: bool
    priority: str  # low, medium, high
    why: list[str]
    look_for: list[dict[str, str]]


@dataclass
class PlotSummary:
    """Plot summary for a scene."""

    logline: str
    beats: list[str]
    characters_present: list[str]
    goal_before: str
    goal_after: str
    stakes_change: str


@dataclass
class Traceability:
    """Traceability information for a summary."""

    source: str
    char_range: tuple[int, int]
    scene_hash: str
    key_quotes: list[dict[str, str]]


@dataclass
class SceneSummary:
    """Complete scene summary conforming to schema."""

    scene_id: str
    heading: str
    plot_summary: PlotSummary
    vision: VisionRequest
    structural_damage: StructuralDamage
    traceability: Traceability

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "scene_id": self.scene_id,
            "heading": self.heading,
            "plot_summary": {
                "logline": self.plot_summary.logline,
                "beats": self.plot_summary.beats,
                "characters_present": self.plot_summary.characters_present,
                "state_change": {
                    "goal_before": self.plot_summary.goal_before,
                    "goal_after": self.plot_summary.goal_after,
                    "stakes_change": self.plot_summary.stakes_change,
                },
            },
            "vision": {
                "needs_vision": self.vision.needs_vision,
                "priority": self.vision.priority,
                "why": self.vision.why,
                "look_for": self.vision.look_for,
            },
            "structural_damage": {
                "overall_level": self.structural_damage.overall_level,
                "confidence": self.structural_damage.confidence,
                "categories": {
                    k: {"level": v.level, "notes": v.notes}
                    for k, v in self.structural_damage.categories.items()
                },
                "estimated_impact": {
                    "areas_affected": self.structural_damage.areas_affected,
                    "immediate_hazards": self.structural_damage.immediate_hazards,
                    "follow_on_risks": self.structural_damage.follow_on_risks,
                },
                "evidence": self.structural_damage.evidence,
            },
            "traceability": {
                "source": self.traceability.source,
                "char_range": list(self.traceability.char_range),
                "scene_hash": self.traceability.scene_hash,
                "key_quotes": self.traceability.key_quotes,
            },
        }


class SceneSummarizer:
    """Generate structured summaries for scenes.

    This is a placeholder for the actual LLM-based summarizer.
    In production, this would call AWS Bedrock or another LLM service.
    """

    def __init__(self, model_id: str | None = None):
        self.model_id = model_id or "anthropic.claude-3-sonnet-20240229-v1:0"

    def summarize(self, scene: SceneRecord, script_source: str) -> SceneSummary:
        """Generate a summary for a scene.

        Args:
            scene: The scene record to summarize
            script_source: The source file name for traceability

        Returns:
            A structured SceneSummary

        Note:
            This is a stub implementation. The actual implementation
            would call an LLM with a carefully crafted prompt and
            parse the structured JSON response.
        """
        # Placeholder implementation - returns minimal valid summary
        return SceneSummary(
            scene_id=scene.scene_id,
            heading=scene.heading,
            plot_summary=PlotSummary(
                logline="[Pending LLM analysis]",
                beats=["[Pending LLM analysis]"],
                characters_present=["[Pending LLM analysis]"],
                goal_before="[Pending LLM analysis]",
                goal_after="[Pending LLM analysis]",
                stakes_change="[Pending LLM analysis]",
            ),
            vision=VisionRequest(
                needs_vision=True,
                priority="medium",
                why=["Scene not yet analyzed by LLM"],
                look_for=[{"target": "general", "details": "Verify scene contents"}],
            ),
            structural_damage=StructuralDamage(
                overall_level="unknown",
                confidence=0.0,
                categories={
                    "fire_smoke": DamageCategory(level="unknown", notes="Pending analysis"),
                    "explosion_blast": DamageCategory(level="unknown", notes="Pending analysis"),
                    "ballistic_damage": DamageCategory(level="unknown", notes="Pending analysis"),
                    "egress_blocked": DamageCategory(level="unknown", notes="Pending analysis"),
                    "water_damage": DamageCategory(level="unknown", notes="Pending analysis"),
                },
                areas_affected=[],
                immediate_hazards=[],
                follow_on_risks=[],
                evidence=[],
            ),
            traceability=Traceability(
                source=script_source,
                char_range=(scene.start_char, scene.end_char),
                scene_hash=scene.scene_hash,
                key_quotes=[],
            ),
        )
