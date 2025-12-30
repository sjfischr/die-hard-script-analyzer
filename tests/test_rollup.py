"""Tests for the rollup module (deterministic script index builder)."""

import json
import tempfile
from pathlib import Path

import pytest

from diehard_pipeline.rollup import (
    DAMAGE_LEVELS,
    build_scene_entry,
    build_script_index,
    compute_stats,
    discover_scene_dirs,
    read_scenes_jsonl,
    read_summary,
    write_script_index,
)
from diehard_pipeline.validators import ValidationError


@pytest.fixture
def valid_summary():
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
            "needs_vision": True,
            "priority": "high",
            "why": ["Reason 1"],
            "look_for": [{"target": "target", "details": "details"}],
        },
        "structural_damage": {
            "overall_level": "moderate",
            "confidence": 0.75,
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
def scene_record():
    """Return a scene record for testing."""
    return {
        "scene_id": "S0001",
        "heading": "INT. TEST - NIGHT",
        "scene_hash": "abc123def456",
        "start_char": 0,
        "end_char": 100,
        "raw_text": "Test content",
    }


class TestReadSummary:
    """Tests for reading summary.json files."""

    def test_reads_valid_summary(self, valid_summary):
        """Test reading a valid summary file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "summary.json"
            path.write_text(json.dumps(valid_summary))

            result = read_summary(path)
            assert result is not None
            assert result["scene_id"] == "S0001"

    def test_returns_none_for_missing_file(self):
        """Test that missing file returns None."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "nonexistent.json"
            assert read_summary(path) is None

    def test_returns_none_for_invalid_json(self):
        """Test that invalid JSON returns None."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "summary.json"
            path.write_text("not valid json")
            assert read_summary(path) is None

    def test_returns_none_for_schema_invalid(self):
        """Test that schema-invalid summary returns None."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "summary.json"
            # Valid JSON but missing required fields
            path.write_text('{"scene_id": "S0001"}')
            assert read_summary(path) is None


class TestReadScenesJsonl:
    """Tests for reading scenes.jsonl."""

    def test_reads_valid_jsonl(self):
        """Test reading a valid JSONL file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "scenes.jsonl"
            path.write_text(
                '{"scene_id": "S0001", "heading": "Scene 1"}\n'
                '{"scene_id": "S0002", "heading": "Scene 2"}\n'
            )

            result = read_scenes_jsonl(path)
            assert len(result) == 2
            assert result["S0001"]["heading"] == "Scene 1"
            assert result["S0002"]["heading"] == "Scene 2"

    def test_returns_empty_for_missing_file(self):
        """Test that missing file returns empty dict."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "nonexistent.jsonl"
            assert read_scenes_jsonl(path) == {}

    def test_handles_blank_lines(self):
        """Test that blank lines are skipped."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "scenes.jsonl"
            path.write_text(
                '{"scene_id": "S0001"}\n'
                '\n'
                '{"scene_id": "S0002"}\n'
            )

            result = read_scenes_jsonl(path)
            assert len(result) == 2


class TestDiscoverSceneDirs:
    """Tests for scene directory discovery."""

    def test_discovers_scene_dirs(self):
        """Test discovering scene directories."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scenes_dir = Path(tmpdir) / "scenes"
            scenes_dir.mkdir()
            (scenes_dir / "S0001").mkdir()
            (scenes_dir / "S0002").mkdir()
            (scenes_dir / "S0003").mkdir()
            # Add a non-scene directory
            (scenes_dir / "other").mkdir()

            result = discover_scene_dirs(scenes_dir)
            assert len(result) == 3
            assert result[0].name == "S0001"
            assert result[1].name == "S0002"
            assert result[2].name == "S0003"

    def test_returns_sorted(self):
        """Test that results are sorted."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scenes_dir = Path(tmpdir) / "scenes"
            scenes_dir.mkdir()
            (scenes_dir / "S0010").mkdir()
            (scenes_dir / "S0001").mkdir()
            (scenes_dir / "S0005").mkdir()

            result = discover_scene_dirs(scenes_dir)
            names = [d.name for d in result]
            assert names == ["S0001", "S0005", "S0010"]

    def test_returns_empty_for_nonexistent(self):
        """Test that nonexistent directory returns empty list."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "nonexistent"
            assert discover_scene_dirs(path) == []


class TestBuildSceneEntry:
    """Tests for building scene entries."""

    def test_builds_from_summary(self, valid_summary):
        """Test building entry from summary."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scene_dir = Path(tmpdir)

            result = build_scene_entry("S0001", scene_dir, valid_summary, None)

            assert result["scene_id"] == "S0001"
            assert result["heading"] == "INT. TEST - NIGHT"
            assert result["scene_hash"] == "abc123def456"
            assert result["char_range"] == [0, 100]
            assert result["flags"]["needs_vision"] is True
            assert result["flags"]["damage_level"] == "moderate"

    def test_builds_from_scene_record(self, scene_record):
        """Test building entry from scene record when no summary."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scene_dir = Path(tmpdir)

            result = build_scene_entry("S0001", scene_dir, None, scene_record)

            assert result["scene_id"] == "S0001"
            assert result["heading"] == "INT. TEST - NIGHT"
            assert result["scene_hash"] == "abc123def456"
            assert result["char_range"] == [0, 100]
            assert result["flags"]["needs_vision"] is None
            assert result["flags"]["damage_level"] is None

    def test_builds_correct_paths(self, valid_summary):
        """Test that paths are built correctly."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scene_dir = Path(tmpdir)

            result = build_scene_entry("S0042", scene_dir, valid_summary, None)

            assert result["paths"]["scene_md"] == "scenes/S0042/scene.md"
            assert result["paths"]["summary_json"] == "scenes/S0042/summary.json"
            assert result["paths"]["vision_json"] == "scenes/S0042/vision.json"


class TestComputeStats:
    """Tests for computing aggregate statistics."""

    def test_counts_needs_vision(self):
        """Test counting needs_vision flags."""
        scenes = [
            {"flags": {"needs_vision": True, "damage_level": "none"}},
            {"flags": {"needs_vision": False, "damage_level": "none"}},
            {"flags": {"needs_vision": True, "damage_level": "none"}},
        ]

        stats = compute_stats(scenes)
        assert stats["needs_vision_count"] == 2

    def test_builds_damage_histogram(self):
        """Test building damage level histogram."""
        scenes = [
            {"flags": {"needs_vision": False, "damage_level": "none"}},
            {"flags": {"needs_vision": False, "damage_level": "low"}},
            {"flags": {"needs_vision": False, "damage_level": "low"}},
            {"flags": {"needs_vision": False, "damage_level": "moderate"}},
            {"flags": {"needs_vision": False, "damage_level": "high"}},
        ]

        stats = compute_stats(scenes)
        assert stats["damage_levels"]["none"] == 1
        assert stats["damage_levels"]["low"] == 2
        assert stats["damage_levels"]["moderate"] == 1
        assert stats["damage_levels"]["high"] == 1
        assert stats["damage_levels"]["severe"] == 0

    def test_counts_processed_unprocessed(self):
        """Test counting processed vs unprocessed."""
        scenes = [
            {"flags": {"needs_vision": False, "damage_level": "none"}},
            {"flags": {"needs_vision": False, "damage_level": "low"}},
            {"flags": {"needs_vision": None, "damage_level": None}},
            {"flags": {"needs_vision": None, "damage_level": None}},
        ]

        stats = compute_stats(scenes)
        assert stats["processed_count"] == 2
        assert stats["unprocessed_count"] == 2

    def test_all_damage_levels_present(self):
        """Test that all damage levels are in histogram."""
        scenes = []
        stats = compute_stats(scenes)

        for level in DAMAGE_LEVELS:
            assert level in stats["damage_levels"]


class TestBuildScriptIndex:
    """Integration tests for building the full script index."""

    def test_builds_complete_index(self, valid_summary, scene_record):
        """Test building a complete script index."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_root = Path(tmpdir)
            script_dir = out_root / "test-script"
            scenes_dir = script_dir / "scenes"
            scene_dir = scenes_dir / "S0001"
            scene_dir.mkdir(parents=True)

            # Write summary
            (scene_dir / "summary.json").write_text(json.dumps(valid_summary))

            # Write scenes.jsonl
            (script_dir / "scenes.jsonl").write_text(json.dumps(scene_record) + "\n")

            # Build index
            index = build_script_index("test-script", str(out_root))

            assert index["script_name"] == "test-script"
            assert index["scene_count"] == 1
            assert len(index["scenes"]) == 1
            assert index["scenes"][0]["scene_id"] == "S0001"
            assert index["scenes"][0]["flags"]["needs_vision"] is True
            assert index["scenes"][0]["flags"]["damage_level"] == "moderate"
            assert index["stats"]["needs_vision_count"] == 1
            assert index["stats"]["processed_count"] == 1

    def test_handles_unprocessed_scenes(self, scene_record):
        """Test handling scenes without summaries."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_root = Path(tmpdir)
            script_dir = out_root / "test-script"
            scenes_dir = script_dir / "scenes"
            scene_dir = scenes_dir / "S0001"
            scene_dir.mkdir(parents=True)

            # No summary.json file

            # Write scenes.jsonl
            (script_dir / "scenes.jsonl").write_text(json.dumps(scene_record) + "\n")

            # Build index
            index = build_script_index("test-script", str(out_root))

            assert index["scene_count"] == 1
            assert index["scenes"][0]["flags"]["needs_vision"] is None
            assert index["scenes"][0]["flags"]["damage_level"] is None
            assert index["stats"]["unprocessed_count"] == 1

    def test_handles_mixed_scenes(self, valid_summary, scene_record):
        """Test with mix of processed and unprocessed scenes."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_root = Path(tmpdir)
            script_dir = out_root / "test-script"
            scenes_dir = script_dir / "scenes"

            # Create two scene directories
            (scenes_dir / "S0001").mkdir(parents=True)
            (scenes_dir / "S0002").mkdir(parents=True)

            # Only write summary for S0001
            summary_s1 = valid_summary.copy()
            summary_s1["scene_id"] = "S0001"
            (scenes_dir / "S0001" / "summary.json").write_text(json.dumps(summary_s1))

            # Write scenes.jsonl
            record_s1 = {**scene_record, "scene_id": "S0001"}
            record_s2 = {**scene_record, "scene_id": "S0002"}
            (script_dir / "scenes.jsonl").write_text(
                json.dumps(record_s1) + "\n" + json.dumps(record_s2) + "\n"
            )

            # Build index
            index = build_script_index("test-script", str(out_root))

            assert index["scene_count"] == 2
            assert index["stats"]["processed_count"] == 1
            assert index["stats"]["unprocessed_count"] == 1


class TestWriteScriptIndex:
    """Tests for writing the script index."""

    def test_writes_valid_index(self, valid_summary, scene_record):
        """Test writing a valid script index."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_root = Path(tmpdir)
            script_dir = out_root / "test-script"
            scenes_dir = script_dir / "scenes"
            scene_dir = scenes_dir / "S0001"
            scene_dir.mkdir(parents=True)

            # Write summary
            (scene_dir / "summary.json").write_text(json.dumps(valid_summary))

            # Write scenes.jsonl
            (script_dir / "scenes.jsonl").write_text(json.dumps(scene_record) + "\n")

            # Write index
            index_path = write_script_index("test-script", str(out_root))

            assert index_path.exists()
            index = json.loads(index_path.read_text())
            assert index["script_name"] == "test-script"

    def test_creates_parent_directories(self, scene_record):
        """Test that parent directories are created."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_root = Path(tmpdir)
            script_dir = out_root / "test-script"
            scenes_dir = script_dir / "scenes"
            scene_dir = scenes_dir / "S0001"
            scene_dir.mkdir(parents=True)

            # Write scenes.jsonl
            (script_dir / "scenes.jsonl").write_text(json.dumps(scene_record) + "\n")

            # Write index (should create parent dirs if needed)
            index_path = write_script_index("test-script", str(out_root))
            assert index_path.exists()


class TestDamageLevelsConstant:
    """Tests for the DAMAGE_LEVELS constant."""

    def test_contains_expected_levels(self):
        """Test that all expected damage levels are present."""
        assert "none" in DAMAGE_LEVELS
        assert "low" in DAMAGE_LEVELS
        assert "moderate" in DAMAGE_LEVELS
        assert "high" in DAMAGE_LEVELS
        assert "severe" in DAMAGE_LEVELS

    def test_correct_order(self):
        """Test that levels are in severity order."""
        assert DAMAGE_LEVELS == ["none", "low", "moderate", "high", "severe"]
