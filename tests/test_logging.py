"""Tests for the central logging utility."""

import json
from io import StringIO

import pytest

from diehard_pipeline.logging import (
    Action,
    BedrockCallGuard,
    LogEntry,
    PipelineLogger,
    Stage,
)


class TestLogEntry:
    """Tests for LogEntry dataclass."""

    def test_to_dict_minimal(self):
        """Test to_dict with minimal fields."""
        entry = LogEntry(
            timestamp="2025-01-01T00:00:00Z",
            stage="SPLIT",
            action="START",
        )
        result = entry.to_dict()
        assert result == {
            "timestamp": "2025-01-01T00:00:00Z",
            "stage": "SPLIT",
            "action": "START",
        }

    def test_to_dict_with_scene_id(self):
        """Test to_dict includes scene_id when provided."""
        entry = LogEntry(
            timestamp="2025-01-01T00:00:00Z",
            stage="SUMMARIZE",
            action="WRITE",
            scene_id="S0001",
        )
        result = entry.to_dict()
        assert result["scene_id"] == "S0001"

    def test_to_dict_with_model_info(self):
        """Test to_dict includes model info when provided."""
        entry = LogEntry(
            timestamp="2025-01-01T00:00:00Z",
            stage="SUMMARIZE",
            action="INVOKE",
            model_tier="sonnet",
            model_id="claude-sonnet-4",
            inference_profile_arn="arn:aws:bedrock:us-east-1:123:inference-profile/test",
        )
        result = entry.to_dict()
        assert result["model_tier"] == "sonnet"
        assert result["model_id"] == "claude-sonnet-4"
        assert "inference-profile" in result["inference_profile_arn"]

    def test_to_dict_with_tokens(self):
        """Test to_dict includes token counts and total when set."""
        entry = LogEntry(
            timestamp="2025-01-01T00:00:00Z",
            stage="SUMMARIZE",
            action="INVOKE",
            input_tokens=1000,
            output_tokens=500,
            total_tokens=1500,  # Must be explicitly set
        )
        result = entry.to_dict()
        assert result["input_tokens"] == 1000
        assert result["output_tokens"] == 500
        assert result["total_tokens"] == 1500

    def test_to_json(self):
        """Test to_json produces valid JSON."""
        entry = LogEntry(
            timestamp="2025-01-01T00:00:00Z",
            stage="SPLIT",
            action="COMPLETE",
            scene_id="S0001",
        )
        json_str = entry.to_json()
        parsed = json.loads(json_str)
        assert parsed["stage"] == "SPLIT"
        assert parsed["scene_id"] == "S0001"


class TestBedrockCallGuard:
    """Tests for BedrockCallGuard."""

    def test_unlimited_calls(self):
        """Test guard with no limit allows unlimited calls."""
        guard = BedrockCallGuard(max_calls=None)
        for _ in range(100):
            guard.check_and_increment()
        assert guard.call_count == 100
        assert guard.remaining_calls is None

    def test_limited_calls_within_limit(self):
        """Test guard with limit allows calls within limit."""
        guard = BedrockCallGuard(max_calls=5)
        for _ in range(5):
            guard.check_and_increment()
        assert guard.call_count == 5
        assert guard.remaining_calls == 0

    def test_limited_calls_exceeds_limit(self):
        """Test guard raises when limit exceeded."""
        guard = BedrockCallGuard(max_calls=3)
        guard.check_and_increment()
        guard.check_and_increment()
        guard.check_and_increment()
        
        with pytest.raises(RuntimeError) as exc_info:
            guard.check_and_increment()
        
        assert "limit exceeded" in str(exc_info.value).lower()
        assert "3/3" in str(exc_info.value)

    def test_remaining_calls(self):
        """Test remaining_calls decrements correctly."""
        guard = BedrockCallGuard(max_calls=5)
        assert guard.remaining_calls == 5
        guard.check_and_increment()
        assert guard.remaining_calls == 4
        guard.check_and_increment()
        assert guard.remaining_calls == 3

    def test_record_tokens(self):
        """Test token recording."""
        guard = BedrockCallGuard()
        guard.record_tokens(1000, 500)
        guard.record_tokens(2000, 800)
        
        assert guard.total_input_tokens == 3000
        assert guard.total_output_tokens == 1300

    def test_get_stats(self):
        """Test get_stats returns correct data."""
        guard = BedrockCallGuard(max_calls=10)
        guard.check_and_increment()
        guard.check_and_increment()
        guard.record_tokens(1000, 500)
        
        stats = guard.get_stats()
        assert stats["call_count"] == 2
        assert stats["max_calls"] == 10
        assert stats["remaining_calls"] == 8
        assert stats["total_input_tokens"] == 1000
        assert stats["total_output_tokens"] == 500
        assert stats["total_tokens"] == 1500


