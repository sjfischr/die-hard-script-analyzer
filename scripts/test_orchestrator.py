"""Test the Orchestrator Agent.

This script tests:
1. Orchestrator agent creation
2. Quick synthesis mode (doesn't run all specialists)
"""

import sys
sys.path.insert(0, str(__file__).replace("\\scripts\\test_orchestrator.py", "\\src"))

from diehard_pipeline.agents import (
    create_orchestrator_agent,
    run_quick_synthesis,
)


def test_orchestrator_creation():
    """Test that we can create the orchestrator agent."""
    print("=" * 60)
    print("Testing Orchestrator Agent Creation")
    print("=" * 60)
    
    agent = create_orchestrator_agent()
    print(f"✓ Orchestrator created successfully")
    print(f"  Model: {agent.model.config.get('model_id', 'unknown')}")
    print(f"  Note: Orchestrator synthesizes specialist reports, no direct tools needed")
    
    return agent


def test_quick_synthesis():
    """Test quick synthesis mode (faster, for development)."""
    print("\n" + "=" * 60)
    print("Testing Quick Synthesis Mode")
    print("=" * 60)
    print("(This gathers evidence directly without running specialists)")
    
    report = run_quick_synthesis(verbose=True)
    
    print(f"\n✓ Quick synthesis complete")
    print(f"  Report length: {len(report):,} characters")
    print("\n--- Report Preview (first 2000 chars) ---\n")
    print(report[:2000])
    print("\n... [truncated] ...")
    
    return report


if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("ORCHESTRATOR AGENT TESTS")
    print("=" * 70)
    
    # Test 1: Creation
    orchestrator = test_orchestrator_creation()
    
    # Test 2: Quick synthesis (doesn't run all 5 specialists)
    if "--quick" in sys.argv or "-q" in sys.argv:
        report = test_quick_synthesis()
    else:
        print("\n\nTip: Run with --quick to test quick synthesis mode")
        print("     Run scripts/run_full_analysis.py to run all specialists")
    
    print("\n" + "=" * 70)
    print("ALL TESTS PASSED ✓")
    print("=" * 70)
