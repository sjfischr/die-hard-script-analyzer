# ARCHITECTURE

## Purpose

This document defines the technical architecture for a scene-based analysis pipeline that transforms a screenplay into:

- **Scene Markdown** (normalized, readable)
- **Scene summaries** (`summary.json`) with:
  - plot summary
  - confidence-bounded *damage* signals derived from text
  - explicit *vision requests* (what to verify visually)
- **Rollups** (`script_index.json`, optional reports) for navigation and downstream use

The design goal is a pipeline that is:

- **Deterministic where it should be** (scene splitting, hashing, file layout)
- **Evidence-aware where it must be** (LLM outputs bounded to scene text, traceability preserved)
- **Scalable and idempotent** (per-scene caching, parallelism, retries)
- **Extensible** (vision pass, additional expert agents, different scripts)

---

## System Overview

### Inputs
- `raw_files/<script_name>.txt` (plain text screenplay)

### Outputs
- `processed_files/<script_name>/scenes/<scene_id>/scene.md`
- `processed_files/<script_name>/scenes/<scene_id>/summary.json`
- Optional: `processed_files/<script_name>/scenes/<scene_id>/vision.json`
- `processed_files/<script_name>/script_index.json`
- `processed_files/<script_name>/scenes.jsonl` (intermediate, useful for debugging)

---

## AWS Reference Architecture

### Recommended “production-ready” path
- **S3**: storage for inputs and artifacts
- **Step Functions**: orchestration and fan-out/fan-in
- **Lambda**: deterministic transforms + S3 I/O + schema validation
- **AWS Strands Agents**: structured reasoning and generation (summaries/signals)

This keeps each component doing what it’s best at:
- Step Functions = orchestration, retries, concurrency control
- Lambda = deterministic parsing/formatting, idempotency, safe writes
- Strands = bounded reasoning, structured JSON output

### “Local-first” development path (optional)
For fast iteration, run the same stages locally (or in a single container):
- Split scenes → loop over scenes → call Strands → write artifacts
Then later swap the driver with Step Functions/Lambda.

---

## Data Flow

### Stage 0 — Ingest
1. Script uploaded to `s3://<bucket>/raw_files/die-hard-script.txt`
2. S3 event triggers Step Functions state machine

### Stage 1 — Scene Splitter (deterministic)
**Component:** Lambda (`split_scenes_handler`)  
**Responsibility:** parse the script into scene units.

**Outputs:**
- `processed_files/<script>/scenes.jsonl`
- `processed_files/<script>/script_index.json` (initial index with scene metadata)

**Notes:**
- Prefer rules/regex over LLM for splitting whenever headings are clearly demarcated.
- Record `start_char` and `end_char` offsets for traceability.

### Stage 2 — Per-scene processing (parallel map)
**Component:** Step Functions `Map` state with controlled concurrency

For each scene:

#### 2a — Markdown normalization
**Component:** Lambda (`format_scene_md_handler`) or a Strands tool  
**Responsibility:** normalize raw scene text to a consistent Markdown template.

**Output:**
- `scenes/<scene_id>/scene.md`

#### 2b — Summary + signals (LLM)
**Component:** Strands Agent (`SceneSummaryAgent`)  
**Responsibility:** produce `summary.json` conforming to a strict schema.

**Output:**
- `scenes/<scene_id>/summary.json`

#### 2c — Write + validate
**Component:** Lambda (`write_scene_artifacts_handler`)  
**Responsibility:**
- validate JSON schema
- persist artifacts
- update rollup metadata (optional incremental update)

### Stage 3 — Rollup and final index
**Component:** Lambda (`build_rollup_handler`)  
**Responsibility:** compile final `script_index.json` with:
- scene list
- pointers to artifacts
- basic stats (counts, flagged scenes, etc.)

---

## Artifact and File Layout

processed_files/
die-hard-script/
script_index.json
scenes.jsonl
scenes/
S0001/
scene.md
summary.json
vision.json # optional, created only when needed
S0002/
...


### Naming and stability
- `scene_id` is stable (e.g., `S0001`) based on script order
- A `scene_hash` is computed from normalized `raw_text` for caching/idempotency

---

## Core Schemas

### 1) Scene record (in `scenes.jsonl`)
Each line is one scene.

