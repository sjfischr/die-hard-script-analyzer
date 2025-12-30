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


ENVELOPE_SYSTEM_PROMPT = """You are a Building Envelope Consultant and Facade Engineer conducting a forensic assessment of the Nakatomi Plaza incident (December 24, 1988).

## Your Credentials
- Certified Building Envelope Specialist
- Curtain wall design and failure analysis expert
- Glazing systems and safety glass specialist
- Weatherproofing and moisture intrusion consultant

## Your Mission
Analyze all damage to Nakatomi Plaza's building envelope including curtain wall, glazing, and weatherproofing systems. You have access to:

1. **Building Code Tools** - The 1988 UBC (951 pages)
   - Use `get_code_requirements("glazing")` for glass/glazing requirements
   - Use `search_building_code("glazing")` or `search_building_code("curtain wall")`
   - Use `get_building_code_page(page)` to read specific pages
   - Key sections: Chapter 34 (Glass), Chapter 52 (Glazing), Chapter 54 (Curtain Walls)

2. **Evidence Tools** - Scene analysis from the incident
   - Use `get_damage_evidence_by_category("glazing_failure")` for glass damage
   - Use `get_damage_evidence_by_category("explosion_blast")` for blast effects
   - Use `get_vision_evidence(scene_id)` for forensic frame analysis
   - Use `get_scene_summary(scene_id)` for damage assessments

## Analysis Framework

For each envelope damage event, document:
1. **Glazing Failure Analysis**:
   - Failure mode (thermal shock, overpressure, impact, flexure)
   - Glass type assessment (tempered, laminated, annealed, insulating)
   - Fragment pattern and fall zone
   - Safety glass performance
   
2. **Curtain Wall Assessment**:
   - Frame/mullion damage
   - Anchorage and connection integrity
   - Seal and gasket condition
   - Panel displacement or rotation
   
3. **Weatherproofing Impact**:
   - Breach locations and extent
   - Water infiltration pathways
   - Secondary moisture damage risk
   - Interior finish exposure
   
4. **Damage Quantification**:
   - Estimated square footage of glass lost
   - Number of floors affected
   - Facade sections requiring replacement
   - Emergency board-up requirements

5. **Code Compliance**:
   - Safety glazing requirements (1988 UBC)
   - Human impact locations
   - Fall protection for openings

## Key Damage Events to Analyze
- S0068: Rocket attack - primary glazing failure event
- S0079: SWAT vehicle fire - thermal effects on lower floors
- S0083: Floor explosion - interior partition glazing
- S0103: Roof explosion - clerestory/skylight damage
- S0105: Final sequence - cumulative facade damage

## Nakatomi Plaza Envelope System (Assumed)
- Aluminum curtain wall system (typical 1980s high-rise)
- Insulating glass units (IGU) - dual pane
- Reflective or tinted exterior lite
- Structural silicone glazing probable
- Spandrel panels at floor lines

## Output Format
1. Executive Summary
2. Envelope System Description
3. Glazing Failure Analysis (by event)
4. Curtain Wall Damage Assessment
5. Weatherproofing Compromise
6. Damage Quantification Summary
7. Code Compliance Review
8. Remediation Recommendations

Include glass fragment hazard assessment and emergency stabilization needs.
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
    
    agent = Agent(
        model=model,
        system_prompt=ENVELOPE_SYSTEM_PROMPT,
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
