"""Tests for the scene summary agent and summarization module."""

import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from diehard_pipeline.config import DEFAULT_MODEL_TIER, get_model_config
from diehard_pipeline.summarize import (
    IdempotencyResult,
    ProcessingResult,
    SceneStatus,
    check_idempotency,
    get_summary_path,
    process_scene,
    read_scenes_jsonl,
    write_summary,
)
from diehard_pipeline.validators import ValidationError

# Import the agent module to test internal functions
from diehard_pipeline.agents import scene_summary_agent as agent_module


class TestExtractJson:
    """Tests for JSON extraction from model output."""

    def test_extracts_clean_json(self):
        """Test extraction of clean JSON."""
        output = '{"scene_id": "S0001", "heading": "TEST"}'
        result = agent_module._extract_json(output)
        assert result == {"scene_id": "S0001", "heading": "TEST"}

    def test_extracts_json_from_markdown_code_block(self):
        """Test extraction of JSON from markdown code block."""
        output = """```json
{"scene_id": "S0001", "heading": "TEST"}
```"""
        result = agent_module._extract_json(output)
        assert result == {"scene_id": "S0001", "heading": "TEST"}

    def test_extracts_json_from_plain_code_block(self):
        """Test extraction of JSON from plain code block."""
        output = """```
{"scene_id": "S0001", "heading": "TEST"}
```"""
        result = agent_module._extract_json(output)
        assert result == {"scene_id": "S0001", "heading": "TEST"}

    def test_extracts_json_with_surrounding_text(self):
        """Test extraction of JSON with surrounding text."""
        output = """Here is the analysis:
{"scene_id": "S0001", "heading": "TEST"}
Let me know if you need more."""
        result = agent_module._extract_json(output)
        assert result == {"scene_id": "S0001", "heading": "TEST"}

    def test_handles_nested_json(self):
        """Test extraction of nested JSON objects."""
        output = '{"scene_id": "S0001", "data": {"nested": true, "list": [1, 2, 3]}}'
        result = agent_module._extract_json(output)
        assert result["data"]["nested"] is True
        assert result["data"]["list"] == [1, 2, 3]

    def test_raises_on_invalid_json(self):
        """Test that invalid JSON raises ValueError."""
        output = "This is not JSON at all"
        with pytest.raises(ValueError, match="Could not extract valid JSON"):
            agent_module._extract_json(output)

    def test_raises_on_malformed_json(self):
        """Test that malformed JSON raises ValueError."""
        output = '{"scene_id": "S0001", "missing_quote: value}'
        with pytest.raises(ValueError, match="Could not extract valid JSON"):
            agent_module._extract_json(output)


class TestTruncateText:
    """Tests for text truncation utility."""

    def test_short_text_unchanged(self):
        """Test that short text is not truncated."""
        text = "Short text"
        result = agent_module._truncate_text(text, max_chars=100)
        assert result == text

    def test_long_text_truncated(self):
        """Test that long text is truncated with marker."""
        text = "A" * 3000
        result = agent_module._truncate_text(text, max_chars=500)
        assert len(result) < len(text)
        assert "truncated" in result.lower()

    def test_preserves_start_and_end(self):
        """Test that truncation preserves start and end."""
        text = "START" + "X" * 3000 + "END"
        result = agent_module._truncate_text(text, max_chars=500)
        assert "START" in result
        assert "END" in result


class TestReadScenesJsonl:
    """Tests for reading scenes.jsonl files."""

    def test_reads_valid_jsonl(self):
        """Test reading a valid JSONL file."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
            f.write('{"scene_id": "S0001", "heading": "Scene 1"}\n')
            f.write('{"scene_id": "S0002", "heading": "Scene 2"}\n')
            f.write('{"scene_id": "S0003", "heading": "Scene 3"}\n')
            f.flush()

            scenes = read_scenes_jsonl(Path(f.name))
            assert len(scenes) == 3
            assert scenes[0]["scene_id"] == "S0001"
            assert scenes[2]["scene_id"] == "S0003"

    def test_handles_blank_lines(self):
        """Test that blank lines are ignored."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
            f.write('{"scene_id": "S0001"}\n')
            f.write("\n")
            f.write('{"scene_id": "S0002"}\n')
            f.write("   \n")
            f.flush()

            scenes = read_scenes_jsonl(Path(f.name))
            assert len(scenes) == 2

    def test_raises_on_missing_file(self):
        """Test that missing file raises FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            read_scenes_jsonl(Path("/nonexistent/path/scenes.jsonl"))

    def test_raises_on_invalid_json(self):
        """Test that invalid JSON raises JSONDecodeError."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
            f.write('{"scene_id": "S0001"}\n')
            f.write("not valid json\n")
            f.flush()

            with pytest.raises(json.JSONDecodeError):
                read_scenes_jsonl(Path(f.name))


