"""Scene formatter - normalize scene text to consistent Markdown."""

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class FormattedScene:
    """A scene formatted as Markdown."""

    scene_id: str
    heading: str
    markdown: str


def format_scene_to_markdown(scene: dict[str, Any]) -> str:
    """Render a scene dict to Markdown format.
    
    Args:
        scene: Scene dictionary with scene_id, heading, raw_text, etc.
        
    Returns:
        Markdown string with header and raw_text in fenced code block.
    """
    scene_id = scene.get("scene_id", "UNKNOWN")
    heading = scene.get("heading", "UNKNOWN")
    raw_text = scene.get("raw_text", "")
    
    markdown = f"""# {scene_id} — {heading}

## Raw Scene

```text
{raw_text}
```
"""
    return markdown


def write_scene_markdown(
    scene: dict[str, Any],
    out_dir: Path | str,
    script_name: str | None = None,
) -> Path:
    """Write a scene's Markdown file to disk.
    
    Args:
        scene: Scene dictionary with scene_id, heading, raw_text
        out_dir: Base output directory (e.g., 'processed_files/die-hard-script')
        script_name: Optional script name (for path construction if out_dir is root)
        
    Returns:
        Path to the written scene.md file
    """
    out_dir = Path(out_dir)
    scene_id = scene.get("scene_id", "UNKNOWN")
    
    # Construct path: out_dir/scenes/<scene_id>/scene.md
    scene_dir = out_dir / "scenes" / scene_id
    scene_dir.mkdir(parents=True, exist_ok=True)
    
    scene_md_path = scene_dir / "scene.md"
    markdown = format_scene_to_markdown(scene)
    scene_md_path.write_text(markdown, encoding="utf-8")
    
    return scene_md_path


# Keep the class-based formatter for backwards compatibility
class SceneFormatter:
    """Format scene records into consistent Markdown documents."""

    def format(self, scene: Any) -> FormattedScene:
        """Format a scene record as Markdown.
        
        Args:
            scene: SceneRecord or dict with scene data
            
        Returns:
            FormattedScene with markdown content
        """
        # Handle both SceneRecord and dict
        if hasattr(scene, "to_dict"):
            scene_dict = scene.to_dict()
        elif hasattr(scene, "__dict__"):
            scene_dict = {
                "scene_id": getattr(scene, "scene_id", "UNKNOWN"),
                "heading": getattr(scene, "heading", "UNKNOWN"),
                "raw_text": getattr(scene, "raw_text", ""),
                "location_type": getattr(scene, "location_type", "UNKNOWN"),
                "location": getattr(scene, "location", "UNKNOWN"),
                "time": getattr(scene, "time", "UNKNOWN"),
                "start_char": getattr(scene, "start_char", 0),
                "end_char": getattr(scene, "end_char", 0),
                "scene_hash": getattr(scene, "scene_hash", ""),
            }
        else:
            scene_dict = scene
            
        markdown = format_scene_to_markdown(scene_dict)
        
        return FormattedScene(
            scene_id=scene_dict.get("scene_id", "UNKNOWN"),
            heading=scene_dict.get("heading", "UNKNOWN"),
            markdown=markdown,
        )
