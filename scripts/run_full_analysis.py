"""Run the full forensic analysis pipeline.

This script runs:
1. All 5 specialist agents in sequence
2. The orchestrator agent to synthesize the final report
3. Saves the report to the reports/ directory

Usage:
    python scripts/run_full_analysis.py                    # Full analysis
    python scripts/run_full_analysis.py --quick            # Quick synthesis only
    python scripts/run_full_analysis.py -o custom_report.md  # Custom output path
    python scripts/run_full_analysis.py --resume <path>    # Resume from previous run
    
Resume mode:
    If a previous run had failed specialists, use --resume to re-run only the
    failed agents and then re-synthesize the final report.
    
    Example:
        python scripts/run_full_analysis.py --resume reports/intermediate/20251230_134009
"""

import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from diehard_pipeline.agents import run_full_analysis, run_quick_synthesis


def main():
    """Run the full analysis pipeline."""
    # Parse arguments
    verbose = "--verbose" in sys.argv or "-v" in sys.argv
    quick = "--quick" in sys.argv or "-q" in sys.argv
    
    # Check for resume mode
    resume_from = None
    for i, arg in enumerate(sys.argv):
        if arg == "--resume" and i + 1 < len(sys.argv):
            resume_from = Path(sys.argv[i + 1])
    
    # Determine output path
    output_path = None
    for i, arg in enumerate(sys.argv):
        if arg in ("--output", "-o") and i + 1 < len(sys.argv):
            output_path = Path(sys.argv[i + 1])
    
    if not output_path:
        # Default output path
        reports_dir = Path(__file__).parent.parent / "reports"
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_path = reports_dir / f"nakatomi_forensic_report_{timestamp}.md"
    
    print("=" * 70)
    print("NAKATOMI PLAZA FORENSIC ANALYSIS PIPELINE")
    print("=" * 70)
    if resume_from:
        print(f"Mode: RESUME - Re-running failed specialists from {resume_from}")
    elif quick:
        print(f"Mode: Quick synthesis")
    else:
        print(f"Mode: Full analysis (5 specialists + orchestrator)")
    print(f"Output: {output_path}")
    print()
    
    try:
        if quick:
            print("Running quick synthesis (skipping specialist agents)...")
            report = run_quick_synthesis(verbose=True)
        else:
            report = run_full_analysis(
                verbose=True,
                output_path=output_path,
                resume_from=resume_from,
            )
        
        print("\n" + "=" * 70)
        print("ANALYSIS COMPLETE")
        print("=" * 70)
        print(f"Report saved to: {output_path}")
        print(f"Report length: {len(report):,} characters")
        
        # Show preview
        print("\n--- Executive Summary Preview ---\n")
        # Try to find executive summary section
        if "EXECUTIVE SUMMARY" in report:
            start = report.find("EXECUTIVE SUMMARY")
            end = report.find("###", start + 20)
            if end == -1:
                end = start + 2000
            print(report[start:end][:1500])
        else:
            print(report[:1500])
        print("\n... [see full report] ...")
        
        return 0
        
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
