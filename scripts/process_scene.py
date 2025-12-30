"""CLI entrypoint for processing individual scenes."""

import sys
from pathlib import Path

import typer
from rich.console import Console

from src.diehard_pipeline import SCRIPT_NAME
from src.diehard_pipeline.splitter import SceneRecord
from src.diehard_pipeline.formatter import SceneFormatter
from src.diehard_pipeline.summarizer import SceneSummarizer
from src.diehard_pipeline.utils import (
    get_processed_path,
    get_scene_path,
    read_jsonl,
    write_json,
    ensure_dir,
    load_config,
)

app = typer.Typer(help="Process individual scenes (format + summarize).")
console = Console()


def find_scene_record(scenes_jsonl: Path, scene_id: str) -> SceneRecord | None:
    """Find a scene record by ID from scenes.jsonl."""
    for record in read_jsonl(scenes_jsonl):
        if record["scene_id"] == scene_id:
            return SceneRecord(
                scene_id=record["scene_id"],
                heading=record["heading"],
                location_type=record["location_type"],
                location=record["location"],
                time=record["time"],
                start_char=record["start_char"],
                end_char=record["end_char"],
                raw_text=record["raw_text"],
                scene_hash=record["scene_hash"],
            )
    return None


@app.command()
def process(
    scene_id: str = typer.Option(
        ...,
        "--scene-id", "-s",
        help="Scene ID to process (e.g., S0001)",
    ),
    script_name: str = typer.Option(
        SCRIPT_NAME,
        "--name", "-n",
        help="Name of the script",
    ),
    skip_summary: bool = typer.Option(
        False,
        "--skip-summary",
        help="Skip LLM summary generation (only format Markdown)",
    ),
    force: bool = typer.Option(
        False,
        "--force", "-f",
        help="Overwrite existing artifacts",
    ),
) -> None:
    """Process a single scene: generate scene.md and summary.json."""
    config = load_config()
    base_dir = Path.cwd()

    # Paths
    processed_path = get_processed_path(script_name, base_dir)
    scenes_jsonl = processed_path / "scenes.jsonl"
    scene_path = get_scene_path(script_name, scene_id, base_dir)

    # Check prerequisites
    if not scenes_jsonl.exists():
        console.print(f"[red]Error:[/red] scenes.jsonl not found at {scenes_jsonl}")
        console.print("[dim]Run 'split_scenes' first to generate scene records[/dim]")
        raise typer.Exit(1)

    # Find scene
    scene = find_scene_record(scenes_jsonl, scene_id)
    if scene is None:
        console.print(f"[red]Error:[/red] Scene {scene_id} not found in {scenes_jsonl}")
        raise typer.Exit(1)

    console.print(f"[bold]Processing scene:[/bold] {scene_id}")
    console.print(f"[dim]Heading:[/dim] {scene.heading}")

    # Check existing artifacts
    scene_md_path = scene_path / "scene.md"
    summary_json_path = scene_path / "summary.json"

    if not force and scene_md_path.exists() and summary_json_path.exists():
        console.print(f"[yellow]Skipping:[/yellow] Artifacts already exist (use --force to overwrite)")
        raise typer.Exit(0)

    # Ensure output directory
    ensure_dir(scene_path)

    # Format scene as Markdown
    formatter = SceneFormatter()
    formatted = formatter.format(scene)
    scene_md_path.write_text(formatted.markdown, encoding="utf-8")
    console.print(f"[green]✓[/green] Wrote {scene_md_path}")

    # Generate summary (unless skipped)
    if not skip_summary:
        summarizer = SceneSummarizer(model_id=config.bedrock_model_id)
        summary = summarizer.summarize(scene, f"{script_name}.txt")
        write_json(summary_json_path, summary.to_dict())
        console.print(f"[green]✓[/green] Wrote {summary_json_path}")
    else:
        console.print(f"[dim]Skipped summary generation[/dim]")

    console.print(f"\n[bold green]✓ Scene {scene_id} processed[/bold green]")


@app.command("batch")
def process_batch(
    script_name: str = typer.Option(
        SCRIPT_NAME,
        "--name", "-n",
        help="Name of the script",
    ),
    start: int = typer.Option(
        1,
        "--start",
        help="Starting scene number",
    ),
    end: int = typer.Option(
        None,
        "--end",
        help="Ending scene number (inclusive)",
    ),
    skip_summary: bool = typer.Option(
        False,
        "--skip-summary",
        help="Skip LLM summary generation",
    ),
    force: bool = typer.Option(
        False,
        "--force", "-f",
        help="Overwrite existing artifacts",
    ),
) -> None:
    """Process a batch of scenes."""
    from src.diehard_pipeline import format_scene_id

    config = load_config()
    base_dir = Path.cwd()

    processed_path = get_processed_path(script_name, base_dir)
    scenes_jsonl = processed_path / "scenes.jsonl"

    if not scenes_jsonl.exists():
        console.print(f"[red]Error:[/red] scenes.jsonl not found")
        raise typer.Exit(1)

    # Count scenes
    scene_count = sum(1 for _ in read_jsonl(scenes_jsonl))
    if end is None:
        end = scene_count

    console.print(f"[bold]Processing scenes {start} to {end}[/bold]")

    success = 0
    skipped = 0
    failed = 0

    for i in range(start, end + 1):
        scene_id = format_scene_id(i)
        scene = find_scene_record(scenes_jsonl, scene_id)

        if scene is None:
            console.print(f"[yellow]Skip:[/yellow] {scene_id} not found")
            skipped += 1
            continue

        scene_path = get_scene_path(script_name, scene_id, base_dir)
        scene_md_path = scene_path / "scene.md"
        summary_json_path = scene_path / "summary.json"

        if not force and scene_md_path.exists():
            console.print(f"[dim]Skip:[/dim] {scene_id} (exists)")
            skipped += 1
            continue

        try:
            ensure_dir(scene_path)

            formatter = SceneFormatter()
            formatted = formatter.format(scene)
            scene_md_path.write_text(formatted.markdown, encoding="utf-8")

            if not skip_summary:
                summarizer = SceneSummarizer(model_id=config.bedrock_model_id)
                summary = summarizer.summarize(scene, f"{script_name}.txt")
                write_json(summary_json_path, summary.to_dict())

            console.print(f"[green]✓[/green] {scene_id}")
            success += 1
        except Exception as e:
            console.print(f"[red]✗[/red] {scene_id}: {e}")
            failed += 1

    console.print(f"\n[bold]Results:[/bold] {success} processed, {skipped} skipped, {failed} failed")


def main() -> None:
    """Main entrypoint."""
    app()


if __name__ == "__main__":
    main()
