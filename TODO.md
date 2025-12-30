# Die Hard Structural Damage Analysis - Implementation TODO

## Overview
Build a comprehensive forensic building damage assessment report that synthesizes script analysis, vision evidence, and 1988 UBC code citations to produce a professional-grade insurance/engineering report.

**Architecture**: Multi-agent specialist system where domain experts analyze evidence through their professional lens, then an orchestrator synthesizes the final report.

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                     ORCHESTRATOR AGENT (Opus)                       │
│  - Coordinates specialist agents                                    │
│  - Collects all section reports                                     │
│  - Synthesizes final 20+ page report                                │
│  - Adds executive summary & recommendations                         │
└─────────────────────────────────────────────────────────────────────┘
                                    │
        ┌───────────────────────────┼───────────────────────────┐
        ▼                           ▼                           ▼
┌───────────────┐         ┌───────────────┐         ┌───────────────┐
│ Fire & Life   │         │  Structural   │         │   Building    │
│ Safety Agent  │         │  Engineering  │         │   Envelope    │
│   (Sonnet)    │         │    (Sonnet)   │         │   (Sonnet)    │
└───────────────┘         └───────────────┘         └───────────────┘
        │                           │                           │
        ▼                           ▼                           ▼
┌───────────────┐         ┌───────────────┐         ┌───────────────┐
│  MEP Systems  │         │    Egress     │         │   Insurance   │
│    (Sonnet)   │         │   (Sonnet)    │         │ & Cost (Opus) │
└───────────────┘         └───────────────┘         └───────────────┘
        │                           │                           │
        └───────────────────────────┼───────────────────────────┘
                                    ▼
                    ┌───────────────────────────────┐
                    │     BUILDING CODE TOOLS       │
                    │  ┌─────────────────────────┐  │
                    │  │ read_toc()              │  │
                    │  │ get_page(n)             │  │
                    │  │ search_code(query)      │  │
                    │  │ get_requirements(cat)   │  │
                    │  │ get_vision_evidence()   │  │
                    │  │ get_script_excerpt()    │  │
                    │  └─────────────────────────┘  │
                    └───────────────────────────────┘
