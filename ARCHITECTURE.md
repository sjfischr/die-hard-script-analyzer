# ARCHITECTURE

## Purpose

This document defines the technical architecture for a forensic building damage analysis pipeline that transforms the *Die Hard* screenplay and visual evidence into a comprehensive professional report.

The system uses **AWS Strands** multi-agent architecture with 5 specialist agents coordinated by an orchestrator, all grounded in the **1988 Uniform Building Code (UBC)**.

---

## System Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         NAKATOMI PLAZA FORENSIC PIPELINE                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────────────┐  │
│  │  Screenplay  │    │  Video/      │    │  1988 UBC PDF                │  │
│  │  (109 scenes)│    │  Stills      │    │  (951 pages)                 │  │
│  └──────┬───────┘    └──────┬───────┘    └──────────────┬───────────────┘  │
│         │                   │                           │                   │
│         ▼                   ▼                           ▼                   │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                         TOOLS LAYER                                   │  │
│  │  ┌────────────────────┐    ┌────────────────────────────────────┐    │  │
│  │  │  Evidence Tools    │    │  Building Code Tools               │    │  │
│  │  │  • list_scenes     │    │  • search_building_code            │    │  │
│  │  │  • get_scene       │    │  • get_code_section                │    │  │
│  │  │  • search_damage   │    │  • get_high_rise_requirements      │    │  │
│  │  │  • get_vision      │    │  • list_code_chapters              │    │  │
│  │  │  • get_category    │    │  • get_occupancy_requirements      │    │  │
│  │  │  • get_timeline    │    │                                    │    │  │
│  │  └────────────────────┘    └────────────────────────────────────┘    │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                      │                                      │
│                                      ▼                                      │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                      SPECIALIST AGENTS (Claude Sonnet 4.5)           │  │
│  │                                                                       │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                │  │
│  │  │ Fire Safety  │  │  Structural  │  │   Envelope   │                │  │
│  │  │    Agent     │  │    Agent     │  │    Agent     │                │  │
│  │  └──────────────┘  └──────────────┘  └──────────────┘                │  │
│  │  ┌──────────────┐  ┌──────────────┐                                  │  │
│  │  │  MEP Systems │  │    Egress    │                                  │  │
│  │  │    Agent     │  │    Agent     │                                  │  │
│  │  └──────────────┘  └──────────────┘                                  │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                      │                                      │
│                                      ▼                                      │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    ORCHESTRATOR AGENT (Claude Opus 4.5)              │  │
│  │                                                                       │  │
│  │  • Dispatches to all 5 specialists                                   │  │
│  │  • Collects individual reports                                       │  │
│  │  • Synthesizes cross-cutting analysis                                │  │
│  │  • Produces final forensic report (15-25 pages)                      │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                      │                                      │
│                                      ▼                                      │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                         FINAL OUTPUT                                  │  │
│  │  reports/nakatomi_forensic_report_YYYYMMDD_HHMMSS.md                 │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
die_hard_analysis/
├── src/diehard_pipeline/
│   ├── agents/                    # Multi-agent system
│   │   ├── fire_safety_agent.py   # Fire & Life Safety specialist
│   │   ├── structural_agent.py    # Structural Engineering specialist
│   │   ├── envelope_agent.py      # Building Envelope specialist
│   │   ├── mep_agent.py           # MEP Systems specialist
│   │   ├── egress_agent.py        # Egress & Life Safety specialist
│   │   ├── orchestrator_agent.py  # Coordinates specialists + synthesis
│   │   └── scene_summary_agent.py # Scene-level analysis (preprocessing)
│   │
│   ├── tools/                     # Strands @tool functions
│   │   ├── building_code_tools.py # 5 tools for 1988 UBC access
│   │   └── evidence_tools.py      # 6 tools for scene/evidence access
│   │
│   └── config.py                  # AWS/model configuration
│
├── data/
│   ├── die-hard-script.txt        # Original screenplay
│   ├── building_code/             # 1988 UBC extracted data
│   │   ├── code_sections.json     # Searchable code sections
│   │   └── chapters.json          # Chapter index
│   └── scenes/                    # 109 analyzed scenes
│       └── S0001/
│           ├── scene.md
│           └── summary.json
│
├── scripts/
│   ├── run_full_analysis.py       # Main pipeline entry point
│   ├── test_orchestrator.py       # Orchestrator test
│   └── test_all_agents.py         # All agents test
│
└── reports/                       # Generated forensic reports
```

---

## Multi-Agent Architecture

### Specialist Agents (Claude Sonnet 4.5)

Each specialist agent is a domain expert with access to all 11 tools (6 evidence + 5 building code):

| Agent | Domain | Key Focus Areas | Primary UBC Sections |
|-------|--------|-----------------|---------------------|
| **Fire Safety** | Fire & Life Safety Engineer | Sprinklers, smoke control, alarms, fire-rated assemblies | Section 1807, Chapters 38, 43 |
| **Structural** | Licensed Structural Engineer | Columns, beams, connections, blast/seismic damage | Chapters 23-27, Section 2312 |
| **Envelope** | Facade/Glazing Consultant | Curtain wall, glass failures, weatherproofing | Chapters 34, 52, 54 |
| **MEP** | MEP Systems Engineer | HVAC, electrical, plumbing, elevators, emergency power | Section 1807(d-i), Chapter 51 |
| **Egress** | Code Compliance Consultant | Exit access, stairways, evacuation, signage | Chapter 33, Section 1807(j) |

### Orchestrator Agent (Claude Opus 4.5)

The orchestrator uses Claude Opus for superior synthesis and reasoning:

- **Temperature**: 0.4 (balanced creativity for synthesis)
- **Max Tokens**: 16,384 (comprehensive final report)
- **Role**: Lead Forensic Engineer coordinating all specialists

### Agent Execution Flow

```
run_full_analysis()
    │
    ├── Phase 1: Run Specialist Agents (Sequential)
    │   ├── run_fire_safety_analysis()     → FireSafetyReport
    │   ├── run_structural_analysis()       → StructuralReport
    │   ├── run_envelope_analysis()         → EnvelopeReport
    │   ├── run_mep_analysis()              → MEPReport
    │   └── run_egress_analysis()           → EgressReport
    │
    └── Phase 2: Orchestrator Synthesis
        └── synthesize_final_report()       → Final Markdown Report
