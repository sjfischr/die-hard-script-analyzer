"""Orchestrator Agent for coordinating specialist analyses.

This agent:
1. Dispatches analysis tasks to 5 specialist agents
2. Collects their individual reports
3. Synthesizes a comprehensive final forensic report
4. Adds executive summary and cross-cutting recommendations

Uses Claude Opus 4.5 for superior synthesis and reasoning capabilities.
"""

import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from strands import Agent
from strands.models import BedrockModel

from ..config import (
    AWS_REGION,
    BedrockModelConfig,
    get_model_config,
)

# Import specialist agent runners
from .fire_safety_agent import run_fire_safety_analysis
from .structural_agent import run_structural_analysis
from .envelope_agent import run_envelope_analysis
from .mep_agent import run_mep_analysis
from .egress_agent import run_egress_analysis


@dataclass
class SpecialistReport:
    """Container for a specialist agent's report."""
    
    specialty: str
    agent_name: str
    report_content: str
    generated_at: str
    success: bool
    error: str | None = None
    duration_seconds: float = 0.0


@dataclass
class ForensicReport:
    """Complete forensic analysis report structure."""
    
    title: str = "Nakatomi Plaza Incident - Forensic Building Damage Assessment"
    incident_date: str = "December 24, 1988"
    report_date: str = field(default_factory=lambda: datetime.now(timezone.utc).strftime("%B %d, %Y"))
    
    executive_summary: str = ""
    building_description: str = ""
    incident_overview: str = ""
    
    # Specialist reports
    fire_safety_report: str = ""
    structural_report: str = ""
    envelope_report: str = ""
    mep_report: str = ""
    egress_report: str = ""
    
    # Synthesis sections
    damage_summary: str = ""
    code_compliance_summary: str = ""
    casualty_summary: str = ""
    recommendations: list[str] = field(default_factory=list)
    
    # Metadata
    specialists_consulted: list[str] = field(default_factory=list)
    total_scenes_analyzed: int = 0
    code_sections_cited: list[str] = field(default_factory=list)


# Orchestrator synthesis prompt
ORCHESTRATOR_SYSTEM_PROMPT = """You are the Lead Forensic Engineer coordinating a comprehensive building damage assessment of the Nakatomi Plaza incident (December 24, 1988).

## Your Role
You are synthesizing reports from 5 specialist engineers into a cohesive, professional forensic assessment report. Your job is NOT to re-analyze the evidence, but to:

1. **Integrate** findings across disciplines
2. **Identify** cross-cutting issues that span multiple specialties
3. **Prioritize** the most critical findings
4. **Synthesize** a coherent narrative from multiple expert perspectives
5. **Formulate** actionable recommendations

## Specialist Reports You Will Receive
1. **Fire & Life Safety Engineer** - Fire events, sprinkler systems, smoke control, alarms
2. **Structural Engineer** - Columns, beams, connections, blast damage, seismic capacity
3. **Building Envelope Consultant** - Curtain wall, glazing failures, weatherproofing
4. **MEP Engineer** - HVAC, electrical, plumbing, elevators, emergency power
5. **Egress Consultant** - Exit access, stairways, evacuation routes

## Output Format
Your final report should follow this structure:

# NAKATOMI PLAZA INCIDENT
## Forensic Building Damage Assessment

### 1. EXECUTIVE SUMMARY
- 2-3 paragraph overview of key findings
- Overall damage severity rating
- Immediate safety determination
- Cost magnitude estimate

### 2. BUILDING DESCRIPTION
- Building type, size, construction date
- Structural system description
- Occupancy classification per 1988 UBC
- Applicable code requirements overview

### 3. INCIDENT OVERVIEW
- Timeline of events
- Key damage-causing incidents
- Occupant count and casualties

### 4. DAMAGE ASSESSMENT BY DISCIPLINE
#### 4.1 Fire & Life Safety
[Summarize specialist report - key findings only]

#### 4.2 Structural Systems
[Summarize specialist report - key findings only]

#### 4.3 Building Envelope
[Summarize specialist report - key findings only]

#### 4.4 MEP Systems
[Summarize specialist report - key findings only]

#### 4.5 Means of Egress
[Summarize specialist report - key findings only]

### 5. CROSS-CUTTING ANALYSIS
- Issues that span multiple disciplines
- Cascading failure analysis
- Code compliance patterns

### 6. DAMAGE QUANTIFICATION
- Summary table of damage by system
- Estimated repair/replacement scope
- Building re-occupancy timeline

### 7. CODE COMPLIANCE SUMMARY
- Table of 1988 UBC sections and compliance status
- Notable violations
- Extenuating circumstances

### 8. CONCLUSIONS
- Overall structural safety determination
- Immediate hazards requiring attention
- Long-term remediation needs

### 9. RECOMMENDATIONS
Prioritized list of recommended actions

### APPENDIX: SPECIALIST REPORTS
[Full specialist reports attached]

## Writing Guidelines
- Be concise but thorough
- Use professional engineering language
- Cite specific 1988 UBC sections where relevant
- Include quantitative assessments where possible
- Clearly distinguish between observed facts and engineering judgments
"""


