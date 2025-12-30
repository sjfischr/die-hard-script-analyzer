"""Vision placeholder ingestion for manual Clipchamp workflow.

This module scans for manually extracted video clips and frames
placed in vision/ folders and creates vision.json files for
downstream vision model processing.

NO vision models are invoked by this module.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import DEFAULT_OUTPUT_ROOT, DEFAULT_SCRIPT_NAME


# Supported asset file extensions
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tiff"}
ASSET_EXTENSIONS = VIDEO_EXTENSIONS | IMAGE_EXTENSIONS


def get_vision_dir(out_root: str, script_name: str, scene_id: str) -> Path:
    """Get the path to a scene's vision assets directory.

    Args:
        out_root: Root output directory
        script_name: Name of the script
        scene_id: Scene identifier (e.g., "S0001")

    Returns:
        Path to the vision/ directory for this scene
    """
    return Path(out_root) / script_name / "scenes" / scene_id / "vision"


def get_vision_json_path(out_root: str, script_name: str, scene_id: str) -> Path:
    """Get the path to a scene's vision.json file.

    Args:
        out_root: Root output directory
        script_name: Name of the script
        scene_id: Scene identifier

    Returns:
        Path to vision.json for this scene
    """
    return Path(out_root) / script_name / "scenes" / scene_id / "vision.json"


def get_summary_path(out_root: str, script_name: str, scene_id: str) -> Path:
    """Get the path to a scene's summary.json file.

    Args:
        out_root: Root output directory
        script_name: Name of the script
        scene_id: Scene identifier

    Returns:
        Path to summary.json for this scene
    """
    return Path(out_root) / script_name / "scenes" / scene_id / "summary.json"


def discover_scene_dirs(out_root: str, script_name: str) -> list[Path]:
    """Discover all scene directories.

    Args:
        out_root: Root output directory
        script_name: Name of the script

    Returns:
        Sorted list of scene directory paths
    """
    scenes_dir = Path(out_root) / script_name / "scenes"
    if not scenes_dir.exists():
        return []

    scene_dirs = [
        d for d in scenes_dir.iterdir()
        if d.is_dir() and d.name.startswith("S") and len(d.name) == 5
    ]
    return sorted(scene_dirs, key=lambda d: d.name)


def scan_vision_assets(vision_dir: Path) -> list[str]:
    """Scan a vision directory for asset files.

    Args:
        vision_dir: Path to the vision/ directory

    Returns:
        List of relative paths to assets found (sorted)
    """
    if not vision_dir.exists():
        return []

    assets = []
    for item in vision_dir.iterdir():
        if item.is_file() and item.suffix.lower() in ASSET_EXTENSIONS:
            # Use relative path from vision dir parent (scene dir)
            assets.append(f"vision/{item.name}")

    return sorted(assets)


def read_summary_look_for(summary_path: Path) -> list[dict[str, str]]:
    """Read the look_for array from a summary.json file.

    Args:
        summary_path: Path to the summary.json file

    Returns:
        The look_for array, or empty list if not found
    """
    if not summary_path.exists():
        return []

    try:
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        return summary.get("vision", {}).get("look_for", [])
    except (json.JSONDecodeError, OSError):
        return []


def build_vision_json(
    scene_id: str,
    assets: list[str],
    look_for: list[dict[str, str]],
) -> dict[str, Any]:
    """Build a vision.json structure.

    Args:
        scene_id: Scene identifier
        assets: List of relative paths to assets
        look_for: The look_for array from summary.json

    Returns:
        Vision JSON structure ready for writing
    """
    return {
        "scene_id": scene_id,
        "status": "ready_for_vision_model",
        "assets_found": assets,
        "requested_questions": look_for,
        "scanned_at": datetime.now(timezone.utc).isoformat(),
    }


def write_vision_json(vision_json_path: Path, vision_data: dict[str, Any]) -> None:
    """Write vision.json to disk.

    Args:
        vision_json_path: Path where to write
        vision_data: Vision data to write
    """
    vision_json_path.parent.mkdir(parents=True, exist_ok=True)
    vision_json_path.write_text(
        json.dumps(vision_data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def scan_scene_for_vision(
    scene_id: str,
    out_root: str,
    script_name: str,
) -> dict[str, Any] | None:
    """Scan a single scene for vision assets and create vision.json if found.

    Args:
        scene_id: Scene identifier
        out_root: Root output directory
        script_name: Name of the script

    Returns:
        The vision.json data if assets were found, None otherwise
    """
    vision_dir = get_vision_dir(out_root, script_name, scene_id)

    # Check if vision directory exists
    if not vision_dir.exists():
        return None

    # Scan for assets
    assets = scan_vision_assets(vision_dir)
    if not assets:
        return None

    # Read look_for from summary.json
    summary_path = get_summary_path(out_root, script_name, scene_id)
    look_for = read_summary_look_for(summary_path)

    # Build and write vision.json
    vision_data = build_vision_json(scene_id, assets, look_for)
    vision_json_path = get_vision_json_path(out_root, script_name, scene_id)
    write_vision_json(vision_json_path, vision_data)

    return vision_data


def scan_for_manual_vision_assets(
    script_name: str = DEFAULT_SCRIPT_NAME,
    out_root: str = DEFAULT_OUTPUT_ROOT,
) -> dict[str, Any]:
    """Scan all scenes for manually added vision assets.

    For each scene that has a vision/ folder with assets:
    - Creates/updates vision.json with asset list
    - Copies requested_questions from summary.json.vision.look_for
    - Sets status to "ready_for_vision_model"

    This function does NOT invoke any vision models.

    Args:
        script_name: Name of the script (e.g., "die-hard-script")
        out_root: Root output directory (e.g., "processed_files")

    Returns:
        Summary dict with scan results:
        - scenes_scanned: total scenes checked
        - scenes_with_assets: scenes that had vision assets
        - total_assets: total number of asset files found
        - scenes: list of scene_ids with vision assets
    """
    scene_dirs = discover_scene_dirs(out_root, script_name)

    scenes_scanned = 0
    scenes_with_assets = 0
    total_assets = 0
    scenes_found: list[str] = []

    for scene_dir in scene_dirs:
        scene_id = scene_dir.name
        scenes_scanned += 1

        result = scan_scene_for_vision(scene_id, out_root, script_name)
        if result:
            scenes_with_assets += 1
            total_assets += len(result.get("assets_found", []))
            scenes_found.append(scene_id)

    return {
        "scenes_scanned": scenes_scanned,
        "scenes_with_assets": scenes_with_assets,
        "total_assets": total_assets,
        "scenes": scenes_found,
    }
