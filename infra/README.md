# Die Hard Analysis Pipeline - Infrastructure

This directory contains AWS SAM/CloudFormation templates for deploying the Die Hard screenplay analysis pipeline using Step Functions with Strands-native agent invocations.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         Step Functions State Machine                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐                                                           │
│  │ SplitScenes  │  Lambda (deterministic, no LLM)                          │
│  │   Lambda     │  → Parse screenplay into scene units                      │
│  └──────┬───────┘  → Output: scenes.jsonl, scene_ids[]                     │
│         │                                                                   │
│         ▼                                                                   │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    ProcessScenes (Map State)                          │  │
│  │                    MaxConcurrency: configurable (default 10)          │  │
│  │  ┌─────────────────────────────────────────────────────────────────┐ │  │
│  │  │  Per Scene Iterator:                                            │ │  │
│  │  │                                                                 │ │  │
│  │  │  ┌────────────────┐                                             │ │  │
│  │  │  │ FormatMarkdown │  Lambda (deterministic)                     │ │  │
│  │  │  │    Lambda      │  → Generate scene.md                        │ │  │
│  │  │  └───────┬────────┘                                             │ │  │
│  │  │          │                                                      │ │  │
│  │  │          ▼                                                      │ │  │
│  │  │  ┌────────────────┐                                             │ │  │
│  │  │  │CheckIdempotency│  Lambda (deterministic)                     │ │  │
│  │  │  │    Lambda      │  → Check hash + schema validation           │ │  │
│  │  │  └───────┬────────┘                                             │ │  │
│  │  │          │                                                      │ │  │
│  │  │          ▼                                                      │ │  │
│  │  │  ┌────────────────┐      ┌─────────────────┐                    │ │  │
│  │  │  │ ShouldSummarize│─────►│ SkipSummarization│  (if valid exists)│ │  │
│  │  │  │    Choice      │      │      Pass        │                   │ │  │
│  │  │  └───────┬────────┘      └────────┬────────┘                    │ │  │
│  │  │          │ (needs work)           │                             │ │  │
│  │  │          ▼                        │                             │ │  │
│  │  │  ╔════════════════╗               │                             │ │  │
│  │  │  ║ SummarizeScene ║  ◄── STRANDS AGENT                          │ │  │
│  │  │  ║    Lambda      ║      Bedrock invocation via Strands         │ │  │
│  │  │  ╚═══════╤════════╝      → Generate summary.json                │ │  │
│  │  │          │                                                      │ │  │
│  │  │          ▼                        │                             │ │  │
│  │  │  ┌────────────────┐               │                             │ │  │
│  │  │  │ WriteArtifacts │◄──────────────┘                             │ │  │
│  │  │  │    Lambda      │  → Persist summary.json to S3               │ │  │
│  │  │  └────────────────┘                                             │ │  │
│  │  └─────────────────────────────────────────────────────────────────┘ │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│         │                                                                   │
│         ▼                                                                   │
│  ┌──────────────┐                                                           │
│  │ BuildRollup  │  Lambda (deterministic, no LLM)                          │
│  │   Lambda     │  → Aggregate stats into script_index.json                │
│  └──────────────┘                                                           │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Where Strands is Invoked

**The `SummarizeScene` Lambda is the ONLY location where Strands agents are invoked.**

This Lambda:
1. Receives scene context (scene_id, markdown S3 key, model_tier)
2. Instantiates a Strands `Agent` with `BedrockModel`
3. Invokes the agent with the scene analysis prompt
4. Parses and validates the structured output
5. Returns the summary for artifact writing

```python
# Conceptual code (see src/diehard_pipeline/summarize.py for implementation)
from strands import Agent
from strands.models import BedrockModel

model = BedrockModel(
    model_id=config.inference_profile_arn,
    region_name="us-east-1"
)
agent = Agent(model=model, system_prompt=SCENE_ANALYSIS_PROMPT)
result = agent(scene_markdown)
```

All other Lambdas (SplitScenes, FormatMarkdown, CheckIdempotency, WriteArtifacts, BuildRollup) are **deterministic** and do not invoke any LLM.

## Model Tiers → Bedrock Inference Profiles

The pipeline uses **Cross-Region Inference Profiles (CRIS)** to route requests to Claude models:

| Tier | Model | Inference Profile ARN | Use Case |
|------|-------|----------------------|----------|
| `haiku` | Claude Haiku 4.5 | `arn:aws:bedrock:us-east-1:{account}:inference-profile/global.anthropic.claude-haiku-4-5-20251001-v1:0` | Fast/lightweight reasoning |
| `sonnet` | Claude Sonnet 4.5 | `arn:aws:bedrock:us-east-1:{account}:inference-profile/global.anthropic.claude-sonnet-4-5-20250929-v1:0` | **Default** - Scene summarization |
| `opus` | Claude Opus 4.5 | `arn:aws:bedrock:us-east-1:{account}:inference-profile/global.anthropic.claude-opus-4-5-20251101-v1:0` | Final writeups |

