"""Building Code Agent for looking up relevant code sections.

This agent searches the extracted 1988 Uniform Building Code (UBC)
and returns relevant citations for damage assessment reports.

The 1988 UBC is the authoritative code for Nakatomi Plaza's construction,
containing detailed technical requirements for fire-resistive construction,
structural design, means of egress, and high-rise building provisions.
"""

import json
import re
from pathlib import Path
from typing import Any

from strands import Agent
from strands.models import BedrockModel

from ..config import (
    AWS_REGION,
    BedrockModelConfig,
    get_model_config,
)


# Paths
BUILDING_CODE_DIR = Path("data/building_code")
FULL_CODE_PATH = BUILDING_CODE_DIR / "full_code.md"
TOC_PATH = BUILDING_CODE_DIR / "toc.md"


def load_building_code() -> str:
    """Load the full building code text."""
    if not FULL_CODE_PATH.exists():
        raise FileNotFoundError(
            f"Building code not found at {FULL_CODE_PATH}. "
            "Run 'python scripts/extract_building_code.py full' first."
        )
    return FULL_CODE_PATH.read_text(encoding="utf-8")


def load_toc() -> str:
    """Load the table of contents."""
    if not TOC_PATH.exists():
        return ""
    return TOC_PATH.read_text(encoding="utf-8")


def load_page(page_number: int) -> str:
    """Load a specific page of the building code."""
    page_path = BUILDING_CODE_DIR / f"page_{page_number:03d}.md"
    if not page_path.exists():
        return f"Page {page_number} not found."
    return page_path.read_text(encoding="utf-8")


def search_code_sections(query: str, full_code: str) -> list[dict[str, Any]]:
    """Search for relevant sections in the building code.
    
    Args:
        query: Search terms (e.g., "fire", "structural", "egress")
        full_code: Full building code text
        
    Returns:
        List of matching sections with page numbers and excerpts
    """
    results = []
    query_lower = query.lower()
    
    # Split by page markers
    pages = re.split(r'\n---\n## Page (\d+)\n', full_code)
    
    # pages[0] is header, then alternating page_num, content
    current_page = 0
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
                        "matches": matching_lines[:5],  # Limit matches per page
                    })
    
    return results[:10]  # Limit total results


def get_article_content(article_number: int, full_code: str) -> str:
    """Extract content for a specific article.
    
    Args:
        article_number: Article number (1-13)
        full_code: Full building code text
        
    Returns:
        Content of the article
    """
    # Roman numeral mapping
    roman = {
        1: "I", 2: "II", 3: "III", 4: "IV", 5: "V",
        6: "VI", 7: "VII", 8: "VIII", 9: "IX", 10: "X",
        11: "XI", 12: "XII", 13: "XIII"
    }
    
    if article_number not in roman:
        return f"Invalid article number: {article_number}"
    
    article_marker = f"ARTICLE {roman[article_number]}"
    next_article = f"ARTICLE {roman.get(article_number + 1, 'XIV')}"
    
    # Find article boundaries
    start_idx = full_code.find(article_marker)
    if start_idx == -1:
        return f"Article {article_number} not found"
    
    end_idx = full_code.find(next_article, start_idx + len(article_marker))
    if end_idx == -1:
        end_idx = len(full_code)
    
    return full_code[start_idx:end_idx].strip()


# Pre-defined code citations for common damage categories
# Page numbers reference the extracted 1988 UBC PDF
DAMAGE_CODE_REFERENCES = {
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
        "relevance": "Fire damage compromises fire-resistive ratings per Table 17-A, requiring assessment against original construction type requirements",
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
        "relevance": "Structural damage from explosions/impacts may compromise load-bearing capacity and seismic resistance per Section 2312",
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
        "relevance": "Blocked or damaged exits represent life-safety code violations per Chapter 33 requiring immediate remediation",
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
            "Sec. 5407: Hinged shower doors safety requirements",
        ],
        "relevance": "Curtain wall failure creates weatherproofing, structural envelope, and safety hazards per Chapter 54",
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
        "relevance": "HVAC damage can spread smoke/fire and compromise building pressurization per Sec. 1807(g)",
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
        "relevance": "Electrical damage creates fire/shock hazards and may disable emergency systems per Sec. 1807(i)",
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
        "relevance": "Sprinkler system damage eliminates primary fire suppression per Sec. 1807(c)",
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
        "relevance": "Nakatomi Plaza (30+ stories) is subject to all Sec. 1807 high-rise requirements",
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
        "relevance": "Elevator system damage affects evacuation capability and fire service access per Sec. 1807(h)",
    },
}


def get_code_citations_for_damage(damage_category: str) -> dict[str, Any]:
    """Get relevant code citations for a damage category.
    
    Args:
        damage_category: One of: fire, structural, egress, glazing, mechanical, electrical, sprinkler, high_rise, elevator
        
    Returns:
        Dictionary with ubc_sections, key_requirements, and relevance
    """
    category_lower = damage_category.lower().replace("-", "_").replace(" ", "_")
    
    if category_lower in DAMAGE_CODE_REFERENCES:
        return DAMAGE_CODE_REFERENCES[category_lower]
    
    # Try partial match
    for key in DAMAGE_CODE_REFERENCES:
        if key in category_lower or category_lower in key:
            return DAMAGE_CODE_REFERENCES[key]
    
    return {
        "ubc_sections": ["Refer to applicable 1988 UBC chapter"],
        "key_requirements": ["Search the full code for specific requirements"],
        "relevance": f"No pre-defined citations for '{damage_category}'. Search the full code for specific references.",
    }


