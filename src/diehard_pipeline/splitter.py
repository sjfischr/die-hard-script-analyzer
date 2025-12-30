"""Scene splitter - deterministic parsing of screenplays into scene units."""

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from . import format_scene_id


def normalize_text(text: str) -> str:
    """Normalize text for hashing: strip trailing spaces per line, normalize line endings to \\n."""
    # Normalize line endings to \n
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    # Strip trailing spaces from each line
    lines = [line.rstrip() for line in normalized.split("\n")]
    return "\n".join(lines)


@dataclass
class SceneRecord:
    """A single scene extracted from a screenplay."""

    scene_id: str
    heading: str
    location_type: str  # INT, EXT, INT/EXT, EXT/INT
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
        normalized = normalize_text(self.raw_text)
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict[str, Any]:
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
    - INT./EXT. LOCATION - TIME
    - EXT./INT. LOCATION - TIME
    
    Also supports numbered screenplay format:
    - 1       INT. LOCATION - TIME                           1
    """

    # Pattern for scene headings (slug lines) per ARCHITECTURE.md
    # Matches: INT., EXT., INT./EXT., EXT./INT. (case-insensitive)
    # Also handles numbered screenplay format with scene numbers on sides
    HEADING_PATTERN = re.compile(
        r"^(?:\d+\s+)?"  # Optional leading scene number
        r"(INT\.|EXT\.|INT\.\/EXT\.|EXT\.\/INT\.)\s+"
        r"(.+?)"  # Location and time
        r"(?:\s+\d+\s*)?$",  # Optional trailing scene number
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

    def find_headings(self) -> list[tuple[re.Match[str], int]]:
        """Find all scene headings with their positions."""
        headings: list[tuple[re.Match[str], int]] = []
        for match in self.HEADING_PATTERN.finditer(self.content):
            headings.append((match, match.start()))
        return headings

    def _parse_location_and_time(self, location_time_str: str) -> tuple[str, str]:
        """Parse location and time from the heading remainder.
        
        Split on ' - '; last token is often time (DAY, NIGHT, etc.)
        """
        # Split on various dash types
        parts = re.split(r"\s+[-–—]\s+", location_time_str.strip())
        
        if len(parts) == 1:
            return parts[0].strip(), "UNSPECIFIED"
        
        # Last part is usually the time
        time_part = parts[-1].strip().upper()
        location_part = " - ".join(parts[:-1]).strip()
        
        return location_part, time_part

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
            location_type_raw = match.group(1).upper()
            # Normalize location type (remove dots for storage)
            location_type = location_type_raw.replace(".", "").replace("/", "/")
            
            # Parse location and time from remainder
            location_time_str = match.group(2)
            location, time = self._parse_location_and_time(location_time_str)

            # Full heading line
            heading = match.group(0).strip()

            # Raw text includes the heading through just before next heading
            raw_text = self.content[start_pos:end_pos]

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


def split_script_to_scenes(
    input_path: Path | str,
    out_dir: Path | str,
    script_name: str,
) -> tuple[list[SceneRecord], Path, Path]:
    """Split a screenplay into scenes and write output files.
    
    Args:
        input_path: Path to the screenplay .txt file
        out_dir: Root output directory (e.g., 'processed_files')
        script_name: Name for the script (used in output paths)
        
    Returns:
        Tuple of (scenes list, scenes.jsonl path, script_index.json path)
    """
    input_path = Path(input_path)
    out_dir = Path(out_dir)
    
    # Create output folder: processed_files/<script_name>/
    script_out_dir = out_dir / script_name
    script_out_dir.mkdir(parents=True, exist_ok=True)
    
    # Split scenes
    splitter = SceneSplitter(input_path)
    scenes = splitter.split_all()
    
    # Write scenes.jsonl (one JSON per line)
    scenes_jsonl_path = script_out_dir / "scenes.jsonl"
    with scenes_jsonl_path.open("w", encoding="utf-8") as f:
        for scene in scenes:
            f.write(json.dumps(scene.to_dict(), ensure_ascii=False) + "\n")
    
    # Write script_index.json
    script_index = {
        "script_name": script_name,
        "source": str(input_path),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scene_count": len(scenes),
        "scenes": [
            {
                "scene_id": s.scene_id,
                "heading": s.heading,
                "scene_hash": s.scene_hash,
                "paths": {
                    "scene_md": f"scenes/{s.scene_id}/scene.md",
                    "summary_json": f"scenes/{s.scene_id}/summary.json",
                    "vision_json": f"scenes/{s.scene_id}/vision.json",
                },
                "flags": {
                    "needs_vision": None,
                    "damage_level": None,
                },
            }
            for s in scenes
        ],
        "stats": {
            "needs_vision_count": 0,
            "damage_levels": {
                "none": 0,
                "low": 0,
                "moderate": 0,
                "high": 0,
                "severe": 0,
                "unknown": len(scenes),
            },
        },
    }
    
    index_path = script_out_dir / "script_index.json"
    with index_path.open("w", encoding="utf-8") as f:
        json.dump(script_index, f, indent=2, ensure_ascii=False)
    
    return scenes, scenes_jsonl_path, index_path
