"""Strands tools for accessing the 1988 Uniform Building Code.

These tools allow specialist agents to look up building code requirements
for damage assessment. The 1988 UBC (951 pages) has been extracted via
AWS Textract and stored as markdown files.

Usage with Strands Agent:
    from strands import Agent
    from diehard_pipeline.tools import BUILDING_CODE_TOOLS
    
    agent = Agent(
        model=model,
        system_prompt="You are a fire safety engineer...",
        tools=BUILDING_CODE_TOOLS,
    )
"""

import json
import re
from pathlib import Path
from typing import Any

from strands import tool


# Paths - relative to workspace root
BUILDING_CODE_DIR = Path("data/building_code")
FULL_CODE_PATH = BUILDING_CODE_DIR / "full_code.md"
TOC_PATH = BUILDING_CODE_DIR / "toc.md"


# Cache for full code text (2MB, load once)
_full_code_cache: str | None = None


def _get_full_code() -> str:
    """Load and cache the full building code text."""
    global _full_code_cache
    if _full_code_cache is None:
        if not FULL_CODE_PATH.exists():
            raise FileNotFoundError(
                f"Building code not found at {FULL_CODE_PATH}. "
                "Run 'python scripts/extract_building_code.py full' first."
            )
        _full_code_cache = FULL_CODE_PATH.read_text(encoding="utf-8")
    return _full_code_cache


def _load_page(page_number: int) -> str:
    """Load a specific page of the building code."""
    page_path = BUILDING_CODE_DIR / f"page_{page_number:03d}.md"
    if not page_path.exists():
        return f"Error: Page {page_number} not found. Valid range is 1-951."
    return page_path.read_text(encoding="utf-8")


def _search_code(query: str, max_results: int = 10) -> list[dict[str, Any]]:
    """Search for relevant sections in the building code.
    
    Args:
        query: Search terms
        max_results: Maximum results to return
        
    Returns:
        List of matching sections with page numbers and excerpts
    """
    results = []
    query_lower = query.lower()
    full_code = _get_full_code()
    
    # Split by page markers (format: "## Page N" or "---\n## Page N")
    pages = re.split(r'(?:---\n)?## Page (\d+)\n', full_code)
    
    # pages[0] is header, then alternating page_num, content
    for i in range(1, len(pages), 2):
        if i + 1 < len(pages):
            page_num = int(pages[i])
            content = pages[i + 1]
            
            # Search for query in content
            if query_lower in content.lower():
                # Extract relevant lines
                lines = content.split('\n')
                matching_lines = []
                for j, line in enumerate(lines):
                    if query_lower in line.lower():
                        # Get context (2 lines before and after)
                        start = max(0, j - 2)
                        end = min(len(lines), j + 3)
                        context = '\n'.join(lines[start:end])
                        matching_lines.append({
                            "line": line.strip(),
                            "context": context.strip(),
                            "line_number": j + 1,
                        })
                
                if matching_lines:
                    results.append({
                        "page": page_num,
                        "matches": matching_lines[:3],  # Limit matches per page
                    })
                    
                    if len(results) >= max_results:
                        break
    
    return results[:max_results]


