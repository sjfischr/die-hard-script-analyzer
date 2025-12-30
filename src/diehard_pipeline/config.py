"""Configuration for AWS Bedrock models and pipeline settings."""

from dataclasses import dataclass
from typing import Literal

# AWS Region for Bedrock
AWS_REGION = "us-east-1"

# Model tier type
ModelTier = Literal["haiku", "sonnet", "opus"]


@dataclass(frozen=True)
class BedrockModelConfig:
    """Configuration for a Bedrock model."""

    model_id: str
    inference_profile_arn: str
    description: str
    max_tokens: int = 4096
    temperature: float = 0.2


# Bedrock inference profiles (CRIS) - Claude models
BEDROCK_MODELS: dict[ModelTier, BedrockModelConfig] = {
    "haiku": BedrockModelConfig(
        model_id="global.anthropic.claude-haiku-4-5-20251001-v1:0",
        inference_profile_arn="arn:aws:bedrock:us-east-1:918221680168:inference-profile/global.anthropic.claude-haiku-4-5-20251001-v1:0",
        description="Fast / lightweight reasoning",
        max_tokens=4096,
        temperature=0.2,
    ),
    "sonnet": BedrockModelConfig(
        model_id="global.anthropic.claude-sonnet-4-5-20250929-v1:0",
        inference_profile_arn="arn:aws:bedrock:us-east-1:918221680168:inference-profile/global.anthropic.claude-sonnet-4-5-20250929-v1:0",
        description="Most complicated reasoning (default for scene summarization)",
        max_tokens=8192,
        temperature=0.3,
    ),
    "opus": BedrockModelConfig(
        model_id="global.anthropic.claude-opus-4-5-20251101-v1:0",
        inference_profile_arn="arn:aws:bedrock:us-east-1:918221680168:inference-profile/global.anthropic.claude-opus-4-5-20251101-v1:0",
        description="Final writeups",
        max_tokens=8192,
        temperature=0.3,
    ),
}


def get_model_config(tier: ModelTier) -> BedrockModelConfig:
    """Get the Bedrock model configuration for a given tier.

    Args:
        tier: Model tier ('haiku', 'sonnet', or 'opus')

    Returns:
        BedrockModelConfig for the specified tier

    Raises:
        ValueError: If tier is not valid
    """
    if tier not in BEDROCK_MODELS:
        valid_tiers = ", ".join(BEDROCK_MODELS.keys())
        raise ValueError(f"Invalid model tier '{tier}'. Valid tiers: {valid_tiers}")
    return BEDROCK_MODELS[tier]


# Default model tier for scene summarization
DEFAULT_MODEL_TIER: ModelTier = "sonnet"

# Pipeline output settings
DEFAULT_OUTPUT_ROOT = "processed_files"
DEFAULT_SCRIPT_NAME = "die-hard-script"

# Retry settings
MAX_RETRIES = 2
RETRY_DELAY_SECONDS = 1.0
