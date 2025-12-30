#!/usr/bin/env python
"""Test script for building code Strands tools.

Usage:
    python scripts/test_building_code_tools.py
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from diehard_pipeline.tools.building_code_tools import (
    read_building_code_toc,
    get_building_code_page,
    search_building_code,
    get_code_requirements,
    get_high_rise_requirements,
    BUILDING_CODE_TOOLS,
)


def test_tool_list():
    """Verify all tools are exported."""
    print("=" * 60)
    print("TEST: Tool List")
    print("=" * 60)
    print(f"Found {len(BUILDING_CODE_TOOLS)} tools:")
    for tool in BUILDING_CODE_TOOLS:
        print(f"  - {tool.tool_name}")
    print()
    assert len(BUILDING_CODE_TOOLS) == 5, "Expected 5 tools"
    print("✓ PASS\n")


def test_read_toc():
    """Test reading the table of contents."""
    print("=" * 60)
    print("TEST: read_building_code_toc()")
    print("=" * 60)
    result = read_building_code_toc()
    print(f"TOC length: {len(result)} characters")
    print(f"First 500 chars:\n{result[:500]}...")
    print()
    assert len(result) > 1000, "TOC seems too short"
    assert "Chapter" in result or "CHAPTER" in result, "TOC should mention chapters"
    print("✓ PASS\n")


def test_get_page():
    """Test getting a specific page."""
    print("=" * 60)
    print("TEST: get_building_code_page(140)")
    print("=" * 60)
    result = get_building_code_page(140)
    print(f"Page 140 length: {len(result)} characters")
    print(f"Content:\n{result[:800]}...")
    print()
    assert "1807" in result, "Page 140 should contain Section 1807"
    print("✓ PASS\n")
    
    # Test invalid page
    print("TEST: get_building_code_page(9999)")
    result = get_building_code_page(9999)
    print(f"Result: {result}")
    assert "Error" in result, "Should return error for invalid page"
    print("✓ PASS\n")


def test_search():
    """Test searching the code."""
    print("=" * 60)
    print("TEST: search_building_code('automatic sprinkler')")
    print("=" * 60)
    result = search_building_code("automatic sprinkler", max_results=3)
    print(f"Search result length: {len(result)} characters")
    print(f"Result:\n{result[:1500]}...")
    print()
    assert "Page" in result, "Should show page numbers"
    print("✓ PASS\n")


def test_get_requirements():
    """Test getting pre-compiled requirements."""
    print("=" * 60)
    print("TEST: get_code_requirements('high_rise')")
    print("=" * 60)
    result = get_code_requirements("high_rise")
    print(f"Result:\n{result}")
    print()
    assert "1807" in result, "Should mention Section 1807"
    print("✓ PASS\n")
    
    # Test invalid category
    print("TEST: get_code_requirements('invalid_category')")
    result = get_code_requirements("invalid_category")
    print(f"Result: {result}")
    assert "Unknown category" in result, "Should return error for invalid category"
    print("✓ PASS\n")


def test_high_rise():
    """Test getting high-rise requirements."""
    print("=" * 60)
    print("TEST: get_high_rise_requirements()")
    print("=" * 60)
    result = get_high_rise_requirements()
    print(f"High-rise requirements length: {len(result)} characters")
    print(f"First 2000 chars:\n{result[:2000]}...")
    print()
    assert "1807" in result, "Should contain Section 1807"
    assert "75 feet" in result, "Should mention 75 feet threshold"
    assert "Page 140" in result, "Should include page 140 content"
    print("✓ PASS\n")


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("BUILDING CODE TOOLS - TEST SUITE")
    print("=" * 60 + "\n")
    
    try:
        test_tool_list()
        test_read_toc()
        test_get_page()
        test_search()
        test_get_requirements()
        test_high_rise()
        
        print("=" * 60)
        print("ALL TESTS PASSED ✓")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n✗ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
