"""Scene formatter - normalize scene text to consistent Markdown."""

from dataclasses import dataclass
from datetime import datetime, timezone

from src.splitter import SceneRecord


@dataclass
class FormattedScene:
    """A scene formatted as Markdown."""

    scene_id: str
    heading: str
    markdown: str


class SceneFormatter:
    """Format scene records into consistent Markdown documents."""

    TEMPLATE = """# {heading}

**Scene ID:** {scene_id}  
**Location Type:** {location_type}  
**Location:** {location}  
**Time:** {time}

---

## Scene Content

{content}

---

*Generated: {timestamp}*  
*Source offset: chars {start_char}–{end_char}*  
*Hash: {scene_hash}*
"""

    def format(self, scene: SceneRecord) -> FormattedScene:
        """Format a scene record as Markdown."""
        # Extract content without the heading line
        lines = scene.raw_text.split("\n")
        content_lines = []
        heading_found = False

        for line in lines:
            if not heading_found and line.strip().upper() == scene.heading.upper():
                heading_found = True
                continue
            content_lines.append(line)

        # If heading wasn't found separately, use full raw text
        content = "\n".join(content_lines).strip() if heading_found else scene.raw_text

        markdown = self.TEMPLATE.format(
            heading=scene.heading,
            scene_id=scene.scene_id,
            location_type=scene.location_type,
            location=scene.location,
            time=scene.time,
            content=content,
            timestamp=datetime.now(timezone.utc).isoformat(),
            start_char=scene.start_char,
            end_char=scene.end_char,
            scene_hash=scene.scene_hash[:16] + "...",
        )

        return FormattedScene(
            scene_id=scene.scene_id,
            heading=scene.heading,
            markdown=markdown,
        )
