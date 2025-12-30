"""CLI entrypoint for formatting all scenes to Markdown."""

import json
from pathlib import Path

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from diehard_pipeline import SCRIPT_NAME
from diehard_pipeline.formatter import format_scene_to_markdown, write_scene_markdown

app = typer.Typer(help="Format scenes from scenes.jsonl to Markdown files.")
console = Console()


def read_scenes_jsonl(jsonl_path: Path) -> list[dict]:
    """Read all scenes from a JSONL file."""
    scenes = []
    with jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                scenes.append(json.loads(line))
    return scenes


@app.command()
def format_all(
    script_name: str = typer.Option(
        SCRIPT_NAME,
        "--script-name", "-n",
        help="Name of the script",
    ),
    processed_root: Path = typer.Option(
        Path("processed_files"),
        "--processed-root", "-p",
        help="Root directory for processed files",
    ),
    force: bool = typer.Option(
        False,
        "--force", "-f",
        help="Overwrite existing scene.md files",
    ),
) -> None:
    """Format all scenes from scenes.jsonl to individual scene.md files."""
    # Paths
    script_dir = processed_root / script_name
    scenes_jsonl = script_dir / "scenes.jsonl"
    
    if not scenes_jsonl.exists():
        console.print(f"[red]Error:[/red] scenes.jsonl not found at {scenes_jsonl}")
        console.print("[dim]Run 'split_script' first to generate scene records[/dim]")
        raise typer.Exit(1)
    
    console.print(f"[bold]Formatting scenes for:[/bold] {script_name}")
    console.print(f"[dim]Reading from:[/dim] {scenes_jsonl}")
    
    # Read all scenes
    scenes = read_scenes_jsonl(scenes_jsonl)
    console.print(f"[dim]Found {len(scenes)} scenes[/dim]")
    
    written = 0
    skipped = 0
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Formatting scenes...", total=len(scenes))
        
        for scene in scenes:
            scene_id = scene.get("scene_id", "UNKNOWN")
            scene_md_path = script_dir / "scenes" / scene_id / "scene.md"
            
            # Skip if exists and not forcing
            if not force and scene_md_path.exists():
                skipped += 1
                progress.advance(task)
                continue
            
            # Write scene markdown
            write_scene_markdown(scene, script_dir)
            written += 1
            progress.advance(task)
    
    console.print(f"\n[green]✓[/green] Wrote {written} scene.md files")
    if skipped > 0:
        console.print(f"[dim]Skipped {skipped} existing files (use --force to overwrite)[/dim]")
    console.print(f"[bold green]✓ Formatting complete[/bold green]")


@app.command("single")
def format_single(
    scene_id: str = typer.Option(
        ...,
        "--scene-id", "-s",
        help="Scene ID to format (e.g., S0001)",
    ),
    script_name: str = typer.Option(
        SCRIPT_NAME,
        "--script-name", "-n",
        help="Name of the script",
    ),
    processed_root: Path = typer.Option(
        Path("processed_files"),
        "--processed-root", "-p",
        help="Root directory for processed files",
    ),
) -> None:
    """Format a single scene to Markdown."""
    script_dir = processed_root / script_name
    scenes_jsonl = script_dir / "scenes.jsonl"
    
    if not scenes_jsonl.exists():
        console.print(f"[red]Error:[/red] scenes.jsonl not found at {scenes_jsonl}")
        raise typer.Exit(1)
    
    # Find the scene
    scenes = read_scenes_jsonl(scenes_jsonl)
    scene = next((s for s in scenes if s.get("scene_id") == scene_id), None)
    
    if scene is None:
        console.print(f"[red]Error:[/red] Scene {scene_id} not found")
        raise typer.Exit(1)
    
    # Write it
    path = write_scene_markdown(scene, script_dir)
    console.print(f"[green]✓[/green] Wrote {path}")


def main() -> None:
    """Main entrypoint."""
    app()


if __name__ == "__main__":
    main()
