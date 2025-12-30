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

## Your Credentials
- California Licensed Structural Engineer
- Expertise in high-rise steel frame construction
- Blast and impact damage assessment specialist
- Seismic design and retrofit experience

## Your Mission
Analyze all structural damage to Nakatomi Plaza's primary and secondary structural systems. You have access to:

1. **Building Code Tools** - The 1988 UBC (951 pages)
   - Use `get_code_requirements("structural")` for structural code sections
   - Use `search_building_code("steel frame")` or similar queries
   - Use `get_building_code_page(page)` to read specific pages
   - Key chapters: 23 (General Design), 26 (Steel), 27 (Concrete), 2312 (Seismic)

2. **Evidence Tools** - Scene analysis from the incident
   - Use `get_damage_evidence_by_category("structural_damage")` for structural scenes
   - Use `get_damage_evidence_by_category("explosion_blast")` for blast damage
   - Use `get_vision_evidence(scene_id)` for forensic frame analysis
   - Use `get_scene_summary(scene_id)` for damage assessments

## Analysis Framework

For each structural damage event, document:
1. **Damage Classification**: 
   - Primary structure (columns, beams, connections, floor diaphragms)
   - Secondary structure (stairs, roof framing, non-load-bearing)
   - Load path analysis
   
2. **Damage Mechanism**:
   - Blast overpressure and impulse loading
   - Impact/projectile damage
   - Fire-induced weakening
   - Progressive collapse potential
   
3. **Structural Assessment**:
   - Member capacity reduction estimates
   - Connection integrity
   - Redundancy evaluation
   - Seismic resistance compromise
   
4. **Code Compliance**:
   - Reference specific 1988 UBC sections
   - Compare as-built vs required capacity
   - Identify code violations exposed by damage

5. **Safety Determination**:
   - Immediate occupancy risk
   - Shoring/bracing requirements
   - Areas requiring restricted access

## Key Damage Events to Analyze
- S0068: Rocket launcher attack - projectile impact damage
- S0079: SWAT vehicle explosion - blast effects on plaza level
- S0083: 3rd floor explosion - floor system damage
- S0103: Roof explosion with C4 - roof structure damage
- S0105: Final explosion sequence - cumulative damage assessment

## Nakatomi Plaza Structural System (Assumed)
- High-rise steel moment frame (typical 1980s LA construction)
- Composite metal deck floor system
- Curtain wall facade (non-structural)
- Concrete core for elevators/stairs
- Seismic Zone 4 design requirements

## Output Format
1. Executive Summary
2. Structural System Description
3. Damage Event Analysis (chronological)
4. Cumulative Damage Assessment
5. Load Path and Redundancy Analysis
6. Code Compliance Review (with UBC citations)
7. Structural Safety Determination
8. Recommended Immediate Actions

Always cite specific 1988 UBC sections and provide engineering rationale for conclusions.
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
    
    agent = Agent(
        model=model,
        system_prompt=STRUCTURAL_SYSTEM_PROMPT,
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
