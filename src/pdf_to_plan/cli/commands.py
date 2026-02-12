"""CLI commands implementation."""

import asyncio
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.table import Table

from ..acquisition.doi_resolver import DOIResolver
from ..acquisition.pdf_downloader import PDFDownloader
from ..cli.config import Config
from ..generation.llm_client import LLMClient
from ..parsing.pymupdf_parser import PyMuPDFParser
from ..parsing.hybrid_parser import HybridParser
from ..parsing.vision_pdf_parser import VisionPDFParser
from ..storage.database import Database
from ..storage.file_manager import FileManager
from ..storage.models import Paper, ParsedContent, ExtractedTable, BriefPlan

logger = logging.getLogger(__name__)
console = Console()


class CommandHandler:
    """Handler for CLI commands."""

    def __init__(self, config: Config, parser_mode: str = "text"):
        """Initialize command handler.

        Args:
            config: Configuration object
            parser_mode: Parser mode - "text", "vision", or "hybrid"
        """
        self.config = config
        self.parser_mode = parser_mode
        self.db = Database(config.storage.data_dir / "database.db")
        self.file_manager = FileManager(config.storage.data_dir)
        self.doi_resolver = DOIResolver(config.api.unpaywall_email)
        self.pdf_downloader = PDFDownloader(
            timeout_seconds=config.processing.timeout_seconds
        )

        # Initialize parsers based on mode
        self.text_parser = PyMuPDFParser()
        if parser_mode in ["vision", "hybrid"]:
            self.vision_parser = VisionPDFParser(
                api_key=config.api.anthropic_api_key,
                model=config.api.anthropic_model,
            )
        if parser_mode == "hybrid":
            self.pdf_parser = HybridParser(
                api_key=config.api.anthropic_api_key,
                model=config.api.anthropic_model,
                use_vision_primary=False,
            )
        elif parser_mode == "vision":
            self.pdf_parser = self.vision_parser
        else:
            self.pdf_parser = self.text_parser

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

            # Step 3: Parse PDF with tables
            parsed_content = self.db.get_parsed_content(doi)
            tables = []
            figures = []

            if not parsed_content or force_reparse:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                ) as progress:
                    task = progress.add_task(
                        f"Parsing PDF with {self.parser_mode} parser...", total=None
                    )

                    # Use appropriate parser based on mode
                    if self.parser_mode == "hybrid":
                        full_text, sections, quality_score, tables, figures, validation_report = await self.pdf_parser.parse_with_tables(
                            pdf_path
                        )
                    elif self.parser_mode == "vision":
                        full_text, sections, quality_score = await self.pdf_parser.parse(pdf_path)
                        tables = await self.pdf_parser.extract_tables_with_vision(pdf_path)
                        figures = []
                        validation_report = None
                    else:
                        full_text, sections, quality_score, tables, figures = self.text_parser.parse_with_tables(
                            pdf_path
                        )
                        validation_report = None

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
                console.print(
                    f"[green]✓[/green] Extracted {len(tables)} tables, {len(figures)} figure references"
                )

                # Show validation report for hybrid mode
                if validation_report:
                    console.print(
                        f"[cyan]ℹ[/cyan] Cross-validation: "
                        f"agreement={validation_report.get('agreement_score', 0):.2f}, "
                        f"method={validation_report.get('primary_method', 'unknown')}"
                    )

                # Save parsed content
                parsed_content = ParsedContent(
                    paper_doi=doi,
                    parser_used=self.parser_mode,
                    full_text=full_text,
                    sections=sections,
                    quality_score=quality_score,
                    parse_date=datetime.now(),
                    validation_report=validation_report,
                )
                self.db.save_parsed_content(doi, parsed_content)

                # Save extracted tables
                if tables:
                    self.db.save_extracted_tables(doi, tables)
            else:
                console.print("[green]✓[/green] Using cached parsed content")
                # Load cached tables
                tables = self.db.get_extracted_tables(doi)

            # Step 4: Generate implementation plan with enhanced extraction
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task(
                    "Extracting research protocols with Claude...", total=None
                )

                plan = await self.llm_client.extract_protocols(
                    paper_title=paper.title or doi,
                    full_text=parsed_content.full_text,
                    sections=parsed_content.sections,
                    tables=tables,
                    figures=figures,
                    paper_doi=doi,
                )

                progress.update(task, completed=True)

            console.print(
                f"[green]✓[/green] Generated plan with {len(plan.methods)} methods"
            )
            console.print(
                f"[green]✓[/green] Extracted {len(plan.protocols)} research protocols"
            )
            console.print(
                f"[green]✓[/green] Found {len(plan.test_targets)} test targets"
            )
            console.print(
                f"[green]✓[/green] Complexity: {plan.estimated_complexity}"
            )

            # Step 5: Verify extraction
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task(
                    "Verifying extraction accuracy...", total=None
                )

                verification = await self.llm_client.verify_extraction(
                    plan, parsed_content.full_text
                )

                progress.update(task, completed=True)

            accuracy_score = verification.get("accuracy_score", 0)
            plan.verification_status = "verified" if accuracy_score > 80 else "needs_review"
            plan.verification_details = verification

            if accuracy_score > 80:
                console.print(
                    f"[green]✓[/green] Verification passed (accuracy: {accuracy_score}%)"
                )
            else:
                console.print(
                    f"[yellow]![/yellow] Verification needs review (accuracy: {accuracy_score}%)"
                )

            # Save plan and protocols
            self.db.save_implementation_plan(doi, plan)
            if plan.protocols:
                self.db.save_protocols(doi, plan.protocols)
            if verification:
                self.db.save_verification_result(doi, verification)

            # Save output files
            md_path = self.file_manager.save_plan_markdown(doi, plan)
            json_path = self.file_manager.save_plan_json(doi, plan)
            script_path = self.file_manager.save_plan_script(doi, plan)

            # Save tables as CSV if available
            if plan.all_tables:
                tables_dir = self.file_manager.save_tables_csv(doi, plan)
                console.print(f"[green]✓[/green] Saved {len(plan.all_tables)} tables to: {tables_dir}")

            # Save verification report if available
            if plan.verification_details:
                verification_path = self.file_manager.save_verification_report(doi, plan)
                console.print(f"[green]✓[/green] Verification report: {verification_path}")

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

    async def parse_pdf(self, pdf_path: Path, doi: Optional[str] = None) -> None:
        """Parse an existing PDF file.

        Args:
            pdf_path: Path to PDF file
            doi: Optional DOI identifier (generated from filename if not provided)
        """
        console.print(f"\n[bold blue]Parsing PDF: {pdf_path}[/bold blue]\n")

        try:
            # Generate DOI from filename if not provided
            if not doi:
                doi = f"local/{pdf_path.stem}"
                console.print(f"[yellow]![/yellow] No DOI provided, using: {doi}")

            # Check if file exists
            if not pdf_path.exists():
                console.print(f"[red]✗[/red] File not found: {pdf_path}")
                return

            # Save paper metadata
            paper = Paper(
                doi=doi,
                title=pdf_path.stem.replace("_", " ").replace("-", " ").title(),
                pdf_path=str(pdf_path),
                pdf_hash=self.pdf_parser.calculate_hash(pdf_path),
                download_date=datetime.now(),
            )
            self.db.save_paper(paper)
            console.print(f"[green]✓[/green] Registered paper: {doi}")

            # Parse PDF with tables
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task("Parsing PDF with table extraction...", total=None)

                full_text, sections, quality_score, tables, figures = self.pdf_parser.parse_with_tables(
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
                f"{', '.join(sections.keys()) if sections else 'none'}"
            )
            console.print(
                f"[green]✓[/green] Extracted {len(tables)} tables, {len(figures)} figure references"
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

            # Save extracted tables
            if tables:
                self.db.save_extracted_tables(doi, tables)

            console.print("\n[bold green]Parsing complete![/bold green]\n")
            console.print(f"Paper registered as: {doi}")
            console.print(f"\nRun 'pdf-to-plan generate {doi}' to generate implementation plan.")

        except Exception as e:
            console.print(f"\n[bold red]Error:[/bold red] {e}")
            logger.exception("Parsing failed")
            raise

    async def generate_plan(self, doi: str) -> None:
        """Generate implementation plan from parsed content.

        Args:
            doi: DOI identifier
        """
        console.print(f"\n[bold blue]Generating plan for: {doi}[/bold blue]\n")

        try:
            # Check if paper exists
            paper = self.db.get_paper_by_doi(doi)
            if not paper:
                console.print(f"[red]✗[/red] Paper not found: {doi}")
                console.print("Run 'pdf-to-plan parse <pdf_path>' or 'pdf-to-plan analyze <doi>' first.")
                return

            # Check if parsed content exists
            parsed_content = self.db.get_parsed_content(doi)
            if not parsed_content:
                console.print(f"[red]✗[/red] No parsed content found for: {doi}")
                console.print("Run 'pdf-to-plan parse <pdf_path>' first.")
                return

            console.print(f"[green]✓[/green] Found paper: {paper.title or doi}")

            # Load tables
            tables = self.db.get_extracted_tables(doi)
            console.print(f"[green]✓[/green] Loaded {len(tables)} extracted tables")

            # Generate implementation plan
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task(
                    "Extracting research protocols with Claude...", total=None
                )

                plan = await self.llm_client.extract_protocols(
                    paper_title=paper.title or doi,
                    full_text=parsed_content.full_text,
                    sections=parsed_content.sections,
                    tables=tables,
                    figures=[],  # Figures not stored in DB yet
                    paper_doi=doi,
                )

                progress.update(task, completed=True)

            console.print(
                f"[green]✓[/green] Generated plan with {len(plan.methods)} methods"
            )
            console.print(
                f"[green]✓[/green] Extracted {len(plan.protocols)} research protocols"
            )
            console.print(
                f"[green]✓[/green] Found {len(plan.test_targets)} test targets"
            )
            console.print(
                f"[green]✓[/green] Complexity: {plan.estimated_complexity}"
            )

            # Verify extraction
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task(
                    "Verifying extraction accuracy...", total=None
                )

                verification = await self.llm_client.verify_extraction(
                    plan, parsed_content.full_text
                )

                progress.update(task, completed=True)

            accuracy_score = verification.get("accuracy_score", 0)
            plan.verification_status = "verified" if accuracy_score > 80 else "needs_review"
            plan.verification_details = verification

            if accuracy_score > 80:
                console.print(
                    f"[green]✓[/green] Verification passed (accuracy: {accuracy_score}%)"
                )
            else:
                console.print(
                    f"[yellow]![/yellow] Verification needs review (accuracy: {accuracy_score}%)"
                )

            # Save plan and protocols
            self.db.save_implementation_plan(doi, plan)
            if plan.protocols:
                self.db.save_protocols(doi, plan.protocols)
            if verification:
                self.db.save_verification_result(doi, verification)

            # Save output files
            md_path = self.file_manager.save_plan_markdown(doi, plan)
            json_path = self.file_manager.save_plan_json(doi, plan)
            script_path = self.file_manager.save_plan_script(doi, plan)

            # Save tables as CSV if available
            if plan.all_tables:
                tables_dir = self.file_manager.save_tables_csv(doi, plan)
                console.print(f"[green]✓[/green] Saved {len(plan.all_tables)} tables to: {tables_dir}")

            # Save verification report
            if plan.verification_details:
                verification_path = self.file_manager.save_verification_report(doi, plan)
                console.print(f"[green]✓[/green] Verification report: {verification_path}")

            console.print("\n[bold green]Plan generation complete![/bold green]\n")
            console.print(f"Plan saved to: {md_path}")
            console.print(f"JSON data: {json_path}")
            console.print(f"Python script: {script_path}")
            console.print(
                f"\nRun 'pdf-to-plan show {doi}' to view the plan."
            )

        except Exception as e:
            console.print(f"\n[bold red]Error:[/bold red] {e}")
            logger.exception("Plan generation failed")
            raise

    def extract_tests(self, doi: str) -> None:
        """Extract and display test targets from a paper.

        Args:
            doi: DOI identifier
        """
        console.print(f"\n[bold blue]Test targets for: {doi}[/bold blue]\n")

        # Get implementation plan
        plan = self.db.get_implementation_plan(doi)

        if not plan:
            console.print(f"[red]✗[/red] No plan found for: {doi}")
            console.print("Run 'pdf-to-plan analyze <doi>' first.")
            return

        if not plan.test_targets:
            console.print("[yellow]No test targets found in this paper.[/yellow]")
            return

        # Display test targets table
        table = Table(title="Test Targets for Validation")
        table.add_column("Property", style="cyan")
        table.add_column("Type", style="blue")
        table.add_column("Expected Value", style="green")
        table.add_column("Unit", style="yellow")
        table.add_column("Tolerance", style="magenta")
        table.add_column("Confidence", style="white")
        table.add_column("Source", style="dim")

        for target in plan.test_targets:
            tolerance = f"±{target.tolerance}" if target.tolerance else "N/A"
            table.add_row(
                target.target_name,
                target.target_type,
                str(target.expected_value),
                target.unit,
                tolerance,
                f"{target.confidence:.2f}",
                target.source_section[:20] + "..." if len(target.source_section) > 20 else target.source_section,
            )

        console.print(table)

        # Also show numerical results from protocols if available
        if plan.protocols:
            for protocol in plan.protocols:
                if protocol.numerical_results:
                    console.print(f"\n[bold]Additional results from {protocol.protocol_name}:[/bold]")
                    results_table = Table()
                    results_table.add_column("Property", style="cyan")
                    results_table.add_column("Value", style="green")
                    results_table.add_column("Unit", style="yellow")
                    results_table.add_column("Uncertainty", style="magenta")

                    for result in protocol.numerical_results:
                        unc = f"±{result.uncertainty}" if result.uncertainty else "N/A"
                        results_table.add_row(
                            result.property_name,
                            str(result.value),
                            result.unit,
                            unc,
                        )

                    console.print(results_table)

        console.print(f"\n[dim]Total test targets: {len(plan.test_targets)}[/dim]")

    async def batch_process(self, dois_file: Path, parallel: int = 5) -> None:
        """Process multiple papers in batch.

        Args:
            dois_file: File containing DOIs (one per line)
            parallel: Number of parallel processes
        """
        console.print(f"\n[bold blue]Batch processing from: {dois_file}[/bold blue]\n")

        try:
            # Read DOIs from file
            dois = []
            with open(dois_file, "r") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        dois.append(line)

            if not dois:
                console.print("[yellow]No DOIs found in file.[/yellow]")
                return

            console.print(f"[green]✓[/green] Found {len(dois)} DOIs to process")

            # Track results
            results = {"success": [], "failed": [], "skipped": []}

            # Process with progress bar
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                console=console,
            ) as progress:
                task = progress.add_task("Processing papers...", total=len(dois))

                # Process in batches
                for i in range(0, len(dois), parallel):
                    batch = dois[i:i + parallel]

                    # Create tasks for parallel processing
                    tasks = []
                    for doi in batch:
                        tasks.append(self._process_single_paper(doi, results))

                    # Run batch in parallel
                    await asyncio.gather(*tasks, return_exceptions=True)

                    progress.update(task, advance=len(batch))

            # Print summary
            console.print("\n[bold]Batch Processing Summary[/bold]")
            console.print(f"[green]✓ Success:[/green] {len(results['success'])}")
            console.print(f"[red]✗ Failed:[/red] {len(results['failed'])}")
            console.print(f"[yellow]- Skipped:[/yellow] {len(results['skipped'])}")

            if results["failed"]:
                console.print("\n[bold red]Failed DOIs:[/bold red]")
                for doi, error in results["failed"]:
                    console.print(f"  - {doi}: {error}")

            if results["success"]:
                console.print("\n[bold green]Successfully processed:[/bold green]")
                for doi in results["success"][:10]:  # Show first 10
                    console.print(f"  - {doi}")
                if len(results["success"]) > 10:
                    console.print(f"  ... and {len(results['success']) - 10} more")

        except Exception as e:
            console.print(f"\n[bold red]Error:[/bold red] {e}")
            logger.exception("Batch processing failed")
            raise

    async def _process_single_paper(self, doi: str, results: dict) -> None:
        """Process a single paper for batch processing.

        Args:
            doi: DOI identifier
            results: Results dictionary to update
        """
        try:
            # Check if already processed
            existing_plan = self.db.get_implementation_plan(doi)
            if existing_plan:
                results["skipped"].append(doi)
                return

            # Resolve DOI
            metadata = await self.doi_resolver.get_metadata(doi)
            pdf_url = await self.doi_resolver.resolve(doi)

            if not pdf_url:
                results["failed"].append((doi, "Not open access"))
                return

            # Download PDF
            pdf_path = self.file_manager.get_pdf_path(doi)
            if not pdf_path.exists():
                await self.pdf_downloader.download(pdf_url, pdf_path)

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

            # Parse PDF
            full_text, sections, quality_score, tables, figures = self.pdf_parser.parse_with_tables(
                pdf_path
            )

            parsed_content = ParsedContent(
                paper_doi=doi,
                parser_used="pymupdf",
                full_text=full_text,
                sections=sections,
                quality_score=quality_score,
                parse_date=datetime.now(),
            )
            self.db.save_parsed_content(doi, parsed_content)

            if tables:
                self.db.save_extracted_tables(doi, tables)

            # Generate plan
            plan = await self.llm_client.extract_protocols(
                paper_title=paper.title or doi,
                full_text=full_text,
                sections=sections,
                tables=tables,
                figures=figures,
                paper_doi=doi,
            )

            # Save plan
            self.db.save_implementation_plan(doi, plan)
            self.file_manager.save_plan_markdown(doi, plan)
            self.file_manager.save_plan_json(doi, plan)

            results["success"].append(doi)

        except Exception as e:
            results["failed"].append((doi, str(e)))
            logger.warning(f"Failed to process {doi}: {e}")

    async def generate_brief_plan(
        self,
        doi: str,
        target_material: Optional[str] = None,
        output_path: Optional[Path] = None,
    ) -> None:
        """Generate minimal plan for single material.

        Args:
            doi: DOI identifier
            target_material: Optional specific material to focus on
            output_path: Optional output file path
        """
        console.print(f"\n[bold blue]Generating brief plan for: {doi}[/bold blue]\n")

        try:
            # Check if paper exists
            paper = self.db.get_paper_by_doi(doi)
            if not paper:
                console.print(f"[red]✗[/red] Paper not found: {doi}")
                console.print(
                    "Run 'pdf-to-plan parse <pdf_path>' or 'pdf-to-plan analyze <doi>' first."
                )
                return

            # Check if parsed content exists
            parsed_content = self.db.get_parsed_content(doi)
            if not parsed_content:
                console.print(f"[red]✗[/red] No parsed content found for: {doi}")
                console.print("Run 'pdf-to-plan parse <pdf_path>' first.")
                return

            console.print(f"[green]✓[/green] Found paper: {paper.title or doi}")

            if target_material:
                console.print(f"[green]✓[/green] Target material: {target_material}")
            else:
                console.print("[green]✓[/green] Auto-detecting primary material")

            # Generate brief plan
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task(
                    "Generating brief plan with Claude...", total=None
                )

                brief_plan = await self.llm_client.generate_brief_plan(
                    paper_title=paper.title or doi,
                    full_text=parsed_content.full_text,
                    sections=parsed_content.sections,
                    paper_doi=doi,
                    target_material=target_material,
                )

                progress.update(task, completed=True)

            console.print(
                f"[green]✓[/green] Target: {brief_plan.target_material.name}"
            )
            console.print(
                f"[green]✓[/green] Method: {brief_plan.primary_method.name}"
            )
            console.print(
                f"[green]✓[/green] Parameters: {len(brief_plan.key_parameters)}"
            )
            console.print(
                f"[green]✓[/green] Results: {len(brief_plan.key_results)}"
            )
            console.print(
                f"[green]✓[/green] Complexity: {brief_plan.estimated_complexity}"
            )

            # Generate markdown
            markdown = self.file_manager.generate_brief_plan_markdown(brief_plan)

            # Save to output path if specified
            if output_path:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(markdown)
                console.print(f"\n[green]✓[/green] Saved to: {output_path}")

            # Also save to plans directory
            saved_path = self.file_manager.save_brief_plan_markdown(doi, brief_plan)
            console.print(f"[green]✓[/green] Saved to: {saved_path}")

            # Print to console if no output path
            if not output_path:
                console.print("\n" + "=" * 60 + "\n")
                console.print(markdown)

            console.print("\n[bold green]Brief plan generation complete![/bold green]")

        except Exception as e:
            console.print(f"\n[bold red]Error:[/bold red] {e}")
            logger.exception("Brief plan generation failed")
            raise