def format_citation(
    section: str,
    description: str,
    page: int | None = None,
) -> str:
    """Format a code citation for the report.
    
    Args:
        section: Section identifier (e.g., "Sec. 1807" or "Chapter 33")
        description: Description of the requirement
        page: Optional page number in extracted 1988 UBC document
        
    Returns:
        Formatted citation string
    """
    citation = f"**{section}**: {description}"
    if page:
        citation += f" (1988 UBC p. {page})"
    return citation


class BuildingCodeAgent:
    """Agent for looking up building code citations."""
    
    def __init__(self, model_tier: str = "haiku", verbose: bool = False):
        """Initialize the agent.
        
        Args:
            model_tier: Model tier to use for complex lookups
            verbose: Print debug information
        """
        self.model_tier = model_tier
        self.verbose = verbose
        self._full_code: str | None = None
        self._toc: str | None = None
    
    @property
    def full_code(self) -> str:
        """Lazy load full code."""
        if self._full_code is None:
            self._full_code = load_building_code()
        return self._full_code
    
    @property
    def toc(self) -> str:
        """Lazy load TOC."""
        if self._toc is None:
            self._toc = load_toc()
        return self._toc
    
    def get_citations_for_damage_type(self, damage_type: str) -> dict[str, Any]:
        """Get code citations relevant to a damage type.
        
        Args:
            damage_type: Type of damage (fire, structural, egress, etc.)
            
        Returns:
            Dictionary with citations and context
        """
        # First check pre-defined citations
        citations = get_code_citations_for_damage(damage_type)
        
        # Also search the actual code text
        search_results = search_code_sections(damage_type, self.full_code)
        
        if search_results:
            citations["search_results"] = search_results
        
        return citations
    
    def get_all_relevant_citations(self, damage_types: list[str]) -> dict[str, dict[str, Any]]:
        """Get citations for multiple damage types.
        
        Args:
            damage_types: List of damage types to look up
            
        Returns:
            Dictionary mapping damage types to their citations
        """
        return {
            dtype: self.get_citations_for_damage_type(dtype)
            for dtype in damage_types
        }
    
    def search(self, query: str) -> list[dict[str, Any]]:
        """Search the building code for a query.
        
        Args:
            query: Search terms
            
        Returns:
            List of matching sections
        """
        return search_code_sections(query, self.full_code)
    
    def get_article(self, article_number: int) -> str:
        """Get the full text of an article.
        
        Args:
            article_number: Article number (1-13)
            
        Returns:
            Article content
        """
        return get_article_content(article_number, self.full_code)
    
    def get_page(self, page_number: int) -> str:
        """Get a specific page of the building code.
        
        Args:
            page_number: Page number
            
        Returns:
            Page content
        """
        return load_page(page_number)
    
    def generate_code_summary_for_report(self) -> str:
        """Generate a summary of relevant code provisions for the report.
        
        Returns:
            Markdown-formatted summary
        """
        summary = """## Building Code Reference Summary

### Applicable Code
This assessment references the **1988 Uniform Building Code (UBC)**, the authoritative building code 
applicable to Nakatomi Plaza at the time of its construction. The 1988 UBC contains 951 pages of 
detailed technical requirements for:

- Fire-resistive construction and fire protection
- Structural design and engineering
- Means of egress and life safety
- High-rise building special provisions
- Mechanical, electrical, and plumbing systems

### Building Classification
Based on construction characteristics visible in evidence:
- **Occupancy Type**: Group B, Division 2 (Office)
- **Construction Type**: Type I (Fire-Resistive) per Chapter 18
- **Height Classification**: High-Rise (floors >75 feet above fire department access)
- **Seismic Zone**: Zone 4 (Los Angeles area) per Section 2312

### Critical High-Rise Requirements (Section 1807)
Section 1807 of the 1988 UBC establishes special provisions for high-rise office buildings:

| System | Requirement | UBC Reference |
|--------|-------------|---------------|
| Sprinklers | Automatic system throughout building | Sec. 1807(c) |
| Smoke Detection | Detectors in mechanical/electrical rooms and HVAC plenums | Sec. 1807(d) |
| Communications | Voice alarm, public address, fire dept comm systems | Sec. 1807(e) |
| Central Control | Fire command station with all system controls | Sec. 1807(f) |
| Smoke Control | Mechanical ventilation for smoke removal | Sec. 1807(g) |
| Elevators | Lobby separation, smoke detectors, automatic recall | Sec. 1807(h) |
| Standby Power | 60-second auto-transfer, 2-hour fuel supply | Sec. 1807(i) |
| Exits | Stairway doors unlockable from central control | Sec. 1807(j) |

### Key Code Sections for Damage Assessment
"""
        
        # Add sections for each major damage category
        for category in ["fire", "structural", "egress", "high_rise", "sprinkler", "elevator"]:
            refs = DAMAGE_CODE_REFERENCES.get(category, {})
            if refs:
                summary += f"\n#### {category.replace('_', ' ').title()}\n"
                for section in refs.get("ubc_sections", [])[:3]:
                    summary += f"- {section}\n"
        
        return summary


# Convenience function for CLI/scripts
def lookup_code(damage_type: str, verbose: bool = False) -> dict[str, Any]:
    """Quick lookup of code citations for a damage type.
    
    Args:
        damage_type: Type of damage
        verbose: Print results
        
    Returns:
        Citations dictionary
    """
    agent = BuildingCodeAgent(verbose=verbose)
    citations = agent.get_citations_for_damage_type(damage_type)
    
    if verbose:
        import json
        print(json.dumps(citations, indent=2))
    
    return citations
