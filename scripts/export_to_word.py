#!/usr/bin/env python3
"""
Export Nakatomi Plaza Forensic Report to Microsoft Word

This script combines the main forensic report with all specialist reports
(as appendices) and exports to a formatted Word document. Optionally includes
key screenshots from the video analysis.

Usage:
    python scripts/export_to_word.py [OPTIONS]
    
Options:
    --output PATH       Output Word document path (default: reports/Nakatomi_Plaza_Forensic_Report.docx)
    --include-images    Include key screenshots from damage scenes
    --intermediate DIR  Path to intermediate reports directory
    --main-report PATH  Path to main forensic report
"""

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

# Check for required package
try:
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.style import WD_STYLE_TYPE
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
except ImportError:
    print("ERROR: python-docx package not found.")
    print("Install it with: uv pip install python-docx")
    sys.exit(1)

# Project paths
PROJECT_ROOT = Path(__file__).parent.parent
REPORTS_DIR = PROJECT_ROOT / "reports"
INTERMEDIATE_DIR = REPORTS_DIR / "intermediate"
SCENES_DIR = PROJECT_ROOT / "processed_files" / "die-hard-script" / "scenes"

# Key damage scenes with their descriptions (for image inclusion)
KEY_DAMAGE_SCENES = {
    "S0079": {
        "title": "Ground Level Vehicle Fire - Anti-Tank Weapon Strike",
        "description": "SWAT armored vehicle destroyed by anti-tank rocket at building entrance",
        "frames": [5, 10, 15],  # Key frames to include
    },
    "S0083": {
        "title": "Elevator Shaft Explosion - C-4 Detonation",
        "description": "C-4 explosive dropped 35 floors, detonating at 3rd floor level",
        "frames": [3, 8, 12],
    },
    "S0105": {
        "title": "Roof Explosion - Helipad Destruction",
        "description": "Coordinated roof explosives destroy helipad and FBI helicopter",
        "frames": [5, 10, 15],
    },
}

# Specialist report order for appendices
SPECIALIST_REPORTS = [
    ("fire_and_life_safety_report.md", "Fire & Life Safety Analysis"),
    ("structural_engineering_report.md", "Structural Engineering Analysis"),
    ("building_envelope_report.md", "Building Envelope Analysis"),
    ("mep_systems_report.md", "MEP Systems Analysis"),
    ("egress_and_life_safety_report.md", "Egress & Life Safety Analysis"),
]


def find_latest_intermediate_dir() -> Path | None:
    """Find the most recent intermediate reports directory."""
    if not INTERMEDIATE_DIR.exists():
        return None
    
    dirs = [d for d in INTERMEDIATE_DIR.iterdir() if d.is_dir()]
    if not dirs:
        return None
    
    return max(dirs, key=lambda d: d.name)


def find_latest_main_report() -> Path | None:
    """Find the most recent main forensic report."""
    reports = list(REPORTS_DIR.glob("nakatomi_forensic_report_*.md"))
    if not reports:
        return None
    
    return max(reports, key=lambda p: p.name)


def setup_document_styles(doc: Document) -> None:
    """Configure document styles for professional formatting."""
    # Set default font
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Calibri'
    font.size = Pt(11)
    
    # Configure heading styles
    for i in range(1, 5):
        style_name = f'Heading {i}'
        if style_name in doc.styles:
            heading_style = doc.styles[style_name]
            heading_style.font.name = 'Calibri'
            heading_style.font.bold = True
            heading_style.font.color.rgb = RGBColor(0, 51, 102)  # Dark blue
            
            if i == 1:
                heading_style.font.size = Pt(18)
            elif i == 2:
                heading_style.font.size = Pt(14)
            elif i == 3:
                heading_style.font.size = Pt(12)
            else:
                heading_style.font.size = Pt(11)


