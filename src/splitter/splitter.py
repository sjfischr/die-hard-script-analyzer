"""Scene splitter - deterministic parsing of screenplays into scene units."""

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

from src import format_scene_id


@dataclass
class SceneRecord:
    """A single scene extracted from a screenplay."""

    scene_id: str
    heading: str
    location_type: str  # INT, EXT, INT/EXT
    location: str
    time: str  # DAY, NIGHT, CONTINUOUS, etc.
    start_char: int
    end_char: int
    raw_text: str
    scene_hash: str = field(default="")

    def __post_init__(self) -> None:
        if not self.scene_hash:
            self.scene_hash = self._compute_hash()

    def _compute_hash(self) -> str:
        """Compute SHA-256 hash of normalized raw text for caching."""
        normalized = self.raw_text.strip().encode("utf-8")
        return hashlib.sha256(normalized).hexdigest()

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "scene_id": self.scene_id,
            "heading": self.heading,
            "location_type": self.location_type,
            "location": self.location,
            "time": self.time,
            "start_char": self.start_char,
            "end_char": self.end_char,
            "raw_text": self.raw_text,
            "scene_hash": self.scene_hash,
        }


class SceneSplitter:
    """Deterministic scene splitter for screenplays.

    Identifies scene boundaries using standard screenplay heading patterns:
    - INT. LOCATION - TIME
    - EXT. LOCATION - TIME
    - INT/EXT. LOCATION - TIME
    """

    # Pattern for scene headings (slug lines)
    HEADING_PATTERN = re.compile(
        r"^(INT\.?|EXT\.?|INT\.?/EXT\.?|I/E\.?)\s+"  # Location type
        r"(.+?)"  # Location
        r"(?:\s*[-–—]\s*(.+))?$",  # Optional time
        re.IGNORECASE | re.MULTILINE,
    )

    def __init__(self, script_path: Path | str):
        self.script_path = Path(script_path)
        self._content: str | None = None

    @property
    def content(self) -> str:
        """Lazy-load script content."""
        if self._content is None:
            self._content = self.script_path.read_text(encoding="utf-8")
        return self._content

    def find_headings(self) -> list[tuple[re.Match, int]]:
        """Find all scene headings with their positions."""
        headings = []
        for match in self.HEADING_PATTERN.finditer(self.content):
            headings.append((match, match.start()))
        return headings

    def split(self) -> Iterator[SceneRecord]:
        """Split the screenplay into scene records."""
        headings = self.find_headings()

        if not headings:
            # No headings found - treat entire script as one scene
            yield SceneRecord(
                scene_id=format_scene_id(1),
                heading="UNKNOWN",
                location_type="UNKNOWN",
                location="UNKNOWN",
                time="UNKNOWN",
                start_char=0,
                end_char=len(self.content),
                raw_text=self.content,
            )
            return

        for i, (match, start_pos) in enumerate(headings, start=1):
            # Determine end position (start of next heading or end of file)
            if i < len(headings):
                end_pos = headings[i][1]
            else:
                end_pos = len(self.content)

            # Extract components
            location_type = match.group(1).upper().replace(".", "")
            location = match.group(2).strip()
            time = match.group(3).strip() if match.group(3) else "UNSPECIFIED"

            # Full heading line
            heading = match.group(0).strip()

            # Raw text includes the heading
            raw_text = self.content[start_pos:end_pos].strip()

            yield SceneRecord(
                scene_id=format_scene_id(i),
                heading=heading,
                location_type=location_type,
                location=location,
                time=time,
                start_char=start_pos,
                end_char=end_pos,
                raw_text=raw_text,
            )

    def split_all(self) -> list[SceneRecord]:
        """Split and return all scenes as a list."""
        return list(self.split())