```

---

## Phase 1: Building Code Extraction ✅ COMPLETE
Convert the 1988 Uniform Building Code PDF to searchable markdown.

### 1.1 PDF to Markdown Extraction ✅
- [x] Create `scripts/extract_building_code.py` using AWS Textract with LAYOUT
- [x] Extract TOC (pages 7-20) - 14 pages of chapter/section listings
- [x] Extract all 951 pages to markdown: `data/building_code/page_001.md`, etc.
- [x] Create `data/building_code/toc.md` with parsed table of contents
- [x] Create `data/building_code/full_code.md` (2.0 MB concatenated)

### 1.2 Building Code Agent ✅
- [x] Create `src/diehard_pipeline/agents/building_code_agent.py`
- [x] Pre-compiled damage category citations (fire, structural, egress, etc.)
- [x] Section 1807 high-rise requirements documented
- [x] CLI tool: `scripts/building_code_lookup.py`

---

## Phase 2: Strands Tools for Specialist Agents ✅ COMPLETE

### 2.1 Building Code Tools ✅
- [x] Create `src/diehard_pipeline/tools/building_code_tools.py`
- [x] `read_building_code_toc()` - Returns 14-page TOC
- [x] `get_building_code_page(page_number)` - Returns specific page (1-951)
- [x] `search_building_code(query, max_results)` - Search full code text
- [x] `get_code_requirements(category)` - Pre-compiled requirements by category
- [x] `get_high_rise_requirements()` - Complete Section 1807 text
- [x] Test script: `scripts/test_building_code_tools.py` ✅ PASSING

### 2.2 Evidence Tools ✅
- [x] Create `src/diehard_pipeline/tools/evidence_tools.py`
- [x] `list_analyzed_scenes()` - List all 109 scenes with damage levels
- [x] `get_scene_summary(scene_id)` - Full summary.json for a scene
- [x] `get_vision_evidence(scene_id)` - Vision analysis results (4 scenes)
- [x] `get_script_excerpt(scene_id)` - Raw screenplay text
- [x] `get_damage_evidence_by_category(category)` - Evidence by damage type
- [x] `search_scenes_for_damage(damage_level)` - Find scenes by severity
- [x] Test script: `scripts/test_evidence_tools.py` ✅ PASSING

---

## Phase 3: Specialist Analysis Agents ← **CURRENT PHASE**

Each specialist agent:
1. Receives the same evidence (vision.json, summaries)
2. Has access to building code tools
3. Focuses on their domain expertise
4. Produces a 3-5 page markdown section

### 3.1 Fire & Life Safety Agent ✅
- [x] Create `src/diehard_pipeline/agents/fire_safety_agent.py`
- [x] System prompt: Certified Fire Protection Engineer persona
- [x] Tools: All building code + evidence tools
- [x] Focus areas:
  - Fire spread patterns and progression
  - Sprinkler system status and failures  
  - Smoke detection/alarm system status
  - Fire-resistive construction compromise
- [x] Key UBC sections: 1807(c-g), Chapters 17, 38, 42
- [x] Test script: `scripts/test_fire_agent.py` ✅ PASSING
- [ ] Full analysis report: `fire_safety_report.md`

### 3.2 Structural Engineering Agent
- [ ] Create `src/diehard_pipeline/agents/structural_agent.py`
- [ ] System prompt: Licensed Structural Engineer (SE) persona
- [ ] Focus areas:
  - Primary structural system damage (columns, beams, connections)
  - Floor system integrity
  - Roof structure damage (helicopter crash)
  - Seismic resistance compromise
  - Blast/impact damage assessment
- [ ] Key UBC chapters: 23, 26, 27, Sec. 2312
- [ ] Output: `structural_report.md`

### 3.3 Building Envelope Agent
- [ ] Create `src/diehard_pipeline/agents/envelope_agent.py`
- [ ] System prompt: Building Envelope Consultant persona
- [ ] Focus areas:
  - Curtain wall system failures
  - Glazing damage percentage
  - Weatherproofing compromise
  - Long-term moisture/corrosion risk
- [ ] Key UBC chapters: 34, 52, 54
- [ ] Output: `envelope_report.md`

### 3.4 MEP Systems Agent
- [ ] Create `src/diehard_pipeline/agents/mep_agent.py`
- [ ] System prompt: MEP Engineer persona
- [ ] Focus areas:
  - Electrical system damage (standby power)
  - HVAC/smoke control system status
  - Plumbing/fire suppression damage
  - Elevator system status
  - Central control station status
- [ ] Key UBC sections: 1807(d-i), Chapter 51
- [ ] Output: `mep_report.md`

### 3.5 Means of Egress Agent
- [ ] Create `src/diehard_pipeline/agents/egress_agent.py`
- [ ] System prompt: Life Safety/Code Compliance Specialist persona
- [ ] Focus areas:
  - Exit stairway status by floor
  - Corridor damage and blockage
  - Exit signage/illumination
  - Evacuation route analysis
- [ ] Key UBC sections: Chapter 33, Sec. 1807(j)
- [ ] Output: `egress_report.md`

### 3.6 Insurance & Valuation Agent
- [ ] Create `src/diehard_pipeline/agents/insurance_agent.py`
- [ ] System prompt: Insurance Adjuster / Cost Estimator persona
- [ ] Focus areas:
  - Damage valuation by system
  - Repair vs. demolition analysis
  - Business interruption assessment
  - "Haunted building" / stigma damage
  - Insurability going forward
- [ ] Output: `insurance_report.md`

---

## Phase 4: Report Orchestration

### 4.1 Orchestrator Agent (Claude Opus)
- [ ] Create `src/diehard_pipeline/agents/orchestrator_agent.py`
- [ ] Responsibilities:
  1. Invoke each specialist agent in sequence
  2. Collect all section reports
  3. Synthesize into cohesive final report
  4. Add executive summary
  5. Add cross-cutting conclusions
  6. Ensure consistent terminology and tone

### 4.2 Report Structure
Final report sections:

1. **Executive Summary** (Orchestrator)
   - Overall damage classification
   - Key findings (3-5 bullets)
   - Recommendation summary

2. **Incident Overview** (Orchestrator)
   - Building description
   - Incident timeline summary
   - Evidence sources

3. **Fire & Life Safety Assessment** ← Fire Agent
4. **Structural Integrity Assessment** ← Structural Agent  
5. **Building Envelope Assessment** ← Envelope Agent
6. **MEP Systems Assessment** ← MEP Agent
7. **Means of Egress Assessment** ← Egress Agent
8. **Insurance & Valuation Analysis** ← Insurance Agent

9. **Building Code Compliance Summary** (Orchestrator)
   - Pre-incident compliance status
   - Code violations caused by damage
   - Required remediation per code

10. **Conclusions & Recommendations** (Orchestrator)
    - Repair vs. demolition verdict
    - Immediate safety actions
    - Long-term prognosis

**Appendices:**
- A: Visual Evidence Index (selected frames)
- B: Complete Scene Damage Log
- C: Building Code Citations
- D: Methodology

### 4.3 CLI Interface
- [ ] Create `scripts/generate_report.py`
- [ ] Commands:
  - `generate_report.py run-specialist fire` - Run single specialist
  - `generate_report.py run-all` - Run all specialists
  - `generate_report.py synthesize` - Run orchestrator on specialist outputs
  - `generate_report.py full` - End-to-end report generation

---

## Phase 5: Quality & Polish

### 5.1 Citation Verification
- [ ] Verify all script quotes match source text
- [ ] Verify all code citations match extracted UBC
- [ ] Verify all frame references exist

### 5.2 Output Generation
- [ ] Generate `processed_files/die-hard-script/damage_report.md`
- [ ] Copy selected frames to `report_assets/`
- [ ] Optional: PDF generation via pandoc

---

## Technical Notes

### AWS Services Used
- **Textract**: PDF extraction with LAYOUT for 1988 UBC (951 pages)
- **Bedrock**: Claude models via Strands Agent framework
- **S3**: Textract async processing bucket

### Model Tier Assignments
| Task | Model | Rationale |
|------|-------|-----------|
| Building code tool calls | Haiku | Fast, simple retrieval |
| Specialist agents | Sonnet 4.5 | Complex domain reasoning |
| Insurance/Cost agent | Opus 4.5 | Nuanced valuation judgment |
| Orchestrator/Synthesis | Opus 4.5 | Highest quality final output |
| Vision analysis | Sonnet 4.5 | Vision + technical reasoning |

### Strands Framework Usage
All agents use Strands for:
- Tool registration via `@tool` decorator
- Structured agent creation with system prompts
- Model configuration via BedrockModel
- Automatic tool calling and response handling

### File Structure
```
src/diehard_pipeline/
  tools/
    building_code_tools.py    # @tool functions for UBC lookup
    evidence_tools.py         # @tool functions for vision/script access
  agents/
    building_code_agent.py    # Legacy lookup (non-Strands)
    fire_safety_agent.py      # Specialist: Fire & Life Safety
    structural_agent.py       # Specialist: Structural Engineering
    envelope_agent.py         # Specialist: Building Envelope
    mep_agent.py              # Specialist: MEP Systems
    egress_agent.py           # Specialist: Means of Egress
    insurance_agent.py        # Specialist: Insurance & Valuation
    orchestrator_agent.py     # Final report synthesis