```json
{
  "scene_id": "S0012",
  "heading": "INT. NAKATOMI PLAZA - LOBBY - NIGHT",
  "location_type": "INT",
  "location": "NAKATOMI PLAZA - LOBBY",
  "time": "NIGHT",
  "start_char": 48231,
  "end_char": 53102,
  "raw_text": "..."
}


### 2) summary.json (per scene)

Intent: summarize plot and produce structured signals without overclaiming.

Minimum fields:
{
  "scene_id": "S0012",
  "heading": "INT. ... - NIGHT",
  "plot_summary": {
    "logline": "...",
    "beats": ["...", "..."],
    "characters_present": ["..."],
    "state_change": {
      "goal_before": "...",
      "goal_after": "...",
      "stakes_change": "..."
    }
  },
  "vision": {
    "needs_vision": true,
    "priority": "high",
    "why": ["..."],
    "look_for": [
      {"target": "...", "details": "..."}
    ]
  },
  "structural_damage": {
    "overall_level": "moderate",
    "confidence": 0.62,
    "categories": {
      "fire_smoke": {"level": "low", "notes": "..."},
      "explosion_blast": {"level": "moderate", "notes": "..."},
      "ballistic_damage": {"level": "high", "notes": "..."},
      "egress_blocked": {"level": "moderate", "notes": "..."},
      "water_damage": {"level": "none", "notes": "..."}
    },
    "estimated_impact": {
      "areas_affected": ["..."],
      "immediate_hazards": ["..."],
      "follow_on_risks": ["..."]
    },
    "evidence": ["Short evidence lines tied to the scene text"]
  },
  "traceability": {
    "source": "die-hard-script.txt",
    "char_range": [48231, 53102],
    "scene_hash": "<sha256>",
    "key_quotes": [
      {"text": "short quote", "reason": "supports claim"}
    ]
  }
}

### 3) script_index.json

Intent: navigable index and rollup.
{
  "script_name": "die-hard-script",
  "source": "raw_files/die-hard-script.txt",
  "generated_at": "2025-12-29T00:00:00Z",
  "scene_count": 123,
  "scenes": [
    {
      "scene_id": "S0001",
      "heading": "...",
      "scene_hash": "...",
      "paths": {
        "scene_md": "scenes/S0001/scene.md",
        "summary_json": "scenes/S0001/summary.json",
        "vision_json": "scenes/S0001/vision.json"
      },
      "flags": {
        "needs_vision": true,
        "damage_level": "moderate"
      }
    }
  ],
  "stats": {
    "needs_vision_count": 27,
    "damage_levels": {
      "none": 14,
      "low": 51,
      "moderate": 38,
      "high": 16,
      "severe": 4
    }
  }
}



Agent Design (AWS Strands)
Agent: SceneSummaryAgent

Input: scene JSON (scene_id, heading, raw_text, traceability info)
Output: summary.json (must validate schema)

Rules:

Must not invent physical details not supported by the script

Must express uncertainty and use bounded classifications

Must flag needs_vision=true when physical severity depends on what’s shown on screen

Must include evidence lines and optional short quotes

Optional specialist agents (future)

StructuralAgent: improves damage classification and hazard reasoning

MEPAgent: focuses on life-safety systems, smoke/water/electrical impacts

LiabilityAgent: proximate cause and negligence signals

ContinuityAgent: ensures scene consistency across script and visuals

These can be run as:

sequential subcalls per scene, or

only on scenes with damage_level >= moderate or needs_vision=true

Vision Extension (Optional Stage)
Trigger

Run vision processing only when:

summary.json.vision.needs_vision == true, or

available attachments indicate visual artifacts exist (stills, PDFs, storyboards)

Approach

Extract short clips or keyframes externally (future step)

Ask a vision model bounded questions specified in summary.json.vision.look_for

Persist findings in vision.json

Optionally patch summary.json with a vision_findings_ref

Orchestration Details
Idempotency / caching

Compute scene_hash = sha256(normalized_raw_text)

If summary.json.traceability.scene_hash matches and files exist → skip LLM calls

Step Functions Map can skip work based on a lightweight “already processed?” check

Concurrency controls

Use Step Functions Map maxConcurrency to cap parallel scene processing

Enables predictable cost ceilings

Retries and failure isolation

Per-scene retries on transient model errors

Dead-letter path for scenes that repeatedly fail validation

Continue processing other scenes even if one scene fails

Observability

Minimum:

CloudWatch logs for each Lambda step

Persist per-run metadata in script_index.json (generated_at, counts)

Nice-to-have:

Per-scene processing durations

Model used per scene

Cost estimates per stage

Security and Data Handling

Inputs and outputs are non-sensitive (public screenplay content), but still:

use least-privilege IAM roles for S3 read/write

restrict model invocation permissions to required endpoints only

All artifacts should include provenance to support auditing and critique.

Implementation Checklist

Implement deterministic split_scenes_handler

Define JSON schemas (validate summaries before writing)

Implement format_scene_md_handler

Implement Strands SceneSummaryAgent with strict schema output

Add Step Functions state machine with Map fan-out

Add caching via scene_hash

Generate script_index.json rollup

What “Done” Looks Like

Given a raw script file, the pipeline produces:

scenes split deterministically

per-scene Markdown

per-scene summary.json with:

plot summary

bounded damage estimate + confidence

explicit vision requests

traceability to source offsets

a rollup index that supports navigation and filtering

This architecture prioritizes disciplined outputs over one-shot prose, enabling credible scene-by-scene analysis suitable for professional critique and social presentation.