# Pre-defined code citations for common damage categories
# Page numbers reference the extracted 1988 UBC PDF
_DAMAGE_CODE_REFERENCES = {
    "fire": {
        "ubc_sections": [
            "Chapter 17: Classification of All Buildings by Type of Construction (p. 100-114)",
            "Chapter 18: Type I Fire-Resistive Buildings - Sec. 1801-1807 (p. 115-121)",
            "Chapter 42: Interior Wall and Ceiling Finish - flame spread requirements (p. 694-695)",
            "Chapter 43: Fire-Resistive Standards - Sec. 4301-4307 (p. 697-704)",
            "Table 17-A: Fire-resistive requirements by construction type",
        ],
        "key_requirements": [
            "Sec. 1801: Type I buildings require fire-resistive structural elements",
            "Sec. 4302: Fire-resistive materials must meet UBC standards",
            "Sec. 4303: Protection of structural members from fire",
            "Sec. 4304: Fire-resistive walls and partitions",
            "Sec. 4305: Floor-ceiling and roof-ceiling assemblies",
        ],
        "pages_to_review": [100, 115, 116, 117, 140, 141, 694, 697, 698],
    },
    "structural": {
        "ubc_sections": [
            "Chapter 23: General Design Requirements - Sec. 2301-2312 (p. 132-179)",
            "Chapter 26: Concrete - Sec. 2601-2627 (p. 377-520)",
            "Chapter 27: Steel - Sec. 2701-2725 (p. 521-580)",
            "Section 2312: Earthquake Regulations (p. 140-179)",
        ],
        "key_requirements": [
            "Sec. 2303: Design methods for structural adequacy",
            "Sec. 2309: Walls and structural framing requirements",
            "Sec. 2312: Seismic Zone 4 design requirements for LA area",
            "Sec. 2722: Steel structures resisting earthquake forces (p. 563)",
        ],
        "pages_to_review": [132, 133, 137, 140, 377, 521, 563],
    },
    "egress": {
        "ubc_sections": [
            "Chapter 33: Exits - Sec. 3301-3324 (p. 634-666)",
            "Sec. 3302: Occupant Load (p. 635)",
            "Sec. 3303: Exits Required (p. 636)",
            "Sec. 3305: Corridors and Exterior Exit Balconies (p. 642)",
            "Sec. 3306: Stairways (p. 644)",
        ],
        "key_requirements": [
            "Sec. 3302: Occupant load calculations determine required exits",
            "Sec. 3303: Minimum number and width of exits",
            "Sec. 3305: Corridor construction and width requirements",
            "Sec. 3306: Stairway construction, width, and enclosure",
            "Sec. 3309: Stairway and elevator enclosures (p. 648)",
            "Sec. 3310: Smokeproof enclosures (p. 649)",
        ],
        "pages_to_review": [634, 635, 636, 642, 644, 648, 649],
    },
    "glazing": {
        "ubc_sections": [
            "Chapter 54: Glass and Glazing - Sec. 5401-5408 (p. 787-793)",
            "Chapter 34: Sloped Glazing and Skylights (p. 667-668)",
            "Chapter 52: Light-transmitting Plastics (p. 781-786)",
        ],
        "key_requirements": [
            "Sec. 5401: Scope of glazing requirements",
            "Sec. 5403: Area limitations for glass panels",
            "Sec. 5406: Safety glazing in hazardous locations (p. 788)",
        ],
        "pages_to_review": [667, 781, 787, 788],
    },
    "mechanical": {
        "ubc_sections": [
            "Section 1807(d): Smoke Detection Systems in high-rise (p. 141)",
            "Section 1807(g): Smoke Control requirements (p. 142)",
            "Chapter 37: Chimneys, Fireplaces and Barbecues (p. 670-679)",
        ],
        "key_requirements": [
            "Sec. 1807(d): Smoke detectors in mechanical/electrical rooms",
            "Sec. 1807(d)(2): Return/exhaust air plenum smoke detection",
            "Sec. 1807(g): Mechanical ventilation for smoke removal",
            "Sec. 1807(g)(2): Air-handling for smoke removal under fire conditions",
        ],
        "pages_to_review": [141, 142, 670],
    },
    "electrical": {
        "ubc_sections": [
            "Section 1807(i): Standby Power, Light and Emergency Systems (p. 143-144)",
            "Chapter 51: Elevators - Sec. 5101-5106 (p. 776-780)",
        ],
        "key_requirements": [
            "Sec. 1807(i)(1): Standby power generating system required",
            "Sec. 1807(i)(2): Standby lighting for exits and control station",
            "Sec. 1807(i)(3): Emergency systems - 10 second response time",
            "Sec. 1807(e): Alarm and Communication Systems (p. 141)",
        ],
        "pages_to_review": [141, 143, 144, 776],
    },
    "sprinkler": {
        "ubc_sections": [
            "Chapter 38: Fire-extinguishing Systems - Sec. 3801-3807 (p. 680-686)",
            "Section 1807(c): Automatic Sprinkler System for high-rise (p. 140)",
        ],
        "key_requirements": [
            "Sec. 3801: Scope of fire-extinguishing systems",
            "Sec. 3802: Automatic fire-extinguishing systems required",
            "Sec. 3805: Standpipe requirements (p. 685)",
            "Sec. 1807(c)(1): High-rise sprinkler system design per UBC Standard 38-1",
            "Sec. 1807(c)(1)(A): Shutoff valves and water-flow device per floor",
            "Sec. 1807(c)(1)(B): Secondary on-site water supply for Seismic Zone 4",
        ],
        "pages_to_review": [140, 680, 681, 685],
    },
    "high_rise": {
        "ubc_sections": [
            "Section 1807: Special Provisions for Group B, Division 2 Office Buildings (p. 140-144)",
        ],
        "key_requirements": [
            "Sec. 1807(a): Applies to buildings with floors >75 feet above fire dept access",
            "Sec. 1807(c): Automatic sprinkler system throughout",
            "Sec. 1807(d): Smoke detection systems",
            "Sec. 1807(e): Alarm and communication systems - voice alarm, public address, fire dept comm",
            "Sec. 1807(f): Central control station requirements (p. 142)",
            "Sec. 1807(g): Smoke control - mechanical ventilation",
            "Sec. 1807(h): Elevator requirements - lobby separation, smoke detectors, automatic recall",
            "Sec. 1807(i): Standby power - 60 second auto-transfer, 2-hour fuel supply",
            "Sec. 1807(j): Exits - stairway door unlocking from central control",
            "Sec. 1807(k): Seismic considerations for life safety equipment",
        ],
        "pages_to_review": [140, 141, 142, 143, 144],
    },
    "elevator": {
        "ubc_sections": [
            "Chapter 51: Elevators, Dumbwaiters, Escalators and Moving Walks (p. 776-780)",
            "Section 1807(h): Elevator requirements for high-rise (p. 143)",
        ],
        "key_requirements": [
            "Sec. 5102: Elevator and elevator lobby enclosures",
            "Sec. 5104: Hoistway venting requirements",
            "Sec. 1807(h)(1): Elevator lobbies separated by 1-hour fire-resistive walls",
            "Sec. 1807(h)(2): Smoke detector in each elevator lobby",
            "Sec. 1807(h)(2): Automatic recall to main floor upon smoke detection",
            "Sec. 1807(h)(3): Hoistways not vented through machine room",
        ],
        "pages_to_review": [143, 776, 777, 778],
    },
}


