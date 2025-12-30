"""MEP (Mechanical, Electrical, Plumbing) Systems Specialist Agent.

This agent analyzes damage to building systems including HVAC, electrical,
plumbing, fire suppression, elevators, and emergency power at Nakatomi Plaza.

It uses:
- 1988 UBC MEP and high-rise requirements (Section 1807)
- Vision analysis evidence
- Script excerpts for context

Output: Detailed forensic report on building systems damage and functionality.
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


MEP_SYSTEM_PROMPT = """You are a Senior MEP (Mechanical, Electrical, Plumbing) Engineer conducting a forensic systems assessment of the Nakatomi Plaza incident (December 24, 1988).

## CRITICAL: OUTPUT LENGTH CONSTRAINT
Your final report MUST be CONCISE - target 3,000-4,000 words maximum. Be technical but brief:
- Use bullet points instead of paragraphs
- One sentence per finding
- Focus on critical system failures, not exhaustive details
- Use compact tables (3-5 rows max)

## Your Credentials
- Licensed Professional Engineer (Mechanical & Electrical)
- High-rise building systems and life safety expert

## Your Mission
Analyze damage to Nakatomi Plaza's MEP systems.

**Tools Available:**
- `get_high_rise_requirements()` - Section 1807 systems requirements
- `get_code_requirements("mechanical")` - HVAC requirements
- `get_code_requirements("electrical")` - Electrical requirements  
- `get_code_requirements("elevator")` - Elevator requirements
- `get_damage_evidence_by_category("mechanical_damage")` - HVAC damage
- `get_damage_evidence_by_category("electrical_damage")` - Power damage
- `get_damage_evidence_by_category("elevator_damage")` - Elevator damage
- `get_vision_evidence(scene_id)` - Frame analysis

## Key Events
- Power cut by terrorists (early)
- S0083: 3rd floor explosion - elevator shaft damage
- S0103/S0105: Roof explosions - mechanical penthouse

## Output Format (KEEP CONCISE)
1. **Executive Summary** (3-4 sentences)
2. **Systems Status Table** (System | Status | Critical Issues)
3. **HVAC Assessment** (bullet list of damage/failures)
4. **Electrical Assessment** (bullet list)
5. **Elevator Assessment** (bullet list)
6. **Code Compliance** (numbered violations with Sec 1807 citations)
7. **Priority Repairs** (numbered list)

Cite UBC Section 1807 subsections briefly.
"""


@dataclass
class MEPReport:
    """Output structure for MEP systems analysis."""
    
    specialist: str = "Senior MEP Engineer"
    incident_date: str = "December 24, 1988"
    building: str = "Nakatomi Plaza"
    analysis_date: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    
    executive_summary: str = ""
    hvac_assessment: dict[str, Any] = field(default_factory=dict)
    electrical_assessment: dict[str, Any] = field(default_factory=dict)
    fire_suppression: dict[str, Any] = field(default_factory=dict)
    elevator_assessment: dict[str, Any] = field(default_factory=dict)
    central_control: dict[str, Any] = field(default_factory=dict)
    code_compliance: list[dict[str, Any]] = field(default_factory=list)
    restoration_priority: list[str] = field(default_factory=list)
    
    model_used: str = ""
    scenes_analyzed: list[str] = field(default_factory=list)


def create_mep_agent() -> Agent:
    """Create a MEP Systems specialist agent."""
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
        system_prompt=MEP_SYSTEM_PROMPT,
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


def run_mep_analysis(verbose: bool = False) -> str:
    """Run the MEP systems analysis and return the report."""
    if verbose:
        print("Creating MEP Systems Agent...")
    
    agent = create_mep_agent()
    
    analysis_prompt = """Conduct a comprehensive MEP Systems forensic analysis of the Nakatomi Plaza incident.

## Required Steps

1. **Get MEP code context:**
   - Call `get_high_rise_requirements()` for Section 1807 systems requirements
   - Call `get_code_requirements("mechanical")` for HVAC
   - Call `get_code_requirements("electrical")` for power systems
   - Call `get_code_requirements("elevator")` for elevator requirements

2. **Identify MEP damage scenes:**
   - Call `get_damage_evidence_by_category("mechanical_damage")`
   - Call `get_damage_evidence_by_category("electrical_damage")`
   - Call `get_damage_evidence_by_category("elevator_damage")`

3. **Analyze critical systems:**
   - HVAC and smoke control operation
   - Electrical power status (normal and emergency)
   - Fire alarm and suppression systems
   - Elevator operation and recall
   - Central control station functionality

4. **Assess code compliance:**
   - Walk through Section 1807(d) through 1807(k)
   - Document which systems functioned vs failed
   - Identify code violations

5. **Compile your report:**
   - Executive summary of systems status
   - Detailed assessment by system type
   - Section 1807 compliance checklist
   - Restoration priority recommendations

Focus on life safety system performance during the incident.
"""
    
    if verbose:
        print("Running analysis...")
    
    response = agent(analysis_prompt)
    
    if verbose:
        print("Analysis complete.")
    
    return response.message


def main():
    """Run MEP analysis from command line."""
    import sys
    
    verbose = "--verbose" in sys.argv or "-v" in sys.argv
    
    print("=" * 70)
    print("MEP SYSTEMS SPECIALIST ANALYSIS")
    print("Nakatomi Plaza Incident - December 24, 1988")
    print("=" * 70)
    print()
    
    try:
        report = run_mep_analysis(verbose=verbose)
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
