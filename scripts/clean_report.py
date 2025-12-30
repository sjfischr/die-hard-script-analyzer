#!/usr/bin/env python3
"""Clean up JSON-wrapped markdown report to proper format."""

import re
import sys
from pathlib import Path

def clean_report(report_path: Path) -> bool:
    """Clean a JSON-wrapped report to proper markdown. Returns True if cleaned."""
    content = report_path.read_text(encoding='utf-8')
    original_content = content
    
    cleaned = None
    
    # Format 1: [{'text': '...content...'}]
    if content.strip().startswith("[{'text':"):
        print(f"Cleaning {report_path.name} (format 1: list wrapper)...")
        
        start_marker = "[{'text': '"
        start_idx = content.find(start_marker)
        if start_idx == -1:
            print("  Could not find start marker")
            return False
        
        start_idx += len(start_marker)
        
        # Find the end
        end_pattern = "'}]"
        metadata_marker = "## Report Metadata"
        metadata_idx = content.find(metadata_marker)
        
        if metadata_idx > 0:
            search_area = content[:metadata_idx]
            end_idx = search_area.rfind(end_pattern)
        else:
            end_idx = content.rfind(end_pattern)
        
        if end_idx == -1:
            print("  Could not find end marker")
            return False
        
        cleaned = content[start_idx:end_idx]
    
    # Format 2: {'role': 'assistant', 'content': [{'text': '...content...'}]}
    elif content.strip().startswith("{'role':"):
        print(f"Cleaning {report_path.name} (format 2: assistant wrapper)...")
        
        # Find the text content start
        start_marker = "'text': '"
        start_idx = content.find(start_marker)
        if start_idx == -1:
            # Try with "text": "
            start_marker = '"text": "'
            start_idx = content.find(start_marker)
        
        if start_idx == -1:
            print("  Could not find text marker")
            return False
        
        start_idx += len(start_marker)
        
        # Find the end - should be '}]}
        end_pattern = "'}]}"
        end_idx = content.rfind(end_pattern)
        
        if end_idx == -1:
            # Try alternate ending
            end_pattern = "'}]"
            end_idx = content.rfind(end_pattern)
        
        if end_idx == -1:
            print("  Could not find end marker")
            return False
        
        cleaned = content[start_idx:end_idx]
    
    else:
        # Check if it looks like valid markdown already
        if content.strip().startswith('#') or content.strip().startswith('---'):
            print(f"Report {report_path.name} already clean")
            return False
        else:
            print(f"Report {report_path.name} - unknown format, skipping")
            return False
    
    if cleaned is None:
        return False
    
    # Convert escaped characters to actual characters
    # Handle \n -> actual newline
    cleaned = cleaned.replace('\\n', '\n')
    # Handle \' -> '
    cleaned = cleaned.replace("\\'", "'")
    # Handle \" -> "
    cleaned = cleaned.replace('\\"', '"')
    # Handle \\ -> \
    cleaned = cleaned.replace('\\\\', '\\')
    
    # Strip any "Now let me compile..." preamble if present
    preamble_markers = [
        "Now let me compile",
        "I'll now compile",
        "Let me compile",
        "Now I'll compile",
    ]
    for marker in preamble_markers:
        if cleaned.startswith(marker):
            # Find the first heading or ---
            heading_idx = cleaned.find('\n#')
            divider_idx = cleaned.find('\n---')
            
            if heading_idx > 0 and (divider_idx == -1 or heading_idx < divider_idx):
                cleaned = cleaned[heading_idx+1:]
            elif divider_idx > 0:
                cleaned = cleaned[divider_idx+1:]
            break
    
    # Clean up any leading/trailing whitespace
    cleaned = cleaned.strip()
    
    # Write cleaned content
    report_path.write_text(cleaned, encoding='utf-8')
    print(f"  ✓ Saved: {len(cleaned)} characters")
    return True

def main():
    project_root = Path(__file__).parent.parent
    reports_dir = project_root / "reports"
    
    cleaned_count = 0
    
    # Clean main forensic reports
    print("=== Main Reports ===")
    for report in reports_dir.glob("nakatomi_forensic_report_*.md"):
        if clean_report(report):
            cleaned_count += 1
    
    # Clean intermediate specialist reports
    print("\n=== Intermediate Reports ===")
    intermediate_dir = reports_dir / "intermediate"
    if intermediate_dir.exists():
        for run_dir in intermediate_dir.iterdir():
            if run_dir.is_dir():
                print(f"\nDirectory: {run_dir.name}")
                for report in run_dir.glob("*.md"):
                    if clean_report(report):
                        cleaned_count += 1
    
    print(f"\n✓ Done! Cleaned {cleaned_count} reports.")

if __name__ == "__main__":
    main()