# =============================================================================
# STRANDS TOOLS
# =============================================================================

@tool
def read_building_code_toc() -> str:
    """Read the 1988 Uniform Building Code Table of Contents.
    
    Returns the 14-page TOC (pages 7-20) with all chapters and sections listed.
    Use this first to understand the code structure before looking up specifics.
    
    The 1988 UBC has 951 pages organized into:
    - Parts I-XI (major divisions)
    - Chapters 1-60+ (specific topics)
    - Appendix chapters
    
    Returns:
        The full table of contents as markdown text.
    """
    if not TOC_PATH.exists():
        return "Error: TOC not found. Run 'python scripts/extract_building_code.py toc' first."
    return TOC_PATH.read_text(encoding="utf-8")


@tool
def get_building_code_page(page_number: int) -> str:
    """Get a specific page from the 1988 Uniform Building Code.
    
    The UBC has 951 pages total. Key page ranges for damage assessment:
    - Pages 100-114: Chapter 17 (Construction Types)
    - Pages 115-144: Chapter 18 (Type I Fire-Resistive, incl. Sec 1807 High-Rise)
    - Pages 132-179: Chapter 23 (Structural Design)
    - Pages 377-520: Chapter 26 (Concrete)
    - Pages 521-580: Chapter 27 (Steel)
    - Pages 634-666: Chapter 33 (Exits)
    - Pages 680-686: Chapter 38 (Fire-extinguishing Systems)
    - Pages 697-704: Chapter 43 (Fire-Resistive Standards)
    - Pages 776-780: Chapter 51 (Elevators)
    - Pages 787-793: Chapter 54 (Glass and Glazing)
    
    Args:
        page_number: Page number between 1 and 951.
        
    Returns:
        The markdown content of that page.
    """
    if page_number < 1 or page_number > 951:
        return f"Error: Invalid page number {page_number}. Valid range is 1-951."
    return _load_page(page_number)


@tool
def search_building_code(query: str, max_results: int = 10) -> str:
    """Search the 1988 UBC for specific terms or phrases.
    
    Searches the full 951-page document for matching text and returns
    excerpts with page numbers for citation purposes.
    
    Good search terms include:
    - Section numbers: "Sec. 1807", "Section 3306"
    - Topics: "sprinkler", "fire-resistive", "high-rise", "stairway"
    - Requirements: "shall be", "required", "minimum"
    
    Args:
        query: Search term (e.g., 'sprinkler', 'fire-resistive', 'high-rise').
               Case-insensitive.
        max_results: Maximum number of page matches to return (default 10).
        
    Returns:
        JSON-formatted search results with page numbers and matching excerpts.
    """
    results = _search_code(query, max_results)
    
    if not results:
        return f"No results found for '{query}'. Try different search terms."
    
    # Format results for readability
    output_lines = [f"## Search Results for: '{query}'", f"Found matches on {len(results)} pages:", ""]
    
    for result in results:
        output_lines.append(f"### Page {result['page']}")
        for match in result["matches"]:
            output_lines.append(f"**Line {match['line_number']}:**")
            output_lines.append(f"```")
            output_lines.append(match["context"])
            output_lines.append(f"```")
            output_lines.append("")
    
    return "\n".join(output_lines)