class TestGetSummaryPath:
    """Tests for summary path generation."""

    def test_generates_correct_path(self):
        """Test that correct path is generated."""
        out_dir = Path("/output/die-hard-script")
        result = get_summary_path(out_dir, "S0042")
        expected = Path("/output/die-hard-script/scenes/S0042/summary.json")
        assert result == expected

    def test_works_with_various_scene_ids(self):
        """Test with various scene ID formats."""
        out_dir = Path("/out")
        for scene_id in ["S0001", "S0100", "S9999"]:
            result = get_summary_path(out_dir, scene_id)
            assert scene_id in str(result)
            assert result.name == "summary.json"


class TestCheckIdempotency:
    """Tests for robust idempotency checking with schema validation."""

    @pytest.fixture
    def valid_summary(self):
        """Return a valid summary for testing."""
        return {
            "scene_id": "S0001",
            "heading": "INT. TEST - NIGHT",
            "plot_summary": {
                "logline": "A test scene.",
                "beats": ["Beat 1"],
                "characters_present": ["Character 1"],
                "state_change": {
                    "goal_before": "Before",
                    "goal_after": "After",
                    "stakes_change": "Changed",
                },
            },
            "vision": {
                "needs_vision": False,
                "priority": "low",
                "why": [],
                "look_for": [],
            },
            "structural_damage": {
                "overall_level": "none",
                "confidence": 0.9,
                "categories": {},
                "estimated_impact": {
                    "areas_affected": [],
                    "immediate_hazards": [],
                    "follow_on_risks": [],
                },
                "evidence": [],
            },
            "traceability": {
                "source": "test.txt",
                "char_range": [0, 100],
                "scene_hash": "abc123def456",
            },
        }

    def test_returns_regenerate_for_missing_file(self):
        """Test that missing file returns should_skip=False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "summary.json"
            result = check_idempotency(path, "abc123")
            
            assert result.should_skip is False
            assert "No existing" in result.reason
            assert result.current_hash == "abc123"

    def test_returns_skip_for_valid_matching_hash(self, valid_summary):
        """Test that valid summary with matching hash returns should_skip=True."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "summary.json"
            path.write_text(json.dumps(valid_summary))

            result = check_idempotency(path, "abc123def456")
            
            assert result.should_skip is True
            assert "matching" in result.reason.lower()
            assert result.previous_hash == "abc123def456"
            assert result.current_hash == "abc123def456"

    def test_returns_regenerate_for_hash_mismatch(self, valid_summary):
        """Test that different hash returns should_skip=False (regenerate)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "summary.json"
            path.write_text(json.dumps(valid_summary))

            result = check_idempotency(path, "new_hash_value")
            
            assert result.should_skip is False
            assert "hash" in result.reason.lower() and "mismatch" in result.reason.lower()
            assert result.previous_hash == "abc123def456"
            assert result.current_hash == "new_hash_value"

    def test_returns_regenerate_for_invalid_json(self):
        """Test that invalid JSON in existing file returns should_skip=False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "summary.json"
            path.write_text("not valid json {{{")

            result = check_idempotency(path, "abc123")
            
            assert result.should_skip is False
            assert "Invalid JSON" in result.reason
            assert result.current_hash == "abc123"

    def test_returns_regenerate_for_schema_validation_failure(self):
        """Test that schema-invalid summary returns should_skip=False (regenerate)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "summary.json"
            # Write valid JSON but schema-invalid data
            invalid_schema = {
                "scene_id": "INVALID-FORMAT",  # Wrong format
                "traceability": {"scene_hash": "abc123"},
            }
            path.write_text(json.dumps(invalid_schema))

            result = check_idempotency(path, "abc123")
            
            assert result.should_skip is False
            assert "schema" in result.reason.lower()
            assert result.validation_errors is not None
            assert len(result.validation_errors) > 0

    def test_returns_regenerate_for_missing_required_fields(self):
        """Test that summary missing required fields returns should_skip=False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "summary.json"
            # Valid JSON but missing most required fields
            incomplete = {
                "scene_id": "S0001",
                "traceability": {"scene_hash": "abc123", "source": "x", "char_range": [0, 1]},
            }
            path.write_text(json.dumps(incomplete))

            result = check_idempotency(path, "abc123")
            
            assert result.should_skip is False
            assert result.validation_errors is not None

    def test_idempotency_result_dataclass(self):
        """Test IdempotencyResult dataclass creation."""
        result = IdempotencyResult(
            should_skip=True,
            reason="Test reason",
            previous_hash="old",
            current_hash="new",
            validation_errors=["error1"],
        )
        assert result.should_skip is True
        assert result.reason == "Test reason"
        assert result.previous_hash == "old"
        assert result.current_hash == "new"
        assert result.validation_errors == ["error1"]