```

---

## Tools Layer

### Building Code Tools (5 tools)

Access to the 1988 Uniform Building Code (951 pages extracted):

| Tool | Purpose |
|------|---------|
| `search_building_code(query, max_results)` | Semantic search across all code sections |
| `get_code_section(section_number)` | Retrieve specific section by number |
| `get_high_rise_requirements()` | Section 1807 high-rise requirements |
| `list_code_chapters()` | List all UBC chapters |
| `get_occupancy_requirements(occupancy_type)` | Requirements by occupancy classification |

### Evidence Tools (6 tools)

Access to screenplay analysis and vision data:

| Tool | Purpose |
|------|---------|
| `list_analyzed_scenes()` | Overview of all 109 scenes with damage levels |
| `get_scene_summary(scene_id)` | Full summary.json for a specific scene |
| `search_scenes_for_damage(query)` | Search for damage across all scenes |
| `get_vision_analysis(scene_id)` | Computer vision analysis (4 scenes available) |
| `get_damage_evidence_by_category(category)` | Evidence by category (fire, structural, etc.) |
| `get_incident_timeline()` | Chronological timeline of events |

---

## Data Pipeline

### Stage 0 — Preprocessing (Complete)

1. **Screenplay Parsing**: 109 scenes extracted with headings, locations, timestamps
2. **Scene Summaries**: Each scene has `summary.json` with damage signals and evidence
3. **Building Code Extraction**: 951 pages of 1988 UBC parsed into searchable JSON
4. **Vision Analysis**: Key scenes analyzed with computer vision (4 scenes complete)

### Stage 1 — Specialist Analysis

Each specialist agent:
1. Queries relevant scenes using evidence tools
2. Retrieves applicable building code sections
3. Cross-references evidence with code requirements
4. Produces structured analysis with citations

### Stage 2 — Orchestrator Synthesis

The orchestrator:
1. Collects all 5 specialist reports
2. Identifies cross-cutting issues
3. Synthesizes into cohesive narrative
4. Produces final forensic report with:
   - Executive summary
   - Damage assessment by discipline
   - Code compliance summary
   - Prioritized recommendations

---

## Output Format

### Final Forensic Report Structure

```markdown
# NAKATOMI PLAZA INCIDENT
## Forensic Building Damage Assessment

### 1. EXECUTIVE SUMMARY
### 2. BUILDING DESCRIPTION
### 3. INCIDENT OVERVIEW
### 4. DAMAGE ASSESSMENT BY DISCIPLINE
    4.1 Fire & Life Safety
    4.2 Structural Systems
    4.3 Building Envelope
    4.4 MEP Systems
    4.5 Means of Egress
### 5. CROSS-CUTTING ANALYSIS
### 6. DAMAGE QUANTIFICATION
### 7. CODE COMPLIANCE SUMMARY
### 8. CONCLUSIONS
### 9. RECOMMENDATIONS
### APPENDIX: SPECIALIST REPORTS
```

---

## Configuration

### AWS Settings (`src/diehard_pipeline/config.py`)

```python
AWS_REGION = "us-west-2"

MODELS = {
    "sonnet": "claude-sonnet-4-5-20250929",      # Specialists
    "opus": "claude-opus-4-5-20251101-v1:0",     # Orchestrator
}
```

### Model Parameters

| Agent Type | Model | Temperature | Max Tokens |
|------------|-------|-------------|------------|
| Specialists | Sonnet 4.5 | 0.2 | 8,192 |
| Orchestrator | Opus 4.5 | 0.4 | 16,384 |

---

## Running the Pipeline

### Full Analysis

```powershell
python scripts/run_full_analysis.py
```

This runs all 5 specialists + orchestrator synthesis (~10-20 minutes).

### Quick Synthesis (Development)

```powershell
python scripts/test_orchestrator.py --quick
```

Skips specialist agents, synthesizes directly from evidence.

### Test Individual Agents

```powershell
python scripts/test_all_agents.py
```

---

## Design Principles

1. **Evidence-Grounded**: All claims must cite scene evidence or code sections
2. **Specialist Expertise**: Each agent has a focused domain with specific code knowledge
3. **Traceability**: Source offsets, scene IDs, and code citations preserved throughout
4. **Professional Output**: Reports suitable for engineering peer review
5. **Idempotent Processing**: Scene hashes enable caching and incremental updates

---

## Future Extensions

- **Additional Vision Analysis**: Expand from 4 to all 109 scenes
- **PDF Report Generation**: Export to formatted PDF with figures
- **Web Interface**: Interactive damage map and report viewer
- **Cost Estimation**: Integration with RSMeans or similar databases
- **Comparative Analysis**: Apply to other building-disaster films
