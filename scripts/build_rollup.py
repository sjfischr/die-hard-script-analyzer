#!/usr/bin/env python
"""CLI for building the script rollup index.

This is a fully deterministic process that aggregates all summary.json
files and builds script_index.json with aggregate statistics.

NO LLM calls are made by this script.
"""

import sys

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from diehard_pipeline.config import DEFAULT_OUTPUT_ROOT, DEFAULT_SCRIPT_NAME
from diehard_pipeline.rollup import build_script_index, write_script_index
from diehard_pipeline.validators import ValidationError

app = typer.Typer(
    name="build_rollup",
    help="Build script_index.json from all scene summaries (deterministic, no LLM)",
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
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        "-n",
        help="Show what would be written without writing",
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        help="Show detailed statistics",
    ),
) -> None:
    """Build the script_index.json rollup from all scene summaries.

    This process is fully deterministic and makes NO LLM calls.
    It reads all summary.json files and aggregates:

    - Scene count
    - Per-scene flags (needs_vision, damage_level)
    - Aggregate statistics (needs_vision_count, damage histogram)
    """
    try:
        # Build the index
        console.print(f"\n[bold]Building rollup index for:[/bold] {script_name}")
        console.print(f"[dim]Output root: {out_root}[/dim]\n")

        script_index = build_script_index(script_name, out_root)

        # Display summary
        stats = script_index["stats"]

        if verbose:
            # Show detailed scene table
            scene_table = Table(title="Scene Summary", show_lines=False)
            scene_table.add_column("Scene ID", style="cyan")
            scene_table.add_column("Vision", justify="center")
            scene_table.add_column("Damage", justify="center")
            scene_table.add_column("Heading", max_width=50)

            for scene in script_index["scenes"][:20]:  # Show first 20
                flags = scene.get("flags", {})
                vision = "✓" if flags.get("needs_vision") else "—"
                damage = flags.get("damage_level") or "—"

                # Color damage levels
                damage_colors = {
                    "none": "green",
                    "low": "yellow",
                    "moderate": "orange1",
                    "high": "red",
                    "severe": "bold red",
                }
                damage_style = damage_colors.get(damage, "dim")

                scene_table.add_row(
                    scene["scene_id"],
                    vision,
                    f"[{damage_style}]{damage}[/{damage_style}]",
                    scene["heading"][:50] + "..." if len(scene["heading"]) > 50 else scene["heading"],
                )

            if len(script_index["scenes"]) > 20:
                scene_table.add_row("...", "...", "...", f"[dim]({len(script_index['scenes']) - 20} more scenes)[/dim]")

            console.print(scene_table)
            console.print()

        # Stats table
        stats_table = Table(title="Aggregate Statistics", show_header=False)
        stats_table.add_column("Metric", style="bold")
        stats_table.add_column("Value", justify="right")

        stats_table.add_row("Total Scenes", str(script_index["scene_count"]))
        stats_table.add_row("Processed", str(stats["processed_count"]))
        stats_table.add_row("Unprocessed", str(stats["unprocessed_count"]))
        stats_table.add_row("Needs Vision", str(stats["needs_vision_count"]))
        stats_table.add_row("", "")

        # Damage histogram
        damage_colors = {
            "none": "green",
            "low": "yellow",
            "moderate": "orange1",
            "high": "red",
            "severe": "bold red",
        }
        for level, count in stats["damage_levels"].items():
            style = damage_colors.get(level, "")
            stats_table.add_row(f"  [{style}]{level.title()}[/{style}]", str(count))

        console.print(stats_table)
        console.print()

        if dry_run:
            console.print("[yellow]Dry run - no files written[/yellow]")
            console.print(Panel(
                f"Would write to: {out_root}/{script_name}/script_index.json",
                title="[yellow]Dry Run[/yellow]",
            ))
        else:
            # Write the index
            index_path = write_script_index(script_name, out_root)
            console.print(Panel(
                f"[green]✓[/green] Written to: {index_path}",
                title="[green]Success[/green]",
            ))

    except ValidationError as e:
        err_console.print(f"\n[red]Validation Error:[/red]")
        for error in e.errors[:5]:
            err_console.print(f"  • {error}")
        sys.exit(1)

    except FileNotFoundError as e:
        err_console.print(f"\n[red]Error:[/red] {e}")
        sys.exit(1)

    except Exception as e:
        err_console.print(f"\n[red]Error:[/red] {type(e).__name__}: {e}")
        sys.exit(1)


if __name__ == "__main__":
    app()