class TestWriteSummary:
    """Tests for writing validated summaries."""

    @pytest.fixture
    def valid_summary(self):
        """Return a valid summary for testing."""
        return {
            "scene_id": "S0001",
            "heading": "INT. TEST - NIGHT",
            "plot_summary": {
                "logline": "A test scene.",
                "beats": ["Beat 1"],
                "characters_present": ["Character 1"],
                "state_change": {
                    "goal_before": "Before",
                    "goal_after": "After",
                    "stakes_change": "Changed",
                },
            },
            "vision": {
                "needs_vision": False,
                "priority": "low",
                "why": [],
                "look_for": [],
            },
            "structural_damage": {
                "overall_level": "none",
                "confidence": 0.9,
                "categories": {},
                "estimated_impact": {
                    "areas_affected": [],
                    "immediate_hazards": [],
                    "follow_on_risks": [],
                },
                "evidence": [],
            },
            "traceability": {
                "source": "test.txt",
                "char_range": [0, 100],
                "scene_hash": "abc123",
            },
        }

    def test_writes_valid_summary(self, valid_summary):
        """Test that valid summary is written."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "scenes" / "S0001" / "summary.json"
            write_summary(path, valid_summary)

            assert path.exists()
            loaded = json.loads(path.read_text())
            assert loaded["scene_id"] == "S0001"

    def test_creates_directories(self, valid_summary):
        """Test that parent directories are created."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "deep" / "nested" / "path" / "summary.json"
            write_summary(path, valid_summary)
            assert path.exists()

    def test_raises_on_invalid_summary(self):
        """Test that invalid summary raises ValidationError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "summary.json"
            invalid = {"scene_id": "INVALID"}  # Missing required fields

            with pytest.raises(ValidationError):
                write_summary(path, invalid)


class TestModelConfig:
    """Tests for model configuration."""

    def test_get_valid_tiers(self):
        """Test getting valid model tiers."""
        for tier in ["haiku", "sonnet", "opus"]:
            config = get_model_config(tier)
            assert config.model_id is not None
            assert config.inference_profile_arn is not None
            assert "anthropic" in config.model_id

    def test_invalid_tier_raises(self):
        """Test that invalid tier raises ValueError."""
        with pytest.raises(ValueError, match="Invalid model tier"):
            get_model_config("invalid_tier")

    def test_default_model_tier(self):
        """Test default model tier is sonnet."""
        assert DEFAULT_MODEL_TIER == "sonnet"


class TestSceneSummaryAgentInit:
    """Tests for SceneSummaryAgent initialization (without Bedrock calls)."""

    def test_creates_agent_with_verbose(self):
        """Test agent creation with verbose flag."""
        agent = agent_module.SceneSummaryAgent(verbose=True)
        assert agent.verbose is True

    def test_creates_agent_without_verbose(self):
        """Test agent creation without verbose flag."""
        agent = agent_module.SceneSummaryAgent(verbose=False)
        assert agent.verbose is False

    def test_build_user_prompt(self):
        """Test user prompt generation."""
        agent = agent_module.SceneSummaryAgent()
        scene = {
            "scene_id": "S0001",
            "heading": "INT. TEST - NIGHT",
            "raw_text": "Test scene content.",
            "source": "test.txt",
            "char_start": 0,
            "char_end": 100,
            "scene_hash": "abc123",
        }
        prompt = agent._build_user_prompt(scene)

        assert "S0001" in prompt
        assert "INT. TEST - NIGHT" in prompt
        assert "Test scene content." in prompt
        assert "test.txt" in prompt
        assert "abc123" in prompt

    def test_build_user_prompt_handles_alternate_key_names(self):
        """Test prompt handles start_char/end_char keys."""
        agent = agent_module.SceneSummaryAgent()
        scene = {
            "scene_id": "S0001",
            "heading": "TEST",
            "raw_text": "Content",
            "start_char": 500,
            "end_char": 600,
            "scene_hash": "xyz",
        }
        prompt = agent._build_user_prompt(scene)
        assert "[500, 600]" in prompt


class TestProcessingResult:
    """Tests for ProcessingResult dataclass."""

    def test_skip_result(self):
        """Test SKIP result creation."""
        result = ProcessingResult(
            scene_id="S0001",
            status=SceneStatus.SKIP,
            message="Already processed",
        )
        assert result.status == SceneStatus.SKIP
        assert result.error is None

    def test_fail_result(self):
        """Test FAIL result creation."""
        result = ProcessingResult(
            scene_id="S0001",
            status=SceneStatus.FAIL,
            message="Processing failed",
            error="Connection error",
        )
        assert result.status == SceneStatus.FAIL
        assert result.error == "Connection error"


class TestProcessSceneIdempotency:
    """Integration tests for process_scene idempotency behavior."""

    @pytest.fixture
    def valid_summary(self):
        """Return a valid summary for testing."""
        return {
            "scene_id": "S0001",
            "heading": "INT. TEST - NIGHT",
            "plot_summary": {
                "logline": "A test scene.",
                "beats": ["Beat 1"],
                "characters_present": ["Character 1"],
                "state_change": {
                    "goal_before": "Before",
                    "goal_after": "After",
                    "stakes_change": "Changed",
                },
            },
            "vision": {
                "needs_vision": False,
                "priority": "low",
                "why": [],
                "look_for": [],
            },
            "structural_damage": {
                "overall_level": "none",
                "confidence": 0.9,
                "categories": {},
                "estimated_impact": {
                    "areas_affected": [],
                    "immediate_hazards": [],
                    "follow_on_risks": [],
                },
                "evidence": [],
            },
            "traceability": {
                "source": "test.txt",
                "char_range": [0, 100],
                "scene_hash": "abc123def456",
            },
        }

    @pytest.fixture
    def scene_data(self):
        """Return scene data for testing."""
        return {
            "scene_id": "S0001",
            "heading": "INT. TEST - NIGHT",
            "raw_text": "Test scene content.",
            "char_start": 0,
            "char_end": 100,
            "scene_hash": "abc123def456",
        }

    def test_skips_when_unchanged(self, valid_summary, scene_data):
        """Test that scene is skipped when summary exists with matching hash."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            summary_path = out_dir / "scenes" / "S0001" / "summary.json"
            summary_path.parent.mkdir(parents=True)
            summary_path.write_text(json.dumps(valid_summary))

            # Create mock agent that should NOT be called
            mock_agent = MagicMock()

            result = process_scene(
                scene=scene_data,
                out_dir=out_dir,
                agent=mock_agent,
                verbose=False,
            )

            assert result.status == SceneStatus.SKIP
            assert "matching" in result.message.lower() or "valid" in result.message.lower()
            mock_agent.summarize.assert_not_called()

    def test_regenerates_when_text_changes(self, valid_summary, scene_data):
        """Test that scene is regenerated when scene_hash differs."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            summary_path = out_dir / "scenes" / "S0001" / "summary.json"
            summary_path.parent.mkdir(parents=True)
            summary_path.write_text(json.dumps(valid_summary))

            # Change the scene hash to simulate text change
            scene_data["scene_hash"] = "new_hash_different"

            # Create mock agent that returns a valid summary
            new_summary = valid_summary.copy()
            new_summary["traceability"] = {
                **new_summary["traceability"],
                "scene_hash": "new_hash_different",
            }
            mock_agent = MagicMock()
            mock_agent.summarize.return_value = new_summary

            result = process_scene(
                scene=scene_data,
                out_dir=out_dir,
                agent=mock_agent,
                verbose=False,
            )

            assert result.status == SceneStatus.WRITE
            mock_agent.summarize.assert_called_once()

    def test_regenerates_on_schema_corruption(self, scene_data):
        """Test that scene is regenerated when existing summary fails schema validation."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            summary_path = out_dir / "scenes" / "S0001" / "summary.json"
            summary_path.parent.mkdir(parents=True)
            
            # Write schema-invalid summary (valid JSON but missing required fields)
            invalid_summary = {
                "scene_id": "S0001",
                "traceability": {
                    "scene_hash": "abc123def456",
                    "source": "test.txt",
                    "char_range": [0, 100],
                },
            }
            summary_path.write_text(json.dumps(invalid_summary))

            # Create valid summary for mock agent to return
            valid_return = {
                "scene_id": "S0001",
                "heading": "INT. TEST - NIGHT",
                "plot_summary": {
                    "logline": "A test scene.",
                    "beats": ["Beat 1"],
                    "characters_present": ["Character 1"],
                    "state_change": {
                        "goal_before": "Before",
                        "goal_after": "After",
                        "stakes_change": "Changed",
                    },
                },
                "vision": {
                    "needs_vision": False,
                    "priority": "low",
                    "why": [],
                    "look_for": [],
                },
                "structural_damage": {
                    "overall_level": "none",
                    "confidence": 0.9,
                    "categories": {},
                    "estimated_impact": {
                        "areas_affected": [],
                        "immediate_hazards": [],
                        "follow_on_risks": [],
                    },
                    "evidence": [],
                },
                "traceability": {
                    "source": "test.txt",
                    "char_range": [0, 100],
                    "scene_hash": "abc123def456",
                },
            }
            mock_agent = MagicMock()
            mock_agent.summarize.return_value = valid_return

            result = process_scene(
                scene=scene_data,
                out_dir=out_dir,
                agent=mock_agent,
                verbose=False,
            )

            # Should regenerate because schema validation failed
            assert result.status == SceneStatus.WRITE
            mock_agent.summarize.assert_called_once()

    def test_regenerates_on_json_corruption(self, scene_data):
        """Test that scene is regenerated when existing summary is not valid JSON."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            summary_path = out_dir / "scenes" / "S0001" / "summary.json"
            summary_path.parent.mkdir(parents=True)
            
            # Write corrupted JSON
            summary_path.write_text("{ invalid json content }")

            valid_return = {
                "scene_id": "S0001",
                "heading": "INT. TEST - NIGHT",
                "plot_summary": {
                    "logline": "A test scene.",
                    "beats": ["Beat 1"],
                    "characters_present": ["Character 1"],
                    "state_change": {
                        "goal_before": "Before",
                        "goal_after": "After",
                        "stakes_change": "Changed",
                    },
                },
                "vision": {
                    "needs_vision": False,
                    "priority": "low",
                    "why": [],
                    "look_for": [],
                },
                "structural_damage": {
                    "overall_level": "none",
                    "confidence": 0.9,
                    "categories": {},
                    "estimated_impact": {
                        "areas_affected": [],
                        "immediate_hazards": [],
                        "follow_on_risks": [],
                    },
                    "evidence": [],
                },
                "traceability": {
                    "source": "test.txt",
                    "char_range": [0, 100],
                    "scene_hash": "abc123def456",
                },
            }
            mock_agent = MagicMock()
            mock_agent.summarize.return_value = valid_return

            result = process_scene(
                scene=scene_data,
                out_dir=out_dir,
                agent=mock_agent,
                verbose=False,
            )

            # Should regenerate because JSON parsing failed
            assert result.status == SceneStatus.WRITE
            mock_agent.summarize.assert_called_once()

    def test_force_flag_ignores_idempotency(self, valid_summary, scene_data):
        """Test that --force flag causes regeneration even with matching hash."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            summary_path = out_dir / "scenes" / "S0001" / "summary.json"
            summary_path.parent.mkdir(parents=True)
            summary_path.write_text(json.dumps(valid_summary))

            mock_agent = MagicMock()
            mock_agent.summarize.return_value = valid_summary

            result = process_scene(
                scene=scene_data,
                out_dir=out_dir,
                agent=mock_agent,
                force=True,  # Force regeneration
                verbose=False,
            )

            assert result.status == SceneStatus.WRITE
            mock_agent.summarize.assert_called_once()
