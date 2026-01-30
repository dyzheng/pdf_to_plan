"""CLI commands implementation."""

import asyncio
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from ..acquisition.doi_resolver import DOIResolver
from ..acquisition.pdf_downloader import PDFDownloader
from ..cli.config import Config
from ..generation.llm_client import LLMClient
from ..parsing.pymupdf_parser import PyMuPDFParser
from ..storage.database import Database
from ..storage.file_manager import FileManager
from ..storage.models import Paper, ParsedContent

logger = logging.getLogger(__name__)
console = Console()


class CommandHandler:
    """Handler for CLI commands."""

    def __init__(self, config: Config):
        """Initialize command handler.

        Args:
            config: Configuration object
        """
        self.config = config
        self.db = Database(config.storage.data_dir / "database.db")
        self.file_manager = FileManager(config.storage.data_dir)
        self.doi_resolver = DOIResolver(config.api.unpaywall_email)
        self.pdf_downloader = PDFDownloader(
            timeout_seconds=config.processing.timeout_seconds
        )
        self.pdf_parser = PyMuPDFParser()
        self.llm_client = LLMClient(
            api_key=config.api.anthropic_api_key,
            model=config.api.anthropic_model,
            max_tokens=config.api.anthropic_max_tokens,
            temperature=config.api.anthropic_temperature,
        )

    def init_project(self) -> None:
        """Initialize project directories and database."""
        console.print("[bold blue]Initializing pdf-to-plan...[/bold blue]")

        # Create directories
        self.config.storage.data_dir.mkdir(parents=True, exist_ok=True)
        self.file_manager.pdfs_dir.mkdir(parents=True, exist_ok=True)
        self.file_manager.cache_dir.mkdir(parents=True, exist_ok=True)
        self.file_manager.plans_dir.mkdir(parents=True, exist_ok=True)

        console.print(
            f"[green]✓[/green] Created data directory: {self.config.storage.data_dir}"
        )
        console.print(
            f"[green]✓[/green] Created PDFs directory: {self.file_manager.pdfs_dir}"
        )
        console.print(
            f"[green]✓[/green] Created cache directory: {self.file_manager.cache_dir}"
        )
        console.print(
            f"[green]✓[/green] Created plans directory: {self.file_manager.plans_dir}"
        )
        console.print("[green]✓[/green] Initialized database")
        console.print("\n[bold green]Initialization complete![/bold green]")

    async def analyze_paper(
        self, doi: str, verbose: bool = False, force_reparse: bool = False
    ) -> None:
        """Analyze a paper end-to-end.

        Args:
            doi: DOI identifier
            verbose: Enable verbose output
            force_reparse: Force re-parsing even if cached
        """
        console.print(f"\n[bold blue]Analyzing paper: {doi}[/bold blue]\n")

        try:
            # Step 1: Resolve DOI and get metadata
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task("Resolving DOI...", total=None)

                metadata = await self.doi_resolver.get_metadata(doi)
                pdf_url = await self.doi_resolver.resolve(doi)

                progress.update(task, completed=True)

            console.print(f"[green]✓[/green] Found: \"{metadata.get('title')}\"")
            if metadata.get("authors"):
                authors_str = ", ".join(metadata["authors"][:3])
                if len(metadata["authors"]) > 3:
                    authors_str += ", et al."
                console.print(f"[green]✓[/green] Authors: {authors_str}")

            if not pdf_url:
                console.print(
                    "[red]✗[/red] Paper is not open access. Please provide PDF manually."
                )
                return

            console.print(f"[green]✓[/green] Found open access PDF")

            # Step 2: Download PDF
            pdf_path = self.file_manager.get_pdf_path(doi)

            if not pdf_path.exists() or force_reparse:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    task = progress.add_task("Downloading PDF...", total=None)

                    await self.pdf_downloader.download(pdf_url, pdf_path)

                    progress.update(task, completed=True)

                file_size = pdf_path.stat().st_size / 1024 / 1024
                console.print(
                    f"[green]✓[/green] Downloaded PDF ({file_size:.2f} MB)"
                )
            else:
                console.print("[green]✓[/green] Using cached PDF")

            # Save paper metadata
            paper = Paper(
                doi=doi,
                title=metadata.get("title"),
                authors=metadata.get("authors"),
                year=metadata.get("year"),
                journal=metadata.get("journal"),
                pdf_path=str(pdf_path),
                pdf_hash=self.pdf_parser.calculate_hash(pdf_path),
                download_date=datetime.now(),
            )
            self.db.save_paper(paper)

            # Step 3: Parse PDF
            parsed_content = self.db.get_parsed_content(doi)

            if not parsed_content or force_reparse:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    task = progress.add_task("Parsing PDF...", total=None)

                    full_text, sections, quality_score = self.pdf_parser.parse(
                        pdf_path
                    )

                    progress.update(task, completed=True)

                word_count = len(full_text.split())
                console.print(
                    f"[green]✓[/green] Extracted {word_count:,} words "
                    f"(quality: {quality_score:.2f})"
                )
                console.print(
                    f"[green]✓[/green] Detected {len(sections)} sections: "
                    f"{', '.join(sections.keys())}"
                )

                # Save parsed content
                parsed_content = ParsedContent(
                    paper_doi=doi,
                    parser_used="pymupdf",
                    full_text=full_text,
                    sections=sections,
                    quality_score=quality_score,
                    parse_date=datetime.now(),
                )
                self.db.save_parsed_content(doi, parsed_content)
            else:
                console.print("[green]✓[/green] Using cached parsed content")

            # Step 4: Generate implementation plan
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task(
                    "Generating implementation plan with Claude...", total=None
                )

                # Get methods and results sections
                methods_text = parsed_content.sections.get(
                    "methods", ""
                ) or parsed_content.sections.get("theory", "")
                results_text = parsed_content.sections.get("results")

                if not methods_text:
                    console.print(
                        "[yellow]![/yellow] No methods section found, using full text"
                    )
                    methods_text = parsed_content.full_text[:10000]  # Limit size

                plan = await self.llm_client.generate_plan(
                    paper_title=paper.title or doi,
                    methods_text=methods_text,
                    results_text=results_text,
                    paper_doi=doi,
                )

                progress.update(task, completed=True)

            console.print(
                f"[green]✓[/green] Generated plan with {len(plan.methods)} methods"
            )
            console.print(
                f"[green]✓[/green] Extracted {len(plan.test_targets)} test targets"
            )
            console.print(
                f"[green]✓[/green] Complexity: {plan.estimated_complexity}"
            )

            # Save plan
            self.db.save_implementation_plan(doi, plan)

            # Save output files
            md_path = self.file_manager.save_plan_markdown(doi, plan)
            json_path = self.file_manager.save_plan_json(doi, plan)
            script_path = self.file_manager.save_plan_script(doi, plan)

            console.print("\n[bold green]Analysis complete![/bold green]\n")
            console.print(f"Plan saved to: {md_path}")
            console.print(f"JSON data: {json_path}")
            console.print(f"Python script: {script_path}")
            console.print(
                f"\nRun 'pdf-to-plan show {doi}' to view the plan."
            )

        except Exception as e:
            console.print(f"\n[bold red]Error:[/bold red] {e}")
            logger.exception("Analysis failed")
            raise

    async def download_paper(self, doi: str) -> None:
        """Download paper PDF only.

        Args:
            doi: DOI identifier
        """
        console.print(f"\n[bold blue]Downloading paper: {doi}[/bold blue]\n")

        try:
            # Resolve DOI
            metadata = await self.doi_resolver.get_metadata(doi)
            pdf_url = await self.doi_resolver.resolve(doi)

            console.print(f"[green]✓[/green] Found: \"{metadata.get('title')}\"")

            if not pdf_url:
                console.print(
                    "[red]✗[/red] Paper is not open access. Please provide PDF manually."
                )
                return

            # Download PDF
            pdf_path = self.file_manager.get_pdf_path(doi)
            await self.pdf_downloader.download(pdf_url, pdf_path)

            file_size = pdf_path.stat().st_size / 1024 / 1024
            console.print(
                f"[green]✓[/green] Downloaded PDF ({file_size:.2f} MB)"
            )
            console.print(f"Saved to: {pdf_path}")

            # Save paper metadata
            paper = Paper(
                doi=doi,
                title=metadata.get("title"),
                authors=metadata.get("authors"),
                year=metadata.get("year"),
                journal=metadata.get("journal"),
                pdf_path=str(pdf_path),
                pdf_hash=self.pdf_parser.calculate_hash(pdf_path),
                download_date=datetime.now(),
            )
            self.db.save_paper(paper)

        except Exception as e:
            console.print(f"\n[bold red]Error:[/bold red] {e}")
            logger.exception("Download failed")
            raise

    def show_plan(self, doi: str, format: str = "md") -> None:
        """Show implementation plan for a paper.

        Args:
            doi: DOI identifier
            format: Output format (md, json, script)
        """
        plan = self.db.get_implementation_plan(doi)

        if not plan:
            console.print(f"[red]✗[/red] No plan found for: {doi}")
            console.print("Run 'pdf-to-plan analyze {doi}' first.")
            return

        if format == "md":
            md_path = self.file_manager.get_plan_dir(doi) / "plan.md"
            if md_path.exists():
                console.print(md_path.read_text())
            else:
                # Generate on the fly
                markdown = self.file_manager._generate_markdown(plan)
                console.print(markdown)

        elif format == "json":
            console.print(plan.model_dump_json(indent=2))

        elif format == "script":
            script_path = self.file_manager.get_plan_dir(doi) / "implementation.py"
            if script_path.exists():
                console.print(script_path.read_text())
            else:
                # Generate on the fly
                script = self.file_manager._generate_script(plan)
                console.print(script)

    def list_papers(self, format: str = "table") -> None:
        """List all processed papers.

        Args:
            format: Output format (table, json)
        """
        papers = self.db.list_papers()

        if not papers:
            console.print("[yellow]No papers found.[/yellow]")
            console.print("Run 'pdf-to-plan analyze <doi>' to process a paper.")
            return

        if format == "table":
            table = Table(title="Processed Papers")
            table.add_column("DOI", style="cyan")
            table.add_column("Title", style="white")
            table.add_column("Year", style="green")
            table.add_column("Authors", style="yellow")

            for paper in papers:
                authors = ""
                if paper.authors:
                    authors = ", ".join(paper.authors[:2])
                    if len(paper.authors) > 2:
                        authors += ", et al."

                table.add_row(
                    paper.doi,
                    paper.title or "N/A",
                    str(paper.year) if paper.year else "N/A",
                    authors or "N/A",
                )

            console.print(table)

        elif format == "json":
            import json

            papers_dict = [paper.model_dump() for paper in papers]
            console.print(json.dumps(papers_dict, indent=2, default=str))

    def export_plan(
        self, doi: str, output: Path, format: str = "md"
    ) -> None:
        """Export plan to file.

        Args:
            doi: DOI identifier
            output: Output file path
            format: Output format (md, json, script)
        """
        plan = self.db.get_implementation_plan(doi)

        if not plan:
            console.print(f"[red]✗[/red] No plan found for: {doi}")
            return

        output.parent.mkdir(parents=True, exist_ok=True)

        if format == "md":
            markdown = self.file_manager._generate_markdown(plan)
            output.write_text(markdown)
        elif format == "json":
            output.write_text(plan.model_dump_json(indent=2))
        elif format == "script":
            script = self.file_manager._generate_script(plan)
            output.write_text(script)

        console.print(f"[green]✓[/green] Exported plan to: {output}")

    def clean(
        self, cache: bool = False, pdfs: bool = False, all: bool = False
    ) -> None:
        """Clean cache and/or PDFs.

        Args:
            cache: Clean cache directory
            pdfs: Clean PDFs directory
            all: Clean everything
        """
        if all:
            cache = True
            pdfs = True

        if cache:
            self.file_manager.clean_cache()
            console.print("[green]✓[/green] Cleaned cache")

        if pdfs:
            for pdf_file in self.file_manager.pdfs_dir.glob("*.pdf"):
                pdf_file.unlink()
            console.print("[green]✓[/green] Cleaned PDFs")

        if not cache and not pdfs:
            console.print(
                "[yellow]Specify --cache, --pdfs, or --all to clean[/yellow]"
            )