def add_title_page(doc: Document) -> None:
    """Add a professional title page."""
    # Add some spacing at top
    for _ in range(3):
        doc.add_paragraph()
    
    # Main title
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("NAKATOMI PLAZA")
    run.font.size = Pt(36)
    run.font.bold = True
    run.font.color.rgb = RGBColor(139, 0, 0)  # Dark red
    
    # Subtitle
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run("Comprehensive Forensic Building Damage Assessment")
    run.font.size = Pt(24)
    run.font.color.rgb = RGBColor(0, 51, 102)
    
    doc.add_paragraph()
    
    # Incident info
    info = doc.add_paragraph()
    info.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = info.add_run("Incident Date: December 24, 1988")
    run.font.size = Pt(14)
    
    location = doc.add_paragraph()
    location.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = location.add_run("Century City, Los Angeles, California")
    run.font.size = Pt(14)
    
    # Add spacing
    for _ in range(5):
        doc.add_paragraph()
    
    # Classification box
    classification = doc.add_paragraph()
    classification.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = classification.add_run("⚠️ BUILDING STATUS: UNSAFE FOR OCCUPANCY ⚠️")
    run.font.size = Pt(16)
    run.font.bold = True
    run.font.color.rgb = RGBColor(255, 0, 0)
    
    for _ in range(3):
        doc.add_paragraph()
    
    # Report metadata
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = meta.add_run(f"Report Generated: {datetime.now().strftime('%B %d, %Y')}")
    run.font.size = Pt(11)
    run.font.italic = True
    
    # Page break after title
    doc.add_page_break()


def parse_markdown_table(lines: list[str], start_idx: int) -> tuple[list[list[str]], int]:
    """Parse a markdown table and return rows and ending index."""
    rows = []
    idx = start_idx
    
    while idx < len(lines):
        line = lines[idx].strip()
        if not line.startswith('|'):
            break
        
        # Skip separator rows (|---|---|)
        if re.match(r'^\|[\s\-:|]+\|$', line):
            idx += 1
            continue
        
        # Parse cells
        cells = [cell.strip() for cell in line.split('|')[1:-1]]
        if cells:
            rows.append(cells)
        idx += 1
    
    return rows, idx


def add_table_to_doc(doc: Document, rows: list[list[str]]) -> None:
    """Add a formatted table to the document."""
    if not rows:
        return
    
    num_cols = len(rows[0])
    table = doc.add_table(rows=len(rows), cols=num_cols)
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    
    for i, row_data in enumerate(rows):
        row = table.rows[i]
        for j, cell_text in enumerate(row_data):
            if j < len(row.cells):
                cell = row.cells[j]
                cell.text = cell_text
                
                # Bold header row
                if i == 0:
                    for paragraph in cell.paragraphs:
                        for run in paragraph.runs:
                            run.font.bold = True
                            run.font.size = Pt(10)
                else:
                    for paragraph in cell.paragraphs:
                        for run in paragraph.runs:
                            run.font.size = Pt(9)
    
    doc.add_paragraph()


def add_markdown_content(doc: Document, content: str, is_appendix: bool = False) -> None:
    """Convert markdown content to Word document elements."""
    lines = content.split('\n')
    i = 0
    
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        
        # Skip empty lines
        if not stripped:
            i += 1
            continue
        
        # Handle headings
        if stripped.startswith('#'):
            level = len(stripped) - len(stripped.lstrip('#'))
            text = stripped.lstrip('#').strip()
            
            # Adjust heading levels for appendices
            if is_appendix and level <= 2:
                level = min(level + 1, 4)
            
            if level == 1:
                doc.add_heading(text, level=1)
            elif level == 2:
                doc.add_heading(text, level=2)
            elif level == 3:
                doc.add_heading(text, level=3)
            else:
                doc.add_heading(text, level=4)
            i += 1
            continue
        
        # Handle tables
        if stripped.startswith('|'):
            rows, i = parse_markdown_table(lines, i)
            if rows:
                add_table_to_doc(doc, rows)
            continue
        
        # Handle code blocks
        if stripped.startswith('```'):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i])
                i += 1
            i += 1  # Skip closing ```
            
            if code_lines:
                para = doc.add_paragraph()
                para.style = 'Normal'
                code_text = '\n'.join(code_lines)
                run = para.add_run(code_text)
                run.font.name = 'Consolas'
                run.font.size = Pt(9)
            continue
        
        # Handle horizontal rules
        if stripped in ['---', '***', '___']:
            # Add a thin line/separator
            para = doc.add_paragraph('─' * 50)
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            i += 1
            continue
        
        # Handle bullet points
        if stripped.startswith('- ') or stripped.startswith('* '):
            text = stripped[2:]
            para = doc.add_paragraph(style='List Bullet')
            add_formatted_text(para, text)
            i += 1
            continue
        
        # Handle numbered lists
        match = re.match(r'^(\d+)\.\s+(.+)$', stripped)
        if match:
            text = match.group(2)
            para = doc.add_paragraph(style='List Number')
            add_formatted_text(para, text)
            i += 1
            continue
        
        # Regular paragraph
        para = doc.add_paragraph()
        add_formatted_text(para, stripped)
        i += 1


