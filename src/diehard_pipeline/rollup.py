"""Script rollup index builder (fully deterministic, no LLM calls).

This module aggregates all summary.json files for a script and builds
a unified script_index.json with scene metadata and aggregate statistics.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import DEFAULT_OUTPUT_ROOT, DEFAULT_SCRIPT_NAME
from .validators import validate_script_index, validate_summary


# Damage levels in order for histogram
DAMAGE_LEVELS = ["none", "low", "moderate", "high", "severe"]


def read_summary(summary_path: Path) -> dict[str, Any] | None:
    """Read and validate a summary.json file.

    Args:
        summary_path: Path to the summary.json file

    Returns:
        The summary dict if valid, None if file doesn't exist or is invalid
    """
    if not summary_path.exists():
        return None

    try:
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        errors = validate_summary(summary)
        if errors:
            return None
        return summary
    except (json.JSONDecodeError, OSError):
        return None


def get_scenes_dir(out_root: str, script_name: str) -> Path:
    """Get the path to the scenes directory.

    Args:
        out_root: Root output directory
        script_name: Name of the script

    Returns:
        Path to the scenes directory
    """
    return Path(out_root) / script_name / "scenes"


def discover_scene_dirs(scenes_dir: Path) -> list[Path]:
    """Discover all scene directories (S0001, S0002, etc).

    Args:
        scenes_dir: Path to the scenes directory

    Returns:
        Sorted list of scene directory paths
    """
    if not scenes_dir.exists():
        return []

    scene_dirs = [
        d for d in scenes_dir.iterdir()
        if d.is_dir() and d.name.startswith("S") and len(d.name) == 5
    ]
    return sorted(scene_dirs, key=lambda d: d.name)


def read_existing_index(index_path: Path) -> dict[str, Any] | None:
    """Read existing script_index.json if it exists.

    Args:
        index_path: Path to the script_index.json

    Returns:
        The existing index dict, or None if not found/invalid
    """
    if not index_path.exists():
        return None

    try:
        return json.loads(index_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def read_scenes_jsonl(jsonl_path: Path) -> dict[str, dict[str, Any]]:
    """Read scenes.jsonl and return a dict keyed by scene_id.

    Args:
        jsonl_path: Path to the scenes.jsonl file

    Returns:
        Dict mapping scene_id to scene record
    """
    if not jsonl_path.exists():
        return {}

    scenes = {}
    try:
        with jsonl_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    scene = json.loads(line)
                    scene_id = scene.get("scene_id")
                    if scene_id:
                        scenes[scene_id] = scene
    except (json.JSONDecodeError, OSError):
        pass

    return scenes


def build_scene_entry(
    scene_id: str,
    scene_dir: Path,
    summary: dict[str, Any] | None,
    scene_record: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build a scene entry for the script index.

    Args:
        scene_id: Scene identifier
        scene_dir: Path to the scene directory
        summary: The summary.json content (or None if not processed)
        scene_record: The scene record from scenes.jsonl (or None)

    Returns:
        Scene entry dict for script_index.json
    """
    # Get heading and hash from summary or scene record
    heading = ""
    scene_hash = ""
    char_range = [0, 0]

    if summary:
        heading = summary.get("heading", "")
        traceability = summary.get("traceability", {})
        scene_hash = traceability.get("scene_hash", "")
        char_range = traceability.get("char_range", [0, 0])
    elif scene_record:
        heading = scene_record.get("heading", "")
        scene_hash = scene_record.get("scene_hash", "")
        char_range = [
            scene_record.get("start_char", scene_record.get("char_start", 0)),
            scene_record.get("end_char", scene_record.get("char_end", 0)),
        ]

    # Build paths (relative to script directory)
    paths = {
        "scene_md": f"scenes/{scene_id}/scene.md",
        "summary_json": f"scenes/{scene_id}/summary.json",
        "vision_json": f"scenes/{scene_id}/vision.json",
    }

    # Extract flags from summary
    needs_vision = None
    damage_level = None

    if summary:
        vision = summary.get("vision", {})
        needs_vision = vision.get("needs_vision")

        structural_damage = summary.get("structural_damage", {})
        damage_level = structural_damage.get("overall_level")

    return {
        "scene_id": scene_id,
        "heading": heading,
        "scene_hash": scene_hash,
        "char_range": char_range,
        "paths": paths,
        "flags": {
            "needs_vision": needs_vision,
            "damage_level": damage_level,
        },
    }