Model tier is configured via:
- **SAM Parameter**: `ModelTier` (default: `sonnet`)
- **Environment Variable**: `MODEL_TIER` on SummarizeSceneFunction
- **Runtime**: Passed per-execution in Step Functions input

See `src/diehard_pipeline/config.py` for full model configuration.

## Retry Strategy

### Per-Scene Retries (Inside Map State)

Each scene is processed independently with isolated retry handling:

#### Strands/Bedrock Retries (`SummarizeScene`)
```json
{
  "ErrorEquals": [
    "Bedrock.ThrottlingException",
    "Bedrock.ServiceUnavailableException",
    "Lambda.TooManyRequestsException"
  ],
  "IntervalSeconds": 5,
  "MaxAttempts": 5,
  "BackoffRate": 2
}
```
- **5 retries** with exponential backoff (5s → 10s → 20s → 40s → 80s)
- Catches Bedrock throttling and service unavailability
- Individual scene failures are caught and recorded without failing the entire pipeline

#### Lambda Service Retries (All Lambdas)
```json
{
  "ErrorEquals": ["Lambda.ServiceException", "Lambda.TooManyRequestsException"],
  "IntervalSeconds": 2,
  "MaxAttempts": 3,
  "BackoffRate": 2
}
```
- **3 retries** for transient Lambda service issues

### Error Isolation

If a scene fails after all retries, the `HandleSummarizeError` state captures the error:
- Error details are preserved in the scene result
- Pipeline continues processing other scenes
- BuildRollup reports failed scenes in aggregate stats

## Idempotency Enforcement

Idempotency is enforced **before** every Strands agent call:

### Check Sequence

1. **Hash Computation**: Calculate SHA-256 of normalized scene content
2. **Existing Summary Check**: Look for `summary.json` in scene directory
3. **Schema Validation**: Validate existing summary against JSON Schema
4. **Hash Comparison**: Compare stored `source_hash` with current hash

### Skip Conditions

The Strands agent is **skipped** if ALL of the following are true:
- `summary.json` exists
- Summary passes schema validation
- `source_hash` in summary matches current scene hash
- `force_reprocess` flag is not set

### Force Reprocessing

To force reprocessing of all scenes:
```json
{
  "script_name": "die-hard-script",
  "force_reprocess": true
}
```

This bypasses idempotency checks and re-invokes Strands for every scene.

## Files

| File | Description |
|------|-------------|
| `template.yaml` | SAM/CloudFormation template defining all resources |
| `statemachine.asl.json` | Step Functions ASL definition |
| `README.md` | This documentation |

## State Machine Input

```json
{
  "script_name": "die-hard-script",
  "s3_input_key": "inputs/die-hard-script.txt",
  "s3_output_prefix": "processed/die-hard-script/",
  "model_tier": "sonnet",
  "force_reprocess": false
}
```

## State Machine Output

```json
{
  "script_name": "die-hard-script",
  "split_result": {
    "scene_count": 109,
    "scenes_jsonl_key": "processed/die-hard-script/scenes.jsonl",
    "scene_ids": ["S0001", "S0002", ...]
  },
  "scene_results": [
    {
      "scene_id": "S0001",
      "status": "success",
      "artifacts": ["summary.json", "scene.md"]
    }
  ],
  "rollup_result": {
    "script_index_key": "processed/die-hard-script/script_index.json",
    "total_scenes": 109,
    "processed_scenes": 109,
    "vision_flagged": 23
  }
}
```

## Deployment

> **Note**: Deployment code is not yet implemented. This is a skeleton for architecture planning.

Future deployment will use:
```bash
sam build
sam deploy --guided
```

## Local Testing

Use the local pipeline runner for development:
```bash
uv run python scripts/run_local_pipeline.py \
  --input data/die-hard-script.txt \
  --script-name die-hard-script \
  --model-tier sonnet \
  --verbose
```

Skip AWS calls for testing:
```bash
uv run python scripts/run_local_pipeline.py \
  --input data/die-hard-script.txt \
  --script-name die-hard-script \
  --skip-summarize \
  --verbose
```

## Cost Considerations

- **Lambda**: Pay per invocation and duration
- **Step Functions**: Pay per state transition
- **Bedrock**: Pay per token (input + output)
- **S3**: Pay for storage and requests

For a typical screenplay (~120 scenes):
- Splitting: ~1 Lambda invocation
- Processing: ~120 Lambda + Bedrock invocations (with idempotency, only new/changed scenes)
- Rollup: ~1 Lambda invocation

Estimated cost per full script: $2-10 depending on scene complexity and model choice.