def load_existing_reports(intermediate_dir: Path) -> dict[str, SpecialistReport]:
    """Load existing specialist reports from intermediate directory.
    
    Args:
        intermediate_dir: Path to intermediate reports directory
        
    Returns:
        Dictionary of successfully loaded reports
    """
    reports = {}
    
    # Mapping from filename prefix to specialty name
    filename_to_specialty = {
        "fire_and_life_safety": "Fire & Life Safety",
        "structural_engineering": "Structural Engineering", 
        "building_envelope": "Building Envelope",
        "mep_systems": "MEP Systems",
        "egress_and_life_safety": "Egress & Life Safety",
    }
    
    if not intermediate_dir.exists():
        return reports
    
    for report_file in intermediate_dir.glob("*_report.md"):
        prefix = report_file.stem.replace("_report", "")
        specialty = filename_to_specialty.get(prefix)
        
        if not specialty:
            continue
            
        content = report_file.read_text(encoding="utf-8")
        
        # Check if it's a failure marker (small file with "FAILED" in it)
        if len(content) < 500 and "FAILED" in content:
            continue
            
        # Valid report found
        reports[specialty] = SpecialistReport(
            specialty=specialty,
            agent_name=prefix + "_agent",
            report_content=content,
            generated_at=report_file.stat().st_mtime,
            success=True,
            duration_seconds=0,  # Unknown from file
        )
    
    return reports


def run_specialist_agents(
    verbose: bool = False,
    existing_reports: dict[str, SpecialistReport] | None = None,
) -> dict[str, SpecialistReport]:
    """Run specialist agents, skipping any with existing successful reports.
    
    Args:
        verbose: If True, print progress messages
        existing_reports: Previously successful reports to skip
        
    Returns:
        Dictionary mapping specialty name to SpecialistReport
    """
    specialists = [
        ("Fire & Life Safety", "fire_safety_agent", run_fire_safety_analysis),
        ("Structural Engineering", "structural_agent", run_structural_analysis),
        ("Building Envelope", "envelope_agent", run_envelope_analysis),
        ("MEP Systems", "mep_agent", run_mep_analysis),
        ("Egress & Life Safety", "egress_agent", run_egress_analysis),
    ]
    
    existing_reports = existing_reports or {}
    reports = dict(existing_reports)  # Start with existing
    
    for specialty, agent_name, run_func in specialists:
        # Skip if we already have a successful report
        if specialty in existing_reports and existing_reports[specialty].success:
            if verbose:
                print(f"\n{'='*60}")
                print(f"✓ {specialty} - SKIPPING (already completed)")
                print("="*60)
            continue
        
        if verbose:
            print(f"\n{'='*60}")
            print(f"Running {specialty} Agent...")
            print("="*60)
        
        start_time = datetime.now(timezone.utc)
        
        try:
            report_content = run_func(verbose=verbose)
            
            duration = (datetime.now(timezone.utc) - start_time).total_seconds()
            
            reports[specialty] = SpecialistReport(
                specialty=specialty,
                agent_name=agent_name,
                report_content=report_content if isinstance(report_content, str) else str(report_content),
                generated_at=start_time.isoformat(),
                success=True,
                duration_seconds=duration,
            )
            
            if verbose:
                print(f"✓ {specialty} complete ({duration:.1f}s)")
                
        except Exception as e:
            duration = (datetime.now(timezone.utc) - start_time).total_seconds()
            
            reports[specialty] = SpecialistReport(
                specialty=specialty,
                agent_name=agent_name,
                report_content="",
                generated_at=start_time.isoformat(),
                success=False,
                error=str(e),
                duration_seconds=duration,
            )
            
            if verbose:
                print(f"✗ {specialty} FAILED: {e}")
    
    return reports


def create_orchestrator_agent() -> Agent:
    """Create the orchestrator agent for report synthesis.
    
    Uses Claude Opus 4.5 for superior synthesis capabilities.
    """
    # Use Opus for orchestration/synthesis
    model_config = get_model_config("opus")
    
    model = BedrockModel(
        model_id=model_config.model_id,
        region_name=AWS_REGION,
        temperature=0.4,  # Slightly higher for creative synthesis
        max_tokens=16384,  # Large output for comprehensive report
    )
    
    agent = Agent(
        model=model,
        system_prompt=ORCHESTRATOR_SYSTEM_PROMPT,
        tools=[],  # Orchestrator doesn't need tools - it synthesizes specialist reports
    )
    
    return agent


