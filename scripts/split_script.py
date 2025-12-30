"""CLI entrypoint for splitting screenplays into scenes."""

import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from src.diehard_pipeline import SCRIPT_NAME
from src.diehard_pipeline.splitter import split_script_to_scenes, SceneSplitter

app = typer.Typer(help="Split a screenplay into individual scenes.")
console = Console()


@app.command()
def split(
    input_file: Path = typer.Option(
        ...,
        "--input", "-i",
        help="Path to the screenplay text file",
    ),
    script_name: str = typer.Option(
        SCRIPT_NAME,
        "--script-name", "-n",
        help="Name for the script (used in output paths)",
    ),
    out_root: Path = typer.Option(
        Path("processed_files"),
        "--out-root", "-o",
        help="Root output directory",
    ),
) -> None:
    """Split a screenplay into scenes and generate scenes.jsonl + script_index.json."""
    if not input_file.exists():
        console.print(f"[red]Error:[/red] Input file not found: {input_file}")
        raise typer.Exit(1)

    console.print(f"[bold]Splitting screenplay:[/bold] {input_file}")
    console.print(f"[bold]Script name:[/bold] {script_name}")
    console.print(f"[bold]Output root:[/bold] {out_root}")

    # Split scenes using the main function
    scenes, scenes_jsonl_path, index_path = split_script_to_scenes(
        input_path=input_file,
        out_dir=out_root,
        script_name=script_name,
    )

    if not scenes:
        console.print("[yellow]Warning:[/yellow] No scenes found in screenplay")
        raise typer.Exit(1)

    console.print(f"[green]Found {len(scenes)} scenes[/green]")
    console.print(f"[dim]Wrote:[/dim] {scenes_jsonl_path}")
    console.print(f"[dim]Wrote:[/dim] {index_path}")

    # Display summary table
    table = Table(title="Scene Summary")
    table.add_column("ID", style="cyan")
    table.add_column("Heading", style="white")
    table.add_column("Start", justify="right")
    table.add_column("End", justify="right")
    table.add_column("Chars", justify="right")

    for s in scenes[:10]:  # Show first 10
        table.add_row(
            s.scene_id,
            s.heading[:40] + "..." if len(s.heading) > 40 else s.heading,
            str(s.start_char),
            str(s.end_char),
            str(s.end_char - s.start_char),
        )

    if len(scenes) > 10:
        table.add_row("...", f"({len(scenes) - 10} more scenes)", "...", "...", "...")

    console.print(table)
    console.print(f"\n[bold green]✓ Split complete[/bold green]")


def main() -> None:
    """Main entrypoint."""
    app()


if __name__ == "__main__":
    main()
