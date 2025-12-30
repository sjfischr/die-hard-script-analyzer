"""Vision analysis module for processing video frames with Claude 4.5 Sonnet.

This module:
1. Extracts frames from video clips using ffmpeg
2. Sends frames to Claude 4.5 Sonnet for forensic building damage analysis
3. Updates vision.json with findings

Requires ffmpeg to be available (either in PATH or specified via FFMPEG_PATH).
"""

import base64
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from strands import Agent
from strands.models import BedrockModel

from .config import (
    AWS_REGION,
    DEFAULT_OUTPUT_ROOT,
    DEFAULT_SCRIPT_NAME,
    BedrockModelConfig,
    get_model_config,
)
from .vision_placeholders import (
    VIDEO_EXTENSIONS,
    IMAGE_EXTENSIONS,
    get_vision_dir,
    get_vision_json_path,
    get_summary_path,
)


# Default ffmpeg path - check tools/ folder first, then PATH
def get_ffmpeg_path() -> str:
    """Get the path to ffmpeg executable."""
    # Check environment variable first
    if os.environ.get("FFMPEG_PATH"):
        return os.environ["FFMPEG_PATH"]
    
    # Check tools/ folder relative to project root
    tools_ffmpeg = Path(__file__).parent.parent.parent / "tools" / "ffmpeg.exe"
    if tools_ffmpeg.exists():
        return str(tools_ffmpeg)
    
    # Fall back to PATH
    return "ffmpeg"


# Frame extraction settings
DEFAULT_FPS = 1  # 1 frame per second
DEFAULT_MAX_FRAMES = 60  # Max frames to extract per video
FRAME_MAX_DIMENSION = 1024  # Resize frames to max this dimension (for token efficiency)
MAX_IMAGES_PER_REQUEST = 20  # Claude's limit per request


@dataclass
class FrameExtractionResult:
    """Result of frame extraction from a video."""
    
    video_path: str
    frames_dir: Path
    frame_paths: list[Path]
    frame_count: int
    duration_seconds: float
    fps_used: float
    error: str | None = None


@dataclass
class VisionFinding:
    """A single finding from vision analysis."""
    
    question_index: int
    target: str
    details: str
    observed: str
    confidence: str  # low, medium, high
    frame_refs: list[int]
    engineering_notes: str


@dataclass
class VisionAnalysisResult:
    """Result of vision analysis for a scene."""
    
    scene_id: str
    status: str
    findings: list[VisionFinding]
    frames_analyzed: int
    videos_processed: list[str]
    model_used: str
    processed_at: str
    duration_seconds: float
    error: str | None = None


