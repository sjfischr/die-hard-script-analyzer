"""Tests for the scene splitter."""

import json
import pytest
from pathlib import Path

from src.diehard_pipeline import format_scene_id, parse_scene_id
from src.diehard_pipeline.splitter import (
    SceneSplitter,
    SceneRecord,
    normalize_text,
    split_script_to_scenes,
)


class TestSceneIdFormatting:
    """Test scene ID formatting utilities."""

    def test_format_scene_id(self):
        assert format_scene_id(1) == "S0001"
        assert format_scene_id(42) == "S0042"
        assert format_scene_id(999) == "S0999"
        assert format_scene_id(1234) == "S1234"

    def test_parse_scene_id(self):
        assert parse_scene_id("S0001") == 1
        assert parse_scene_id("S0042") == 42
        assert parse_scene_id("S1234") == 1234

    def test_parse_scene_id_invalid(self):
        with pytest.raises(ValueError):
            parse_scene_id("X0001")


class TestNormalization:
    """Test text normalization for hashing."""

    def test_normalizes_crlf_to_lf(self):
        text = "line1\r\nline2\r\nline3"
        assert normalize_text(text) == "line1\nline2\nline3"

    def test_normalizes_cr_to_lf(self):
        text = "line1\rline2\rline3"
        assert normalize_text(text) == "line1\nline2\nline3"

    def test_strips_trailing_spaces_per_line(self):
        text = "line1   \nline2  \nline3"
        assert normalize_text(text) == "line1\nline2\nline3"

    def test_preserves_leading_spaces(self):
        text = "  line1\n    line2"
        assert normalize_text(text) == "  line1\n    line2"


class TestSceneRecord:
    """Test SceneRecord dataclass."""

    def test_creates_hash(self):
        record = SceneRecord(
            scene_id="S0001",
            heading="INT. OFFICE - DAY",
            location_type="INT",
            location="OFFICE",
            time="DAY",
            start_char=0,
            end_char=100,
            raw_text="Some scene content here.",
        )
        assert record.scene_hash
        assert len(record.scene_hash) == 64  # SHA-256 hex

    def test_hash_is_deterministic(self):
        kwargs = {
            "scene_id": "S0001",
            "heading": "INT. OFFICE - DAY",
            "location_type": "INT",
            "location": "OFFICE",
            "time": "DAY",
            "start_char": 0,
            "end_char": 100,
            "raw_text": "Same content.",
        }
        record1 = SceneRecord(**kwargs)
        record2 = SceneRecord(**kwargs)
        assert record1.scene_hash == record2.scene_hash

    def test_hash_ignores_trailing_whitespace_differences(self):
        """Hash should be same regardless of trailing whitespace."""
        record1 = SceneRecord(
            scene_id="S0001",
            heading="INT. OFFICE - DAY",
            location_type="INT",
            location="OFFICE",
            time="DAY",
            start_char=0,
            end_char=100,
            raw_text="line1\nline2",
        )
        record2 = SceneRecord(
            scene_id="S0001",
            heading="INT. OFFICE - DAY",
            location_type="INT",
            location="OFFICE",
            time="DAY",
            start_char=0,
            end_char=100,
            raw_text="line1   \nline2  ",
        )
        assert record1.scene_hash == record2.scene_hash

    def test_to_dict(self):
        record = SceneRecord(
            scene_id="S0001",
            heading="INT. OFFICE - DAY",
            location_type="INT",
            location="OFFICE",
            time="DAY",
            start_char=0,
            end_char=100,
            raw_text="Content.",
        )
        d = record.to_dict()
        assert d["scene_id"] == "S0001"
        assert d["heading"] == "INT. OFFICE - DAY"
        assert d["start_char"] == 0
        assert d["end_char"] == 100
        assert "scene_hash" in d


