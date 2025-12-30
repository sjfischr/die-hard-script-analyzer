"""CLI entrypoint for splitting screenplays into scenes."""

import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from src import SCRIPT_NAME
from src.splitter import SceneSplitter
from src.utils import get_processed_path, write_jsonl, write_json, load_config

app = typer.Typer(help="Split a screenplay into individual scenes.")
console = Console()


@app.command()
def split(
    input_file: Path = typer.Option(
        None,
        "--input", "-i",
        help="Path to the screenplay text file",
    ),
    script_name: str = typer.Option(
        SCRIPT_NAME,
        "--name", "-n",
        help="Name for the script (used in output paths)",
    ),
    output_dir: Path = typer.Option(
        None,
        "--output", "-o",
        help="Output directory (defaults to processed_files/)",
    ),
) -> None:
    """Split a screenplay into scenes and generate scenes.jsonl + script_index.json."""
    config = load_config()

    # Determine input file
    if input_file is None:
        input_file = config.local_raw_path / f"{script_name}.txt"

    if not input_file.exists():
        console.print(f"[red]Error:[/red] Input file not found: {input_file}")
        raise typer.Exit(1)

    # Determine output directory
    if output_dir is None:
        output_dir = get_processed_path(script_name, Path.cwd())

    console.print(f"[bold]Splitting screenplay:[/bold] {input_file}")
    console.print(f"[bold]Output directory:[/bold] {output_dir}")

    # Split scenes
    splitter = SceneSplitter(input_file)
    scenes = splitter.split_all()

    if not scenes:
        console.print("[yellow]Warning:[/yellow] No scenes found in screenplay")
        raise typer.Exit(1)

    console.print(f"[green]Found {len(scenes)} scenes[/green]")

    # Write scenes.jsonl
    scenes_jsonl_path = output_dir / "scenes.jsonl"
    write_jsonl(scenes_jsonl_path, [s.to_dict() for s in scenes])
    console.print(f"[dim]Wrote:[/dim] {scenes_jsonl_path}")

    # Write initial script_index.json
    script_index = {
        "script_name": script_name,
        "source": str(input_file),
        "generated_at": None,  # Will be set by rollup
        "scene_count": len(scenes),
        "scenes": [
            {
                "scene_id": s.scene_id,
                "heading": s.heading,
                "scene_hash": s.scene_hash,
                "paths": {
                    "scene_md": f"scenes/{s.scene_id}/scene.md",
                    "summary_json": f"scenes/{s.scene_id}/summary.json",
                },
                "flags": {
                    "needs_vision": None,
                    "damage_level": None,
                },
            }
            for s in scenes
        ],
        "stats": {
            "needs_vision_count": 0,
            "damage_levels": {
                "none": 0,
                "low": 0,
                "moderate": 0,
                "high": 0,
                "severe": 0,
                "unknown": len(scenes),
            },
        },
    }
    index_path = output_dir / "script_index.json"
    write_json(index_path, script_index)
    console.print(f"[dim]Wrote:[/dim] {index_path}")

    # Display summary table
    table = Table(title="Scene Summary")
    table.add_column("ID", style="cyan")
    table.add_column("Heading", style="white")
    table.add_column("Chars", justify="right")

    for s in scenes[:10]:  # Show first 10
        table.add_row(
            s.scene_id,
            s.heading[:50] + "..." if len(s.heading) > 50 else s.heading,
            str(s.end_char - s.start_char),
        )

    if len(scenes) > 10:
        table.add_row("...", f"({len(scenes) - 10} more scenes)", "...")

    console.print(table)
    console.print(f"\n[bold green]✓ Split complete[/bold green]")


def main() -> None:
    """Main entrypoint."""
    app()


if __name__ == "__main__":
    main()