def extract_frames(
    video_path: Path,
    output_dir: Path,
    fps: float = DEFAULT_FPS,
    max_frames: int = DEFAULT_MAX_FRAMES,
    max_dimension: int = FRAME_MAX_DIMENSION,
    verbose: bool = False,
) -> FrameExtractionResult:
    """Extract frames from a video file using ffmpeg.
    
    Args:
        video_path: Path to the video file
        output_dir: Directory to save extracted frames
        fps: Frames per second to extract (default 1)
        max_frames: Maximum number of frames to extract
        max_dimension: Max width/height for resizing
        verbose: Print progress information
        
    Returns:
        FrameExtractionResult with paths to extracted frames
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    ffmpeg_path = get_ffmpeg_path()
    
    try:
        # Get duration using ffmpeg directly (works without ffprobe)
        # Use a quick decode pass to get duration
        duration_cmd = [
            ffmpeg_path,
            "-i", str(video_path),
            "-f", "null",
            "-t", "0.001",  # Only read first millisecond to get metadata
            "-",
        ]
        duration_result = subprocess.run(
            duration_cmd,
            capture_output=True,
            text=True,
            timeout=30,
        )
        
        # Parse duration from ffmpeg stderr (it prints metadata there)
        duration = 30.0  # Default fallback
        stderr = duration_result.stderr
        
        # Look for "Duration: HH:MM:SS.ms" in output
        import re
        duration_match = re.search(r"Duration:\s*(\d+):(\d+):(\d+)\.(\d+)", stderr)
        if duration_match:
            hours, mins, secs, ms = duration_match.groups()
            duration = int(hours) * 3600 + int(mins) * 60 + int(secs) + int(ms) / 100
        
        # Calculate actual fps to not exceed max_frames
        total_frames_at_fps = int(duration * fps)
        if total_frames_at_fps > max_frames:
            actual_fps = max_frames / duration
        else:
            actual_fps = fps
            
        if verbose:
            print(f"  Video duration: {duration:.1f}s, extracting at {actual_fps:.2f} fps", file=sys.stderr)
        
        # Extract frames with ffmpeg
        # Scale to fit within max_dimension while preserving aspect ratio
        output_pattern = output_dir / "frame_%04d.jpg"
        
        extract_cmd = [
            ffmpeg_path,
            "-i", str(video_path),
            "-vf", f"fps={actual_fps},scale='min({max_dimension},iw)':min'({max_dimension},ih)':force_original_aspect_ratio=decrease",
            "-q:v", "2",  # High quality JPEG
            "-frames:v", str(max_frames),
            "-y",  # Overwrite existing
            str(output_pattern),
        ]
        
        extract_result = subprocess.run(
            extract_cmd,
            capture_output=True,
            text=True,
            timeout=120,
        )
        
        if extract_result.returncode != 0:
            return FrameExtractionResult(
                video_path=str(video_path),
                frames_dir=output_dir,
                frame_paths=[],
                frame_count=0,
                duration_seconds=duration,
                fps_used=actual_fps,
                error=f"ffmpeg failed: {extract_result.stderr[:500]}",
            )
        
        # Collect extracted frames
        frame_paths = sorted(output_dir.glob("frame_*.jpg"))
        
        if verbose:
            print(f"  Extracted {len(frame_paths)} frames to {output_dir}", file=sys.stderr)
        
        return FrameExtractionResult(
            video_path=str(video_path),
            frames_dir=output_dir,
            frame_paths=frame_paths,
            frame_count=len(frame_paths),
            duration_seconds=duration,
            fps_used=actual_fps,
        )
        
    except subprocess.TimeoutExpired:
        return FrameExtractionResult(
            video_path=str(video_path),
            frames_dir=output_dir,
            frame_paths=[],
            frame_count=0,
            duration_seconds=0,
            fps_used=fps,
            error="ffmpeg timed out",
        )
    except Exception as e:
        return FrameExtractionResult(
            video_path=str(video_path),
            frames_dir=output_dir,
            frame_paths=[],
            frame_count=0,
            duration_seconds=0,
            fps_used=fps,
            error=str(e),
        )


def load_image_as_base64(image_path: Path) -> tuple[str, str]:
    """Load an image file and return as base64 with media type.
    
    Args:
        image_path: Path to image file
        
    Returns:
        Tuple of (base64_data, media_type)
    """
    suffix = image_path.suffix.lower()
    media_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }
    media_type = media_types.get(suffix, "image/jpeg")
    
    with open(image_path, "rb") as f:
        data = base64.standard_b64encode(f.read()).decode("utf-8")
    
    return data, media_type


def build_vision_prompt(
    scene_id: str,
    heading: str,
    logline: str,
    structural_damage: dict[str, Any],
    look_for: list[dict[str, str]],
) -> tuple[str, str]:
    """Build the system and user prompts for vision analysis.
    
    Args:
        scene_id: Scene identifier
        heading: Scene heading
        logline: Plot summary logline
        structural_damage: Current damage assessment from summary.json
        look_for: List of questions to answer from summary.json
        
    Returns:
        Tuple of (system_prompt, user_prompt)
    """
    system_prompt = """You are a forensic building engineer and structural damage analyst reviewing video evidence from a feature film. Your role is to provide professional, technical assessments of visible structural damage, fire/smoke conditions, and safety hazards.