class TestSceneSplitter:
    """Test SceneSplitter class."""

    def test_finds_int_heading(self, tmp_path):
        script = tmp_path / "test.txt"
        script.write_text("INT. NAKATOMI PLAZA - LOBBY - NIGHT\n\nSome content here.")

        splitter = SceneSplitter(script)
        headings = splitter.find_headings()
        assert len(headings) == 1

    def test_finds_ext_heading(self, tmp_path):
        script = tmp_path / "test.txt"
        script.write_text("EXT. STREET - DAY\n\nOutdoor scene.")

        splitter = SceneSplitter(script)
        headings = splitter.find_headings()
        assert len(headings) == 1

    def test_finds_int_ext_heading(self, tmp_path):
        """Test INT./EXT. variant."""
        script = tmp_path / "test.txt"
        script.write_text("INT./EXT. CAR - MOVING - DAY\n\nDriving scene.")

        splitter = SceneSplitter(script)
        headings = splitter.find_headings()
        assert len(headings) == 1

    def test_finds_ext_int_heading(self, tmp_path):
        """Test EXT./INT. variant."""
        script = tmp_path / "test.txt"
        script.write_text("EXT./INT. HOUSE - DAY\n\nTransition scene.")

        splitter = SceneSplitter(script)
        headings = splitter.find_headings()
        assert len(headings) == 1

    def test_finds_numbered_screenplay_format(self, tmp_path):
        """Test professional screenplay format with scene numbers."""
        script = tmp_path / "test.txt"
        script.write_text("""1       INT. AIRPLANE - NIGHT                           1

Passengers settle in.

2       EXT. AIRPORT - NIGHT                                2

Planes taxi on runway.

3       INT. BUILDING LOBBY - DAY                           3

Security guard watches monitors.
""")

        splitter = SceneSplitter(script)
        scenes = splitter.split_all()
        assert len(scenes) == 3
        assert scenes[0].location_type == "INT"
        assert scenes[1].location_type == "EXT"

    def test_case_insensitive(self, tmp_path):
        """Headings should match case-insensitively."""
        script = tmp_path / "test.txt"
        script.write_text("int. office - day\n\nLowercase heading.")

        splitter = SceneSplitter(script)
        headings = splitter.find_headings()
        assert len(headings) == 1

    def test_finds_multiple_headings(self, tmp_path):
        script = tmp_path / "test.txt"
        script.write_text("""INT. OFFICE - DAY

First scene content.

EXT. PARKING LOT - NIGHT

Second scene content.

INT./EXT. CAR - CONTINUOUS

Third scene content.
""")

        splitter = SceneSplitter(script)
        headings = splitter.find_headings()
        assert len(headings) == 3

    def test_split_returns_scene_records(self, tmp_path):
        script = tmp_path / "test.txt"
        script.write_text("""INT. OFFICE - DAY

John sits at his desk.

EXT. STREET - NIGHT

Rain falls on the empty street.
""")

        splitter = SceneSplitter(script)
        scenes = splitter.split_all()

        assert len(scenes) == 2
        assert scenes[0].scene_id == "S0001"
        assert scenes[0].location_type == "INT"
        assert scenes[0].location == "OFFICE"
        assert scenes[0].time == "DAY"

        assert scenes[1].scene_id == "S0002"
        assert scenes[1].location_type == "EXT"
        assert scenes[1].location == "STREET"
        assert scenes[1].time == "NIGHT"

    def test_handles_no_headings(self, tmp_path):
        script = tmp_path / "test.txt"
        script.write_text("Just some random text without scene headings.")

        splitter = SceneSplitter(script)
        scenes = splitter.split_all()

        assert len(scenes) == 1
        assert scenes[0].heading == "UNKNOWN"


class TestCharOffsets:
    """Test that character offsets are correct."""

    def test_first_scene_starts_at_zero(self, tmp_path):
        script = tmp_path / "test.txt"
        script.write_text("INT. OFFICE - DAY\n\nContent here.")

        splitter = SceneSplitter(script)
        scenes = splitter.split_all()

        assert scenes[0].start_char == 0

    def test_offsets_are_contiguous(self, tmp_path):
        """Each scene should start where the previous one ends."""
        script = tmp_path / "test.txt"
        content = """INT. OFFICE - DAY

First scene.

EXT. STREET - NIGHT

Second scene.

INT. HOUSE - DAY

Third scene.
"""
        script.write_text(content)

        splitter = SceneSplitter(script)
        scenes = splitter.split_all()

        assert len(scenes) == 3
        # First scene starts at 0
        assert scenes[0].start_char == 0
        # Each subsequent scene starts where previous ends
        assert scenes[1].start_char == scenes[0].end_char
        assert scenes[2].start_char == scenes[1].end_char
        # Last scene ends at content length
        assert scenes[2].end_char == len(content)

    def test_raw_text_matches_offsets(self, tmp_path):
        """raw_text should equal content[start_char:end_char]."""
        script = tmp_path / "test.txt"
        content = """INT. OFFICE - DAY

First scene content here.

EXT. STREET - NIGHT

Second scene content here.
"""
        script.write_text(content)

        splitter = SceneSplitter(script)
        scenes = splitter.split_all()

        for scene in scenes:
            expected = content[scene.start_char:scene.end_char]
            assert scene.raw_text == expected