def add_formatted_text(para, text: str) -> None:
    """Add text with basic markdown formatting (bold, italic)."""
    # Handle bold and italic
    pattern = r'(\*\*\*(.+?)\*\*\*|\*\*(.+?)\*\*|\*(.+?)\*|`(.+?)`)'
    
    last_end = 0
    for match in re.finditer(pattern, text):
        # Add text before match
        if match.start() > last_end:
            para.add_run(text[last_end:match.start()])
        
        # Add formatted text
        if match.group(2):  # Bold italic ***text***
            run = para.add_run(match.group(2))
            run.bold = True
            run.italic = True
        elif match.group(3):  # Bold **text**
            run = para.add_run(match.group(3))
            run.bold = True
        elif match.group(4):  # Italic *text*
            run = para.add_run(match.group(4))
            run.italic = True
        elif match.group(5):  # Code `text`
            run = para.add_run(match.group(5))
            run.font.name = 'Consolas'
            run.font.size = Pt(10)
        
        last_end = match.end()
    
    # Add remaining text
    if last_end < len(text):
        para.add_run(text[last_end:])


def add_image_appendix(doc: Document, include_images: bool) -> None:
    """Add an appendix with key damage scene images."""
    if not include_images:
        return
    
    doc.add_page_break()
    doc.add_heading("APPENDIX: Key Damage Scene Documentation", level=1)
    
    intro = doc.add_paragraph()
    intro.add_run(
        "The following images are extracted from video analysis of key damage events "
        "during the Nakatomi Plaza incident. These frames document the three major "
        "explosive events referenced throughout this report."
    )
    
    for scene_id, scene_info in KEY_DAMAGE_SCENES.items():
        frames_dir = SCENES_DIR / scene_id / "vision" / "frames" / scene_id
        
        if not frames_dir.exists():
            continue
        
        doc.add_heading(f"{scene_id}: {scene_info['title']}", level=2)
        
        desc = doc.add_paragraph()
        desc.add_run(scene_info['description']).italic = True
        
        # Add selected frames
        frames_added = 0
        for frame_num in scene_info['frames']:
            frame_path = frames_dir / f"frame_{frame_num:04d}.jpg"
            
            if frame_path.exists() and frames_added < 3:
                try:
                    doc.add_picture(str(frame_path), width=Inches(5.5))
                    
                    # Add caption
                    caption = doc.add_paragraph()
                    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    run = caption.add_run(f"Figure: {scene_id} - Frame {frame_num}")
                    run.font.size = Pt(9)
                    run.font.italic = True
                    
                    frames_added += 1
                except Exception as e:
                    print(f"Warning: Could not add image {frame_path}: {e}")
        
        if frames_added == 0:
            para = doc.add_paragraph()
            para.add_run("[Images not available for this scene]").italic = True


def add_table_of_contents(doc: Document) -> None:
    """Add a table of contents placeholder."""
    doc.add_heading("Table of Contents", level=1)
    
    para = doc.add_paragraph()
    para.add_run(
        "[To generate Table of Contents in Word: Place cursor below this text, "
        "go to References > Table of Contents > Automatic Table 1]"
    ).italic = True
    
    # Add TOC field code (Word will populate it)
    paragraph = doc.add_paragraph()
    run = paragraph.add_run()
    fldChar1 = OxmlElement('w:fldChar')
    fldChar1.set(qn('w:fldCharType'), 'begin')
    
    instrText = OxmlElement('w:instrText')
    instrText.set(qn('xml:space'), 'preserve')
    instrText.text = 'TOC \\o "1-3" \\h \\z \\u'
    
    fldChar2 = OxmlElement('w:fldChar')
    fldChar2.set(qn('w:fldCharType'), 'separate')
    
    fldChar3 = OxmlElement('w:fldChar')
    fldChar3.set(qn('w:fldCharType'), 'end')
    
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)
    
    doc.add_paragraph()
    doc.add_page_break()


