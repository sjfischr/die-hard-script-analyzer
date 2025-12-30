"""Evidence tools for specialist agents using Strands framework.

These tools provide access to:
1. Vision analysis results (from Claude vision analysis)
2. Script excerpts and scene content
3. Scene summaries with damage assessments
4. Cross-referenced evidence for damage categories

Each tool is decorated with @tool for Strands framework registration.
"""

import json
from pathlib import Path
from typing import Any

from strands import tool

# Data paths - relative to project root
_PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
_OUTPUT_ROOT = _PROJECT_ROOT / "processed_files" / "die-hard-script"
_SCENES_DIR = _OUTPUT_ROOT / "scenes"
_SCENES_JSONL = _OUTPUT_ROOT / "scenes.jsonl"
_SCRIPT_PATH = _PROJECT_ROOT / "data" / "die-hard-script.txt"


def _load_scenes_index() -> dict[str, dict]:
    """Load scenes.jsonl into a scene_id -> scene_data mapping."""
    if not _SCENES_JSONL.exists():
        return {}
    
    scenes = {}
    with open(_SCENES_JSONL, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                scene = json.loads(line)
                scenes[scene["scene_id"]] = scene
    return scenes


def _get_scene_dir(scene_id: str) -> Path:
    """Get the directory path for a scene."""
    return _SCENES_DIR / scene_id


# Pre-compiled damage categories with relevant scenes
# Based on summary.json structural_damage.categories analysis
_DAMAGE_SCENE_INDEX = {
    "fire_smoke": {
        "description": "Fire, smoke, and combustion damage scenes",
        "high_priority_scenes": [
            "S0068",  # Rocket launcher explosion
            "S0079",  # SWAT vehicle fire
            "S0083",  # Helicopter approach / roof explosion
            "S0103",  # C4 explosion on roof
            "S0105",  # Final explosion / Hans falling
        ],
        "look_for": [
            "Sprinkler activation or failure",
            "Fire door performance",
            "Smoke migration through building",
            "Fire damage to structural elements",
            "Burned or melted materials",
        ],
    },
    "explosion_blast": {
        "description": "Explosive events and blast damage",
        "high_priority_scenes": [
            "S0068",  # Rocket launcher vs police car
            "S0079",  # SWAT RV hit by rocket
            "S0103",  # Roof explosion with C4
            "S0105",  # Final explosion sequence
        ],
        "look_for": [
            "Blast radius and pressure damage",
            "Structural member deformation",
            "Window/glazing failures",
            "Secondary fragmentation damage",
            "Crater or origin point evidence",
        ],
    },
    "ballistic_damage": {
        "description": "Gunfire and projectile damage",
        "high_priority_scenes": [
            "S0034",  # First terrorist encounter
            "S0038",  # McClane vs Karl in stairwell
            "S0051",  # Duct system with bullet holes
            "S0064",  # Table saw room gunfight
            "S0092",  # McClane vs terrorists near vault
        ],
        "look_for": [
            "Bullet holes in walls, glass, furniture",
            "Ricochet damage patterns",
            "Penetration vs spall damage",
            "Automatic vs semi-automatic patterns",
            "Cover effectiveness",
        ],
    },
    "egress_blocked": {
        "description": "Exit and evacuation path obstruction",
        "high_priority_scenes": [
            "S0029",  # Terrorists control lobby
            "S0044",  # Stairwell lockdown
            "S0083",  # Roof evacuation blocked
            "S0103",  # Roof access destroyed
        ],
        "look_for": [
            "Blocked stairwells",
            "Locked or barricaded exits",
            "Debris blocking corridors",
            "Elevator unavailability",
            "Emergency exit signage visibility",
        ],
    },
    "water_damage": {
        "description": "Water damage from broken pipes or sprinklers",
        "high_priority_scenes": [
            "S0079",  # Post-explosion fire suppression
        ],
        "look_for": [
            "Sprinkler activation",
            "Broken water mains",
            "Flooding on floors",
            "Water damage to electrical systems",
            "Slip hazards",
        ],
    },
    "glazing_failure": {
        "description": "Window and glass breakage",
        "high_priority_scenes": [
            "S0068",  # Rocket explosion glass damage
            "S0079",  # SWAT incident windows
            "S0092",  # Executive floor damage
            "S0105",  # Final sequence window failures
        ],
        "look_for": [
            "Thermal shock vs impact breakage",
            "Safety glass performance",
            "Curtain wall frame damage",
            "Glass fragment distribution",
            "Weather barrier breach",
        ],
    },
    "structural_damage": {
        "description": "Primary structural element damage",
        "high_priority_scenes": [
            "S0068",  # Explosion structural effects
            "S0103",  # Roof structural damage
            "S0105",  # Building-wide structural assessment",
        ],
        "look_for": [
            "Column or beam damage",
            "Floor slab cracking",
            "Connection failures",
            "Load path interruption",
            "Foundation effects",
        ],
    },
    "elevator_damage": {
        "description": "Elevator system damage and failures",
        "high_priority_scenes": [
            "S0029",  # Terrorists control elevators
            "S0044",  # Elevator lockdown
            "S0083",  # Elevator shaft access
        ],
        "look_for": [
            "Elevator car damage",
            "Shaft integrity",
            "Door mechanism damage",
            "Control system compromise",
            "Emergency recall function",
        ],
    },
    "mechanical_damage": {
        "description": "HVAC, plumbing, and mechanical system damage",
        "high_priority_scenes": [
            "S0046",  # McClane in duct system
            "S0051",  # Bullet-damaged ducts
            "S0103",  # Mechanical penthouse damage
        ],
        "look_for": [
            "Ductwork penetrations",
            "Smoke control system status",
            "Plumbing damage",
            "Equipment room damage",
            "Ventilation system compromise",
        ],
    },
    "electrical_damage": {
        "description": "Electrical system damage and failures",
        "high_priority_scenes": [
            "S0029",  # Power cut to building
            "S0079",  # Emergency power systems
            "S0103",  # Electrical damage from explosions
        ],
        "look_for": [
            "Power distribution damage",
            "Emergency lighting status",
            "Fire alarm system status",
            "Communications system damage",
            "Generator/backup power status",
        ],
    },
}


@tool
def list_analyzed_scenes() -> str:
    """List all scenes that have been analyzed, including vision analysis status.
    
    Returns a summary of all 109 scenes showing which have:
    - Scene summaries (summary.json)
    - Vision analysis (vision.json)
    - High damage levels
    
    Use this first to identify which scenes to investigate for your specialty.
    """
    if not _SCENES_DIR.exists():
        return "Error: Scenes directory not found. Run the pipeline first."
    
    scenes = []
    for scene_dir in sorted(_SCENES_DIR.iterdir()):
        if not scene_dir.is_dir() or not scene_dir.name.startswith("S"):
            continue
        
        scene_id = scene_dir.name
        summary_path = scene_dir / "summary.json"
        vision_path = scene_dir / "vision.json"
        
        scene_info = {
            "scene_id": scene_id,
            "has_summary": summary_path.exists(),
            "has_vision": vision_path.exists(),
            "heading": "",
            "damage_level": "unknown",
            "vision_status": "none",
        }
        
        # Load summary if exists
        if summary_path.exists():
            try:
                with open(summary_path, "r", encoding="utf-8") as f:
                    summary = json.load(f)
                    scene_info["heading"] = summary.get("heading", "")
                    damage = summary.get("structural_damage", {})
                    scene_info["damage_level"] = damage.get("overall_level", "unknown")
            except Exception:
                pass
        
        # Check vision status
        if vision_path.exists():
            try:
                with open(vision_path, "r", encoding="utf-8") as f:
                    vision = json.load(f)
                    scene_info["vision_status"] = vision.get("status", "unknown")
            except Exception:
                pass
        
        scenes.append(scene_info)
    
    # Build output
    lines = [
        "# Die Hard Scene Analysis Index",
        f"\nTotal scenes: {len(scenes)}",
        f"With summaries: {sum(1 for s in scenes if s['has_summary'])}",
        f"With vision analysis: {sum(1 for s in scenes if s['has_vision'])}",
        "",
        "## High-Damage Scenes (priority for forensic analysis)",
        "",
    ]
    
    # Group by damage level
    high_damage = [s for s in scenes if s["damage_level"] in ("high", "severe", "critical")]
    medium_damage = [s for s in scenes if s["damage_level"] == "medium"]
    
    for scene in high_damage:
        vision_marker = "📹" if scene["has_vision"] else ""
        lines.append(f"- **{scene['scene_id']}** [{scene['damage_level'].upper()}] {vision_marker}: {scene['heading'][:60]}")
    
    lines.append("\n## Medium-Damage Scenes")
    for scene in medium_damage:
        vision_marker = "📹" if scene["has_vision"] else ""
        lines.append(f"- {scene['scene_id']} [{scene['damage_level']}] {vision_marker}: {scene['heading'][:60]}")
    
    lines.append("\n## Scenes with Vision Analysis (📹)")
    for scene in scenes:
        if scene["has_vision"]:
            lines.append(f"- {scene['scene_id']}: {scene['heading'][:60]}")
    
    return "\n".join(lines)


@tool
def get_scene_summary(scene_id: str) -> str:
    """Get the full analysis summary for a specific scene.
    
    Args:
        scene_id: Scene identifier (e.g., "S0079")
    
    Returns the summary.json contents including:
    - Plot summary and beats
    - Vision analysis needs
    - Structural damage assessment by category
    - Estimated impact and hazards
    - Traceability to source script
    """
    scene_dir = _get_scene_dir(scene_id)
    summary_path = scene_dir / "summary.json"
    
    if not summary_path.exists():
        return f"Error: No summary found for scene {scene_id}"
    
    try:
        with open(summary_path, "r", encoding="utf-8") as f:
            summary = json.load(f)
        
        return f"# Scene Summary: {scene_id}\n\n```json\n{json.dumps(summary, indent=2)}\n```"
    except Exception as e:
        return f"Error reading summary for {scene_id}: {e}"


@tool
def get_vision_evidence(scene_id: str) -> str:
    """Get vision analysis results for a specific scene.
    
    Args:
        scene_id: Scene identifier (e.g., "S0079")
    
    Returns the vision.json contents including:
    - Forensic findings from frame analysis
    - Engineering notes for each observation
    - Confidence levels
    - Frame references
    - Overall damage assessment
    - Recommended actions
    
    Only returns results for scenes that have been analyzed with Claude Vision.
    Use list_analyzed_scenes() to see which scenes have vision analysis.
    """
    scene_dir = _get_scene_dir(scene_id)
    vision_path = scene_dir / "vision.json"
    
    if not vision_path.exists():
        return f"Error: No vision analysis found for scene {scene_id}. Use list_analyzed_scenes() to see which scenes have vision analysis."
    
    try:
        with open(vision_path, "r", encoding="utf-8") as f:
            vision = json.load(f)
        
        # Format the findings for readability
        lines = [
            f"# Vision Analysis: {scene_id}",
            f"\n**Status:** {vision.get('status', 'unknown')}",
            f"**Model:** {vision.get('model_used', 'unknown')}",
            f"**Frames Analyzed:** {vision.get('frames_analyzed', 0)}",
            f"**Videos:** {', '.join(vision.get('videos_processed', []))}",
            "",
            "## Forensic Findings",
            "",
        ]
        
        for finding in vision.get("findings", []):
            lines.append(f"### {finding.get('target', 'Unknown Target')}")
            lines.append(f"**Question:** {finding.get('details', '')}")
            lines.append(f"**Confidence:** {finding.get('confidence', 'unknown')}")
            lines.append(f"**Frames:** {finding.get('frame_refs', [])}")
            lines.append(f"\n**Observed:**\n{finding.get('observed', '')}")
            lines.append(f"\n**Engineering Notes:**\n{finding.get('engineering_notes', '')}")
            lines.append("")
        
        # Overall assessment
        assessment = vision.get("overall_assessment", {})
        if assessment:
            lines.append("## Overall Assessment")
            lines.append(f"\n**Damage Severity:** {assessment.get('damage_severity', 'unknown')}")
            
            hazards = assessment.get("primary_hazards", [])
            if hazards:
                lines.append("\n**Primary Hazards:**")
                for h in hazards:
                    lines.append(f"- {h}")
            
            lines.append(f"\n**Structural Integrity:**\n{assessment.get('structural_integrity', '')}")
            
            actions = assessment.get("recommended_actions", [])
            if actions:
                lines.append("\n**Recommended Actions:**")
                for a in actions:
                    lines.append(f"- {a}")
        
        # Temporal progression
        temporal = vision.get("temporal_progression", "")
        if temporal:
            lines.append(f"\n## Temporal Progression\n{temporal}")
        
        return "\n".join(lines)
    except Exception as e:
        return f"Error reading vision analysis for {scene_id}: {e}"


@tool
def get_script_excerpt(scene_id: str) -> str:
    """Get the raw screenplay text for a specific scene.
    
    Args:
        scene_id: Scene identifier (e.g., "S0079")
    
    Returns the original screenplay text including:
    - Scene heading
    - Action lines
    - Dialogue
    - Parentheticals
    
    This is the authoritative source text for the scene.
    """
    # First try scene.md in the scene directory
    scene_dir = _get_scene_dir(scene_id)
    scene_md = scene_dir / "scene.md"
    
    if scene_md.exists():
        try:
            with open(scene_md, "r", encoding="utf-8") as f:
                return f"# Script Excerpt: {scene_id}\n\n{f.read()}"
        except Exception:
            pass
    
    # Fall back to scenes.jsonl
    scenes = _load_scenes_index()
    if scene_id in scenes:
        scene = scenes[scene_id]
        return f"# Script Excerpt: {scene_id}\n\n**Heading:** {scene['heading']}\n\n---\n\n{scene['raw_text']}"
    
    return f"Error: Scene {scene_id} not found"


@tool
def get_damage_evidence_by_category(category: str) -> str:
    """Get all evidence related to a specific damage category.
    
    Args:
        category: Damage category to retrieve. Valid categories:
            - fire_smoke: Fire and combustion damage
            - explosion_blast: Explosive events
            - ballistic_damage: Gunfire damage
            - egress_blocked: Exit obstructions
            - water_damage: Sprinkler/pipe damage
            - glazing_failure: Window/glass breakage
            - structural_damage: Primary structural damage
            - elevator_damage: Elevator system damage
            - mechanical_damage: HVAC/plumbing damage
            - electrical_damage: Power system damage
    
    Returns compiled evidence from all scenes for this damage type including:
    - Priority scenes to investigate
    - What to look for in evidence
    - Summary data from scenes with this damage type
    """
    category = category.lower().strip()
    
    if category not in _DAMAGE_SCENE_INDEX:
        available = ", ".join(sorted(_DAMAGE_SCENE_INDEX.keys()))
        return f"Unknown category: '{category}'. Available categories: {available}"
    
    cat_info = _DAMAGE_SCENE_INDEX[category]
    
    lines = [
        f"# Evidence for Category: {category.upper().replace('_', ' ')}",
        f"\n{cat_info['description']}",
        "",
        "## Priority Scenes to Investigate",
        "",
    ]
    
    # Load data for priority scenes
    for scene_id in cat_info["high_priority_scenes"]:
        scene_dir = _get_scene_dir(scene_id)
        summary_path = scene_dir / "summary.json"
        vision_path = scene_dir / "vision.json"
        
        lines.append(f"### {scene_id}")
        
        if summary_path.exists():
            try:
                with open(summary_path, "r", encoding="utf-8") as f:
                    summary = json.load(f)
                lines.append(f"**Heading:** {summary.get('heading', 'Unknown')}")
                
                # Get damage info for this category
                damage = summary.get("structural_damage", {})
                categories = damage.get("categories", {})
                
                # Map category to summary field name
                cat_field_map = {
                    "fire_smoke": "fire_smoke",
                    "explosion_blast": "explosion_blast",
                    "ballistic_damage": "ballistic_damage",
                    "egress_blocked": "egress_blocked",
                    "water_damage": "water_damage",
                    "glazing_failure": "fire_smoke",  # Check fire for glass failure
                    "structural_damage": "explosion_blast",  # Check explosion for structural
                    "elevator_damage": "egress_blocked",
                    "mechanical_damage": "fire_smoke",
                    "electrical_damage": "fire_smoke",
                }
                
                field = cat_field_map.get(category, category)
                if field in categories:
                    cat_damage = categories[field]
                    lines.append(f"**Damage Level:** {cat_damage.get('level', 'unknown')}")
                    lines.append(f"**Notes:** {cat_damage.get('notes', '')}")
                
                lines.append(f"**Overall Scene Damage:** {damage.get('overall_level', 'unknown')}")
            except Exception:
                lines.append("*(Summary data unavailable)*")
        
        if vision_path.exists():
            lines.append("📹 **Vision analysis available** - use `get_vision_evidence('{scene_id}')` for details")
        
        lines.append("")
    
    lines.append("## What to Look For")
    for item in cat_info["look_for"]:
        lines.append(f"- {item}")
    
    return "\n".join(lines)


@tool
def search_scenes_for_damage(damage_level: str = "high") -> str:
    """Search all scenes for a specific damage level.
    
    Args:
        damage_level: Damage level to search for. Options:
            - "critical" or "severe": Most damaged scenes
            - "high": Significant damage
            - "medium": Moderate damage  
            - "low": Minor damage
            - "none": No damage (establishing scenes)
    
    Returns list of scenes matching the damage level with summaries.
    """
    damage_level = damage_level.lower().strip()
    
    # Normalize level
    if damage_level in ("critical", "severe"):
        search_levels = {"critical", "severe", "high"}
    else:
        search_levels = {damage_level}
    
    if not _SCENES_DIR.exists():
        return "Error: Scenes directory not found"
    
    matching_scenes = []
    
    for scene_dir in sorted(_SCENES_DIR.iterdir()):
        if not scene_dir.is_dir() or not scene_dir.name.startswith("S"):
            continue
        
        summary_path = scene_dir / "summary.json"
        if not summary_path.exists():
            continue
        
        try:
            with open(summary_path, "r", encoding="utf-8") as f:
                summary = json.load(f)
            
            damage = summary.get("structural_damage", {})
            level = damage.get("overall_level", "unknown")
            
            if level in search_levels:
                matching_scenes.append({
                    "scene_id": scene_dir.name,
                    "heading": summary.get("heading", ""),
                    "level": level,
                    "categories": damage.get("categories", {}),
                    "hazards": damage.get("estimated_impact", {}).get("immediate_hazards", []),
                })
        except Exception:
            continue
    
    if not matching_scenes:
        return f"No scenes found with damage level: {damage_level}"
    
    lines = [
        f"# Scenes with {damage_level.upper()} Damage",
        f"\nFound {len(matching_scenes)} matching scenes:",
        "",
    ]
    
    for scene in matching_scenes:
        lines.append(f"## {scene['scene_id']}")
        lines.append(f"**Heading:** {scene['heading']}")
        lines.append(f"**Damage Level:** {scene['level']}")
        
        # Show active damage categories
        active_cats = []
        for cat, info in scene["categories"].items():
            if info.get("level") not in ("none", "unknown"):
                active_cats.append(f"{cat}: {info.get('level')}")
        if active_cats:
            lines.append(f"**Active Categories:** {', '.join(active_cats)}")
        
        if scene["hazards"]:
            lines.append("**Hazards:**")
            for h in scene["hazards"][:3]:  # First 3 hazards
                lines.append(f"  - {h}")
        
        lines.append("")
    
    return "\n".join(lines)


# Export all tools for easy registration
EVIDENCE_TOOLS = [
    list_analyzed_scenes,
    get_scene_summary,
    get_vision_evidence,
    get_script_excerpt,
    get_damage_evidence_by_category,
    search_scenes_for_damage,
]
