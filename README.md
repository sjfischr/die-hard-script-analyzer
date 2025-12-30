# Die Hard Analysis Pipeline

A Python-first, scene-based screenplay analysis pipeline that transforms scripts into structured, evidence-aware analytical artifacts.

## Overview

This project demonstrates how AI systems can perform **structured, evidence-aware analysis** when forced to work the way professionals actually do—decomposed, bounded, and auditable.

- **[CONTEXT.md](CONTEXT.md)** — Why this project exists and what we're trying to prove
- **[ARCHITECTURE.md](ARCHITECTURE.md)** — Technical architecture and data flow

## Quick Start

### Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) (recommended) or pip

### Installation

```bash
# Clone the repo
git clone <repo-url>
cd die_hard_analysis

# Install with uv (recommended)
uv sync

# Or with pip
pip install -e ".[dev]"
```

### Configuration

Copy the environment template and configure:

```bash
cp .env.example .env
# Edit .env with your AWS credentials and settings
```

### Running the Pipeline

#### 1. Split screenplay into scenes

```bash
# Using uv
uv run python scripts/split_script.py --input data/die-hard-script.txt --script-name die-hard-script

# Or directly
python scripts/split_script.py --input data/die-hard-script.txt --script-name die-hard-script
```

#### 2. Format scenes to Markdown

```bash
uv run python scripts/format_scenes.py format-all --script-name die-hard-script
```

#### 3. Generate scene summaries (AWS Bedrock)

**Prerequisites:**
- AWS credentials configured (via environment, `~/.aws/credentials`, or IAM role)
- Access to the Bedrock inference profiles specified in `src/diehard_pipeline/config.py`

```bash
# Process all scenes with default settings (Sonnet model)
uv run python scripts/summarize_scenes.py --script-name die-hard-script

# Process with verbose logging (see agent reasoning)
uv run python scripts/summarize_scenes.py --script-name die-hard-script --verbose

# Process a single scene
uv run python scripts/summarize_scenes.py --script-name die-hard-script --scene-id S0001 --verbose

# Use a different model tier
uv run python scripts/summarize_scenes.py --script-name die-hard-script --model-tier haiku

# Process first N scenes
uv run python scripts/summarize_scenes.py --script-name die-hard-script --max-scenes 5 --verbose

# Force reprocessing (ignore cached summaries)
uv run python scripts/summarize_scenes.py --script-name die-hard-script --force
```

**Model Tiers:**
| Tier | Use Case | Speed |
|------|----------|-------|
| `haiku` | Fast iteration, testing | Fastest |
| `sonnet` | Default for scene summarization | Balanced |
| `opus` | Final writeups (highest quality) | Slowest |

#### 4. Build rollup index

```bash
uv run python scripts/build_rollup.py --name die-hard-script
```

## Verbose Mode

The `--verbose` flag enables detailed agent execution traces:

```bash
uv run python scripts/run_local_pipeline.py \
  --input data/die-hard-script.txt \
  --script-name die-hard-script \
  --verbose
```

This outputs:
- **Model Selection**: Which model tier is being used and why
- **User Prompt**: The full prompt sent to Bedrock (scene text may be truncated)
- **Raw Model Output**: The raw JSON response from the model
- **Validation Results**: Pass/fail status and any schema errors
- **Retry Attempts**: If validation fails, shows the repair prompt and retry
- **Token Counts**: Input/output tokens per invocation (verbose only)
- **Pipeline Log Summary**: Aggregated counts by action type

### Structured Logging

The pipeline produces **structured JSON logs** when using `--json-logs`:

```bash
uv run python scripts/run_local_pipeline.py \
  --input data/die-hard-script.txt \
  --script-name die-hard-script \
  --json-logs 2> pipeline.log
```

Log entries contain:
| Field | Description |
|-------|-------------|
| `timestamp` | ISO 8601 UTC timestamp |
| `stage` | Pipeline stage: SPLIT, FORMAT, SUMMARIZE, ROLLUP, VISION |
| `action` | Action type: START, SKIP, WRITE, INVOKE, RETRY, FAIL, COMPLETE |
| `scene_id` | Scene identifier (when applicable) |
| `model_tier` | Model tier used (haiku/sonnet/opus) |
| `model_id` | Full Bedrock model ID (verbose only) |
| `inference_profile_arn` | Bedrock inference profile ARN (verbose only) |
| `input_tokens` | Input token count (verbose only) |
| `output_tokens` | Output token count (verbose only) |
| `message` | Human-readable description |
| `error` | Error message (on failures) |

**Important**: Logs contain only **structured outputs**—no chain-of-thought reasoning, intermediate states, or raw LLM outputs. This ensures logs are suitable for compliance and cost tracking.

### Cost Guardrails

Limit Bedrock API calls to prevent runaway costs:

```bash
# Fail after 5 Bedrock calls
uv run python scripts/run_local_pipeline.py \
  --input data/die-hard-script.txt \
  --script-name die-hard-script \
  --max-bedrock-calls 5
```