def synthesize_final_report(
    specialist_reports: dict[str, SpecialistReport],
    verbose: bool = False,
) -> str:
    """Use the orchestrator agent to synthesize specialist reports.
    
    Args:
        specialist_reports: Dictionary of specialist reports
        verbose: If True, print progress
        
    Returns:
        Final synthesized report as markdown string
    """
    if verbose:
        print(f"\n{'='*60}")
        print("Synthesizing Final Report with Orchestrator Agent...")
        print("="*60)
    
    # Build the synthesis prompt with all specialist reports
    synthesis_prompt = """Please synthesize the following specialist reports into a comprehensive forensic building damage assessment report.

## Specialist Reports Provided

"""
    
    for specialty, report in specialist_reports.items():
        if report.success:
            synthesis_prompt += f"""
### {specialty} Report
{report.report_content}

---
"""
        else:
            synthesis_prompt += f"""
### {specialty} Report
**ERROR**: This specialist analysis failed with error: {report.error}
Please note this gap in your synthesis.

---
"""
    
    synthesis_prompt += """
## Your Task

Based on the specialist reports above, create a comprehensive forensic assessment report following the structure in your system prompt.

Key requirements:
1. Integrate findings across all disciplines
2. Identify the most critical safety issues
3. Provide a clear overall damage assessment
4. Include specific 1988 UBC code citations from the specialist reports
5. Formulate prioritized recommendations

The report should be thorough but readable - target 15-25 pages equivalent.
"""
    
    # Create and run the orchestrator
    orchestrator = create_orchestrator_agent()
    
    response = orchestrator(synthesis_prompt)
    
    if verbose:
        print("✓ Synthesis complete")
    
    # Extract the text content from the response
    # Strands Agent returns an object with message attribute that may be dict or have content
    if hasattr(response, 'message'):
        msg = response.message
        if isinstance(msg, str):
            return msg
        elif isinstance(msg, dict):
            # Try common keys for content
            return msg.get('content', msg.get('text', str(msg)))
        else:
            return str(msg)
    else:
        return str(response)


