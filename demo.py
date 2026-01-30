#!/usr/bin/env python3
"""
Demonstration script for pdf_to_plan system.

This script shows how to use the pdf_to_plan library programmatically
(as opposed to using the CLI).
"""

import asyncio
import os
from pathlib import Path

from pdf_to_plan.acquisition.doi_resolver import DOIResolver
from pdf_to_plan.acquisition.pdf_downloader import PDFDownloader
from pdf_to_plan.generation.llm_client import LLMClient
from pdf_to_plan.parsing.pymupdf_parser import PyMuPDFParser
from pdf_to_plan.storage.database import Database
from pdf_to_plan.storage.file_manager import FileManager
from pdf_to_plan.storage.models import Paper, ParsedContent


async def demo_full_pipeline(doi: str):
    """Demonstrate the full pipeline for analyzing a paper.

    Args:
        doi: DOI of the paper to analyze
    """
    print(f"\n{'='*70}")
    print(f"PDF-to-Plan Demo: Analyzing {doi}")
    print(f"{'='*70}\n")

    # Initialize components
    print("1. Initializing components...")
    data_dir = Path("./demo_data")
    data_dir.mkdir(exist_ok=True)

    db = Database(data_dir / "database.db")
    file_manager = FileManager(data_dir)
    doi_resolver = DOIResolver(email=os.getenv("UNPAYWALL_EMAIL", "test@example.com"))
    pdf_downloader = PDFDownloader()
    pdf_parser = PyMuPDFParser()

    # Only initialize LLM client if API key is available
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if api_key and not api_key.startswith("test-"):
        llm_client = LLMClient(api_key=api_key)
        llm_available = True
    else:
        llm_client = None
        llm_available = False
        print("   ⚠️  No valid Anthropic API key found - LLM features will be skipped")

    print("   ✓ Components initialized\n")

    # Step 2: Resolve DOI and get metadata
    print("2. Resolving DOI and fetching metadata...")
    try:
        metadata = await doi_resolver.get_metadata(doi)
        print(f"   ✓ Title: {metadata.get('title')}")
        print(f"   ✓ Year: {metadata.get('year')}")
        print(f"   ✓ Authors: {', '.join(metadata.get('authors', [])[:3])}")
        print(f"   ✓ Open Access: {metadata.get('is_oa')}\n")
    except Exception as e:
        print(f"   ✗ Failed to fetch metadata: {e}\n")
        return

    # Step 3: Download PDF
    print("3. Downloading PDF...")
    try:
        pdf_url = await doi_resolver.resolve(doi)
        if not pdf_url:
            print("   ✗ Paper is not open access\n")
            return

        pdf_path = file_manager.get_pdf_path(doi)
        if not pdf_path.exists():
            await pdf_downloader.download(pdf_url, pdf_path)
            file_size = pdf_path.stat().st_size / 1024 / 1024
            print(f"   ✓ Downloaded: {file_size:.2f} MB")
        else:
            print(f"   ✓ Using cached PDF")
        print(f"   ✓ Saved to: {pdf_path}\n")
    except Exception as e:
        print(f"   ✗ Failed to download PDF: {e}\n")
        return

    # Step 4: Parse PDF
    print("4. Parsing PDF...")
    try:
        full_text, sections, quality_score = pdf_parser.parse(pdf_path)
        word_count = len(full_text.split())
        print(f"   ✓ Extracted {word_count:,} words")
        print(f"   ✓ Quality score: {quality_score:.2f}")
        print(f"   ✓ Detected sections: {', '.join(sections.keys())}\n")

        # Save to database
        paper = Paper(
            doi=doi,
            title=metadata.get("title"),
            authors=metadata.get("authors"),
            year=metadata.get("year"),
            journal=metadata.get("journal"),
            pdf_path=str(pdf_path),
            pdf_hash=pdf_parser.calculate_hash(pdf_path),
        )
        db.save_paper(paper)

        parsed_content = ParsedContent(
            paper_doi=doi,
            parser_used="pymupdf",
            full_text=full_text,
            sections=sections,
            quality_score=quality_score,
            parse_date=asyncio.get_event_loop().time(),
        )
        # Note: parse_date should be datetime, but using timestamp for demo
        from datetime import datetime
        parsed_content.parse_date = datetime.now()
        db.save_parsed_content(doi, parsed_content)

    except Exception as e:
        print(f"   ✗ Failed to parse PDF: {e}\n")
        return

    # Step 5: Generate implementation plan (if LLM available)
    if llm_available and llm_client:
        print("5. Generating implementation plan with Claude...")
        try:
            methods_text = sections.get("methods", "") or sections.get("theory", "")
            results_text = sections.get("results")

            if not methods_text:
                print("   ⚠️  No methods section found, using first 5000 chars")
                methods_text = full_text[:5000]

            plan = await llm_client.generate_plan(
                paper_title=metadata.get("title", doi),
                methods_text=methods_text,
                results_text=results_text,
                paper_doi=doi,
            )

            print(f"   ✓ Generated plan with {len(plan.methods)} methods")
            print(f"   ✓ Extracted {len(plan.test_targets)} test targets")
            print(f"   ✓ Complexity: {plan.estimated_complexity}\n")

            # Save plan
            db.save_implementation_plan(doi, plan)

            # Export to files
            md_path = file_manager.save_plan_markdown(doi, plan)
            json_path = file_manager.save_plan_json(doi, plan)
            script_path = file_manager.save_plan_script(doi, plan)

            print("6. Saved outputs:")
            print(f"   ✓ Markdown: {md_path}")
            print(f"   ✓ JSON: {json_path}")
            print(f"   ✓ Python script: {script_path}\n")

            # Show a preview of the plan
            print("7. Plan Preview:")
            print(f"   Summary: {plan.summary[:200]}...")
            print(f"\n   Methods:")
            for i, method in enumerate(plan.methods[:3], 1):
                print(f"     {i}. {method.name} ({method.method_type})")
            if len(plan.methods) > 3:
                print(f"     ... and {len(plan.methods) - 3} more")

            if plan.test_targets:
                print(f"\n   Test Targets:")
                for target in plan.test_targets[:5]:
                    print(f"     - {target.target_name}: {target.expected_value} {target.unit}")
                if len(plan.test_targets) > 5:
                    print(f"     ... and {len(plan.test_targets) - 5} more")

        except Exception as e:
            print(f"   ✗ Failed to generate plan: {e}\n")
            import traceback
            traceback.print_exc()
    else:
        print("5. Skipping LLM plan generation (no API key)\n")

    print(f"\n{'='*70}")
    print("Demo complete!")
    print(f"{'='*70}\n")


