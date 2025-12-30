#!/usr/bin/env python3
"""Extract building code PDF to markdown using AWS Textract with LAYOUT.

This script:
1. Uploads PDF pages to S3 (required for Textract async)
2. Runs Textract with LAYOUT feature for structured extraction
3. Converts results to markdown files per page
4. Extracts and parses TOC from pages 7-20

Usage:
    # Extract just the TOC (pages 7-20)
    python scripts/extract_building_code.py toc

    # Extract specific page range
    python scripts/extract_building_code.py pages --start 1 --end 10

    # Extract entire document
    python scripts/extract_building_code.py all

    # Check extraction status
    python scripts/extract_building_code.py status
"""

import json
import os
import sys
import time
from pathlib import Path

import boto3
import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.table import Table

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from diehard_pipeline.config import AWS_REGION

app = typer.Typer(help="Extract building code PDF using AWS Textract")
console = Console()
err_console = Console(stderr=True)

# Paths
PDF_PATH = Path("data/the-1988-ubc-pdf-free.pdf")
OUTPUT_DIR = Path("data/building_code")
S3_BUCKET = "die-hard-analysis-textract"  # Will be created if needed
S3_PREFIX = "ubc-1988"

# Textract settings
TEXTRACT_FEATURES = ["LAYOUT"]  # LAYOUT gives us structured text extraction


def ensure_s3_bucket(s3_client, bucket_name: str) -> bool:
    """Ensure S3 bucket exists, create if not."""
    try:
        s3_client.head_bucket(Bucket=bucket_name)
        return True
    except s3_client.exceptions.ClientError as e:
        error_code = e.response.get("Error", {}).get("Code")
        if error_code == "404":
            # Bucket doesn't exist, create it
            try:
                if AWS_REGION == "us-east-1":
                    s3_client.create_bucket(Bucket=bucket_name)
                else:
                    s3_client.create_bucket(
                        Bucket=bucket_name,
                        CreateBucketConfiguration={"LocationConstraint": AWS_REGION}
                    )
                console.print(f"[green]Created S3 bucket:[/green] {bucket_name}")
                return True
            except Exception as create_error:
                console.print(f"[red]Failed to create bucket:[/red] {create_error}")
                return False
        else:
            console.print(f"[red]S3 error:[/red] {e}")
            return False


def upload_pdf_to_s3(s3_client, pdf_path: Path, bucket: str, key: str) -> bool:
    """Upload PDF to S3 for Textract processing."""
    try:
        s3_client.upload_file(str(pdf_path), bucket, key)
        console.print(f"[green]Uploaded to S3:[/green] s3://{bucket}/{key}")
        return True
    except Exception as e:
        console.print(f"[red]Upload failed:[/red] {e}")
        return False


def start_textract_job(
    textract_client,
    bucket: str,
    document_key: str,
    features: list[str],
    pages: list[int] | None = None,
) -> str | None:
    """Start async Textract document analysis job."""
    try:
        params = {
            "DocumentLocation": {
                "S3Object": {
                    "Bucket": bucket,
                    "Name": document_key,
                }
            },
            "FeatureTypes": features,
        }
        
        # Note: Textract doesn't support page ranges directly in the API
        # We'll handle page filtering in post-processing
        
        response = textract_client.start_document_analysis(**params)
        job_id = response["JobId"]
        console.print(f"[green]Started Textract job:[/green] {job_id}")
        return job_id
        
    except Exception as e:
        console.print(f"[red]Failed to start Textract job:[/red] {e}")
        return None


def wait_for_textract_job(textract_client, job_id: str, timeout: int = 600) -> dict | None:
    """Wait for Textract job to complete and return results."""
    start_time = time.time()
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Waiting for Textract...", total=None)
        
        while True:
            response = textract_client.get_document_analysis(JobId=job_id)
            status = response["JobStatus"]
            
            if status == "SUCCEEDED":
                progress.update(task, description="[green]Textract complete!")
                return response
            elif status == "FAILED":
                error = response.get("StatusMessage", "Unknown error")
                progress.update(task, description=f"[red]Textract failed: {error}")
                return None
            elif status == "PARTIAL_SUCCESS":
                progress.update(task, description="[yellow]Partial success...")
                # Continue to get results
                return response
            
            elapsed = time.time() - start_time
            if elapsed > timeout:
                progress.update(task, description="[red]Timeout waiting for Textract")
                return None
            
            progress.update(task, description=f"Status: {status} ({int(elapsed)}s)")
            time.sleep(5)


