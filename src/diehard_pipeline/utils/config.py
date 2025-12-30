"""Configuration management."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


@dataclass
class Config:
    """Pipeline configuration."""

    # AWS
    aws_region: str = "us-east-1"
    aws_profile: str | None = None
    s3_bucket: str | None = None
    s3_raw_prefix: str = "raw_files/"
    s3_processed_prefix: str = "processed_files/"

    # Model
    bedrock_model_id: str = "anthropic.claude-3-sonnet-20240229-v1:0"
    bedrock_max_tokens: int = 4096

    # Local
    local_mode: bool = True
    local_raw_path: Path = field(default_factory=lambda: Path("data"))
    local_processed_path: Path = field(default_factory=lambda: Path("processed_files"))

    # Logging
    log_level: str = "INFO"

    # Pipeline
    max_concurrency: int = 5
    retry_attempts: int = 3
    scene_cache_enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        """Convert config to dictionary."""
        return {
            "aws_region": self.aws_region,
            "aws_profile": self.aws_profile,
            "s3_bucket": self.s3_bucket,
            "s3_raw_prefix": self.s3_raw_prefix,
            "s3_processed_prefix": self.s3_processed_prefix,
            "bedrock_model_id": self.bedrock_model_id,
            "bedrock_max_tokens": self.bedrock_max_tokens,
            "local_mode": self.local_mode,
            "local_raw_path": str(self.local_raw_path),
            "local_processed_path": str(self.local_processed_path),
            "log_level": self.log_level,
            "max_concurrency": self.max_concurrency,
            "retry_attempts": self.retry_attempts,
            "scene_cache_enabled": self.scene_cache_enabled,
        }


def load_config(env_file: Path | None = None) -> Config:
    """Load configuration from environment variables.

    Args:
        env_file: Path to .env file (optional)

    Returns:
        Config instance
    """
    if env_file:
        load_dotenv(env_file)
    else:
        load_dotenv()

    return Config(
        aws_region=os.getenv("AWS_REGION", "us-east-1"),
        aws_profile=os.getenv("AWS_PROFILE"),
        s3_bucket=os.getenv("S3_BUCKET"),
        s3_raw_prefix=os.getenv("S3_RAW_PREFIX", "raw_files/"),
        s3_processed_prefix=os.getenv("S3_PROCESSED_PREFIX", "processed_files/"),
        bedrock_model_id=os.getenv(
            "BEDROCK_MODEL_ID", "anthropic.claude-3-sonnet-20240229-v1:0"
        ),
        bedrock_max_tokens=int(os.getenv("BEDROCK_MAX_TOKENS", "4096")),
        local_mode=os.getenv("LOCAL_MODE", "true").lower() == "true",
        local_raw_path=Path(os.getenv("LOCAL_RAW_PATH", "data")),
        local_processed_path=Path(os.getenv("LOCAL_PROCESSED_PATH", "processed_files")),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        max_concurrency=int(os.getenv("MAX_CONCURRENCY", "5")),
        retry_attempts=int(os.getenv("RETRY_ATTEMPTS", "3")),
        scene_cache_enabled=os.getenv("SCENE_CACHE_ENABLED", "true").lower() == "true",
    )
