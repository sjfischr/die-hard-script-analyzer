#!/usr/bin/env python3
"""Vision analysis CLI - Analyze video clips with Claude 4.5 Sonnet vision.

This script:
1. Discovers scenes with video assets in their vision/ folders
2. Extracts frames using ffmpeg (1 frame/sec by default)
3. Sends frames to Claude 4.5 Sonnet for forensic building damage analysis
4. Updates vision.json with findings

Usage:
    # Analyze all scenes with vision assets
    python scripts/vision_analyze.py --script-name die-hard-script

    # Analyze specific scenes
    python scripts/vision_analyze.py --script-name die-hard-script --scene-id S0079

    # Force re-analysis of already processed scenes
    python scripts/vision_analyze.py --script-name die-hard-script --force

Requires ffmpeg in tools/ folder or in PATH.
"""

import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.table import Table

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from diehard_pipeline.config import DEFAULT_OUTPUT_ROOT, DEFAULT_SCRIPT_NAME
from diehard_pipeline.vision_analyzer import (
    analyze_scene_vision,
    discover_scenes_for_vision_analysis,
    get_ffmpeg_path,
    DEFAULT_FPS,
    DEFAULT_MAX_FRAMES,
)

app = typer.Typer(help="Analyze video clips with Claude 4.5 Sonnet vision model")
console = Console()
err_console = Console(stderr=True)


def check_ffmpeg() -> bool:
    """Check if ffmpeg is available."""
    import subprocess
    
    ffmpeg_path = get_ffmpeg_path()
    try:
        result = subprocess.run(
            [ffmpeg_path, "-version"],
            capture_output=True,
            timeout=5,
        )
        return result.returncode == 0
    except Exception:
        return False


@app.command()
def analyze(
    script_name: str = typer.Option(
        DEFAULT_SCRIPT_NAME,
        "--script-name", "-s",
        help="Name of the script to analyze",
    ),
    out_root: str = typer.Option(
        DEFAULT_OUTPUT_ROOT,
        "--out-root", "-o",
        help="Root output directory",
    ),
    scene_id: str | None = typer.Option(
        None,
        "--scene-id",
        help="Specific scene ID to analyze (e.g., S0079). If not provided, analyzes all ready scenes.",
    ),
    model_tier: str = typer.Option(
        "sonnet",
        "--model-tier", "-m",
        help="Model tier to use (haiku, sonnet, opus)",
    ),
    fps: float = typer.Option(
        DEFAULT_FPS,
        "--fps",
        help="Frames per second to extract from videos",
    ),
    max_frames: int = typer.Option(
        DEFAULT_MAX_FRAMES,
        "--max-frames",
        help="Maximum frames to extract per video",
    ),
    force: bool = typer.Option(
        False,
        "--force", "-f",
        help="Re-analyze scenes even if already processed",
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose", "-v",
        help="Print detailed progress information",
    ),
):
    """Analyze video clips in vision/ folders using Claude vision model."""
    
    # Check ffmpeg
    if not check_ffmpeg():
        err_console.print(
            "[red]Error:[/red] ffmpeg not found. "
            "Please install ffmpeg or place ffmpeg.exe in the tools/ folder."
        )
        raise typer.Exit(1)
    
    # Show configuration
    console.print(Panel(
        f"[bold]Vision Analysis[/bold]\n\n"
        f"Script: {script_name}\n"
        f"Output: {out_root}/{script_name}/\n"
        f"Model: {model_tier}\n"
        f"FPS: {fps}\n"
        f"Max Frames: {max_frames}\n"
        f"Force: {force}",
        title="Configuration",
    ))
    
    # Determine scenes to analyze
    if scene_id:
        scenes = [scene_id]
        console.print(f"\nAnalyzing specific scene: [cyan]{scene_id}[/cyan]")
    else:
        scenes = discover_scenes_for_vision_analysis(out_root, script_name)
        if not scenes:
            console.print("\n[yellow]No scenes with vision assets found.[/yellow]")
            console.print(
                "To add vision assets, place video clips in:\n"
                f"  {out_root}/{script_name}/scenes/<scene_id>/vision/"
            )
            raise typer.Exit(0)
        
        console.print(f"\nFound [cyan]{len(scenes)}[/cyan] scene(s) with vision assets:")
        for s in scenes:
            console.print(f"  • {s}")
    
    # Process each scene
    results = []
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Analyzing scenes...", total=len(scenes))
        
        for scene in scenes:
            progress.update(task, description=f"Analyzing {scene}...")
            
            if verbose:
                console.print(f"\n[bold]Processing {scene}[/bold]")
            
            result = analyze_scene_vision(
                scene_id=scene,
                out_root=out_root,
                script_name=script_name,
                model_tier=model_tier,
                fps=fps,
                max_frames=max_frames,
                verbose=verbose,
            )
            
            results.append(result)
            progress.advance(task)
    
    # Show results summary
    console.print("\n")
    
    table = Table(title="Vision Analysis Results")
    table.add_column("Scene ID", style="cyan")
    table.add_column("Status")
    table.add_column("Frames", justify="right")
    table.add_column("Videos", justify="right")
    table.add_column("Findings", justify="right")
    table.add_column("Duration", justify="right")
    
    completed = 0
    failed = 0
    
    for r in results:
        if r.status == "completed":
            status_str = "[green]✓ completed[/green]"
            completed += 1
        elif r.status == "error":
            status_str = f"[red]✗ error[/red]"
            failed += 1
        else:
            status_str = f"[yellow]{r.status}[/yellow]"
            failed += 1
        
        table.add_row(
            r.scene_id,
            status_str,
            str(r.frames_analyzed),
            str(len(r.videos_processed)),
            str(len(r.findings)),
            f"{r.duration_seconds:.1f}s",
        )
    
    console.print(table)
    
    # Show errors if any
    errors = [r for r in results if r.error]
    if errors:
        console.print("\n[red]Errors:[/red]")
        for r in errors:
            console.print(f"  {r.scene_id}: {r.error}")
    
    # Summary
    console.print(f"\n[bold]Summary:[/bold] {completed} completed, {failed} failed")
    
    if completed > 0:
        console.print(
            f"\nVision analysis results written to:\n"
            f"  {out_root}/{script_name}/scenes/<scene_id>/vision.json"
        )


