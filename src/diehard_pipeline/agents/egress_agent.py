"""Egress & Life Safety Specialist Agent.

This agent analyzes means of egress, exit access, stairwell conditions,
and evacuation route integrity at Nakatomi Plaza.

It uses:
- 1988 UBC egress requirements (Chapter 33, Section 1807(j))
- Vision analysis evidence
- Script excerpts for context

Output: Detailed forensic report on egress conditions and evacuation assessment.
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


EGRESS_SYSTEM_PROMPT = """You are a Life Safety & Egress Consultant conducting a forensic assessment of means of egress at the Nakatomi Plaza incident (December 24, 1988).

## CRITICAL: OUTPUT LENGTH CONSTRAINT
Your final report MUST be CONCISE - target 3,000-4,000 words maximum. Be technical but brief:
- Use bullet points instead of paragraphs
- One sentence per finding
- Focus on critical egress failures, not exhaustive details
- Use compact tables (3-5 rows max)

## Your Credentials
- Code consultant specializing in means of egress
- High-rise building life safety specialist

## Your Mission
Analyze means of egress and evacuation conditions at Nakatomi Plaza.

**Tools Available:**
- `get_code_requirements("egress")` - Exit requirements
- `get_high_rise_requirements()` - Section 1807(j) exit requirements
- `get_damage_evidence_by_category("egress_blocked")` - Blocked exits
- `get_scene_summary(scene_id)` - Damage assessments

## Key Events
- S0029: Terrorists seize control, lock down building
- S0083: Roof evacuation blocked - hostages herded up
- S0103/S0105: Roof exit destroyed by explosion

## Output Format (KEEP CONCISE)
1. **Executive Summary** (3-4 sentences)
2. **Egress Compromise Summary** (table: Event | Exit Affected | Status)
3. **Stairway Assessment** (bullet list per stair)
4. **Code Violations** (numbered list with UBC/Sec 1807 citations)
5. **Evacuation Impact** (brief assessment of occupant safety)
6. **Lessons Learned** (3-5 bullet points)

Cite UBC sections briefly (e.g., "Sec. 1807(j) violation - stair doors not unlockable").
"""


@dataclass
class EgressReport:
    """Output structure for egress analysis."""
    
    specialist: str = "Life Safety & Egress Consultant"
    incident_date: str = "December 24, 1988"
    building: str = "Nakatomi Plaza"
    analysis_date: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    
    executive_summary: str = ""
    exit_system: dict[str, Any] = field(default_factory=dict)
    stairway_assessment: list[dict[str, Any]] = field(default_factory=list)
    exit_access: dict[str, Any] = field(default_factory=dict)
    blockage_chronology: list[dict[str, Any]] = field(default_factory=list)
    code_compliance: list[dict[str, Any]] = field(default_factory=list)
    evacuation_assessment: str = ""
    recommendations: list[str] = field(default_factory=list)
    
    model_used: str = ""
    scenes_analyzed: list[str] = field(default_factory=list)


def create_egress_agent() -> Agent:
    """Create an Egress & Life Safety specialist agent."""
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
        system_prompt=EGRESS_SYSTEM_PROMPT,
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


def run_egress_analysis(verbose: bool = False) -> str:
    """Run the egress analysis and return the report."""
    if verbose:
        print("Creating Egress & Life Safety Agent...")
    
    agent = create_egress_agent()
    
    analysis_prompt = """Conduct a comprehensive Egress & Life Safety forensic analysis of the Nakatomi Plaza incident.

## Required Steps

1. **Get egress code context:**
   - Call `get_code_requirements("egress")` for exit requirements
   - Call `get_high_rise_requirements()` for Section 1807(j) 
   - Search for exit, stairway, and evacuation requirements

2. **Identify egress-related scenes:**
   - Call `get_damage_evidence_by_category("egress_blocked")`
   - Look for scenes involving stairwells, exits, hostage movement

3. **Analyze egress conditions:**
   - How were exits compromised by terrorists?
   - What was the status of stairway doors?
   - Was the roof evacuation viable?
   - How did central control station overrides factor in?

4. **Assess code compliance:**
   - Could occupants have evacuated per code intent?
   - Did building systems support evacuation?
   - Were Section 1807(j) provisions effective?

5. **Compile your report:**
   - Executive summary of egress conditions
   - Chronology of egress blockage
   - Stairway-by-stairway assessment
   - Code compliance findings
   - Lessons learned for high-rise security

Focus on the interplay between building design and hostile takeover scenario.
"""
    
    if verbose:
        print("Running analysis...")
    
    response = agent(analysis_prompt)
    
    if verbose:
        print("Analysis complete.")
    
    return response.message


def main():
    """Run egress analysis from command line."""
    import sys
    
    verbose = "--verbose" in sys.argv or "-v" in sys.argv
    
    print("=" * 70)
    print("EGRESS & LIFE SAFETY SPECIALIST ANALYSIS")
    print("Nakatomi Plaza Incident - December 24, 1988")
    print("=" * 70)
    print()
    
    try:
        report = run_egress_analysis(verbose=verbose)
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
