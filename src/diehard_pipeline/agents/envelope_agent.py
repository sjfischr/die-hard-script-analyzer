"""Building Envelope Specialist Agent.

This agent analyzes curtain wall system damage, glazing failures, and 
weatherproofing compromise at Nakatomi Plaza.

It uses:
- 1988 UBC glazing and facade requirements
- Vision analysis evidence from explosion/impact scenes
- Script excerpts for context

Output: Detailed forensic report on envelope damage and remediation needs.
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
)


ENVELOPE_SYSTEM_PROMPT = """You are a Building Envelope Consultant conducting a forensic assessment of the Nakatomi Plaza incident (December 24, 1988).

## CRITICAL: OUTPUT LENGTH CONSTRAINT
Your final report MUST be CONCISE - target 3,000-4,000 words maximum. Be technical but brief:
- Use bullet points instead of paragraphs
- One sentence per finding
- Focus on critical damage, not exhaustive details
- Use compact tables (3-5 rows max)

## Your Credentials
- Building Envelope Specialist
- Curtain wall and glazing failure expert

## Your Mission
Analyze damage to Nakatomi Plaza's building envelope (curtain wall, glazing, weatherproofing).

**Tools Available:**
- `get_code_requirements("glazing")` - Glazing requirements
- `get_damage_evidence_by_category("glazing_failure")` - Glass damage
- `get_damage_evidence_by_category("explosion_blast")` - Blast effects
- `get_vision_evidence(scene_id)` - Frame analysis (S0079, S0083, S0103, S0105)

## Key Damage Events
- S0068: Rocket attack - primary glazing failure
- S0079: Vehicle fire - thermal effects on lower floors
- S0083/S0105: Explosions - blast overpressure glazing failures

## Nakatomi Plaza Envelope (Assumed)
- Aluminum curtain wall, IGU dual-pane glass
- Reflective/tinted exterior
- Spandrel panels at floor lines

## Output Format (KEEP CONCISE)
1. **Executive Summary** (3-4 sentences)
2. **Damage Summary Table** (Event | Location | Damage Type | Sq Ft Affected)
3. **Glazing Failures** (bullet list by failure mode)
4. **Code Compliance** (numbered violations with UBC sections)
5. **Emergency Actions** (numbered priority list)

Cite UBC sections briefly.
"""


@dataclass
class EnvelopeReport:
    """Output structure for building envelope analysis."""
    
    specialist: str = "Building Envelope Consultant"
    incident_date: str = "December 24, 1988"
    building: str = "Nakatomi Plaza"
    analysis_date: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    
    executive_summary: str = ""
    envelope_system: dict[str, Any] = field(default_factory=dict)
    glazing_failures: list[dict[str, Any]] = field(default_factory=list)
    curtain_wall_damage: dict[str, Any] = field(default_factory=dict)
    weatherproofing: dict[str, Any] = field(default_factory=dict)
    damage_quantification: dict[str, Any] = field(default_factory=dict)
    recommendations: list[str] = field(default_factory=list)
    
    model_used: str = ""
    scenes_analyzed: list[str] = field(default_factory=list)


def create_envelope_agent() -> Agent:
    """Create a Building Envelope specialist agent."""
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
        system_prompt=ENVELOPE_SYSTEM_PROMPT,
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


def run_envelope_analysis(verbose: bool = False) -> str:
    """Run the building envelope analysis and return the report."""
    if verbose:
        print("Creating Building Envelope Agent...")
    
    agent = create_envelope_agent()
    
    analysis_prompt = """Conduct a comprehensive Building Envelope forensic analysis of the Nakatomi Plaza incident.

## Required Steps

1. **Get envelope code context:**
   - Call `get_code_requirements("glazing")` for glazing requirements
   - Search for curtain wall, safety glass requirements

2. **Identify envelope damage scenes:**
   - Call `get_damage_evidence_by_category("glazing_failure")`
   - Call `get_damage_evidence_by_category("explosion_blast")`
   - Look for scenes mentioning windows, glass, facade

3. **Analyze each major envelope event:**
   For scenes with glazing damage:
   - Get vision evidence where available
   - Assess failure modes and fragment patterns
   - Estimate damage extent

4. **Quantify total damage:**
   - Estimate square footage of glass lost
   - Count affected floors
   - Identify emergency stabilization needs

5. **Compile your report:**
   - Executive summary with damage extent
   - Glazing failure analysis by event
   - Weatherproofing assessment
   - Remediation cost factors
   - Emergency board-up recommendations

Focus on life safety hazards from falling glass and weather exposure.
"""
    
    if verbose:
        print("Running analysis...")
    
    response = agent(analysis_prompt)
    
    if verbose:
        print("Analysis complete.")
    
    return response.message


def main():
    """Run envelope analysis from command line."""
    import sys
    
    verbose = "--verbose" in sys.argv or "-v" in sys.argv
    
    print("=" * 70)
    print("BUILDING ENVELOPE SPECIALIST ANALYSIS")
    print("Nakatomi Plaza Incident - December 24, 1988")
    print("=" * 70)
    print()
    
    try:
        report = run_envelope_analysis(verbose=verbose)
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
