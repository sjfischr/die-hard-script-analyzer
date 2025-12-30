"""I/O utilities for the pipeline."""

import json
from pathlib import Path
from typing import Any, Iterator

from src.diehard_pipeline import OUTPUT_ROOT


def ensure_dir(path: Path) -> Path:
    """Ensure a directory exists, creating it if necessary."""
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_json(path: Path, data: dict[str, Any], indent: int = 2) -> None:
    """Write data to a JSON file."""
    ensure_dir(path.parent)
    path.write_text(json.dumps(data, indent=indent, ensure_ascii=False), encoding="utf-8")


def read_json(path: Path) -> dict[str, Any]:
    """Read data from a JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    """Write records to a JSONL file (one JSON object per line)."""
    ensure_dir(path.parent)
    lines = [json.dumps(record, ensure_ascii=False) for record in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    """Read records from a JSONL file."""
    for line in path.read_text(encoding="utf-8").strip().split("\n"):
        if line:
            yield json.loads(line)


def get_processed_path(script_name: str, base_dir: Path | None = None) -> Path:
    """Get the processed files path for a script.

    Args:
        script_name: Name of the script (e.g., 'die-hard-script')
        base_dir: Base directory (defaults to current working directory)

    Returns:
        Path to processed_files/<script_name>/
    """
    base = base_dir or Path.cwd()
    return base / OUTPUT_ROOT / script_name


def get_scene_path(script_name: str, scene_id: str, base_dir: Path | None = None) -> Path:
    """Get the path for a specific scene's artifacts.

    Args:
        script_name: Name of the script
        scene_id: Scene ID (e.g., 'S0001')
        base_dir: Base directory

    Returns:
        Path to processed_files/<script_name>/scenes/<scene_id>/
    """
    return get_processed_path(script_name, base_dir) / "scenes" / scene_id