def get_all_textract_results(textract_client, job_id: str) -> list[dict]:
    """Get all pages of Textract results (handles pagination)."""
    all_blocks = []
    next_token = None
    
    while True:
        if next_token:
            response = textract_client.get_document_analysis(
                JobId=job_id,
                NextToken=next_token
            )
        else:
            response = textract_client.get_document_analysis(JobId=job_id)
        
        all_blocks.extend(response.get("Blocks", []))
        next_token = response.get("NextToken")
        
        if not next_token:
            break
    
    return all_blocks


def blocks_to_markdown(blocks: list[dict], page_number: int | None = None) -> str:
    """Convert Textract blocks to markdown text.
    
    Args:
        blocks: Textract block objects
        page_number: Optional filter for specific page
        
    Returns:
        Markdown formatted text
    """
    # Filter blocks by page if specified
    if page_number is not None:
        blocks = [b for b in blocks if b.get("Page") == page_number]
    
    # Sort blocks by position (top to bottom, left to right)
    def block_position(block):
        geo = block.get("Geometry", {}).get("BoundingBox", {})
        return (block.get("Page", 0), geo.get("Top", 0), geo.get("Left", 0))
    
    blocks = sorted(blocks, key=block_position)
    
    lines = []
    current_page = None
    
    for block in blocks:
        block_type = block.get("BlockType")
        page = block.get("Page", 1)
        
        # Add page separator if page changed
        if current_page is not None and page != current_page:
            lines.append(f"\n---\n*Page {page}*\n")
        current_page = page
        
        if block_type == "LINE":
            text = block.get("Text", "")
            lines.append(text)
            
        elif block_type == "LAYOUT_TITLE":
            text = block.get("Text", "")
            lines.append(f"\n## {text}\n")
            
        elif block_type == "LAYOUT_SECTION_HEADER":
            text = block.get("Text", "")
            lines.append(f"\n### {text}\n")
            
        elif block_type == "LAYOUT_TEXT":
            # Get child LINE blocks for the text content
            child_ids = [rel["Ids"] for rel in block.get("Relationships", []) 
                        if rel["Type"] == "CHILD"]
            child_ids = [id for ids in child_ids for id in ids]  # Flatten
            
            # Find the actual text from LINE blocks
            child_texts = []
            for child_id in child_ids:
                for b in blocks:
                    if b.get("Id") == child_id and b.get("BlockType") == "LINE":
                        child_texts.append(b.get("Text", ""))
            
            if child_texts:
                lines.append("\n" + " ".join(child_texts) + "\n")
            
        elif block_type == "LAYOUT_LIST":
            # List items
            child_ids = [rel["Ids"] for rel in block.get("Relationships", []) 
                        if rel["Type"] == "CHILD"]
            child_ids = [id for ids in child_ids for id in ids]
            
            for child_id in child_ids:
                for b in blocks:
                    if b.get("Id") == child_id:
                        text = b.get("Text", "")
                        if text:
                            lines.append(f"- {text}")
            lines.append("")
            
        elif block_type == "LAYOUT_TABLE":
            lines.append("\n[TABLE - See original document]\n")
    
    return "\n".join(lines)


def extract_page_lines(blocks: list[dict], page_number: int) -> list[str]:
    """Extract just the LINE text from a specific page."""
    page_blocks = [b for b in blocks if b.get("Page") == page_number and b.get("BlockType") == "LINE"]
    
    # Sort by position
    def block_position(block):
        geo = block.get("Geometry", {}).get("BoundingBox", {})
        return (geo.get("Top", 0), geo.get("Left", 0))
    
    page_blocks = sorted(page_blocks, key=block_position)
    
    return [b.get("Text", "") for b in page_blocks]


