"""CLI main entry point."""

import asyncio
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from ..cli.commands import CommandHandler
from ..cli.config import load_config
from ..utils.logging_config import setup_logging

app = typer.Typer(
    name="pdf-to-plan",
    help="Extract computational methods from scientific papers and generate implementation plans",
    add_completion=False,
)

console = Console()


def get_handler() -> CommandHandler:
    """Get command handler with loaded config.

    Returns:
        CommandHandler instance

    Raises:
        typer.Exit: If configuration is invalid
    """
    try:
        config = load_config()
        setup_logging(config.log_level)
        return CommandHandler(config)
    except ValueError as e:
        console.print(f"[bold red]Configuration Error:[/bold red] {e}")
        console.print("\nPlease set required environment variables:")
        console.print("  - ANTHROPIC_API_KEY")
        console.print("  - UNPAYWALL_EMAIL")
        console.print("\nSee .env.example for details.")
        raise typer.Exit(1)


@app.command()
def init() -> None:
    """Initialize project directories and database."""
    handler = get_handler()
    handler.init_project()


@app.command()
def analyze(
    doi: str = typer.Argument(..., help="DOI of the paper to analyze"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable verbose output"),
    force_reparse: bool = typer.Option(
        False, "--force-reparse", "-f", help="Force re-parsing even if cached"
    ),
) -> None:
    """Analyze a paper end-to-end (download, parse, generate plan)."""
    handler = get_handler()
    asyncio.run(handler.analyze_paper(doi, verbose, force_reparse))


@app.command()
def download(
    doi: str = typer.Argument(..., help="DOI of the paper to download"),
) -> None:
    """Download paper PDF only."""
    handler = get_handler()
    asyncio.run(handler.download_paper(doi))


@app.command()
def parse(
    pdf_path: Path = typer.Argument(..., help="Path to PDF file", exists=True),
    doi: Optional[str] = typer.Option(None, "--doi", help="DOI of the paper"),
) -> None:
    """Parse existing PDF file."""
    console.print("[yellow]Parse command not yet implemented[/yellow]")
    console.print("Use 'analyze' command with a DOI instead.")


@app.command()
def generate(
    doi: str = typer.Argument(..., help="DOI of the paper"),
) -> None:
    """Generate implementation plan from parsed content."""
    console.print("[yellow]Generate command not yet implemented[/yellow]")
    console.print("Use 'analyze' command instead.")


@app.command(name="extract-tests")
def extract_tests(
    doi: str = typer.Argument(..., help="DOI of the paper"),
) -> None:
    """Extract test targets from paper."""
    console.print("[yellow]Extract-tests command not yet implemented[/yellow]")
    console.print("Test targets are extracted automatically during 'analyze'.")


@app.command(name="list")
def list_papers(
    format: str = typer.Option(
        "table", "--format", "-f", help="Output format (table, json)"
    ),
) -> None:
    """List all processed papers."""
    handler = get_handler()
    handler.list_papers(format)


@app.command()
def show(
    doi: str = typer.Argument(..., help="DOI of the paper"),
    format: str = typer.Option(
        "md", "--format", "-f", help="Output format (md, json, script)"
    ),
) -> None:
    """Show implementation plan for a paper."""
    handler = get_handler()
    handler.show_plan(doi, format)


@app.command()
def export(
    doi: str = typer.Argument(..., help="DOI of the paper"),
    output: Path = typer.Option(..., "--output", "-o", help="Output file path"),
    format: str = typer.Option(
        "md", "--format", "-f", help="Output format (md, json, script)"
    ),
) -> None:
    """Export implementation plan to file."""
    handler = get_handler()
    handler.export_plan(doi, output, format)


@app.command()
def batch(
    dois_file: Path = typer.Argument(..., help="File containing DOIs (one per line)", exists=True),
    parallel: int = typer.Option(5, "--parallel", "-p", help="Number of parallel processes"),
) -> None:
    """Process multiple papers in batch."""
    console.print("[yellow]Batch command not yet implemented[/yellow]")


@app.command()
def clean(
    cache: bool = typer.Option(False, "--cache", help="Clean cache directory"),
    pdfs: bool = typer.Option(False, "--pdfs", help="Clean PDFs directory"),
    all: bool = typer.Option(False, "--all", help="Clean everything"),
) -> None:
    """Clean cache and/or PDFs."""
    handler = get_handler()
    handler.clean(cache, pdfs, all)


def main() -> None:
    """Main entry point."""
    app()


if __name__ == "__main__":
    main()