def compute_stats(scenes: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute aggregate statistics from scene entries.

    Args:
        scenes: List of scene entries

    Returns:
        Stats dict with counts and histogram
    """
    needs_vision_count = 0
    damage_histogram = {level: 0 for level in DAMAGE_LEVELS}
    processed_count = 0
    unprocessed_count = 0

    for scene in scenes:
        flags = scene.get("flags", {})

        # Count needs_vision
        if flags.get("needs_vision") is True:
            needs_vision_count += 1

        # Count damage levels
        damage_level = flags.get("damage_level")
        if damage_level in damage_histogram:
            damage_histogram[damage_level] += 1
            processed_count += 1
        else:
            # Scene not processed (damage_level is None)
            unprocessed_count += 1

    return {
        "needs_vision_count": needs_vision_count,
        "damage_levels": damage_histogram,
        "processed_count": processed_count,
        "unprocessed_count": unprocessed_count,
    }


def build_script_index(
    script_name: str = DEFAULT_SCRIPT_NAME,
    out_root: str = DEFAULT_OUTPUT_ROOT,
) -> dict[str, Any]:
    """Build the script_index.json from all summary.json files.

    This function is fully deterministic and makes NO LLM calls.

    Args:
        script_name: Name of the script (e.g., "die-hard-script")
        out_root: Root output directory (e.g., "processed_files")

    Returns:
        The complete script index dict
    """
    out_dir = Path(out_root) / script_name
    scenes_dir = out_dir / "scenes"
    jsonl_path = out_dir / "scenes.jsonl"
    index_path = out_dir / "script_index.json"

    # Read existing index to preserve certain fields
    existing_index = read_existing_index(index_path)

    # Read scenes.jsonl for scene metadata
    scene_records = read_scenes_jsonl(jsonl_path)

    # Discover all scene directories
    scene_dirs = discover_scene_dirs(scenes_dir)

    # Build scene entries
    scenes = []
    for scene_dir in scene_dirs:
        scene_id = scene_dir.name
        summary_path = scene_dir / "summary.json"

        summary = read_summary(summary_path)
        scene_record = scene_records.get(scene_id)

        entry = build_scene_entry(scene_id, scene_dir, summary, scene_record)
        scenes.append(entry)

    # Compute aggregate stats
    stats = compute_stats(scenes)

    # Determine source path
    source = f"data/{script_name}.txt"
    if existing_index:
        source = existing_index.get("source", source)

    # Build the index
    script_index = {
        "script_name": script_name,
        "source": source,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scene_count": len(scenes),
        "scenes": scenes,
        "stats": stats,
    }

    return script_index


def write_script_index(
    script_name: str = DEFAULT_SCRIPT_NAME,
    out_root: str = DEFAULT_OUTPUT_ROOT,
) -> Path:
    """Build and write the script_index.json file.

    Args:
        script_name: Name of the script
        out_root: Root output directory

    Returns:
        Path to the written script_index.json file

    Raises:
        ValidationError: If the generated index fails validation
    """
    from .validators import ValidationError

    # Build the index
    script_index = build_script_index(script_name, out_root)

    # Validate before writing
    errors = validate_script_index(script_index)
    if errors:
        raise ValidationError(errors)

    # Write to file
    index_path = Path(out_root) / script_name / "script_index.json"
    index_path.parent.mkdir(parents=True, exist_ok=True)

    index_path.write_text(
        json.dumps(script_index, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return index_path
