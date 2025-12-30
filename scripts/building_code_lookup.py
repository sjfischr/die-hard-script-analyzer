#!/usr/bin/env python
"""CLI for the Building Code Agent.

Usage:
    python scripts/building_code_lookup.py lookup fire
    python scripts/building_code_lookup.py search "sprinkler"
    python scripts/building_code_lookup.py article 4
    python scripts/building_code_lookup.py summary
"""

import argparse
import json
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from diehard_pipeline.agents.building_code_agent import (
    BuildingCodeAgent,
    get_code_citations_for_damage,
    DAMAGE_CODE_REFERENCES,
)


def cmd_lookup(args):
    """Look up code citations for a damage type."""
    agent = BuildingCodeAgent(verbose=args.verbose)
    citations = agent.get_citations_for_damage_type(args.damage_type)
    
    print(f"\n{'='*60}")
    print(f"1988 UBC Citations for: {args.damage_type.upper()}")
    print(f"{'='*60}\n")
    
    print("UBC SECTIONS:")
    for cite in citations.get("ubc_sections", []):
        print(f"  • {cite}")
    
    print("\nKEY REQUIREMENTS:")
    for cite in citations.get("key_requirements", []):
        print(f"  • {cite}")
    
    print(f"\nRELEVANCE:")
    print(f"  {citations.get('relevance', 'N/A')}")
    
    if "search_results" in citations:
        print(f"\nSEARCH RESULTS IN EXTRACTED CODE:")
        for result in citations["search_results"][:3]:
            print(f"\n  Page {result['page']}:")
            for match in result["matches"][:2]:
                print(f"    Line {match['line_number']}: {match['line'][:80]}...")


def cmd_search(args):
    """Search the building code text."""
    agent = BuildingCodeAgent(verbose=args.verbose)
    results = agent.search(args.query)
    
    print(f"\n{'='*60}")
    print(f"Search Results for: '{args.query}'")
    print(f"{'='*60}\n")
    
    if not results:
        print("No results found.")
        return
    
    for result in results:
        print(f"\nPage {result['page']}:")
        print("-" * 40)
        for match in result["matches"]:
            print(f"  Line {match['line_number']}:")
            # Print context with some formatting
            for line in match["context"].split("\n"):
                print(f"    {line}")
            print()


def cmd_article(args):
    """Get a specific article from the code."""
    agent = BuildingCodeAgent(verbose=args.verbose)
    content = agent.get_article(args.number)
    
    print(f"\n{'='*60}")
    print(f"ARTICLE {args.number}")
    print(f"{'='*60}\n")
    print(content[:5000])  # Limit output
    if len(content) > 5000:
        print(f"\n... (truncated, {len(content)} total chars)")


def cmd_page(args):
    """Get a specific page from the code."""
    agent = BuildingCodeAgent(verbose=args.verbose)
    content = agent.get_page(args.number)
    
    print(f"\n{'='*60}")
    print(f"PAGE {args.number}")
    print(f"{'='*60}\n")
    print(content)


def cmd_summary(args):
    """Generate the code summary for the report."""
    agent = BuildingCodeAgent(verbose=args.verbose)
    summary = agent.generate_code_summary_for_report()
    print(summary)


def cmd_list_categories(args):
    """List available damage categories."""
    print("\nAvailable Damage Categories:")
    print("-" * 40)
    for category in DAMAGE_CODE_REFERENCES.keys():
        print(f"  • {category}")
    print("\nUse: python scripts/building_code_lookup.py lookup <category>")


def main():
    parser = argparse.ArgumentParser(
        description="Building Code Agent CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")
    
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # lookup command
    lookup_parser = subparsers.add_parser("lookup", help="Look up citations for a damage type")
    lookup_parser.add_argument("damage_type", help="Damage type (fire, structural, egress, etc.)")
    lookup_parser.set_defaults(func=cmd_lookup)
    
    # search command
    search_parser = subparsers.add_parser("search", help="Search the building code")
    search_parser.add_argument("query", help="Search query")
    search_parser.set_defaults(func=cmd_search)
    
    # article command
    article_parser = subparsers.add_parser("article", help="Get a specific article")
    article_parser.add_argument("number", type=int, help="Article number (1-13)")
    article_parser.set_defaults(func=cmd_article)
    
    # page command
    page_parser = subparsers.add_parser("page", help="Get a specific page")
    page_parser.add_argument("number", type=int, help="Page number")
    page_parser.set_defaults(func=cmd_page)
    
    # summary command
    summary_parser = subparsers.add_parser("summary", help="Generate code summary for report")
    summary_parser.set_defaults(func=cmd_summary)
    
    # list command
    list_parser = subparsers.add_parser("list", help="List available damage categories")
    list_parser.set_defaults(func=cmd_list_categories)
    
    args = parser.parse_args()
    
    if args.command is None:
        parser.print_help()
        return
    
    args.func(args)


if __name__ == "__main__":
    main()
