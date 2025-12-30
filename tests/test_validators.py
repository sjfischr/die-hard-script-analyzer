"""Tests for schema validators module."""

import pytest

from diehard_pipeline.validators import (
    SchemaValidator,
    ValidationError,
    is_valid_scene_record,
    is_valid_script_index,
    is_valid_summary,
    validate_scene_record,
    validate_script_index,
    validate_summary,
)


class TestValidateSummary:
    """Tests for summary.schema.json validation."""

    @pytest.fixture
    def valid_summary(self):
        """Return a valid summary structure."""
        return {
            "scene_id": "S0001",
            "heading": "INT. NAKATOMI PLAZA - LOBBY - NIGHT",
            "plot_summary": {
                "logline": "John arrives at Nakatomi Plaza for Holly's party.",
                "beats": ["John enters lobby", "Guard checks him in"],
                "characters_present": ["John McClane", "Guard"],
                "state_change": {
                    "goal_before": "Get to Holly's party",
                    "goal_after": "Find Holly",
                    "stakes_change": "Established setting",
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
                "confidence": 0.95,
                "categories": {},
                "estimated_impact": {
                    "areas_affected": [],
                    "immediate_hazards": [],
                    "follow_on_risks": [],
                },
                "evidence": [],
            },
            "traceability": {
                "source": "die-hard-script.txt",
                "char_range": [0, 1500],
                "scene_hash": "abc123def456",
            },
        }

    def test_valid_summary_passes(self, valid_summary):
        """Test that a valid summary passes validation."""
        errors = validate_summary(valid_summary)
        assert errors == []
        assert is_valid_summary(valid_summary) is True

    def test_missing_required_field_fails(self, valid_summary):
        """Test that missing required field fails validation."""
        del valid_summary["scene_id"]
        errors = validate_summary(valid_summary)
        assert len(errors) > 0
        assert any("scene_id" in e for e in errors)

    def test_invalid_scene_id_format_fails(self, valid_summary):
        """Test that invalid scene_id format fails validation."""
        valid_summary["scene_id"] = "SCENE001"  # Wrong format
        errors = validate_summary(valid_summary)
        assert len(errors) > 0
        assert any("scene_id" in e for e in errors)

    def test_valid_scene_id_formats(self, valid_summary):
        """Test valid scene_id patterns."""
        for sid in ["S0001", "S0042", "S0100", "S9999"]:
            valid_summary["scene_id"] = sid
            assert is_valid_summary(valid_summary) is True

    def test_invalid_damage_level_fails(self, valid_summary):
        """Test that invalid damage level enum fails validation."""
        valid_summary["structural_damage"]["overall_level"] = "extreme"  # Invalid
        errors = validate_summary(valid_summary)
        assert len(errors) > 0

    def test_valid_damage_levels(self, valid_summary):
        """Test all valid damage level enum values."""
        for level in ["none", "low", "moderate", "high", "severe"]:
            valid_summary["structural_damage"]["overall_level"] = level
            assert is_valid_summary(valid_summary) is True

    def test_invalid_vision_priority_fails(self, valid_summary):
        """Test that invalid vision priority fails validation."""
        valid_summary["vision"]["priority"] = "critical"  # Invalid
        errors = validate_summary(valid_summary)
        assert len(errors) > 0

    def test_valid_vision_priorities(self, valid_summary):
        """Test all valid vision priority enum values."""
        for priority in ["low", "medium", "high"]:
            valid_summary["vision"]["priority"] = priority
            assert is_valid_summary(valid_summary) is True

    def test_confidence_must_be_0_to_1(self, valid_summary):
        """Test that confidence must be between 0 and 1."""
        # Valid values
        for val in [0, 0.5, 1, 0.0, 1.0]:
            valid_summary["structural_damage"]["confidence"] = val
            assert is_valid_summary(valid_summary) is True

        # Invalid: above 1
        valid_summary["structural_damage"]["confidence"] = 1.5
        assert is_valid_summary(valid_summary) is False

        # Invalid: below 0
        valid_summary["structural_damage"]["confidence"] = -0.1
        assert is_valid_summary(valid_summary) is False

    def test_char_range_must_be_two_integers(self, valid_summary):
        """Test that char_range must be exactly 2 integers."""
        # Valid
        valid_summary["traceability"]["char_range"] = [0, 100]
        assert is_valid_summary(valid_summary) is True

        # Invalid: only one element
        valid_summary["traceability"]["char_range"] = [0]
        assert is_valid_summary(valid_summary) is False

        # Invalid: three elements
        valid_summary["traceability"]["char_range"] = [0, 50, 100]
        assert is_valid_summary(valid_summary) is False

        # Invalid: negative value
        valid_summary["traceability"]["char_range"] = [-1, 100]
        assert is_valid_summary(valid_summary) is False


class TestValidateScriptIndex:
    """Tests for script_index.schema.json validation."""

    @pytest.fixture
    def valid_index(self):
        """Return a valid script index structure."""
        return {
            "script_name": "die-hard-script",
            "source": "data/die-hard-script.txt",
            "generated_at": "2024-01-15T10:30:00Z",
            "scene_count": 2,
            "scenes": [
                {
                    "scene_id": "S0001",
                    "heading": "INT. LOBBY - NIGHT",
                    "scene_hash": "abc123",
                    "char_range": [0, 1000],
                    "paths": {
                        "scene_md": "scenes/S0001/scene.md",
                        "summary_json": "scenes/S0001/summary.json",
                    },
                    "flags": {
                        "needs_vision": False,
                        "damage_level": "none",
                    },
                },
                {
                    "scene_id": "S0002",
                    "heading": "EXT. ROOFTOP - NIGHT",
                    "scene_hash": "def456",
                    "char_range": [1001, 2000],
                    "paths": {
                        "scene_md": "scenes/S0002/scene.md",
                        "summary_json": "scenes/S0002/summary.json",
                    },
                    "flags": {
                        "needs_vision": True,
                        "damage_level": "high",
                    },
                },
            ],
            "stats": {
                "needs_vision_count": 1,
                "damage_levels": {"none": 1, "high": 1},
                "processed_count": 2,
                "unprocessed_count": 0,
            },
        }

    def test_valid_index_passes(self, valid_index):
        """Test that a valid script index passes validation."""
        errors = validate_script_index(valid_index)
        assert errors == []
        assert is_valid_script_index(valid_index) is True

    def test_missing_required_field_fails(self, valid_index):
        """Test that missing required field fails validation."""
        del valid_index["script_name"]
        errors = validate_script_index(valid_index)
        assert len(errors) > 0

    def test_invalid_scene_id_in_scenes_fails(self, valid_index):
        """Test that invalid scene_id in scenes array fails."""
        valid_index["scenes"][0]["scene_id"] = "BAD_ID"
        errors = validate_script_index(valid_index)
        assert len(errors) > 0

    def test_char_range_must_be_two_integers(self, valid_index):
        """Test char_range constraint in scenes."""
        # Invalid: only one element
        valid_index["scenes"][0]["char_range"] = [0]
        assert is_valid_script_index(valid_index) is False

    def test_damage_level_enum_in_flags(self, valid_index):
        """Test damage_level enum values in scene flags."""
        for level in ["none", "low", "moderate", "high", "severe", None]:
            valid_index["scenes"][0]["flags"]["damage_level"] = level
            assert is_valid_script_index(valid_index) is True

        # Invalid enum value
        valid_index["scenes"][0]["flags"]["damage_level"] = "unknown"
        assert is_valid_script_index(valid_index) is False


class TestValidateSceneRecord:
    """Tests for scene record validation (scenes.jsonl entries)."""

    @pytest.fixture
    def valid_scene_record(self):
        """Return a valid scene record."""
        return {
            "scene_id": "S0001",
            "heading": "INT. LOBBY - NIGHT",
            "char_start": 0,
            "char_end": 1500,
            "scene_hash": "abc123def456",
            "raw_text": "INT. LOBBY - NIGHT\n\nJohn enters.",
        }

    def test_valid_record_passes(self, valid_scene_record):
        """Test that a valid scene record passes validation."""
        errors = validate_scene_record(valid_scene_record)
        assert errors == []
        assert is_valid_scene_record(valid_scene_record) is True

    def test_missing_required_fields(self, valid_scene_record):
        """Test that missing required fields fail validation."""
        for field in ["scene_id", "heading", "char_start", "char_end", "scene_hash", "raw_text"]:
            record = valid_scene_record.copy()
            del record[field]
            errors = validate_scene_record(record)
            assert len(errors) > 0
            assert any(field in e for e in errors)

    def test_invalid_scene_id_format(self, valid_scene_record):
        """Test that invalid scene_id format fails."""
        valid_scene_record["scene_id"] = "INVALID"
        errors = validate_scene_record(valid_scene_record)
        assert len(errors) > 0
        assert any("scene_id" in e for e in errors)

    def test_char_positions_must_be_integers(self, valid_scene_record):
        """Test that char_start and char_end must be integers."""
        valid_scene_record["char_start"] = "0"
        errors = validate_scene_record(valid_scene_record)
        assert len(errors) > 0

        valid_scene_record["char_start"] = 0
        valid_scene_record["char_end"] = "1500"
        errors = validate_scene_record(valid_scene_record)
        assert len(errors) > 0

    def test_char_start_must_be_less_than_char_end(self, valid_scene_record):
        """Test that char_start must be <= char_end."""
        valid_scene_record["char_start"] = 1000
        valid_scene_record["char_end"] = 500
        errors = validate_scene_record(valid_scene_record)
        assert len(errors) > 0


class TestSchemaValidator:
    """Tests for SchemaValidator class."""

    def test_loads_summary_schema(self):
        """Test that summary schema can be loaded."""
        validator = SchemaValidator()
        # This should not raise
        validator._load_schema("summary")

    def test_loads_script_index_schema(self):
        """Test that script_index schema can be loaded."""
        validator = SchemaValidator()
        validator._load_schema("script_index")

    def test_missing_schema_raises_error(self):
        """Test that missing schema raises FileNotFoundError."""
        validator = SchemaValidator()
        with pytest.raises(FileNotFoundError):
            validator._load_schema("nonexistent_schema")

    def test_validate_or_raise_with_valid_data(self):
        """Test validate_or_raise with valid data."""
        validator = SchemaValidator()
        valid_data = {
            "scene_id": "S0001",
            "heading": "INT. TEST",
            "plot_summary": {
                "logline": "Test",
                "beats": [],
                "characters_present": [],
                "state_change": {"goal_before": "", "goal_after": "", "stakes_change": ""},
            },
            "vision": {"needs_vision": False, "priority": "low", "why": [], "look_for": []},
            "structural_damage": {
                "overall_level": "none",
                "confidence": 0.5,
                "categories": {},
                "estimated_impact": {
                    "areas_affected": [],
                    "immediate_hazards": [],
                    "follow_on_risks": [],
                },
                "evidence": [],
            },
            "traceability": {"source": "test.txt", "char_range": [0, 100], "scene_hash": "abc"},
        }
        # Should not raise
        validator.validate_or_raise(valid_data, "summary")

    def test_validate_or_raise_with_invalid_data(self):
        """Test validate_or_raise raises ValidationError for invalid data."""
        validator = SchemaValidator()
        invalid_data = {"scene_id": "INVALID"}

        with pytest.raises(ValidationError) as exc_info:
            validator.validate_or_raise(invalid_data, "summary")

        assert len(exc_info.value.errors) > 0
