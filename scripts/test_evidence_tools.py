#!/usr/bin/env python
"""Test script for evidence tools."""

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from diehard_pipeline.tools.evidence_tools import (
    list_analyzed_scenes,
    get_scene_summary,
    get_vision_evidence,
    get_script_excerpt,
    get_damage_evidence_by_category,
    search_scenes_for_damage,
    EVIDENCE_TOOLS,
)


def print_section(title: str):
    print(f"\n{'=' * 60}")
    print(f"TEST: {title}")
    print("=" * 60)


def test_tool_list():
    """Test that all tools are exported."""
    print_section("Tool List")
    print(f"Found {len(EVIDENCE_TOOLS)} tools:")
    for tool in EVIDENCE_TOOLS:
        print(f"  - {tool.tool_name}")
    assert len(EVIDENCE_TOOLS) == 6, "Should have 6 evidence tools"
    print("\n✓ PASS")


def test_list_analyzed_scenes():
    """Test listing all scenes."""
    print_section("list_analyzed_scenes()")
    result = list_analyzed_scenes()
    print(f"Result length: {len(result)} characters")
    print(f"First 1000 chars:\n{result[:1000]}")
    
    assert "Total scenes:" in result, "Should show total scene count"
    assert "S0079" in result, "Should include S0079 (known vision scene)"
    print("\n✓ PASS")


def test_get_scene_summary():
    """Test getting a scene summary."""
    print_section("get_scene_summary('S0079')")
    result = get_scene_summary("S0079")
    print(f"Result length: {len(result)} characters")
    print(f"First 1000 chars:\n{result[:1000]}")
    
    assert "S0079" in result, "Should include scene ID"
    assert "structural_damage" in result or "fire" in result.lower(), "Should include damage info"
    print("\n✓ PASS")
    
    # Test invalid scene
    print("\nTEST: get_scene_summary('S9999')")
    result = get_scene_summary("S9999")
    print(f"Result: {result}")
    assert "Error" in result, "Should return error for invalid scene"
    print("✓ PASS")


def test_get_vision_evidence():
    """Test getting vision analysis results."""
    print_section("get_vision_evidence('S0079')")
    result = get_vision_evidence("S0079")
    print(f"Result length: {len(result)} characters")
    print(f"First 1500 chars:\n{result[:1500]}")
    
    assert "Vision Analysis" in result, "Should be a vision analysis result"
    assert "Forensic Findings" in result, "Should include forensic findings"
    assert "Engineering Notes" in result, "Should include engineering notes"
    print("\n✓ PASS")
    
    # Test scene without vision
    print("\nTEST: get_vision_evidence('S0001')")
    result = get_vision_evidence("S0001")
    print(f"Result: {result}")
    assert "Error" in result or "No vision" in result, "Should indicate no vision analysis"
    print("✓ PASS")


def test_get_script_excerpt():
    """Test getting script content."""
    print_section("get_script_excerpt('S0001')")
    result = get_script_excerpt("S0001")
    print(f"Result length: {len(result)} characters")
    print(f"First 800 chars:\n{result[:800]}")
    
    assert "S0001" in result, "Should include scene ID"
    assert "McClane" in result or "747" in result or "AIRPLANE" in result, "Should have scene content"
    print("\n✓ PASS")


def test_get_damage_evidence_by_category():
    """Test getting damage evidence by category."""
    print_section("get_damage_evidence_by_category('fire_smoke')")
    result = get_damage_evidence_by_category("fire_smoke")
    print(f"Result length: {len(result)} characters")
    print(f"First 1500 chars:\n{result[:1500]}")
    
    assert "fire_smoke" in result.upper() or "FIRE" in result.upper(), "Should be about fire"
    assert "S0079" in result or "S0068" in result, "Should include priority scenes"
    print("\n✓ PASS")
    
    # Test invalid category
    print("\nTEST: get_damage_evidence_by_category('invalid_cat')")
    result = get_damage_evidence_by_category("invalid_cat")
    print(f"Result: {result}")
    assert "Unknown category" in result, "Should return error for invalid category"
    print("✓ PASS")


def test_search_scenes_for_damage():
    """Test searching scenes by damage level."""
    print_section("search_scenes_for_damage('high')")
    result = search_scenes_for_damage("high")
    print(f"Result length: {len(result)} characters")
    print(f"First 1500 chars:\n{result[:1500]}")
    
    assert "HIGH" in result.upper() or "Damage" in result, "Should show damage level"
    print("\n✓ PASS")
    
    # Test severe/critical
    print("\nTEST: search_scenes_for_damage('severe')")
    result = search_scenes_for_damage("severe")
    print(f"First 500 chars:\n{result[:500]}")
    print("✓ PASS")


def main():
    print("=" * 60)
    print("EVIDENCE TOOLS - TEST SUITE")
    print("=" * 60)
    
    try:
        test_tool_list()
        test_list_analyzed_scenes()
        test_get_scene_summary()
        test_get_vision_evidence()
        test_get_script_excerpt()
        test_get_damage_evidence_by_category()
        test_search_scenes_for_damage()
        
        print("\n" + "=" * 60)
        print("ALL TESTS PASSED ✓")
        print("=" * 60)
        return 0
    except AssertionError as e:
        print(f"\n✗ FAILED: {e}")
        return 1
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