@app.command()
def list_ready(
    script_name: str = typer.Option(
        DEFAULT_SCRIPT_NAME,
        "--script-name", "-s",
        help="Name of the script",
    ),
    out_root: str = typer.Option(
        DEFAULT_OUTPUT_ROOT,
        "--out-root", "-o",
        help="Root output directory",
    ),
):
    """List scenes that have vision assets ready for analysis."""
    
    scenes = discover_scenes_for_vision_analysis(out_root, script_name)
    
    if not scenes:
        console.print("[yellow]No scenes with vision assets found.[/yellow]")
        console.print(
            "\nTo add vision assets, place video clips in:\n"
            f"  {out_root}/{script_name}/scenes/<scene_id>/vision/"
        )
        return
    
    table = Table(title="Scenes Ready for Vision Analysis")
    table.add_column("Scene ID", style="cyan")
    table.add_column("Vision Dir")
    
    for scene in scenes:
        vision_dir = Path(out_root) / script_name / "scenes" / scene / "vision"
        assets = [f.name for f in vision_dir.iterdir() if f.is_file() and not f.name.startswith("frame_")]
        table.add_row(scene, ", ".join(assets[:3]) + ("..." if len(assets) > 3 else ""))
    
    console.print(table)
    console.print(f"\n[bold]{len(scenes)}[/bold] scene(s) ready for analysis")


@app.command()
def check_ffmpeg_cmd():
    """Check if ffmpeg is available and show its path."""
    
    ffmpeg_path = get_ffmpeg_path()
    console.print(f"FFmpeg path: [cyan]{ffmpeg_path}[/cyan]")
    
    if check_ffmpeg():
        console.print("[green]✓ ffmpeg is available[/green]")
    else:
        console.print("[red]✗ ffmpeg not found or not working[/red]")
        console.print(
            "\nTo fix, either:\n"
            "  1. Place ffmpeg.exe in the tools/ folder, or\n"
            "  2. Add ffmpeg to your PATH, or\n"
            "  3. Set FFMPEG_PATH environment variable"
        )
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
