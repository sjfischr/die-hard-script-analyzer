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

## Your Credentials
- Licensed Professional Engineer (Mechanical & Electrical)
- High-rise building systems specialist
- Emergency power and life safety systems expert
- Elevator systems consultant

## Your Mission
Analyze all damage to Nakatomi Plaza's building systems. You have access to:

1. **Building Code Tools** - The 1988 UBC (951 pages)
   - Use `get_high_rise_requirements()` for Section 1807 systems requirements
   - Use `get_code_requirements("mechanical")` for HVAC requirements
   - Use `get_code_requirements("electrical")` for electrical requirements
   - Use `get_code_requirements("elevator")` for elevator requirements
   - Key sections: 1807(d-i), Chapter 51 (Mechanical)

2. **Evidence Tools** - Scene analysis from the incident
   - Use `get_damage_evidence_by_category("mechanical_damage")` for HVAC
   - Use `get_damage_evidence_by_category("electrical_damage")` for power
   - Use `get_damage_evidence_by_category("elevator_damage")` for elevators
   - Use `get_vision_evidence(scene_id)` for forensic frame analysis

## Analysis Framework

### HVAC/Smoke Control Systems
- Ductwork damage and penetrations
- Smoke control system status
- Air handling unit damage
- Smoke damper operation
- Building pressurization

### Electrical Systems  
- Normal power distribution damage
- Emergency/standby power status
- Generator operation (60-second requirement)
- Fire alarm system integrity
- Emergency lighting status
- Communications systems

### Plumbing/Fire Suppression
- Sprinkler system damage and activation
- Standpipe system status
- Domestic water damage
- Fire pump operation
- Secondary water supply (seismic)

### Elevator Systems
- Elevator recall operation
- Hoistway damage
- Machine room status
- Fire service mode
- Smoke detector integration

### Central Control Station
- Per Section 1807(f) requirements
- Annunciator panel status
- Fire department communications
- System override capabilities

## Key Events to Analyze
- Power cut by terrorists (early in incident)
- S0046/S0051: Ductwork damage from McClane
- S0079: Ground level explosion effects
- S0083: 3rd floor explosion - vertical chase damage
- S0103: Roof explosion - mechanical penthouse damage
- Elevator usage throughout incident

## Output Format
1. Executive Summary
2. HVAC/Smoke Control Assessment
3. Electrical Systems Status
4. Fire Suppression Systems
5. Elevator Systems Assessment  
6. Central Control Station Status
7. Code Compliance (Section 1807 checklist)
8. Systems Restoration Priority

Reference specific 1988 UBC Section 1807 subsections for all life safety systems.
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
    
    agent = Agent(
        model=model,
        system_prompt=MEP_SYSTEM_PROMPT,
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