ANALYSIS FRAMEWORK:
- Examine each frame for physical evidence of damage
- Note progression of damage across frames (temporal analysis)
- Distinguish between practical effects and implied damage
- Assess damage severity using engineering terminology
- Identify specific building systems affected (structural, MEP, egress)

DAMAGE CATEGORIES TO ASSESS:
1. Fire/Smoke: Active flames, smoke density, spread patterns
2. Explosion/Blast: Debris field, pressure wave evidence, fragmentation
3. Ballistic: Bullet impacts, penetration patterns, ricochet marks
4. Structural: Column/beam damage, floor collapse, wall breaches
5. Egress: Blocked exits, compromised stairs, broken windows
6. Water/Sprinkler: Active suppression, flooding, water damage

OUTPUT FORMAT:
Provide your analysis as valid JSON matching this structure:
{
  "findings": [
    {
      "question_index": 0,
      "target": "target from the question",
      "observed": "detailed description of what you observe",
      "confidence": "low|medium|high",
      "frame_refs": [1, 5, 12],
      "engineering_notes": "professional technical assessment"
    }
  ],
  "overall_assessment": {
    "damage_severity": "none|low|moderate|high|severe",
    "primary_hazards": ["list of immediate hazards"],
    "structural_integrity": "assessment of building stability",
    "recommended_actions": ["what a building engineer would recommend"]
  },
  "temporal_progression": "description of how damage evolves across frames"
}"""

    # Build the questions list
    questions_text = "\n".join(
        f"{i+1}. Target: {q.get('target', 'unknown')}\n   Details: {q.get('details', 'Analyze this aspect')}"
        for i, q in enumerate(look_for)
    ) if look_for else "1. Target: general\n   Details: Assess all visible structural damage and safety hazards"

    # Summarize current damage assessment
    damage_summary = "Unknown"
    if structural_damage:
        level = structural_damage.get("overall_level", "unknown")
        confidence = structural_damage.get("confidence", 0)
        damage_summary = f"{level} (confidence: {confidence:.0%})"
        
        categories = structural_damage.get("categories", {})
        if categories:
            cat_details = ", ".join(
                f"{k}: {v.get('level', 'unknown')}"
                for k, v in categories.items()
                if v.get("level") and v.get("level") != "none"
            )
            if cat_details:
                damage_summary += f"\n   Categories: {cat_details}"

    user_prompt = f"""SCENE CONTEXT:
- Scene ID: {scene_id}
- Heading: {heading}
- Plot: {logline}
- Current text-based damage assessment: {damage_summary}

QUESTIONS TO ANSWER FROM VIDEO EVIDENCE:
{questions_text}

Analyze the provided frames and answer each question based on what you can visually observe. Be specific about which frames support your observations. If you cannot determine something from the visual evidence, say so clearly.