async def demo_list_papers():
    """Demonstrate listing papers from the database."""
    print("\nListing papers in database:")
    print("-" * 70)

    data_dir = Path("./demo_data")
    if not (data_dir / "database.db").exists():
        print("No database found. Run the full pipeline demo first.")
        return

    db = Database(data_dir / "database.db")
    papers = db.list_papers()

    if not papers:
        print("No papers found in database.")
        return

    for i, paper in enumerate(papers, 1):
        print(f"\n{i}. {paper.title or 'Untitled'}")
        print(f"   DOI: {paper.doi}")
        print(f"   Year: {paper.year or 'N/A'}")
        if paper.authors:
            authors_str = ", ".join(paper.authors[:3])
            if len(paper.authors) > 3:
                authors_str += ", et al."
            print(f"   Authors: {authors_str}")

    print(f"\nTotal: {len(papers)} paper(s)")


def main():
    """Main demo function."""
    import sys

    # Check for command line arguments
    if len(sys.argv) > 1:
        doi = sys.argv[1]
    else:
        # Use the test DOI from the plan
        doi = "10.5772/intechopen.72020"
        print(f"No DOI provided, using test DOI: {doi}")

    # Run the demo
    asyncio.run(demo_full_pipeline(doi))

    # List papers
    asyncio.run(demo_list_papers())


if __name__ == "__main__":
    main()