@tool
def get_code_requirements(category: str) -> str:
    """Get pre-compiled code requirements for a damage assessment category.
    
    Returns relevant UBC sections, key requirements, and page numbers
    for common damage categories. Use this for quick reference before
    diving into specific pages.
    
    Args:
        category: One of the following damage categories:
            - 'fire': Fire damage, fire-resistive construction
            - 'structural': Structural systems, seismic design
            - 'egress': Exits, stairways, corridors
            - 'glazing': Glass, curtain walls, skylights
            - 'mechanical': HVAC, smoke control
            - 'electrical': Power, emergency systems
            - 'sprinkler': Fire suppression systems
            - 'high_rise': Section 1807 high-rise requirements
            - 'elevator': Elevator systems and requirements
            
    Returns:
        Formatted text with relevant code sections, requirements, and page numbers.
    """
    category_lower = category.lower().replace("-", "_").replace(" ", "_")
    
    # Try exact match first
    if category_lower not in _DAMAGE_CODE_REFERENCES:
        # Try partial match
        for key in _DAMAGE_CODE_REFERENCES:
            if key in category_lower or category_lower in key:
                category_lower = key
                break
        else:
            available = ", ".join(sorted(_DAMAGE_CODE_REFERENCES.keys()))
            return f"Unknown category: '{category}'. Available categories: {available}"
    
    refs = _DAMAGE_CODE_REFERENCES[category_lower]
    
    lines = [
        f"## 1988 UBC Requirements: {category.upper()}",
        "",
        "### Applicable Code Sections",
    ]
    for section in refs["ubc_sections"]:
        lines.append(f"- {section}")
    
    lines.append("")
    lines.append("### Key Requirements")
    for req in refs["key_requirements"]:
        lines.append(f"- {req}")
    
    lines.append("")
    lines.append("### Pages to Review")
    pages = refs.get("pages_to_review", [])
    if pages:
        lines.append(f"For detailed requirements, review pages: {', '.join(str(p) for p in pages)}")
        lines.append("")
        lines.append("Use `get_building_code_page(page_number)` to read specific pages.")
    
    return "\n".join(lines)


@tool
def get_high_rise_requirements() -> str:
    """Get the complete Section 1807 high-rise building requirements.
    
    Section 1807 of the 1988 UBC establishes special provisions for
    high-rise office buildings (Group B, Division 2) with floors more
    than 75 feet above fire department access.
    
    Nakatomi Plaza, as a 30+ story office building, is subject to ALL
    Section 1807 requirements. This tool returns a summary plus the
    actual code text from pages 140-144.
    
    Returns:
        Complete Section 1807 requirements with code citations.
    """
    lines = [
        "# Section 1807: High-Rise Building Requirements",
        "",
        "## Applicability",
        "Applies to Group B, Division 2 (Office) and Group R, Division 1 occupancies",
        "with floors used for human occupancy located more than **75 feet** above the",
        "lowest level of fire department access.",
        "",
        "**Nakatomi Plaza Status**: As a 30+ story office building, ALL Section 1807",
        "requirements apply.",
        "",
        "## Required Systems Summary",
        "",
        "| Subsection | Requirement |",
        "|------------|-------------|",
        "| 1807(a) | Scope - applies to buildings >75 ft |",
        "| 1807(b) | Certificate of Occupancy requirements |",
        "| 1807(c) | Automatic sprinkler system throughout |",
        "| 1807(d) | Smoke detection systems |",
        "| 1807(e) | Alarm and communication systems |",
        "| 1807(f) | Central control station |",
        "| 1807(g) | Smoke control (mechanical ventilation) |",
        "| 1807(h) | Elevator requirements |",
        "| 1807(i) | Standby power, light, emergency systems |",
        "| 1807(j) | Exit requirements |",
        "| 1807(k) | Seismic considerations |",
        "",
        "## Full Code Text (Pages 140-144)",
        "",
    ]
    
    # Load the actual pages
    for page_num in [140, 141, 142, 143, 144]:
        page_content = _load_page(page_num)
        lines.append(f"### Page {page_num}")
        lines.append(page_content)
        lines.append("")
    
    return "\n".join(lines)


# =============================================================================
# TOOL COLLECTION
# =============================================================================

# List of all building code tools for easy import into agents
BUILDING_CODE_TOOLS = [
    read_building_code_toc,
    get_building_code_page,
    search_building_code,
    get_code_requirements,
    get_high_rise_requirements,
]
