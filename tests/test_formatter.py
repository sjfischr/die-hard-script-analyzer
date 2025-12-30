"""Tests for the scene formatter module."""

import tempfile
from pathlib import Path

import pytest

from diehard_pipeline.formatter import format_scene_to_markdown, write_scene_markdown


class TestFormatSceneToMarkdown:
    """Tests for format_scene_to_markdown function."""

    def test_basic_scene_format(self):
        """Test basic markdown formatting."""
        scene = {
            "scene_id": "S0001",
            "heading": "INT. NAKATOMI PLAZA - LOBBY - NIGHT",
            "raw_text": "John walks in.\n\nHe looks around.",
        }
        result = format_scene_to_markdown(scene)

        assert "# S0001 — INT. NAKATOMI PLAZA - LOBBY - NIGHT" in result

    def test_header_format_with_em_dash(self):
        """Verify header uses em dash (—) separator."""
        scene = {
            "scene_id": "S0042",
            "heading": "EXT. ROOFTOP - NIGHT",
            "raw_text": "Scene content here.",
        }
        result = format_scene_to_markdown(scene)

        # Check for em dash specifically (U+2014), not hyphen
        assert "# S0042 — EXT. ROOFTOP - NIGHT" in result
        assert "# S0042 - " not in result  # Should NOT use regular hyphen as separator

    def test_raw_text_in_fenced_code_block(self):
        """Verify raw_text appears verbatim inside fenced code block."""
        raw_text = """        JOHN
    Hello there!

        HOLLY
    John? What are you doing here?

John looks nervous."""
        scene = {
            "scene_id": "S0001",
            "heading": "INT. OFFICE - NIGHT",
            "raw_text": raw_text,
        }
        result = format_scene_to_markdown(scene)

        # Should have fenced code block
        assert "```text" in result
        assert "```" in result

        # Raw text should appear verbatim (preserving indentation)
        assert raw_text in result
        assert "        JOHN" in result
        assert "    Hello there!" in result

    def test_raw_text_preserves_whitespace(self):
        """Ensure whitespace is preserved exactly."""
        raw_text = "  Line with leading spaces\n\n\nMultiple blank lines above\n\tTab character"
        scene = {
            "scene_id": "S0005",
            "heading": "INT. SOMEWHERE",
            "raw_text": raw_text,
        }
        result = format_scene_to_markdown(scene)

        assert "  Line with leading spaces" in result
        assert "\n\n\n" in result
        assert "\tTab character" in result

    def test_multiline_raw_text(self):
        """Test handling of multiline scene content."""
        scene = {
            "scene_id": "S0010",
            "heading": "EXT. BUILDING - DAY",
            "raw_text": "Line 1\nLine 2\nLine 3",
        }
        result = format_scene_to_markdown(scene)

        assert "Line 1\nLine 2\nLine 3" in result

    def test_empty_raw_text(self):
        """Test handling of empty raw_text."""
        scene = {
            "scene_id": "S0099",
            "heading": "INT. EMPTY SCENE",
            "raw_text": "",
        }
        result = format_scene_to_markdown(scene)

        assert "# S0099 — INT. EMPTY SCENE" in result
        assert "```text" in result


class TestWriteSceneMarkdown:
    """Tests for write_scene_markdown function."""

    def test_writes_to_correct_path(self):
        """Test that file is written to scenes/<scene_id>/scene.md."""
        scene = {
            "scene_id": "S0042",
            "heading": "INT. TEST LOCATION",
            "raw_text": "Test content",
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            result_path = write_scene_markdown(scene, out_dir)

            expected_path = out_dir / "scenes" / "S0042" / "scene.md"
            assert result_path == expected_path
            assert expected_path.exists()

    def test_creates_directory_structure(self):
        """Test that directory structure is created."""
        scene = {
            "scene_id": "S0001",
            "heading": "INT. SOMEWHERE",
            "raw_text": "Content",
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            write_scene_markdown(scene, out_dir)

            assert (out_dir / "scenes").is_dir()
            assert (out_dir / "scenes" / "S0001").is_dir()

    def test_file_content_matches_format_output(self):
        """Test that written content matches format_scene_to_markdown output."""
        scene = {
            "scene_id": "S0007",
            "heading": "EXT. PARKING LOT - NIGHT",
            "raw_text": "Cars everywhere.\n\nJohn runs.",
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            result_path = write_scene_markdown(scene, out_dir)

            expected_content = format_scene_to_markdown(scene)
            actual_content = result_path.read_text(encoding="utf-8")

            assert actual_content == expected_content

    def test_overwrites_existing_file(self):
        """Test that existing file is overwritten."""
        scene = {
            "scene_id": "S0003",
            "heading": "INT. ROOM",
            "raw_text": "Original content",
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)

            # Write first version
            write_scene_markdown(scene, out_dir)

            # Update and write again
            scene["raw_text"] = "Updated content"
            result_path = write_scene_markdown(scene, out_dir)

            content = result_path.read_text(encoding="utf-8")
            assert "Updated content" in content
            assert "Original content" not in content

    def test_returns_path_object(self):
        """Test that function returns a Path object."""
        scene = {
            "scene_id": "S0001",
            "heading": "INT. TEST",
            "raw_text": "Test",
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            result = write_scene_markdown(scene, Path(tmpdir))
            assert isinstance(result, Path)


class TestFormatterIntegration:
    """Integration tests for formatter module."""

    def test_format_multiple_scenes(self):
        """Test formatting multiple scenes."""
        scenes = [
            {"scene_id": "S0001", "heading": "INT. LOBBY", "raw_text": "Scene 1"},
            {"scene_id": "S0002", "heading": "EXT. STREET", "raw_text": "Scene 2"},
            {"scene_id": "S0003", "heading": "INT. OFFICE", "raw_text": "Scene 3"},
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)

            for scene in scenes:
                write_scene_markdown(scene, out_dir)

            # Verify all files created
            for scene in scenes:
                path = out_dir / "scenes" / scene["scene_id"] / "scene.md"
                assert path.exists()
                content = path.read_text(encoding="utf-8")
                assert scene["scene_id"] in content
                assert scene["heading"] in content