data/
  building_code/
    toc.md                    # 14-page Table of Contents
    page_001.md ... page_951.md
    full_code.md              # 2.0 MB concatenated
    raw_blocks.json           # 364.7 MB Textract cache

processed_files/die-hard-script/
  reports/
    fire_safety_report.md     # Specialist outputs
    structural_report.md
    envelope_report.md
    mep_report.md
    egress_report.md
    insurance_report.md
  damage_report.md            # Final synthesized report
  report_assets/              # Selected frames
```

---

## Current Status

### Completed
- [x] Scene splitting and summarization pipeline (109 scenes)
- [x] Vision analysis for 4 key scenes (S0079, S0083, S0103, S0105)
- [x] Frame extraction with ffmpeg
- [x] 184 tests passing
- [x] **1988 UBC extracted via Textract (951 pages)**
- [x] TOC extracted (pages 7-20)
- [x] All pages converted to markdown
- [x] Building Code Agent with pre-compiled citations
- [x] CLI: `scripts/building_code_lookup.py`

### In Progress
- [ ] Phase 2: Building Code Tools for Strands <-- **CURRENT**

### Not Started
- [ ] Evidence Tools (Phase 2.2)
- [ ] Specialist Agents (Phase 3)
- [ ] Orchestrator Agent (Phase 4)
- [ ] Report Generation CLI (Phase 4.3)
- [ ] Quality Review (Phase 5)

---

## Recommended Next Steps

### Immediate: Phase 2.1 - Building Code Tools
**Why first?** All specialist agents need these tools. Build once, use everywhere.

1. Create `src/diehard_pipeline/tools/building_code_tools.py`
2. Implement 4 tools: `read_toc`, `get_page`, `search_code`, `get_requirements`
3. Test tools standalone before integrating with agents

### Then: Phase 3.1 - Fire & Life Safety Agent (Template)
**Why Fire first?**
- Most dramatic damage in the film
- Clear visual evidence (fire, explosions, sprinkler failures)
- Good test case for tool integration
- Can serve as template for other specialists

### Validation Approach
Test Fire Safety Agent on scene S0079 (30th floor fire):
- Can it find relevant UBC sections?
- Does it cite Sec. 1807 high-rise requirements?
- Does it reference the vision analysis?
- Is the output professional quality?

Once Fire agent works, replicate pattern for other specialists.