class TestSceneIdOrdering:
    """Test that scene IDs are stable and correctly ordered."""

    def test_scene_ids_are_sequential(self, tmp_path):
        script = tmp_path / "test.txt"
        script.write_text("""INT. SCENE ONE - DAY

Content 1.

EXT. SCENE TWO - NIGHT

Content 2.

INT. SCENE THREE - DAY

Content 3.

EXT. SCENE FOUR - NIGHT

Content 4.

INT. SCENE FIVE - DAY

Content 5.
""")

        splitter = SceneSplitter(script)
        scenes = splitter.split_all()

        assert len(scenes) == 5
        assert scenes[0].scene_id == "S0001"
        assert scenes[1].scene_id == "S0002"
        assert scenes[2].scene_id == "S0003"
        assert scenes[3].scene_id == "S0004"
        assert scenes[4].scene_id == "S0005"

    def test_scene_ids_stable_on_reparse(self, tmp_path):
        """Parsing the same script twice should yield identical IDs."""
        script = tmp_path / "test.txt"
        script.write_text("""INT. OFFICE - DAY

Content.

EXT. STREET - NIGHT

More content.
""")

        splitter1 = SceneSplitter(script)
        scenes1 = splitter1.split_all()

        splitter2 = SceneSplitter(script)
        scenes2 = splitter2.split_all()

        assert len(scenes1) == len(scenes2)
        for s1, s2 in zip(scenes1, scenes2):
            assert s1.scene_id == s2.scene_id
            assert s1.scene_hash == s2.scene_hash


class TestSplitScriptToScenes:
    """Test the main split_script_to_scenes function."""

    def test_creates_output_directory(self, tmp_path):
        script = tmp_path / "test.txt"
        script.write_text("INT. OFFICE - DAY\n\nContent.")

        out_dir = tmp_path / "output"
        scenes, jsonl_path, index_path = split_script_to_scenes(
            input_path=script,
            out_dir=out_dir,
            script_name="test-script",
        )

        assert (out_dir / "test-script").exists()
        assert jsonl_path.exists()
        assert index_path.exists()

    def test_writes_valid_jsonl(self, tmp_path):
        script = tmp_path / "test.txt"
        script.write_text("""INT. OFFICE - DAY

First scene.

EXT. STREET - NIGHT

Second scene.
""")

        out_dir = tmp_path / "output"
        scenes, jsonl_path, index_path = split_script_to_scenes(
            input_path=script,
            out_dir=out_dir,
            script_name="test-script",
        )

        # Read and parse JSONL
        lines = jsonl_path.read_text().strip().split("\n")
        assert len(lines) == 2

        for line in lines:
            record = json.loads(line)
            assert "scene_id" in record
            assert "heading" in record
            assert "scene_hash" in record

    def test_writes_valid_script_index(self, tmp_path):
        script = tmp_path / "test.txt"
        script.write_text("""INT. OFFICE - DAY

First scene.

EXT. STREET - NIGHT

Second scene.
""")

        out_dir = tmp_path / "output"
        scenes, jsonl_path, index_path = split_script_to_scenes(
            input_path=script,
            out_dir=out_dir,
            script_name="my-script",
        )

        index = json.loads(index_path.read_text())
        assert index["script_name"] == "my-script"
        assert index["scene_count"] == 2
        assert len(index["scenes"]) == 2
        assert "generated_at" in index
        
        # Check scene entries have required paths
        for scene_entry in index["scenes"]:
            assert "paths" in scene_entry
            assert "scene_md" in scene_entry["paths"]
            assert "summary_json" in scene_entry["paths"]
            assert "vision_json" in scene_entry["paths"]
        assert scenes[0].location == "OFFICE"
        assert scenes[0].time == "DAY"

        assert scenes[1].scene_id == "S0002"
        assert scenes[1].location_type == "EXT"
        assert scenes[1].time == "NIGHT"

    def test_handles_no_headings(self, tmp_path):
        script = tmp_path / "test.txt"
        script.write_text("Just some random text without scene headings.")

        splitter = SceneSplitter(script)
        scenes = splitter.split_all()

        assert len(scenes) == 1
        assert scenes[0].heading == "UNKNOWN"