def export_to_word(
    output_path: Path,
    main_report_path: Path,
    intermediate_dir: Path,
    include_images: bool = False
) -> None:
    """Export the complete forensic report to Word format."""
    print(f"Creating Word document: {output_path}")
    
    # Create document
    doc = Document()
    setup_document_styles(doc)
    
    # Add title page
    print("  Adding title page...")
    add_title_page(doc)
    
    # Add table of contents
    print("  Adding table of contents...")
    add_table_of_contents(doc)
    
    # Add main forensic report
    print(f"  Adding main report: {main_report_path.name}")
    main_content = main_report_path.read_text(encoding='utf-8')
    add_markdown_content(doc, main_content)
    
    # Add appendices (specialist reports)
    appendix_letter = ord('A')
    
    for report_filename, report_title in SPECIALIST_REPORTS:
        report_path = intermediate_dir / report_filename
        
        if not report_path.exists():
            print(f"  Warning: {report_filename} not found, skipping...")
            continue
        
        doc.add_page_break()
        
        # Add appendix header
        appendix_heading = f"APPENDIX {chr(appendix_letter)}: {report_title}"
        doc.add_heading(appendix_heading, level=1)
        print(f"  Adding {appendix_heading}")
        
        # Add report content
        report_content = report_path.read_text(encoding='utf-8')
        add_markdown_content(doc, report_content, is_appendix=True)
        
        appendix_letter += 1
    
    # Add image appendix if requested
    if include_images:
        print("  Adding damage scene images...")
        add_image_appendix(doc, include_images)
    
    # Save document
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    
    print(f"\n✓ Word document saved: {output_path}")
    print(f"  File size: {output_path.stat().st_size / 1024:.1f} KB")


def main():
    parser = argparse.ArgumentParser(
        description="Export Nakatomi Plaza Forensic Report to Microsoft Word"
    )
    parser.add_argument(
        "--output", "-o",
        type=Path,
        default=REPORTS_DIR / "Nakatomi_Plaza_Forensic_Report.docx",
        help="Output Word document path"
    )
    parser.add_argument(
        "--include-images", "-i",
        action="store_true",
        help="Include key screenshots from damage scenes"
    )
    parser.add_argument(
        "--intermediate",
        type=Path,
        default=None,
        help="Path to intermediate reports directory"
    )
    parser.add_argument(
        "--main-report",
        type=Path,
        default=None,
        help="Path to main forensic report"
    )
    
    args = parser.parse_args()
    
    # Find intermediate directory
    intermediate_dir = args.intermediate
    if intermediate_dir is None:
        intermediate_dir = find_latest_intermediate_dir()
        if intermediate_dir is None:
            print("ERROR: No intermediate reports directory found.")
            print("Please specify --intermediate path")
            sys.exit(1)
    
    if not intermediate_dir.exists():
        print(f"ERROR: Intermediate directory not found: {intermediate_dir}")
        sys.exit(1)
    
    # Find main report
    main_report = args.main_report
    if main_report is None:
        main_report = find_latest_main_report()
        if main_report is None:
            print("ERROR: No main forensic report found.")
            print("Please specify --main-report path")
            sys.exit(1)
    
    if not main_report.exists():
        print(f"ERROR: Main report not found: {main_report}")
        sys.exit(1)
    
    print("=" * 60)
    print("NAKATOMI PLAZA FORENSIC REPORT - Word Export")
    print("=" * 60)
    print(f"Main report:      {main_report}")
    print(f"Intermediate dir: {intermediate_dir}")
    print(f"Output:           {args.output}")
    print(f"Include images:   {args.include_images}")
    print("=" * 60)
    
    export_to_word(
        output_path=args.output,
        main_report_path=main_report,
        intermediate_dir=intermediate_dir,
        include_images=args.include_images
    )
    
    print("\n✓ Export complete!")


if __name__ == "__main__":
    main()
