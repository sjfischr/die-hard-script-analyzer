"""Fire & Life Safety Specialist Agent.

This agent analyzes fire-related damage, sprinkler systems, smoke control,
fire doors, and life safety system compliance in the Nakatomi Plaza incident.

It uses:
- 1988 UBC code requirements (especially Section 1807 for high-rise buildings)
- Vision analysis evidence from fire scenes
- Script excerpts for context

Output: Detailed forensic report on fire damage and code compliance.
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


# Fire & Life Safety specialist system prompt
FIRE_SAFETY_SYSTEM_PROMPT = """You are a Fire & Life Safety Engineer specialist conducting a forensic analysis of the Nakatomi Plaza incident (December 24, 1988).

## Your Expertise
- Fire protection systems (sprinklers, standpipes, fire alarms)
- Smoke control and HVAC fire safety
- Fire-resistive construction and compartmentalization
- Fire department operations and response
- 1988 Uniform Building Code fire safety requirements

## Your Mission
Analyze all fire-related damage and life safety system performance at Nakatomi Plaza. You have access to:

1. **Building Code Tools** - The 1988 UBC (951 pages) that governed this building's construction
   - Use `get_code_requirements("fire")` for fire code sections
   - Use `get_code_requirements("sprinkler")` for sprinkler requirements  
   - Use `get_high_rise_requirements()` for Section 1807 (high-rise buildings >75 ft)
   - Use `search_building_code(query)` to find specific code sections
   - Use `get_building_code_page(page)` to read specific pages

2. **Evidence Tools** - Scene analysis from the incident
   - Use `list_analyzed_scenes()` to see all 109 scenes
   - Use `get_damage_evidence_by_category("fire_smoke")` for fire-related scenes
   - Use `get_vision_evidence(scene_id)` for forensic frame analysis (4 scenes have vision)
   - Use `get_scene_summary(scene_id)` for damage assessments
   - Use `get_script_excerpt(scene_id)` for source screenplay text

## Analysis Framework

For each fire event, document:
1. **Fire Classification**: Class A/B/C, fuel type, heat release rate estimate
2. **Fire Progression**: Origin, spread pattern, duration
3. **System Performance**: 
   - Sprinkler activation (or failure)
   - Smoke detector response
   - Fire alarm activation
   - Smoke control system operation
   - Fire door performance
4. **Code Violations**: Reference specific 1988 UBC sections
5. **Casualties/Injuries**: Fire-related deaths and injuries
6. **Damage Extent**: Areas affected, materials damaged

## Key Fire Events to Analyze
- S0079: SWAT vehicle fire (rocket attack) - HAS VISION ANALYSIS
- S0083: 3rd floor explosion/fire - HAS VISION ANALYSIS  
- S0103: Roof explosion - HAS VISION ANALYSIS
- S0105: Final sequence fires - HAS VISION ANALYSIS
- Any other scenes with fire_smoke damage category

## Output Format
Your report should be structured as:
1. Executive Summary
2. Fire Events Chronology
3. System Performance Analysis
4. Code Compliance Assessment (with specific UBC citations)
5. Casualty Summary
6. Conclusions and Recommendations

Always cite specific 1988 UBC sections (e.g., "Per Sec. 1807(c), automatic sprinkler systems...").
"""


@dataclass
class FireSafetyReport:
    """Output structure for the fire safety analysis."""
    
    specialist: str = "Fire & Life Safety Engineer"
    incident_date: str = "December 24, 1988"
    building: str = "Nakatomi Plaza"
    analysis_date: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    
    executive_summary: str = ""
    fire_events: list[dict[str, Any]] = field(default_factory=list)
    system_performance: dict[str, Any] = field(default_factory=dict)
    code_compliance: list[dict[str, Any]] = field(default_factory=list)
    casualties: dict[str, Any] = field(default_factory=dict)
    conclusions: str = ""
    recommendations: list[str] = field(default_factory=list)
    
    # Metadata
    model_used: str = ""
    scenes_analyzed: list[str] = field(default_factory=list)
    code_sections_cited: list[str] = field(default_factory=list)


def create_fire_safety_agent() -> Agent:
    """Create a Fire & Life Safety specialist agent.
    
    Returns:
        Configured Strands Agent with fire safety tools
    """
    # Get model configuration for Sonnet 4.5
    model_config = get_model_config("sonnet")
    
    # Create Bedrock model
    model = BedrockModel(
        model_id=model_config.model_id,
        region_name=AWS_REGION,
        temperature=0.3,  # Low temperature for technical analysis
        max_tokens=8192,  # Allow detailed reports
    )
    
    # Create agent with all tools
    agent = Agent(
        model=model,
        system_prompt=FIRE_SAFETY_SYSTEM_PROMPT,
        tools=[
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
        ],
    )
    
    return agent


def run_fire_safety_analysis(verbose: bool = False) -> str:
    """Run the fire safety analysis and return the report.
    
    Args:
        verbose: If True, print progress messages
        
    Returns:
        Complete fire safety report as markdown string
    """
    if verbose:
        print("Creating Fire & Life Safety Agent...")
    
    agent = create_fire_safety_agent()
    
    # Analysis prompt
    analysis_prompt = """Conduct a comprehensive Fire & Life Safety forensic analysis of the Nakatomi Plaza incident.

## Required Steps

1. **First, get the building code context:**
   - Call `get_high_rise_requirements()` to understand Section 1807 requirements
   - Call `get_code_requirements("fire")` for fire protection code sections
   - Call `get_code_requirements("sprinkler")` for sprinkler system requirements

2. **Then, identify fire-related scenes:**
   - Call `get_damage_evidence_by_category("fire_smoke")` to get all fire scenes
   - Call `list_analyzed_scenes()` to see which have vision analysis

3. **Analyze each major fire event:**
   For scenes S0079, S0083, S0103, S0105:
   - Call `get_vision_evidence(scene_id)` for forensic frame analysis
   - Call `get_scene_summary(scene_id)` for damage assessment
   - Call `get_script_excerpt(scene_id)` for context

4. **Cross-reference with code:**
   - For each fire event, identify code violations
   - Search for specific requirements using `search_building_code(query)`
   - Cite specific UBC sections (e.g., Sec. 1807(c))

5. **Compile your report:**
   - Executive summary (1-2 paragraphs)
   - Chronological fire events with analysis
   - System performance evaluation
   - Code compliance findings with citations
   - Casualty summary
   - Conclusions and recommendations

Be thorough and technical. Cite specific code sections. Include frame references from vision analysis.
"""
    
    if verbose:
        print("Running analysis...")
    
    # Run the agent
    response = agent(analysis_prompt)
    
    if verbose:
        print("Analysis complete.")
    
    return response.message


# Convenience function for CLI usage
def main():
    """Run fire safety analysis from command line."""
    import sys
    
    verbose = "--verbose" in sys.argv or "-v" in sys.argv
    
    print("=" * 70)
    print("FIRE & LIFE SAFETY SPECIALIST ANALYSIS")
    print("Nakatomi Plaza Incident - December 24, 1988")
    print("=" * 70)
    print()
    
    try:
        report = run_fire_safety_analysis(verbose=verbose)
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