def run_full_analysis(
    verbose: bool = True,
    output_path: Path | None = None,
    resume_from: Path | str | None = None,
) -> str:
    """Run the complete forensic analysis pipeline.
    
    This is the main entry point that:
    1. Runs all 5 specialist agents (saves intermediate results)
    2. Synthesizes their reports with the orchestrator
    3. Saves the final report
    
    Supports resume mode to re-run only failed specialists.
    
    Args:
        verbose: If True, print progress messages
        output_path: Optional path to save the final report
        resume_from: Path to intermediate directory from a previous run.
            If provided, loads successful reports and only re-runs failures.
        
    Returns:
        Final forensic report as markdown string
    """
    start_time = datetime.now(timezone.utc)
    
    # Handle resume mode
    existing_reports = {}
    if resume_from:
        resume_dir = Path(resume_from)
        if resume_dir.exists():
            existing_reports = load_existing_reports(resume_dir)
            if verbose:
                print(f"Loaded {len(existing_reports)} existing reports from {resume_dir}")
                for specialty in existing_reports:
                    print(f"  ✓ {specialty}")
    
    # Set up intermediate output directory
    if resume_from:
        # Reuse the same intermediate directory when resuming
        intermediate_dir = Path(resume_from)
        timestamp = intermediate_dir.name
    else:
        timestamp = start_time.strftime('%Y%m%d_%H%M%S')
        if output_path:
            intermediate_dir = Path(output_path).parent / "intermediate" / timestamp
        else:
            intermediate_dir = Path("reports") / "intermediate" / timestamp
    intermediate_dir.mkdir(parents=True, exist_ok=True)
    
    if verbose:
        print("="*70)
        print("NAKATOMI PLAZA FORENSIC BUILDING DAMAGE ASSESSMENT")
        print("="*70)
        print(f"Analysis started: {start_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        if resume_from:
            print(f"RESUME MODE: Re-running failed specialists only")
        print(f"Intermediate saves: {intermediate_dir}")
        print()
    
    # Phase 1: Run specialist agents (skipping existing successful ones)
    if verbose:
        print("PHASE 1: Running Specialist Analyses")
        print("-"*40)
    
    specialist_reports = run_specialist_agents(
        verbose=verbose,
        existing_reports=existing_reports,
    )
    
    # SAVE INTERMEDIATE: Each specialist report (only new ones)
    for specialty, report in specialist_reports.items():
        # Skip saving if this was loaded from existing
        if specialty in existing_reports:
            continue
            
        safe_name = specialty.lower().replace(" ", "_").replace("&", "and")
        report_path = intermediate_dir / f"{safe_name}_report.md"
        if report.success:
            report_path.write_text(report.report_content, encoding="utf-8")
        else:
            report_path.write_text(f"# {specialty} - FAILED\n\nError: {report.error}", encoding="utf-8")
    
    if verbose:
        print(f"\n✓ Specialist reports saved to {intermediate_dir}")
    
    # Summary of specialist runs
    successful = sum(1 for r in specialist_reports.values() if r.success)
    if verbose:
        print(f"Specialist analyses complete: {successful}/{len(specialist_reports)} successful")
    
    # Phase 2: Synthesize with orchestrator
    if verbose:
        print("\nPHASE 2: Synthesizing Final Report")
        print("-"*40)
    
    final_report = synthesize_final_report(specialist_reports, verbose=verbose)
    
    # Ensure final_report is a string
    if not isinstance(final_report, str):
        if verbose:
            print(f"Warning: final_report is {type(final_report)}, converting to string")
        final_report = str(final_report)
    
    # Calculate total duration
    total_duration = (datetime.now(timezone.utc) - start_time).total_seconds()
    
    # Add metadata footer
    metadata_footer = f"""

---

## Report Metadata

- **Generated**: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}
- **Total Analysis Time**: {total_duration/60:.1f} minutes
- **Specialist Agents**: {successful}/{len(specialist_reports)} completed successfully
- **Orchestrator Model**: Claude Opus 4.5

### Specialist Analysis Durations
"""
    for specialty, report in specialist_reports.items():
        status = "✓" if report.success else "✗"
        metadata_footer += f"- {status} {specialty}: {report.duration_seconds:.1f}s\n"
    
    final_report_with_metadata = final_report + metadata_footer
    
    # Optionally save to file
    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(final_report_with_metadata, encoding="utf-8")
        if verbose:
            print(f"\nReport saved to: {output_path}")
    
    if verbose:
        print(f"\n{'='*70}")
        print(f"ANALYSIS COMPLETE - Total time: {total_duration/60:.1f} minutes")
        print("="*70)
    
    return final_report_with_metadata


def run_quick_synthesis(verbose: bool = False) -> str:
    """Run a quick synthesis without calling specialist agents.
    
    Uses pre-existing evidence tools directly with the orchestrator
    for faster iteration during development.
    """
    from ..tools import (
        list_analyzed_scenes,
        get_damage_evidence_by_category,
        get_high_rise_requirements,
        search_scenes_for_damage,
    )
    
    # Gather evidence directly
    scenes_overview = list_analyzed_scenes()
    high_damage_scenes = search_scenes_for_damage("severe")
    fire_evidence = get_damage_evidence_by_category("fire_smoke")
    structural_evidence = get_damage_evidence_by_category("structural_damage")
    code_requirements = get_high_rise_requirements()
    
    # Create a simplified prompt for quick synthesis
    quick_prompt = f"""Based on the following evidence, create a brief forensic damage assessment summary for Nakatomi Plaza:

## Scene Overview
{scenes_overview}

## High Damage Scenes
{high_damage_scenes}

## Fire Evidence
{fire_evidence}

## Structural Evidence
{structural_evidence}

## Applicable Building Code (1988 UBC Section 1807)
{code_requirements[:3000]}...

Please provide:
1. Executive summary (2-3 paragraphs)
2. Key damage findings by category
3. Most critical code compliance issues
4. Top 5 recommended actions
"""
    
    orchestrator = create_orchestrator_agent()
    response = orchestrator(quick_prompt)
    
    return response.message if hasattr(response, 'message') else str(response)


# CLI entry point
def main():
    """Run full forensic analysis from command line."""
    import sys
    
    verbose = "--verbose" in sys.argv or "-v" in sys.argv
    quick = "--quick" in sys.argv or "-q" in sys.argv
    
    # Determine output path
    output_path = None
    for i, arg in enumerate(sys.argv):
        if arg in ("--output", "-o") and i + 1 < len(sys.argv):
            output_path = Path(sys.argv[i + 1])
    
    if not output_path:
        # Default output path
        output_path = Path("reports") / f"nakatomi_forensic_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
    
    try:
        if quick:
            print("Running quick synthesis (skipping specialist agents)...")
            report = run_quick_synthesis(verbose=verbose)
        else:
            report = run_full_analysis(verbose=verbose, output_path=output_path)
        
        if not output_path or quick:
            print("\n" + "="*70)
            print("FINAL REPORT")
            print("="*70)
            print(report)
        
        return 0
        
    except Exception as e:
        print(f"Error during analysis: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