Respond with valid JSON only."""

    return system_prompt, user_prompt


def analyze_frames_with_vision(
    frame_paths: list[Path],
    system_prompt: str,
    user_prompt: str,
    model_config: BedrockModelConfig,
    verbose: bool = False,
) -> dict[str, Any]:
    """Send frames to Claude vision model for analysis.
    
    Args:
        frame_paths: List of frame image paths
        system_prompt: System prompt for the model
        user_prompt: User prompt with context
        model_config: Bedrock model configuration
        verbose: Print progress information
        
    Returns:
        Parsed JSON response from the model
    """
    import boto3
    
    # Build content blocks for Bedrock Converse API
    content_blocks = []
    
    # Add images first
    for i, frame_path in enumerate(frame_paths):
        try:
            b64_data, media_type = load_image_as_base64(frame_path)
            
            # Bedrock Converse API image format
            content_blocks.append({
                "image": {
                    "format": media_type.split("/")[1],  # "jpeg", "png", etc.
                    "source": {
                        "bytes": base64.standard_b64decode(b64_data)
                    }
                }
            })
            # Add frame label
            content_blocks.append({
                "text": f"[Frame {i+1} of {len(frame_paths)}]"
            })
        except Exception as e:
            if verbose:
                print(f"  Warning: Could not load frame {frame_path}: {e}", file=sys.stderr)
    
    # Add the analysis prompt at the end
    content_blocks.append({
        "text": user_prompt
    })
    
    if verbose:
        print(f"  Sending {len(frame_paths)} frames to {model_config.model_id}...", file=sys.stderr)
    
    # Use Bedrock Converse API directly for vision
    client = boto3.client("bedrock-runtime", region_name=AWS_REGION)
    
    try:
        response = client.converse(
            modelId=model_config.inference_profile_arn,
            messages=[
                {
                    "role": "user",
                    "content": content_blocks
                }
            ],
            system=[{"text": system_prompt}],
            inferenceConfig={
                "maxTokens": model_config.max_tokens,
                "temperature": model_config.temperature,
            }
        )
        
        # Extract response text
        response_text = ""
        if "output" in response and "message" in response["output"]:
            for block in response["output"]["message"].get("content", []):
                if "text" in block:
                    response_text += block["text"]
        
    except Exception as e:
        return {
            "error": f"Bedrock API error: {str(e)}",
        }
    
    # Try to extract JSON from response
    try:
        # Look for JSON in response
        if "```json" in response_text:
            json_start = response_text.find("```json") + 7
            json_end = response_text.find("```", json_start)
            json_str = response_text[json_start:json_end].strip()
        elif "```" in response_text:
            json_start = response_text.find("```") + 3
            json_end = response_text.find("```", json_start)
            json_str = response_text[json_start:json_end].strip()
        elif "{" in response_text:
            # Find the JSON object
            json_start = response_text.find("{")
            # Find matching closing brace
            depth = 0
            json_end = json_start
            for i, c in enumerate(response_text[json_start:], json_start):
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                    if depth == 0:
                        json_end = i + 1
                        break
            json_str = response_text[json_start:json_end]
        else:
            json_str = response_text
            
        return json.loads(json_str)
        
    except json.JSONDecodeError as e:
        if verbose:
            print(f"  Warning: Could not parse JSON response: {e}", file=sys.stderr)
        return {
            "error": f"JSON parse error: {e}",
            "raw_response": response_text[:2000],
        }


def analyze_scene_vision(
    scene_id: str,
    out_root: str = DEFAULT_OUTPUT_ROOT,
    script_name: str = DEFAULT_SCRIPT_NAME,
    model_tier: str = "sonnet",
    fps: float = DEFAULT_FPS,
    max_frames: int = DEFAULT_MAX_FRAMES,
    verbose: bool = False,
) -> VisionAnalysisResult:
    """Analyze vision assets for a single scene.
    
    Args:
        scene_id: Scene identifier (e.g., "S0079")
        out_root: Root output directory
        script_name: Name of the script
        model_tier: Model tier to use
        fps: Frames per second to extract
        max_frames: Maximum frames per video
        verbose: Print progress information
        
    Returns:
        VisionAnalysisResult with findings
    """
    start_time = datetime.now(timezone.utc)
    
    # Get paths
    vision_dir = get_vision_dir(out_root, script_name, scene_id)
    vision_json_path = get_vision_json_path(out_root, script_name, scene_id)
    summary_path = get_summary_path(out_root, script_name, scene_id)
    
    # Check vision dir exists
    if not vision_dir.exists():
        return VisionAnalysisResult(
            scene_id=scene_id,
            status="error",
            findings=[],
            frames_analyzed=0,
            videos_processed=[],
            model_used="",
            processed_at=start_time.isoformat(),
            duration_seconds=0,
            error=f"Vision directory not found: {vision_dir}",
        )
    
    # Load summary.json for context
    heading = ""
    logline = ""
    structural_damage = {}
    look_for = []
    
    if summary_path.exists():
        try:
            with open(summary_path) as f:
                summary = json.load(f)
            heading = summary.get("heading", "")
            plot = summary.get("plot_summary", {})
            logline = plot.get("logline", "") if isinstance(plot, dict) else ""
            structural_damage = summary.get("structural_damage", {})
            vision_section = summary.get("vision", {})
            look_for = vision_section.get("look_for", [])
        except Exception as e:
            if verbose:
                print(f"  Warning: Could not load summary.json: {e}", file=sys.stderr)
    
    # Find video files
    video_files = [
        f for f in vision_dir.iterdir()
        if f.is_file() and f.suffix.lower() in VIDEO_EXTENSIONS
    ]
    
    # Also check for existing image files (stills)
    image_files = [
        f for f in vision_dir.iterdir()
        if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS and "frame_" not in f.name
    ]
    
    if not video_files and not image_files:
        return VisionAnalysisResult(
            scene_id=scene_id,
            status="no_assets",
            findings=[],
            frames_analyzed=0,
            videos_processed=[],
            model_used="",
            processed_at=start_time.isoformat(),
            duration_seconds=0,
            error="No video or image files found in vision directory",
        )
    
    # Extract frames from videos
    all_frames: list[Path] = []
    videos_processed = []
    frames_dir = vision_dir / "frames"
    
    for video_file in sorted(video_files):
        if verbose:
            print(f"  Processing video: {video_file.name}", file=sys.stderr)
        
        video_frames_dir = frames_dir / video_file.stem
        result = extract_frames(
            video_file,
            video_frames_dir,
            fps=fps,
            max_frames=max_frames,
            verbose=verbose,
        )
        
        if result.error:
            if verbose:
                print(f"  Error extracting frames: {result.error}", file=sys.stderr)
        else:
            all_frames.extend(result.frame_paths)
            videos_processed.append(video_file.name)
    
    # Add any standalone images
    all_frames.extend(sorted(image_files))
    
    if not all_frames:
        return VisionAnalysisResult(
            scene_id=scene_id,
            status="extraction_failed",
            findings=[],
            frames_analyzed=0,
            videos_processed=videos_processed,
            model_used="",
            processed_at=start_time.isoformat(),
            duration_seconds=(datetime.now(timezone.utc) - start_time).total_seconds(),
            error="Failed to extract any frames from videos",
        )
    
    # Get model config
    model_config = get_model_config(model_tier)
    
    # Build prompts
    system_prompt, user_prompt = build_vision_prompt(
        scene_id=scene_id,
        heading=heading,
        logline=logline,
        structural_damage=structural_damage,
        look_for=look_for,
    )
    
    # Process frames in batches if needed
    all_findings = []
    overall_assessment = None
    temporal_progression = None
    
    # For now, take up to MAX_IMAGES_PER_REQUEST frames
    # If we have more, sample evenly
    if len(all_frames) > MAX_IMAGES_PER_REQUEST:
        step = len(all_frames) / MAX_IMAGES_PER_REQUEST
        frames_to_analyze = [all_frames[int(i * step)] for i in range(MAX_IMAGES_PER_REQUEST)]
    else:
        frames_to_analyze = all_frames
    
    if verbose:
        print(f"  Analyzing {len(frames_to_analyze)} frames (from {len(all_frames)} total)", file=sys.stderr)
    
    try:
        result = analyze_frames_with_vision(
            frames_to_analyze,
            system_prompt,
            user_prompt,
            model_config,
            verbose=verbose,
        )
        
        if "error" in result and "findings" not in result:
            return VisionAnalysisResult(
                scene_id=scene_id,
                status="analysis_failed",
                findings=[],
                frames_analyzed=len(frames_to_analyze),
                videos_processed=videos_processed,
                model_used=model_config.model_id,
                processed_at=start_time.isoformat(),
                duration_seconds=(datetime.now(timezone.utc) - start_time).total_seconds(),
                error=result.get("error", "Unknown error"),
            )
        
        # Extract findings
        raw_findings = result.get("findings", [])
        for i, f in enumerate(raw_findings):
            all_findings.append(VisionFinding(
                question_index=f.get("question_index", i),
                target=f.get("target", ""),
                details=look_for[i].get("details", "") if i < len(look_for) else "",
                observed=f.get("observed", ""),
                confidence=f.get("confidence", "medium"),
                frame_refs=f.get("frame_refs", []),
                engineering_notes=f.get("engineering_notes", ""),
            ))
        
        overall_assessment = result.get("overall_assessment", {})
        temporal_progression = result.get("temporal_progression", "")
        
    except Exception as e:
        return VisionAnalysisResult(
            scene_id=scene_id,
            status="error",
            findings=[],
            frames_analyzed=len(frames_to_analyze),
            videos_processed=videos_processed,
            model_used=model_config.model_id,
            processed_at=start_time.isoformat(),
            duration_seconds=(datetime.now(timezone.utc) - start_time).total_seconds(),
            error=str(e),
        )
    
    end_time = datetime.now(timezone.utc)
    
    # Build final result
    analysis_result = VisionAnalysisResult(
        scene_id=scene_id,
        status="completed",
        findings=all_findings,
        frames_analyzed=len(frames_to_analyze),
        videos_processed=videos_processed,
        model_used=model_config.model_id,
        processed_at=end_time.isoformat(),
        duration_seconds=(end_time - start_time).total_seconds(),
    )
    
    # Write updated vision.json
    vision_output = {
        "scene_id": scene_id,
        "status": "completed",
        "processed_at": end_time.isoformat(),
        "model_used": model_config.model_id,
        "frames_analyzed": len(frames_to_analyze),
        "total_frames_available": len(all_frames),
        "videos_processed": videos_processed,
        "findings": [
            {
                "question_index": f.question_index,
                "target": f.target,
                "details": f.details,
                "observed": f.observed,
                "confidence": f.confidence,
                "frame_refs": f.frame_refs,
                "engineering_notes": f.engineering_notes,
            }
            for f in all_findings
        ],
        "overall_assessment": overall_assessment,
        "temporal_progression": temporal_progression,
    }
    
    with open(vision_json_path, "w") as f:
        json.dump(vision_output, f, indent=2)
    
    if verbose:
        print(f"  Wrote {vision_json_path}", file=sys.stderr)
    
    return analysis_result


def discover_scenes_for_vision_analysis(
    out_root: str = DEFAULT_OUTPUT_ROOT,
    script_name: str = DEFAULT_SCRIPT_NAME,
) -> list[str]:
    """Discover scenes that have vision assets ready for analysis.
    
    Args:
        out_root: Root output directory
        script_name: Name of the script
        
    Returns:
        List of scene IDs with vision assets
    """
    scenes_dir = Path(out_root) / script_name / "scenes"
    if not scenes_dir.exists():
        return []
    
    ready_scenes = []
    
    for scene_dir in sorted(scenes_dir.iterdir()):
        if not scene_dir.is_dir() or not scene_dir.name.startswith("S"):
            continue
        
        vision_dir = scene_dir / "vision"
        if not vision_dir.exists():
            continue
        
        # Check for video or image assets (not extracted frames)
        has_assets = any(
            f.is_file() and (
                f.suffix.lower() in VIDEO_EXTENSIONS or
                (f.suffix.lower() in IMAGE_EXTENSIONS and "frame_" not in f.name)
            )
            for f in vision_dir.iterdir()
        )
        
        if has_assets:
            # Check if already completed
            vision_json = scene_dir / "vision.json"
            if vision_json.exists():
                try:
                    with open(vision_json) as f:
                        data = json.load(f)
                    if data.get("status") == "completed":
                        continue  # Skip already processed
                except:
                    pass
            
            ready_scenes.append(scene_dir.name)
    
    return ready_scenes