def save_page_markdown(blocks: list[dict], page_number: int, output_dir: Path) -> Path:
    """Save a single page as markdown."""
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Get lines for this page
    lines = extract_page_lines(blocks, page_number)
    content = f"# Page {page_number}\n\n" + "\n".join(lines)
    
    output_path = output_dir / f"page_{page_number:03d}.md"
    output_path.write_text(content, encoding="utf-8")
    
    return output_path


def parse_toc_lines(lines: list[str]) -> list[dict]:
    """Parse TOC lines into structured entries."""
    entries = []
    current_chapter = None
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
        
        # Look for chapter headers (e.g., "Chapter 1 - Administration")
        if line.lower().startswith("chapter"):
            current_chapter = line
            entries.append({
                "type": "chapter",
                "title": line,
                "sections": []
            })
        
        # Look for section references (e.g., "Section 101 - Title")
        elif line.lower().startswith("section") or line.lower().startswith("sec."):
            if entries:
                entries[-1]["sections"].append(line)
            else:
                entries.append({
                    "type": "section",
                    "title": line,
                    "sections": []
                })
        
        # Look for article references
        elif line.lower().startswith("article"):
            entries.append({
                "type": "article",
                "title": line,
                "sections": []
            })
    
    return entries


@app.command()
def toc(
    bucket: str = typer.Option(S3_BUCKET, "--bucket", "-b", help="S3 bucket for Textract"),
):
    """Extract just the Table of Contents (pages 7-20)."""
    
    if not PDF_PATH.exists():
        console.print(f"[red]PDF not found:[/red] {PDF_PATH}")
        raise typer.Exit(1)
    
    console.print(Panel(
        f"[bold]1988 UBC TOC Extraction[/bold]\n\n"
        f"PDF: {PDF_PATH}\n"
        f"Pages: 7-20 (Table of Contents)\n"
        f"S3 Bucket: {bucket}",
        title="Configuration"
    ))
    
    # Initialize AWS clients
    s3_client = boto3.client("s3", region_name=AWS_REGION)
    textract_client = boto3.client("textract", region_name=AWS_REGION)
    
    # Ensure bucket exists
    if not ensure_s3_bucket(s3_client, bucket):
        raise typer.Exit(1)
    
    # Upload PDF to S3
    s3_key = f"{S3_PREFIX}/{PDF_PATH.name}"
    if not upload_pdf_to_s3(s3_client, PDF_PATH, bucket, s3_key):
        raise typer.Exit(1)
    
    # Start Textract job
    job_id = start_textract_job(textract_client, bucket, s3_key, TEXTRACT_FEATURES)
    if not job_id:
        raise typer.Exit(1)
    
    # Wait for completion
    result = wait_for_textract_job(textract_client, job_id)
    if not result:
        raise typer.Exit(1)
    
    # Get all results
    console.print("Retrieving results...")
    all_blocks = get_all_textract_results(textract_client, job_id)
    console.print(f"Retrieved {len(all_blocks)} blocks")
    
    # Determine total pages
    max_page = max(b.get("Page", 1) for b in all_blocks)
    console.print(f"Document has {max_page} pages")
    
    # Save raw blocks for debugging
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    blocks_path = OUTPUT_DIR / "raw_blocks.json"
    with open(blocks_path, "w") as f:
        json.dump(all_blocks, f, indent=2)
    console.print(f"[dim]Saved raw blocks to {blocks_path}[/dim]")
    
    # Extract TOC pages (7-20)
    toc_lines = []
    for page in range(7, 21):  # Pages 7-20 inclusive
        if page <= max_page:
            page_lines = extract_page_lines(all_blocks, page)
            toc_lines.extend(page_lines)
            console.print(f"Page {page}: {len(page_lines)} lines")
            
            # Save individual page
            save_page_markdown(all_blocks, page, OUTPUT_DIR)
    
    # Create TOC markdown
    toc_content = f"""# 1988 Uniform Building Code - Table of Contents

Extracted from: {PDF_PATH.name}
Pages: 7-20

---

"""
    toc_content += "\n".join(toc_lines)
    
    toc_path = OUTPUT_DIR / "toc.md"
    toc_path.write_text(toc_content, encoding="utf-8")
    console.print(f"\n[green]✓ Saved TOC to:[/green] {toc_path}")
    
    # Parse and display TOC structure
    entries = parse_toc_lines(toc_lines)
    if entries:
        table = Table(title="TOC Structure")
        table.add_column("Type")
        table.add_column("Title")
        table.add_column("Sections")
        
        for entry in entries[:20]:  # Show first 20
            table.add_row(
                entry["type"],
                entry["title"][:50] + "..." if len(entry["title"]) > 50 else entry["title"],
                str(len(entry.get("sections", [])))
            )
        
        console.print(table)
        if len(entries) > 20:
            console.print(f"[dim]... and {len(entries) - 20} more entries[/dim]")


