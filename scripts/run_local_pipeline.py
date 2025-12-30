#!/usr/bin/env python
"""End-to-end local pipeline runner.

Executes the full Die Hard analysis pipeline locally:
1. Split scenes (deterministic)
2. Format Markdown (deterministic)
3. Summarize scenes (Strands agent with Bedrock)
4. Build rollup index (deterministic)
5. Scan for manual vision assets (deterministic)
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from diehard_pipeline.config import DEFAULT_MODEL_TIER, DEFAULT_OUTPUT_ROOT, ModelTier
from diehard_pipeline.formatter import write_scene_markdown
from diehard_pipeline.logging import (
    Action,
    BedrockCallGuard,
    PipelineLogger,
    Stage,
)
from diehard_pipeline.rollup import build_script_index, write_script_index
from diehard_pipeline.splitter import split_script_to_scenes
from diehard_pipeline.summarize import read_scenes_jsonl, summarize_script
from diehard_pipeline.vision_placeholders import scan_for_manual_vision_assets

app = typer.Typer(
    name="run_local_pipeline",
    help="Run the full Die Hard analysis pipeline locally",
)
console = Console()
err_console = Console(stderr=True)


def print_stage_header(stage_num: int, stage_name: str, verbose: bool) -> None:
    """Print a stage header."""
    console.print(f"\n[bold cyan]{'=' * 60}[/bold cyan]")
    console.print(f"[bold cyan]  Stage {stage_num}: {stage_name}[/bold cyan]")
    console.print(f"[bold cyan]{'=' * 60}[/bold cyan]\n")


def print_strands_marker(start: bool, verbose: bool) -> None:
    """Print Strands agent demarcation markers."""
    if verbose:
        marker = "START" if start else "END"
        console.print(f"\n[bold magenta]{'=' * 20} STRANDS AGENT {marker} {'=' * 20}[/bold magenta]\n")


@app.command()
def main(
    input_file: str = typer.Option(
        ...,
        "--input",
        "-i",
        help="Path to the input screenplay .txt file",
    ),
    script_name: str = typer.Option(
        ...,
        "--script-name",
        "-s",
        help="Name identifier for the script (e.g., 'die-hard-script')",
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
        help="Model tier for summarization: haiku, sonnet, or opus",
    ),
    max_scenes: int | None = typer.Option(
        None,
        "--max-scenes",
        help="Maximum number of scenes to process (for testing)",
    ),
    scene_id: str | None = typer.Option(
        None,
        "--scene-id",
        help="Process only this specific scene ID",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Force reprocessing even if summaries exist",
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        help="Enable verbose output with Strands agent markers",
    ),
    skip_summarize: bool = typer.Option(
        False,
        "--skip-summarize",
        help="Skip summarization stage (for testing without AWS credentials)",
    ),
    max_bedrock_calls: int | None = typer.Option(
        None,
        "--max-bedrock-calls",
        help="Maximum Bedrock API calls allowed (fail fast if exceeded)",
    ),
    json_logs: bool = typer.Option(
        False,
        "--json-logs",
        help="Output structured JSON logs to stderr",
    ),
) -> None:
    """Run the full Die Hard screenplay analysis pipeline.

    This script executes all stages in sequence:

    1. SPLIT: Parse screenplay into scene units
    2. FORMAT: Generate Markdown for each scene
    3. SUMMARIZE: Use Strands agent to generate summary.json (requires AWS)
    4. ROLLUP: Build script_index.json with aggregate stats
    5. VISION: Scan for manually added vision assets
    """
    start_time = datetime.now(timezone.utc)

    # Initialize observability
    logger = PipelineLogger(verbose=verbose, json_output=json_logs, console=console)
    guard = BedrockCallGuard(max_calls=max_bedrock_calls)

    # Validate inputs
    input_path = Path(input_file)
    if not input_path.exists():
        err_console.print(f"[red]Error:[/red] Input file not found: {input_file}")
        sys.exit(1)

    if model_tier not in ("haiku", "sonnet", "opus"):
        err_console.print(f"[red]Error:[/red] Invalid model tier: {model_tier}")
        err_console.print("Valid options: haiku, sonnet, opus")
        sys.exit(1)

    # Print header
    header_text = (
        f"[bold]Die Hard Analysis Pipeline[/bold]\n\n"
        f"Input: {input_file}\n"
        f"Script Name: {script_name}\n"
        f"Output: {out_root}/{script_name}/\n"
        f"Model Tier: {model_tier}\n"
        f"Max Scenes: {max_scenes or 'all'}\n"
        f"Scene ID: {scene_id or 'all'}\n"
        f"Verbose: {verbose}"
    )
    if max_bedrock_calls is not None:
        header_text += f"\nMax Bedrock Calls: {max_bedrock_calls}"
    
    console.print(Panel(
        header_text,
        title="[cyan]Pipeline Configuration[/cyan]",
    ))

    try:
        # ================================================================
        # Stage 1: Split Scenes
        # ================================================================
        print_stage_header(1, "Split Scenes (Deterministic)", verbose)
        logger.log_stage_start(Stage.SPLIT)

        scenes, jsonl_path, index_path = split_script_to_scenes(
            input_path=input_path,
            out_dir=out_root,
            script_name=script_name,
        )

        logger.log_write(Stage.SPLIT, artifact=str(jsonl_path))
        logger.log_stage_complete(Stage.SPLIT, scene_count=len(scenes))

        console.print(f"[green]✓[/green] Split {len(scenes)} scenes")
        console.print(f"  → {jsonl_path}")
        console.print(f"  → {index_path}")

        # ================================================================
        # Stage 2: Format Markdown
        # ================================================================
        print_stage_header(2, "Format Markdown (Deterministic)", verbose)
        logger.log_stage_start(Stage.FORMAT)

        out_dir = Path(out_root) / script_name
        formatted_count = 0

        # Determine which scenes to process
        scenes_to_format = scenes
        if scene_id:
            scenes_to_format = [s for s in scenes if s.scene_id == scene_id]
        elif max_scenes:
            scenes_to_format = scenes[:max_scenes]

        for scene in scenes_to_format:
            scene_dict = scene.to_dict()
            md_path = write_scene_markdown(scene_dict, out_dir)
            formatted_count += 1
            logger.log_write(Stage.FORMAT, scene_id=scene.scene_id, artifact="scene.md")
            if verbose:
                console.print(f"  → {md_path.relative_to(out_dir)}")

        logger.log_stage_complete(Stage.FORMAT, scenes_formatted=formatted_count)
        console.print(f"[green]✓[/green] Formatted {formatted_count} scene(s) to Markdown")

        # ================================================================
        # Stage 3: Summarize Scenes (Strands Agent)
        # ================================================================
        print_stage_header(3, "Summarize Scenes (Strands Agent)", verbose)
        logger.log_stage_start(Stage.SUMMARIZE)

        if skip_summarize:
            console.print("[yellow]⏭️ Skipping summarization (--skip-summarize)[/yellow]")
            summarize_stats = {"SKIP": 0, "WRITE": 0, "RETRY": 0, "FAIL": 0}
            logger.log_skip(Stage.SUMMARIZE, reason="--skip-summarize flag")
        else:
            print_strands_marker(start=True, verbose=verbose)

            summarize_stats = summarize_script(
                script_name=script_name,
                out_root=out_root,
                model_tier=model_tier,  # type: ignore
                scene_id=scene_id,
                max_scenes=max_scenes,
                force=force,
                verbose=verbose,
                logger=logger,
                guard=guard,
            )

            print_strands_marker(start=False, verbose=verbose)

            console.print(f"[green]✓[/green] Summarization complete:")
            console.print(f"  • Written: {summarize_stats.get('WRITE', 0)}")
            console.print(f"  • Skipped: {summarize_stats.get('SKIP', 0)}")
            console.print(f"  • Retried: {summarize_stats.get('RETRY', 0)}")
            console.print(f"  • Failed: {summarize_stats.get('FAIL', 0)}")
            
            # Log Bedrock call stats
            if guard.call_count > 0:
                console.print(f"  • Bedrock Calls: {guard.call_count}")
                if verbose and guard.total_input_tokens > 0:
                    console.print(f"  • Total Tokens: {guard.total_input_tokens + guard.total_output_tokens:,}")

        logger.log_stage_complete(Stage.SUMMARIZE, **summarize_stats)

        # ================================================================
        # Stage 4: Build Rollup Index
        # ================================================================
        print_stage_header(4, "Build Rollup Index (Deterministic)", verbose)
        logger.log_stage_start(Stage.ROLLUP)

        rollup_index = build_script_index(script_name, out_root)
        rollup_path = write_script_index(script_name, out_root)

        logger.log_write(Stage.ROLLUP, artifact="script_index.json")
        logger.log_stage_complete(Stage.ROLLUP)

        console.print(f"[green]✓[/green] Built rollup index")
        console.print(f"  → {rollup_path}")
        console.print(f"  • Processed: {rollup_index['stats']['processed_count']}")
        console.print(f"  • Unprocessed: {rollup_index['stats']['unprocessed_count']}")

        # ================================================================
        # Stage 5: Scan for Vision Assets
        # ================================================================
        print_stage_header(5, "Scan Vision Assets (Deterministic)", verbose)
        logger.log_stage_start(Stage.VISION)

        vision_results = scan_for_manual_vision_assets(script_name, out_root)

        logger.log_stage_complete(Stage.VISION, **vision_results)

        console.print(f"[green]✓[/green] Vision asset scan complete")
        console.print(f"  • Scenes with assets: {vision_results['scenes_with_assets']}")
        console.print(f"  • Total assets found: {vision_results['total_assets']}")

        # ================================================================
        # Final Summary
        # ================================================================
        end_time = datetime.now(timezone.utc)
        duration = (end_time - start_time).total_seconds()
        duration_ms = int(duration * 1000)

        logger.log_stage_complete(Stage.PIPELINE, duration_ms=duration_ms)

        console.print(f"\n[bold cyan]{'=' * 60}[/bold cyan]")
        console.print(f"[bold cyan]  Pipeline Complete[/bold cyan]")
        console.print(f"[bold cyan]{'=' * 60}[/bold cyan]\n")

        # Summary table
        summary_table = Table(title="Pipeline Summary", show_header=False)
        summary_table.add_column("Metric", style="bold")
        summary_table.add_column("Value", justify="right")

        summary_table.add_row("Total Scenes", str(rollup_index["scene_count"]))
        summary_table.add_row("Scenes Flagged for Vision", str(rollup_index["stats"]["needs_vision_count"]))
        summary_table.add_row("Model Tier Used", model_tier)
        summary_table.add_row("Duration", f"{duration:.1f}s")
        if guard.call_count > 0:
            summary_table.add_row("Bedrock Calls", str(guard.call_count))
            if max_bedrock_calls:
                summary_table.add_row("Max Allowed", str(max_bedrock_calls))

        console.print(summary_table)
        console.print()

        # Color mapping for damage levels (used in both tables)
        damage_colors = {
            "none": "green",
            "low": "yellow",
            "moderate": "orange1",
            "high": "red",
            "severe": "bold red",
        }

        # Top 10 scenes with highest damage
        damage_priority = {"severe": 5, "high": 4, "moderate": 3, "low": 2, "none": 1}

        scenes_with_damage = [
            (s["scene_id"], s["flags"].get("damage_level"))
            for s in rollup_index["scenes"]
            if s["flags"].get("damage_level") is not None
        ]

        if scenes_with_damage:
            # Sort by damage level (highest first)
            sorted_scenes = sorted(
                scenes_with_damage,
                key=lambda x: damage_priority.get(x[1] or "none", 0),
                reverse=True,
            )[:10]

            damage_table = Table(title="Top 10 Scenes by Damage Level")
            damage_table.add_column("Scene ID", style="cyan")
            damage_table.add_column("Damage Level", justify="center")

            for sid, level in sorted_scenes:
                style = damage_colors.get(level or "none", "dim")
                damage_table.add_row(sid, f"[{style}]{level}[/{style}]")

            console.print(damage_table)
        else:
            console.print("[dim]No damage assessments available yet.[/dim]")

        # Damage histogram
        console.print()
        hist_table = Table(title="Damage Level Distribution")
        hist_table.add_column("Level", style="bold")
        hist_table.add_column("Count", justify="right")

        for level in ["none", "low", "moderate", "high", "severe"]:
            count = rollup_index["stats"]["damage_levels"].get(level, 0)
            style = damage_colors.get(level, "")
            hist_table.add_row(f"[{style}]{level.title()}[/{style}]", str(count))

        console.print(hist_table)

        # Print log summary in verbose mode
        if verbose or json_logs:
            console.print()
            logger.print_summary_table(guard)

        console.print(Panel(
            f"[green]✓ Pipeline completed successfully in {duration:.1f}s[/green]",
            title="[green]Success[/green]",
        ))

    except KeyboardInterrupt:
        logger.log_fail(Stage.PIPELINE, error="Interrupted by user")
        console.print("\n[yellow]Pipeline interrupted by user[/yellow]")
        sys.exit(130)

    except RuntimeError as e:
        # Handle guardrail violations (e.g., max Bedrock calls exceeded)
        logger.log_fail(Stage.PIPELINE, error=str(e))
        from rich.markup import escape
        err_console.print(f"\n[red]Guardrail Violation:[/red] {escape(str(e))}")
        if verbose or json_logs:
            logger.print_summary_table(guard)
        sys.exit(2)

    except Exception as e:
        logger.log_fail(Stage.PIPELINE, error=f"{type(e).__name__}: {e}")
        from rich.markup import escape
        err_console.print(f"\n[red]Error:[/red] {escape(f'{type(e).__name__}: {e}')}")
        if verbose:
            import traceback
            err_console.print(escape(traceback.format_exc()))
        if verbose or json_logs:
            logger.print_summary_table(guard)
        sys.exit(1)


if __name__ == "__main__":
    app()
