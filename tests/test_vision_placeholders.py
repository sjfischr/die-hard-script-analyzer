"""Tests for the vision placeholders module."""

import json
import tempfile
from pathlib import Path

import pytest

from diehard_pipeline.vision_placeholders import (
    ASSET_EXTENSIONS,
    IMAGE_EXTENSIONS,
    VIDEO_EXTENSIONS,
    build_vision_json,
    discover_scene_dirs,
    get_summary_path,
    get_vision_dir,
    get_vision_json_path,
    read_summary_look_for,
    scan_for_manual_vision_assets,
    scan_scene_for_vision,
    scan_vision_assets,
    write_vision_json,
)


@pytest.fixture
def valid_summary():
    """Return a valid summary with look_for items."""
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
            "look_for": [
                {"target": "broken window", "details": "Check if glass is shattered"},
                {"target": "fire damage", "details": "Look for scorch marks"},
            ],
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


class TestPathHelpers:
    """Tests for path helper functions."""

    def test_get_vision_dir(self):
        """Test vision directory path generation."""
        result = get_vision_dir("output", "die-hard", "S0001")
        expected = Path("output/die-hard/scenes/S0001/vision")
        assert result == expected

    def test_get_vision_json_path(self):
        """Test vision.json path generation."""
        result = get_vision_json_path("output", "die-hard", "S0001")
        expected = Path("output/die-hard/scenes/S0001/vision.json")
        assert result == expected

    def test_get_summary_path(self):
        """Test summary.json path generation."""
        result = get_summary_path("output", "die-hard", "S0001")
        expected = Path("output/die-hard/scenes/S0001/summary.json")
        assert result == expected


class TestDiscoverSceneDirs:
    """Tests for scene directory discovery."""

    def test_discovers_scene_dirs(self):
        """Test discovering scene directories."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scenes_dir = Path(tmpdir) / "test-script" / "scenes"
            (scenes_dir / "S0001").mkdir(parents=True)
            (scenes_dir / "S0002").mkdir()
            (scenes_dir / "S0003").mkdir()

            result = discover_scene_dirs(tmpdir, "test-script")
            assert len(result) == 3
            assert result[0].name == "S0001"

    def test_ignores_non_scene_dirs(self):
        """Test that non-scene directories are ignored."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scenes_dir = Path(tmpdir) / "test-script" / "scenes"
            (scenes_dir / "S0001").mkdir(parents=True)
            (scenes_dir / "other").mkdir()
            (scenes_dir / "temp").mkdir()

            result = discover_scene_dirs(tmpdir, "test-script")
            assert len(result) == 1

    def test_returns_empty_for_nonexistent(self):
        """Test that nonexistent directory returns empty list."""
        with tempfile.TemporaryDirectory() as tmpdir:
            result = discover_scene_dirs(tmpdir, "nonexistent")
            assert result == []


class TestScanVisionAssets:
    """Tests for vision asset scanning."""

    def test_scans_video_files(self):
        """Test scanning for video files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            vision_dir = Path(tmpdir)
            (vision_dir / "clip.mp4").touch()
            (vision_dir / "scene.mov").touch()

            result = scan_vision_assets(vision_dir)
            assert len(result) == 2
            assert "vision/clip.mp4" in result
            assert "vision/scene.mov" in result

    def test_scans_image_files(self):
        """Test scanning for image files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            vision_dir = Path(tmpdir)
            (vision_dir / "frame_0001.jpg").touch()
            (vision_dir / "frame_0002.png").touch()

            result = scan_vision_assets(vision_dir)
            assert len(result) == 2
            assert "vision/frame_0001.jpg" in result
            assert "vision/frame_0002.png" in result

    def test_ignores_non_asset_files(self):
        """Test that non-asset files are ignored."""
        with tempfile.TemporaryDirectory() as tmpdir:
            vision_dir = Path(tmpdir)
            (vision_dir / "clip.mp4").touch()
            (vision_dir / "notes.txt").touch()
            (vision_dir / "data.json").touch()

            result = scan_vision_assets(vision_dir)
            assert len(result) == 1
            assert "vision/clip.mp4" in result

    def test_returns_sorted(self):
        """Test that results are sorted."""
        with tempfile.TemporaryDirectory() as tmpdir:
            vision_dir = Path(tmpdir)
            (vision_dir / "z_last.mp4").touch()
            (vision_dir / "a_first.mp4").touch()
            (vision_dir / "m_middle.mp4").touch()

            result = scan_vision_assets(vision_dir)
            assert result == ["vision/a_first.mp4", "vision/m_middle.mp4", "vision/z_last.mp4"]

    def test_returns_empty_for_nonexistent(self):
        """Test that nonexistent directory returns empty list."""
        result = scan_vision_assets(Path("/nonexistent/path"))
        assert result == []

    def test_returns_empty_for_no_assets(self):
        """Test that directory with no assets returns empty list."""
        with tempfile.TemporaryDirectory() as tmpdir:
            vision_dir = Path(tmpdir)
            (vision_dir / "readme.txt").touch()

            result = scan_vision_assets(vision_dir)
            assert result == []


