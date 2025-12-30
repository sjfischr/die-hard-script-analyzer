#!/usr/bin/env python
"""Test script to verify all specialist agents can be created."""

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


def print_section(title: str):
    print(f"\n{'=' * 60}")
    print(f"TEST: {title}")
    print("=" * 60)


def test_all_agents():
    """Test that all specialist agents can be created."""
    print_section("Agent Creation Test")
    
    from diehard_pipeline.agents import (
        create_fire_safety_agent,
        create_structural_agent,
        create_envelope_agent,
        create_mep_agent,
        create_egress_agent,
    )
    
    agents = [
        ("Fire & Life Safety", create_fire_safety_agent),
        ("Structural Engineering", create_structural_agent),
        ("Building Envelope", create_envelope_agent),
        ("MEP Systems", create_mep_agent),
        ("Egress & Life Safety", create_egress_agent),
    ]
    
    created = []
    for name, factory in agents:
        try:
            agent = factory()
            created.append(name)
            print(f"  ✓ {name} Agent created")
        except Exception as e:
            print(f"  ✗ {name} Agent FAILED: {e}")
    
    print(f"\n{len(created)}/{len(agents)} agents created successfully")
    
    assert len(created) == len(agents), f"Only {len(created)} of {len(agents)} agents created"
    print("\n✓ PASS - All specialist agents created")


def test_agent_quick_query():
    """Test a quick query to one agent to verify tool connectivity."""
    print_section("Quick Query Test (Structural Agent)")
    
    from diehard_pipeline.agents import create_structural_agent
    
    agent = create_structural_agent()
    
    # Simple query to test tool access
    query = "What are the key structural code requirements for high-rise buildings in the 1988 UBC? Use get_code_requirements('structural') to find this."
    
    print("Sending test query...")
    response = agent(query)
    
    print("Response received successfully")
    print("\n✓ PASS - Agent can process queries with tools")


def main():
    print("=" * 60)
    print("SPECIALIST AGENTS - VERIFICATION TEST")
    print("=" * 60)
    
    try:
        test_all_agents()
        test_agent_quick_query()
        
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