@app.command()
def pages(
    start: int = typer.Option(1, "--start", "-s", help="Start page number"),
    end: int = typer.Option(10, "--end", "-e", help="End page number"),
    bucket: str = typer.Option(S3_BUCKET, "--bucket", "-b", help="S3 bucket for Textract"),
):
    """Extract specific page range to markdown."""
    
    if not PDF_PATH.exists():
        console.print(f"[red]PDF not found:[/red] {PDF_PATH}")
        raise typer.Exit(1)
    
    console.print(Panel(
        f"[bold]Building Code Page Extraction[/bold]\n\n"
        f"PDF: {PDF_PATH}\n"
        f"Pages: {start}-{end}\n"
        f"S3 Bucket: {bucket}",
        title="Configuration"
    ))
    
    # Check if we have cached blocks
    blocks_path = OUTPUT_DIR / "raw_blocks.json"
    if blocks_path.exists():
        console.print(f"[cyan]Using cached blocks from {blocks_path}[/cyan]")
        with open(blocks_path) as f:
            all_blocks = json.load(f)
    else:
        # Need to run Textract
        s3_client = boto3.client("s3", region_name=AWS_REGION)
        textract_client = boto3.client("textract", region_name=AWS_REGION)
        
        if not ensure_s3_bucket(s3_client, bucket):
            raise typer.Exit(1)
        
        s3_key = f"{S3_PREFIX}/{PDF_PATH.name}"
        if not upload_pdf_to_s3(s3_client, PDF_PATH, bucket, s3_key):
            raise typer.Exit(1)
        
        job_id = start_textract_job(textract_client, bucket, s3_key, TEXTRACT_FEATURES)
        if not job_id:
            raise typer.Exit(1)
        
        result = wait_for_textract_job(textract_client, job_id)
        if not result:
            raise typer.Exit(1)
        
        all_blocks = get_all_textract_results(textract_client, job_id)
        
        # Cache for future use
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        with open(blocks_path, "w") as f:
            json.dump(all_blocks, f, indent=2)
    
    # Extract requested pages
    max_page = max(b.get("Page", 1) for b in all_blocks)
    end = min(end, max_page)
    
    console.print(f"\nExtracting pages {start}-{end} (document has {max_page} pages)")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Extracting pages...", total=end - start + 1)
        
        for page in range(start, end + 1):
            progress.update(task, description=f"Page {page}...")
            save_page_markdown(all_blocks, page, OUTPUT_DIR)
            progress.advance(task)
    
    console.print(f"\n[green]✓ Extracted {end - start + 1} pages to:[/green] {OUTPUT_DIR}/")