When the limit is exceeded, the pipeline:
1. Logs a `FAIL` action with the guardrail violation
2. Prints a clear error message
3. Exits with code 2 (distinguishable from other errors)

Example verbose output:
```
╭─────────────────────── Model Selection: SONNET ───────────────────────╮
│ Model ID: global.anthropic.claude-sonnet-4-5-20250929-v1:0           │
│ ARN: arn:aws:bedrock:us-east-1:...                                    │
│ Description: Most complicated reasoning (default for scene...)        │
╰───────────────────────────────────────────────────────────────────────╯

╭────────────────────── Processing Scene: S0001 ────────────────────────╮
│ Model: sonnet (global.anthropic.claude-sonnet-4-5-20250929-v1:0)      │
│ Heading: INT. 747 - PASSENGERS - SAME                                 │
╰───────────────────────────────────────────────────────────────────────╯
```

## Local AWS Credential Setup

The pipeline requires AWS credentials with Bedrock `InvokeModel` permissions.

### Option 1: Environment Variables (Development)

```bash
export AWS_ACCESS_KEY_ID=your-access-key
export AWS_SECRET_ACCESS_KEY=your-secret-key
export AWS_DEFAULT_REGION=us-east-1
```

### Option 2: AWS Credentials File (Recommended)

Create `~/.aws/credentials`:

```ini
[default]
aws_access_key_id = your-access-key
aws_secret_access_key = your-secret-key

[die-hard-pipeline]
aws_access_key_id = your-access-key
aws_secret_access_key = your-secret-key
```

Use a named profile:
```bash
export AWS_PROFILE=die-hard-pipeline
```

### Option 3: AWS SSO (Corporate)

```bash
aws configure sso
aws sso login --profile your-sso-profile
export AWS_PROFILE=your-sso-profile
```

### Option 4: IAM Roles (Production/EC2/Lambda)

When running on AWS infrastructure, use IAM roles attached to the compute resource. No explicit credentials needed.

### Verifying Credentials

```bash
# Check current identity
aws sts get-caller-identity

# Test Bedrock access
aws bedrock list-foundation-models --region us-east-1
```

### Required IAM Permissions

The pipeline requires Bedrock `InvokeModel` permissions for the inference profiles:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "bedrock:InvokeModel",
      "Resource": [
        "arn:aws:bedrock:us-east-1:*:inference-profile/global.anthropic.claude-*"
      ]
    }
  ]
}
```

### Environment Variables

```bash
# AWS credentials (if not using profiles)
export AWS_ACCESS_KEY_ID=your-key
export AWS_SECRET_ACCESS_KEY=your-secret
export AWS_DEFAULT_REGION=us-east-1

# Or use AWS profiles
export AWS_PROFILE=your-profile
```

## Project Structure

```
die_hard_analysis/
├── CONTEXT.md              # Project rationale and goals
├── ARCHITECTURE.md         # Technical architecture
├── README.md               # This file
├── pyproject.toml          # Project config (uv/pip)
├── .env.example            # Environment template
├── .gitignore              # Git ignores
│
├── data/                   # Raw input files
│   └── die-hard-script.txt
│
├── src/
│   └── diehard_pipeline/   # Main Python package
│       ├── __init__.py
│       ├── splitter.py     # Scene splitting logic
│       ├── formatter/      # Markdown normalization
│       ├── summarizer/     # LLM-based summary generation
│       ├── validators/     # Schema validation
│       └── utils/          # Shared utilities
│
├── scripts/                # CLI entrypoints
│   ├── split_script.py     # Split screenplay into scenes
│   ├── process_scene.py
│   └── build_rollup.py
│
├── tests/                  # Test suite
│   ├── __init__.py
│   ├── test_splitter.py
│   ├── test_formatter.py
│   └── test_validators.py
│
├── schemas/                # JSON Schemas for validation
│   ├── scene_record.schema.json
│   ├── summary.schema.json
│   └── script_index.schema.json
│
├── infra/                  # AWS infrastructure (placeholder)
│   ├── README.md
│   └── template.yaml
│
├── examples/               # Sample outputs (committed)
│   └── die-hard-script/
│       └── scenes/
│           └── S0001/
│
└── processed_files/        # Generated outputs (git-ignored)
    └── <script_name>/
        ├── script_index.json
        ├── scenes.jsonl
        └── scenes/
            └── S0001/
                ├── scene.md
                └── summary.json
```

## Naming Conventions

| Item | Convention | Example |
|------|-----------|---------|
| Script name | Lowercase, hyphenated | `die-hard-script` |
| Scene ID | `S` + 4-digit zero-padded | `S0001`, `S0042` |
| Output root | `processed_files/<script_name>/` | `processed_files/die-hard-script/` |

## Development

### Running Tests

```bash
uv run pytest
```

### Linting

```bash
uv run ruff check .
uv run ruff format .
```

### Type Checking

```bash
uv run mypy src/
```

## License

MIT
