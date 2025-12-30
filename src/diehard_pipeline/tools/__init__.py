"""Strands tools for the Die Hard analysis pipeline.

Tools are organized into modules:
- building_code_tools: Access to 1988 UBC code sections
- evidence_tools: Access to vision analysis and scene data
"""

from .building_code_tools import (
    read_building_code_toc,
    get_building_code_page,
    search_building_code,
    get_code_requirements,
    get_high_rise_requirements,
    BUILDING_CODE_TOOLS,
)

from .evidence_tools import (
    list_analyzed_scenes,
    get_scene_summary,
    get_vision_evidence,
    get_script_excerpt,
    get_damage_evidence_by_category,
    search_scenes_for_damage,
    EVIDENCE_TOOLS,
)

# Combined tool list for agents that need all tools
ALL_TOOLS = BUILDING_CODE_TOOLS + EVIDENCE_TOOLS

__all__ = [
    # Building Code Tools
    "read_building_code_toc",
    "get_building_code_page",
    "search_building_code",
    "get_code_requirements",
    "get_high_rise_requirements",
    "BUILDING_CODE_TOOLS",
    # Evidence Tools
    "list_analyzed_scenes",
    "get_scene_summary",
    "get_vision_evidence",
    "get_script_excerpt",
    "get_damage_evidence_by_category",
    "search_scenes_for_damage",
    "EVIDENCE_TOOLS",
    # Combined
    "ALL_TOOLS",
]