@app.command()
def full(
    bucket: str = typer.Option(S3_BUCKET, "--bucket", "-b", help="S3 bucket for Textract"),
):
    """Extract entire document to markdown."""
    
    if not PDF_PATH.exists():
        console.print(f"[red]PDF not found:[/red] {PDF_PATH}")
        raise typer.Exit(1)
    
    # Check if we have cached blocks
    blocks_path = OUTPUT_DIR / "raw_blocks.json"
    if blocks_path.exists():
        console.print(f"[cyan]Using cached blocks from {blocks_path}[/cyan]")
        with open(blocks_path) as f:
            all_blocks = json.load(f)
    else:
        console.print("[yellow]No cached blocks found. Run 'toc' command first to extract document.[/yellow]")
        raise typer.Exit(1)
    
    max_page = max(b.get("Page", 1) for b in all_blocks)
    console.print(f"Extracting all {max_page} pages...")
    
    # Extract all pages
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Extracting pages...", total=max_page)
        
        all_content = []
        for page in range(1, max_page + 1):
            progress.update(task, description=f"Page {page}...")
            
            page_path = save_page_markdown(all_blocks, page, OUTPUT_DIR)
            
            # Also collect for full document
            lines = extract_page_lines(all_blocks, page)
            all_content.append(f"\n\n---\n## Page {page}\n\n" + "\n".join(lines))
            
            progress.advance(task)
    
    # Save concatenated full document
    full_content = f"""# 1989 Ventura County Building Code
## Complete Document

Extracted from: {PDF_PATH.name}
Total Pages: {max_page}

---
""" + "".join(all_content)
    
    full_path = OUTPUT_DIR / "full_code.md"
    full_path.write_text(full_content, encoding="utf-8")
    
    console.print(f"\n[green]✓ Extracted {max_page} pages[/green]")
    console.print(f"  Individual pages: {OUTPUT_DIR}/page_XXX.md")
    console.print(f"  Full document: {full_path}")


@app.command()
def status():
    """Check extraction status and show available files."""
    
    console.print(Panel("[bold]Building Code Extraction Status[/bold]", title="Status"))
    
    # Check PDF
    if PDF_PATH.exists():
        size_mb = PDF_PATH.stat().st_size / (1024 * 1024)
        console.print(f"[green]✓[/green] Source PDF: {PDF_PATH} ({size_mb:.1f} MB)")
    else:
        console.print(f"[red]✗[/red] Source PDF not found: {PDF_PATH}")
        return
    
    # Check output directory
    if not OUTPUT_DIR.exists():
        console.print(f"[yellow]![/yellow] Output directory not created yet: {OUTPUT_DIR}")
        console.print("\nRun [cyan]python scripts/extract_building_code.py toc[/cyan] to start extraction")
        return
    
    # Check for files
    blocks_path = OUTPUT_DIR / "raw_blocks.json"
    toc_path = OUTPUT_DIR / "toc.md"
    full_path = OUTPUT_DIR / "full_code.md"
    page_files = list(OUTPUT_DIR.glob("page_*.md"))
    
    table = Table(title="Extracted Files")
    table.add_column("File")
    table.add_column("Status")
    table.add_column("Size")
    
    def file_status(path):
        if path.exists():
            size = path.stat().st_size
            if size > 1024 * 1024:
                size_str = f"{size / (1024*1024):.1f} MB"
            elif size > 1024:
                size_str = f"{size / 1024:.1f} KB"
            else:
                size_str = f"{size} B"
            return "[green]✓[/green]", size_str
        return "[red]✗[/red]", "-"
    
    status, size = file_status(blocks_path)
    table.add_row("raw_blocks.json (cache)", status, size)
    
    status, size = file_status(toc_path)
    table.add_row("toc.md", status, size)
    
    status, size = file_status(full_path)
    table.add_row("full_code.md", status, size)
    
    table.add_row(f"page_*.md ({len(page_files)} files)", 
                  "[green]✓[/green]" if page_files else "[red]✗[/red]",
                  f"{len(page_files)} pages")
    
    console.print(table)
    
    if blocks_path.exists():
        with open(blocks_path) as f:
            blocks = json.load(f)
        max_page = max(b.get("Page", 1) for b in blocks)
        console.print(f"\nDocument has [cyan]{max_page}[/cyan] pages total")
        
        if len(page_files) < max_page:
            console.print(f"[yellow]Hint:[/yellow] Run 'full' command to extract all pages")


if __name__ == "__main__":
    app()