class TestReadSummaryLookFor:
    """Tests for reading look_for from summary.json."""

    def test_reads_look_for(self, valid_summary):
        """Test reading look_for array."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "summary.json"
            path.write_text(json.dumps(valid_summary))

            result = read_summary_look_for(path)
            assert len(result) == 2
            assert result[0]["target"] == "broken window"
            assert result[1]["target"] == "fire damage"

    def test_returns_empty_for_missing_file(self):
        """Test that missing file returns empty list."""
        result = read_summary_look_for(Path("/nonexistent/summary.json"))
        assert result == []

    def test_returns_empty_for_invalid_json(self):
        """Test that invalid JSON returns empty list."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "summary.json"
            path.write_text("not valid json")

            result = read_summary_look_for(path)
            assert result == []

    def test_returns_empty_for_missing_vision(self):
        """Test that missing vision section returns empty list."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "summary.json"
            path.write_text('{"scene_id": "S0001"}')

            result = read_summary_look_for(path)
            assert result == []


class TestBuildVisionJson:
    """Tests for building vision.json structure."""

    def test_builds_complete_structure(self):
        """Test building complete vision.json."""
        assets = ["vision/clip.mp4", "vision/frame.jpg"]
        look_for = [{"target": "damage", "details": "check for damage"}]

        result = build_vision_json("S0001", assets, look_for)

        assert result["scene_id"] == "S0001"
        assert result["status"] == "ready_for_vision_model"
        assert result["assets_found"] == assets
        assert result["requested_questions"] == look_for
        assert "scanned_at" in result

    def test_handles_empty_look_for(self):
        """Test building with empty look_for."""
        result = build_vision_json("S0001", ["vision/clip.mp4"], [])

        assert result["requested_questions"] == []
        assert result["status"] == "ready_for_vision_model"


class TestWriteVisionJson:
    """Tests for writing vision.json."""

    def test_writes_to_file(self):
        """Test writing vision.json to disk."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "vision.json"
            data = {"scene_id": "S0001", "status": "ready_for_vision_model"}

            write_vision_json(path, data)

            assert path.exists()
            loaded = json.loads(path.read_text())
            assert loaded["scene_id"] == "S0001"

    def test_creates_parent_directories(self):
        """Test that parent directories are created."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "deep" / "nested" / "vision.json"
            data = {"scene_id": "S0001"}

            write_vision_json(path, data)

            assert path.exists()


class TestScanSceneForVision:
    """Tests for scanning a single scene."""

    def test_creates_vision_json_when_assets_found(self, valid_summary):
        """Test that vision.json is created when assets exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_root = tmpdir
            script_name = "test-script"
            scene_dir = Path(tmpdir) / script_name / "scenes" / "S0001"
            vision_dir = scene_dir / "vision"
            vision_dir.mkdir(parents=True)

            # Add assets
            (vision_dir / "clip.mp4").touch()
            (vision_dir / "frame.jpg").touch()

            # Add summary
            (scene_dir / "summary.json").write_text(json.dumps(valid_summary))

            result = scan_scene_for_vision("S0001", out_root, script_name)

            assert result is not None
            assert result["scene_id"] == "S0001"
            assert len(result["assets_found"]) == 2
            assert len(result["requested_questions"]) == 2

            # Check file was written
            vision_json = scene_dir / "vision.json"
            assert vision_json.exists()

    def test_returns_none_when_no_vision_dir(self):
        """Test that None is returned when no vision directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scene_dir = Path(tmpdir) / "test-script" / "scenes" / "S0001"
            scene_dir.mkdir(parents=True)

            result = scan_scene_for_vision("S0001", tmpdir, "test-script")
            assert result is None

    def test_returns_none_when_no_assets(self):
        """Test that None is returned when vision dir is empty."""
        with tempfile.TemporaryDirectory() as tmpdir:
            vision_dir = Path(tmpdir) / "test-script" / "scenes" / "S0001" / "vision"
            vision_dir.mkdir(parents=True)
            # Add non-asset file
            (vision_dir / "readme.txt").touch()

            result = scan_scene_for_vision("S0001", tmpdir, "test-script")
            assert result is None


class TestScanForManualVisionAssets:
    """Integration tests for full scan."""

    def test_scans_multiple_scenes(self, valid_summary):
        """Test scanning multiple scenes."""
        with tempfile.TemporaryDirectory() as tmpdir:
            script_dir = Path(tmpdir) / "test-script" / "scenes"

            # Scene 1: has assets
            scene1 = script_dir / "S0001"
            (scene1 / "vision").mkdir(parents=True)
            (scene1 / "vision" / "clip.mp4").touch()
            (scene1 / "summary.json").write_text(json.dumps(valid_summary))

            # Scene 2: no vision dir
            scene2 = script_dir / "S0002"
            scene2.mkdir(parents=True)

            # Scene 3: has assets
            scene3 = script_dir / "S0003"
            (scene3 / "vision").mkdir(parents=True)
            (scene3 / "vision" / "frame1.jpg").touch()
            (scene3 / "vision" / "frame2.jpg").touch()

            result = scan_for_manual_vision_assets("test-script", tmpdir)

            assert result["scenes_scanned"] == 3
            assert result["scenes_with_assets"] == 2
            assert result["total_assets"] == 3
            assert "S0001" in result["scenes"]
            assert "S0003" in result["scenes"]
            assert "S0002" not in result["scenes"]

    def test_returns_empty_when_no_assets(self):
        """Test returns zeros when no vision assets."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scene_dir = Path(tmpdir) / "test-script" / "scenes" / "S0001"
            scene_dir.mkdir(parents=True)

            result = scan_for_manual_vision_assets("test-script", tmpdir)

            assert result["scenes_scanned"] == 1
            assert result["scenes_with_assets"] == 0
            assert result["total_assets"] == 0
            assert result["scenes"] == []

    def test_returns_empty_for_nonexistent_script(self):
        """Test returns zeros for nonexistent script."""
        with tempfile.TemporaryDirectory() as tmpdir:
            result = scan_for_manual_vision_assets("nonexistent", tmpdir)

            assert result["scenes_scanned"] == 0
            assert result["scenes_with_assets"] == 0


class TestAssetExtensions:
    """Tests for asset extension constants."""

    def test_video_extensions(self):
        """Test video extensions include common formats."""
        assert ".mp4" in VIDEO_EXTENSIONS
        assert ".mov" in VIDEO_EXTENSIONS
        assert ".avi" in VIDEO_EXTENSIONS

    def test_image_extensions(self):
        """Test image extensions include common formats."""
        assert ".jpg" in IMAGE_EXTENSIONS
        assert ".jpeg" in IMAGE_EXTENSIONS
        assert ".png" in IMAGE_EXTENSIONS

    def test_asset_extensions_union(self):
        """Test ASSET_EXTENSIONS is union of video and image."""
        assert ASSET_EXTENSIONS == VIDEO_EXTENSIONS | IMAGE_EXTENSIONS
