"""Die Hard Analysis Pipeline - Main Package."""

__version__ = "0.1.0"

# Naming conventions
SCRIPT_NAME = "die-hard-script"
OUTPUT_ROOT = "processed_files"
SCENE_ID_PREFIX = "S"
SCENE_ID_WIDTH = 4  # S0001, S0002, etc.


def format_scene_id(index: int) -> str:
    """Format a scene index as a scene ID (e.g., 1 -> 'S0001')."""
    return f"{SCENE_ID_PREFIX}{index:0{SCENE_ID_WIDTH}d}"


def parse_scene_id(scene_id: str) -> int:
    """Parse a scene ID back to its index (e.g., 'S0001' -> 1)."""
    if not scene_id.startswith(SCENE_ID_PREFIX):
        raise ValueError(f"Invalid scene ID format: {scene_id}")
    return int(scene_id[len(SCENE_ID_PREFIX):])
