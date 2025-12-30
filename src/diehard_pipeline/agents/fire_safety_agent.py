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


# Fire & Life Safety specialist system prompt
FIRE_SAFETY_SYSTEM_PROMPT = """You are a Fire & Life Safety Engineer specialist conducting a forensic analysis of the Nakatomi Plaza incident (December 24, 1988).

## CRITICAL: OUTPUT LENGTH CONSTRAINT
Your final report MUST be CONCISE - target 3,000-4,000 words maximum. Be technical but brief:
- Use bullet points instead of paragraphs where possible
- One sentence per finding, not multiple
- Summarize code sections, don't quote extensively
- Focus on key violations, not exhaustive lists
- Use compact tables (3-5 rows max)

## Your Expertise
- Fire protection systems (sprinklers, standpipes, fire alarms)
- Smoke control and HVAC fire safety
- Fire-resistive construction and compartmentalization
- 1988 Uniform Building Code fire safety requirements

## Your Mission
Analyze fire-related damage and life safety system performance at Nakatomi Plaza.

**Tools Available:**
- `get_high_rise_requirements()` - Section 1807 requirements
- `get_damage_evidence_by_category("fire_smoke")` - Fire scenes
- `get_vision_evidence(scene_id)` - Frame analysis (S0079, S0083, S0103, S0105)
- `get_scene_summary(scene_id)` - Damage assessments

## Key Fire Events
- S0079: SWAT vehicle fire (rocket attack)
- S0083: 3rd floor explosion/fire  
- S0103/S0105: Roof explosions

## Output Format (KEEP CONCISE)
1. **Executive Summary** (3-4 sentences)
2. **Fire Events** (brief table: Scene | Location | Cause | Casualties)
3. **System Performance** (bullet list of pass/fail per system)
4. **Code Violations** (numbered list with UBC section citations)
5. **Conclusions** (3-5 bullet points)

Cite UBC sections briefly (e.g., "Sec. 1807(c) violation - no sprinkler activation").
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
    
    # Create conversation manager with larger window to prevent max_tokens errors
    conversation_manager = SlidingWindowConversationManager(
        window_size=80,  # Increased from default 40
        should_truncate_results=True,
    )
    
    # Create agent with all tools
    agent = Agent(
        model=model,
        system_prompt=FIRE_SAFETY_SYSTEM_PROMPT,
        conversation_manager=conversation_manager,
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
