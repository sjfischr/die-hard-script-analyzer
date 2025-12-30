"""Agents module for AI-powered analysis.

Specialist Agents:
- FireSafetyAgent: Fire & life safety systems forensic analysis
- StructuralAgent: Structural engineering damage assessment
- EnvelopeAgent: Building envelope and glazing analysis
- MEPAgent: Mechanical, electrical, plumbing systems
- EgressAgent: Means of egress and evacuation analysis

Support Agents:
- SceneSummaryAgent: Initial scene analysis and damage classification
"""

from .scene_summary_agent import SceneSummaryAgent

from .fire_safety_agent import (
    create_fire_safety_agent,
    run_fire_safety_analysis,
    FireSafetyReport,
)

from .structural_agent import (
    create_structural_agent,
    run_structural_analysis,
    StructuralReport,
)

from .envelope_agent import (
    create_envelope_agent,
    run_envelope_analysis,
    EnvelopeReport,
)

from .mep_agent import (
    create_mep_agent,
    run_mep_analysis,
    MEPReport,
)

from .egress_agent import (
    create_egress_agent,
    run_egress_analysis,
    EgressReport,
)

from .orchestrator_agent import (
    create_orchestrator_agent,
    run_full_analysis,
    run_quick_synthesis,
    run_specialist_agents,
    synthesize_final_report,
    SpecialistReport,
    ForensicReport,
)

__all__ = [
    # Scene analysis
    "SceneSummaryAgent",
    # Fire Safety
    "create_fire_safety_agent",
    "run_fire_safety_analysis",
    "FireSafetyReport",
    # Structural
    "create_structural_agent",
    "run_structural_analysis",
    "StructuralReport",
    # Envelope
    "create_envelope_agent",
    "run_envelope_analysis",
    "EnvelopeReport",
    # MEP
    "create_mep_agent",
    "run_mep_analysis",
    "MEPReport",
    # Egress
    "create_egress_agent",
    "run_egress_analysis",
    "EgressReport",
    # Orchestrator
    "create_orchestrator_agent",
    "run_full_analysis",
    "run_quick_synthesis",
    "run_specialist_agents",
    "synthesize_final_report",
    "SpecialistReport",
    "ForensicReport",
]
