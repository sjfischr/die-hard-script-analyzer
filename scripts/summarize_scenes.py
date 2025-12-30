#!/usr/bin/env python
"""CLI for summarizing screenplay scenes using AWS Bedrock.

Example usage:
    # Process all scenes with default settings (sonnet model)
    python scripts/summarize_scenes.py --script-name die-hard-script

    # Process with verbose logging
    python scripts/summarize_scenes.py --script-name die-hard-script --verbose

    # Process a single scene
    python scripts/summarize_scenes.py --script-name die-hard-script --scene-id S0001 --verbose

    # Use a different model tier
    python scripts/summarize_scenes.py --script-name die-hard-script --model-tier haiku

    # Process first N scenes
    python scripts/summarize_scenes.py --script-name die-hard-script --max-scenes 5 --verbose
"""

import sys
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from diehard_pipeline.config import DEFAULT_MODEL_TIER, DEFAULT_OUTPUT_ROOT, DEFAULT_SCRIPT_NAME, ModelTier
from diehard_pipeline.summarize import SceneStatus, summarize_script

app = typer.Typer(
    help="Summarize screenplay scenes using AWS Bedrock and the Strands agent framework.",
    add_completion=False,
)
console = Console()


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
    model_tier: str = typer.Option(
        DEFAULT_MODEL_TIER,
        "--model-tier",
        "-m",
        help="Model tier to use: haiku (fast), sonnet (default), opus (best)",
    ),
    scene_id: Optional[str] = typer.Option(
        None,
        "--scene-id",
        "-i",
        help="Process only this scene ID (e.g., S0001)",
    ),
    max_scenes: Optional[int] = typer.Option(
        None,
        "--max-scenes",
        "-n",
        help="Maximum number of scenes to process",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Force reprocessing even if summary exists with same hash",
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        help="Enable verbose output with agent execution traces",
    ),
) -> None:
    """Process screenplay scenes and generate structured summaries.

    Reads scenes from processed_files/<script_name>/scenes.jsonl and generates
    validated summary.json files for each scene using AWS Bedrock.

    The agent produces structured summaries including:
    - Plot summary with logline, beats, and character list
    - Vision requirements (what to verify visually)
    - Structural damage assessment with confidence scores
    - Traceability with key quotes

    Summaries are cached by scene hash for idempotency.
    """
    # Validate model tier
    valid_tiers = ["haiku", "sonnet", "opus"]
    if model_tier not in valid_tiers:
        console.print(
            f"[red]Error:[/red] Invalid model tier '{model_tier}'. "
            f"Valid options: {', '.join(valid_tiers)}"
        )
        raise typer.Exit(1)

    # Print header
    console.print()
    console.print("[bold cyan]Scene Summarization Pipeline[/bold cyan]")
    console.print(f"  Script: [green]{script_name}[/green]")
    console.print(f"  Model:  [green]{model_tier}[/green]")
    if scene_id:
        console.print(f"  Scene:  [green]{scene_id}[/green]")
    if max_scenes:
        console.print(f"  Limit:  [green]{max_scenes} scenes[/green]")
    if force:
        console.print("  Mode:   [yellow]Force reprocessing[/yellow]")
    if verbose:
        console.print("  Output: [yellow]Verbose mode enabled[/yellow]")
    console.print()

    try:
        # Run the summarization
        stats = summarize_script(
            script_name=script_name,
            out_root=out_root,
            model_tier=model_tier,  # type: ignore
            scene_id=scene_id,
            max_scenes=max_scenes,
            force=force,
            verbose=verbose,
        )

        # Print summary table
        console.print()
        table = Table(title="Processing Summary")
        table.add_column("Status", style="cyan")
        table.add_column("Count", justify="right", style="green")

        for status in SceneStatus:
            count = stats.get(status.value, 0)
            style = {
                SceneStatus.SKIP: "dim",
                SceneStatus.WRITE: "green",
                SceneStatus.RETRY: "yellow",
                SceneStatus.FAIL: "red",
            }.get(status, "white")
            table.add_row(status.value, str(count), style=style)

        total = sum(stats.values())
        table.add_row("─" * 8, "─" * 5)
        table.add_row("TOTAL", str(total), style="bold")

        console.print(table)

        # Exit with error code if any failures
        if stats.get(SceneStatus.FAIL.value, 0) > 0:
            raise typer.Exit(1)

    except FileNotFoundError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)

    except Exception as e:
        console.print(f"[red]Error:[/red] {type(e).__name__}: {e}")
        if verbose:
            import traceback
            console.print(traceback.format_exc())
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