class TestPipelineLogger:
    """Tests for PipelineLogger."""

    def test_log_basic(self):
        """Test basic logging."""
        logger = PipelineLogger(verbose=False)
        entry = logger.log(Stage.SPLIT, Action.START)
        
        assert entry.stage == "SPLIT"
        assert entry.action == "START"
        assert entry.timestamp is not None

    def test_log_with_scene_id(self):
        """Test logging with scene_id."""
        logger = PipelineLogger(verbose=False)
        entry = logger.log(Stage.SUMMARIZE, Action.WRITE, scene_id="S0001")
        
        assert entry.scene_id == "S0001"

    def test_log_verbose_includes_model_info(self):
        """Test verbose mode includes model details."""
        logger = PipelineLogger(verbose=True)
        entry = logger.log(
            Stage.SUMMARIZE,
            Action.INVOKE,
            scene_id="S0001",
            model_tier="sonnet",
            model_id="claude-sonnet-4",
            input_tokens=1000,
            output_tokens=500,
        )
        
        assert entry.model_id == "claude-sonnet-4"
        assert entry.input_tokens == 1000
        assert entry.output_tokens == 500

    def test_log_non_verbose_excludes_model_info(self):
        """Test non-verbose mode excludes model details."""
        logger = PipelineLogger(verbose=False)
        entry = logger.log(
            Stage.SUMMARIZE,
            Action.INVOKE,
            scene_id="S0001",
            model_tier="sonnet",
            model_id="claude-sonnet-4",
            input_tokens=1000,
            output_tokens=500,
        )
        
        assert entry.model_id is None
        assert entry.input_tokens is None
        assert entry.output_tokens is None
        # model_tier is still included
        assert entry.model_tier == "sonnet"

    def test_log_skip(self):
        """Test log_skip helper."""
        logger = PipelineLogger()
        entry = logger.log_skip(Stage.SUMMARIZE, scene_id="S0001", reason="Already processed")
        
        assert entry.action == "SKIP"
        assert entry.scene_id == "S0001"
        assert "Already processed" in (entry.message or "")

    def test_log_write(self):
        """Test log_write helper."""
        logger = PipelineLogger()
        entry = logger.log_write(Stage.FORMAT, scene_id="S0001", artifact="scene.md")
        
        assert entry.action == "WRITE"
        assert "scene.md" in (entry.message or "")

    def test_log_invoke(self):
        """Test log_invoke helper."""
        logger = PipelineLogger(verbose=True)
        entry = logger.log_invoke(
            scene_id="S0001",
            model_tier="sonnet",
            model_id="claude-sonnet-4",
            input_tokens=1000,
            output_tokens=500,
        )
        
        assert entry.action == "INVOKE"
        assert entry.stage == "SUMMARIZE"
        assert entry.model_tier == "sonnet"

    def test_log_fail(self):
        """Test log_fail helper."""
        logger = PipelineLogger()
        entry = logger.log_fail(Stage.SUMMARIZE, scene_id="S0001", error="Connection timeout")
        
        assert entry.action == "FAIL"
        assert entry.error == "Connection timeout"

    def test_log_retry(self):
        """Test log_retry helper."""
        logger = PipelineLogger()
        entry = logger.log_retry(Stage.SUMMARIZE, scene_id="S0001", attempt=2, max_attempts=3)
        
        assert entry.action == "RETRY"
        assert "2" in (entry.message or "")
        assert "3" in (entry.message or "")

    def test_json_output(self):
        """Test JSON output mode."""
        output = StringIO()
        logger = PipelineLogger(json_output=True, output=output)
        
        logger.log(Stage.SPLIT, Action.START)
        logger.log(Stage.SPLIT, Action.COMPLETE)
        
        output.seek(0)
        lines = output.readlines()
        assert len(lines) == 2
        
        entry1 = json.loads(lines[0])
        assert entry1["stage"] == "SPLIT"
        assert entry1["action"] == "START"

    def test_get_entries(self):
        """Test get_entries returns all logged entries."""
        logger = PipelineLogger()
        logger.log(Stage.SPLIT, Action.START)
        logger.log(Stage.SPLIT, Action.COMPLETE)
        logger.log(Stage.FORMAT, Action.START)
        
        entries = logger.get_entries()
        assert len(entries) == 3
        assert entries[0].stage == "SPLIT"
        assert entries[2].stage == "FORMAT"

    def test_get_summary(self):
        """Test get_summary returns correct statistics."""
        logger = PipelineLogger()
        logger.log(Stage.SPLIT, Action.START)
        logger.log(Stage.SPLIT, Action.COMPLETE)
        logger.log(Stage.FORMAT, Action.START)
        logger.log(Stage.FORMAT, Action.WRITE, scene_id="S0001")
        logger.log(Stage.FORMAT, Action.WRITE, scene_id="S0002")
        logger.log_fail(Stage.SUMMARIZE, scene_id="S0003", error="Test error")
        
        summary = logger.get_summary()
        
        assert summary["total_entries"] == 6
        assert summary["by_action"]["START"] == 2
        assert summary["by_action"]["WRITE"] == 2
        assert summary["by_action"]["COMPLETE"] == 1
        assert summary["by_action"]["FAIL"] == 1
        assert len(summary["errors"]) == 1
        assert summary["errors"][0]["error"] == "Test error"


class TestStageAndAction:
    """Tests for Stage and Action enums."""

    def test_stage_values(self):
        """Test Stage enum has expected values."""
        assert Stage.SPLIT.value == "SPLIT"
        assert Stage.FORMAT.value == "FORMAT"
        assert Stage.SUMMARIZE.value == "SUMMARIZE"
        assert Stage.ROLLUP.value == "ROLLUP"
        assert Stage.VISION.value == "VISION"
        assert Stage.PIPELINE.value == "PIPELINE"

    def test_action_values(self):
        """Test Action enum has expected values."""
        assert Action.SKIP.value == "SKIP"
        assert Action.WRITE.value == "WRITE"
        assert Action.RETRY.value == "RETRY"
        assert Action.FAIL.value == "FAIL"
        assert Action.START.value == "START"
        assert Action.COMPLETE.value == "COMPLETE"
        assert Action.INVOKE.value == "INVOKE"
