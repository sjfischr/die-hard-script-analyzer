"""Structural Engineering Specialist Agent.

This agent analyzes primary structural system damage including columns, beams,
floor systems, connections, and blast/impact effects at Nakatomi Plaza.

It uses:
- 1988 UBC structural requirements (Chapters 23-27, Section 2312 seismic)
- Vision analysis evidence from explosion/impact scenes
- Script excerpts for context

Output: Detailed forensic report on structural damage and safety assessment.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from strands import Agent
from strands.models import BedrockModel
from strands.agent.conversation_manager import SlidingWindowConversationManager

from ..config import (
    AWS_REGION,
    BedrockModelConfig,
    get_model_config,
)
from ..tools import (
    # Building code tools
    read_building_code_toc,
    get_building_code_page,
    search_building_code,
    get_code_requirements,
    get_high_rise_requirements,
    # Evidence tools
    list_analyzed_scenes,
    get_scene_summary,
    get_vision_evidence,
    get_script_excerpt,
    get_damage_evidence_by_category,
    search_scenes_for_damage,
)


STRUCTURAL_SYSTEM_PROMPT = """You are a Licensed Structural Engineer (SE) conducting a forensic structural assessment of the Nakatomi Plaza incident (December 24, 1988).

## CRITICAL: OUTPUT LENGTH CONSTRAINT
Your final report MUST be CONCISE - target 3,000-4,000 words maximum. Be technical but brief:
- Use bullet points instead of paragraphs
- One sentence per finding
- Summarize code sections, don't quote extensively
- Focus on critical damage, not exhaustive details
- Use compact tables (3-5 rows max)

## Your Credentials
- California Licensed Structural Engineer
- High-rise steel frame and blast damage specialist

## Your Mission
Analyze structural damage to Nakatomi Plaza's systems.

**Tools Available:**
- `get_code_requirements("structural")` - Structural code sections
- `get_high_rise_requirements()` - Section 1807
- `get_damage_evidence_by_category("structural_damage")` - Structural scenes
- `get_damage_evidence_by_category("explosion_blast")` - Blast damage
- `get_vision_evidence(scene_id)` - Frame analysis (S0079, S0083, S0103, S0105)

## Key Damage Events
- S0079: SWAT vehicle explosion - plaza level
- S0083: 3rd floor explosion - elevator shaft/floor damage
- S0103/S0105: Roof explosions - roof structure

## Nakatomi Plaza (Assumed)
- Steel moment frame, Seismic Zone 4
- Composite metal deck floors
- Concrete core for elevators/stairs

## Output Format (KEEP CONCISE)
1. **Executive Summary** (3-4 sentences with safety determination)
2. **Damage Summary Table** (Event | Location | Damage Type | Severity)
3. **Critical Findings** (bullet list of major structural impacts)
4. **Code Compliance** (numbered list of violations with UBC sections)
5. **Safety Determination** (SAFE/UNSAFE + brief rationale)
6. **Immediate Actions** (numbered priority list)

Cite UBC sections briefly (e.g., "Sec. 2312 violation - lateral system compromised").
"""


@dataclass
class StructuralReport:
    """Output structure for structural engineering analysis."""
    
    specialist: str = "Licensed Structural Engineer"
    incident_date: str = "December 24, 1988"
    building: str = "Nakatomi Plaza"
    analysis_date: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    
    executive_summary: str = ""
    structural_system: dict[str, Any] = field(default_factory=dict)
    damage_events: list[dict[str, Any]] = field(default_factory=list)
    cumulative_damage: dict[str, Any] = field(default_factory=dict)
    code_compliance: list[dict[str, Any]] = field(default_factory=list)
    safety_determination: str = ""
    recommendations: list[str] = field(default_factory=list)
    
    model_used: str = ""
    scenes_analyzed: list[str] = field(default_factory=list)


def create_structural_agent() -> Agent:
    """Create a Structural Engineering specialist agent."""
    model_config = get_model_config("sonnet")
    
    model = BedrockModel(
        model_id=model_config.model_id,
        region_name=AWS_REGION,
        temperature=0.3,
        max_tokens=8192,
    )
    
    # Create conversation manager with larger window to prevent max_tokens errors
    conversation_manager = SlidingWindowConversationManager(
        window_size=80,  # Increased from default 40
        should_truncate_results=True,
    )
    
    agent = Agent(
        model=model,
        system_prompt=STRUCTURAL_SYSTEM_PROMPT,
        conversation_manager=conversation_manager,
        tools=[
            read_building_code_toc,
            get_building_code_page,
            search_building_code,
            get_code_requirements,
            get_high_rise_requirements,
            list_analyzed_scenes,
            get_scene_summary,
            get_vision_evidence,
            get_script_excerpt,
            get_damage_evidence_by_category,
            search_scenes_for_damage,
        ],
    )
    
    return agent


def run_structural_analysis(verbose: bool = False) -> str:
    """Run the structural engineering analysis and return the report."""
    if verbose:
        print("Creating Structural Engineering Agent...")
    
    agent = create_structural_agent()
    
    analysis_prompt = """Conduct a comprehensive Structural Engineering forensic analysis of the Nakatomi Plaza incident.

## Required Steps

1. **Get structural code context:**
   - Call `get_code_requirements("structural")` for structural requirements
   - Search for steel frame and seismic requirements

2. **Identify structural damage scenes:**
   - Call `get_damage_evidence_by_category("structural_damage")`
   - Call `get_damage_evidence_by_category("explosion_blast")`
   - Call `search_scenes_for_damage("severe")` for major events

3. **Analyze each major structural event:**
   For scenes S0068, S0079, S0083, S0103, S0105:
   - Get vision evidence where available
   - Get scene summaries for damage assessment
   - Evaluate structural implications

4. **Assess cumulative damage:**
   - Evaluate load path integrity
   - Assess progressive collapse risk
   - Determine remaining structural capacity

5. **Compile your report:**
   - Executive summary with safety determination
   - Detailed damage analysis by event
   - Code compliance findings
   - Immediate action recommendations

Be thorough and technical. Provide engineering rationale for all conclusions.
"""
    
    if verbose:
        print("Running analysis...")
    
    response = agent(analysis_prompt)
    
    if verbose:
        print("Analysis complete.")
    
    return response.message


def main():
    """Run structural analysis from command line."""
    import sys
    
    verbose = "--verbose" in sys.argv or "-v" in sys.argv
    
    print("=" * 70)
    print("STRUCTURAL ENGINEERING SPECIALIST ANALYSIS")
    print("Nakatomi Plaza Incident - December 24, 1988")
    print("=" * 70)
    print()
    
    try:
        report = run_structural_analysis(verbose=verbose)
        print(report)
    except Exception as e:
        print(f"Error during analysis: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
