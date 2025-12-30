#!/usr/bin/env python
"""CLI for scanning manually added vision assets.

This script scans for video clips and frames placed in vision/ folders
under each scene directory and creates vision.json files for downstream
vision model processing.

NO vision models are invoked by this script.
"""

import sys

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from diehard_pipeline.config import DEFAULT_OUTPUT_ROOT, DEFAULT_SCRIPT_NAME
from diehard_pipeline.vision_placeholders import scan_for_manual_vision_assets

app = typer.Typer(
    name="vision_scan",
    help="Scan for manually added vision assets (Clipchamp workflow)",
)
console = Console()
err_console = Console(stderr=True)


@app.command()
def main(
    script_name: str = typer.Option(
        DEFAULT_SCRIPT_NAME,
        "--script-name",
        "-s",
        help="Name of the script to process",
    ),
    out_root: str = typer.Option(
        DEFAULT_OUTPUT_ROOT,
        "--out-root",
        "-o",
        help="Root output directory",
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        help="Show detailed output",
    ),
) -> None:
    """Scan for manually extracted video clips and frames.

    This script looks for vision/ folders under each scene directory.
    If found, it creates vision.json with:

    - scene_id
    - assets_found (relative paths to clips/frames)
    - status: "ready_for_vision_model"
    - requested_questions (copied from summary.json.vision.look_for)

    NO vision models are invoked.
    """
    try:
        console.print(f"\n[bold]Scanning for vision assets:[/bold] {script_name}")
        console.print(f"[dim]Output root: {out_root}[/dim]")
        console.print(f"[dim]Looking in: {out_root}/{script_name}/scenes/*/vision/[/dim]\n")

        # Run the scan
        results = scan_for_manual_vision_assets(script_name, out_root)

        # Display results
        if verbose and results["scenes"]:
            # Show detailed table
            scene_table = Table(title="Scenes with Vision Assets")
            scene_table.add_column("Scene ID", style="cyan")
            scene_table.add_column("Status", style="green")

            for scene_id in results["scenes"]:
                scene_table.add_row(scene_id, "ready_for_vision_model")

            console.print(scene_table)
            console.print()

        # Summary stats
        stats_table = Table(title="Scan Results", show_header=False)
        stats_table.add_column("Metric", style="bold")
        stats_table.add_column("Value", justify="right")

        stats_table.add_row("Scenes Scanned", str(results["scenes_scanned"]))
        stats_table.add_row("Scenes with Assets", str(results["scenes_with_assets"]))
        stats_table.add_row("Total Assets Found", str(results["total_assets"]))

        console.print(stats_table)
        console.print()

        if results["scenes_with_assets"] > 0:
            console.print(Panel(
                f"[green]✓[/green] Created/updated vision.json for {results['scenes_with_assets']} scene(s)",
                title="[green]Success[/green]",
            ))
        else:
            console.print(Panel(
                "[yellow]No vision assets found.[/yellow]\n\n"
                "To add vision assets:\n"
                f"1. Create folder: {out_root}/{script_name}/scenes/<scene_id>/vision/\n"
                "2. Add clips (*.mp4) or frames (*.jpg, *.png) to the folder\n"
                "3. Run this script again",
                title="[yellow]No Assets[/yellow]",
            ))

    except Exception as e:
        err_console.print(f"\n[red]Error:[/red] {type(e).__name__}: {e}")
        sys.exit(1)


if __name__ == "__main__":
    app()
