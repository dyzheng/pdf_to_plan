"""Table and figure extraction from PDFs using PyMuPDF."""

import logging
import re
from typing import Dict, List, Optional

import fitz  # PyMuPDF

from ..storage.models import ExtractedTable, FigureReference

logger = logging.getLogger(__name__)


class TableExtractor:
    """Extract tables and figure references from PDFs."""

    # Patterns for figure references
    FIGURE_PATTERNS = [
        r"(?:Figure|Fig\.?)\s*(\d+[a-z]?)",
        r"(?:Figure|Fig\.?)\s*(\d+)\s*\([a-z]\)",
        r"(?:Figure|Fig\.?)\s*S?(\d+)",
    ]

    # Patterns for table captions
    TABLE_CAPTION_PATTERNS = [
        r"Table\s+(\d+)[.:]?\s*(.*?)(?:\n|$)",
        r"TABLE\s+(\d+)[.:]?\s*(.*?)(?:\n|$)",
    ]

    # Keywords to classify table types
    TABLE_TYPE_KEYWORDS = {
        "results": ["result", "calculated", "computed", "obtained", "measured", "experimental"],
        "parameters": ["parameter", "setting", "configuration", "input", "cutoff", "convergence"],
        "comparison": ["comparison", "compare", "literature", "reference", "previous", "other"],
        "properties": ["property", "properties", "band gap", "lattice", "energy", "magnetic"],
    }

    def __init__(self) -> None:
        """Initialize table extractor."""
        logger.info("Initialized TableExtractor")

    def extract_tables(self, pdf_path: str) -> List[ExtractedTable]:
        """Extract tables using PyMuPDF find_tables().

        Args:
            pdf_path: Path to PDF file

        Returns:
            List of ExtractedTable objects
        """
        logger.info(f"Extracting tables from: {pdf_path}")
        tables: List[ExtractedTable] = []

        try:
            doc = fitz.open(pdf_path)

            for page_num in range(len(doc)):
                page = doc[page_num]
                page_text = page.get_text()

                # Find tables on this page
                try:
                    page_tables = page.find_tables()
                    for idx, table in enumerate(page_tables.tables):
                        extracted = self._process_table(
                            table, page_num, idx, page_text
                        )
                        if extracted:
                            tables.append(extracted)
                except Exception as e:
                    logger.warning(f"Failed to extract tables from page {page_num}: {e}")
                    continue

            doc.close()
            logger.info(f"Extracted {len(tables)} tables")
            return tables

        except Exception as e:
            logger.error(f"Failed to extract tables: {e}")
            return []

    def _process_table(
        self,
        table: "fitz.Table",
        page_num: int,
        table_idx: int,
        page_text: str,
    ) -> Optional[ExtractedTable]:
        """Process a single table and convert to ExtractedTable.

        Args:
            table: PyMuPDF table object
            page_num: Page number (0-indexed)
            table_idx: Table index on page
            page_text: Full text of the page

        Returns:
            ExtractedTable or None if invalid
        """
        try:
            # Extract table data
            data = table.extract()

            if not data or len(data) < 2:
                return None

            # First row is typically headers
            headers = [str(cell) if cell else "" for cell in data[0]]
            rows = [[str(cell) if cell else "" for cell in row] for row in data[1:]]

            # Skip tables with too few columns or rows
            if len(headers) < 2 or len(rows) < 1:
                return None

            # Find caption
            caption = self._find_table_caption(page_text, table_idx + 1)

            # Classify table type
            table_type = self._classify_table_type(headers, rows, caption)

            # Generate markdown
            markdown = self._table_to_markdown(headers, rows, caption)

            table_id = f"table_{page_num + 1}_{table_idx + 1}"

            return ExtractedTable(
                table_id=table_id,
                caption=caption,
                headers=headers,
                rows=rows,
                page_number=page_num + 1,
                table_type=table_type,
                markdown=markdown,
            )

        except Exception as e:
            logger.warning(f"Failed to process table: {e}")
            return None

    def _find_table_caption(self, page_text: str, table_num: int) -> Optional[str]:
        """Find caption for a table.

        Args:
            page_text: Full text of the page
            table_num: Table number to find

        Returns:
            Caption text or None
        """
        for pattern in self.TABLE_CAPTION_PATTERNS:
            matches = re.finditer(pattern, page_text, re.IGNORECASE)
            for match in matches:
                if int(match.group(1)) == table_num:
                    caption = match.group(2).strip() if match.group(2) else None
                    return caption
        return None

    def _classify_table_type(
        self,
        headers: List[str],
        rows: List[List[str]],
        caption: Optional[str],
    ) -> str:
        """Classify the type of table based on content.

        Args:
            headers: Table headers
            rows: Table rows
            caption: Table caption

        Returns:
            Table type string
        """
        # Combine all text for analysis
        all_text = " ".join(headers).lower()
        if caption:
            all_text += " " + caption.lower()
        for row in rows[:3]:  # Check first few rows
            all_text += " " + " ".join(row).lower()

        # Score each type
        scores: Dict[str, int] = {}
        for table_type, keywords in self.TABLE_TYPE_KEYWORDS.items():
            scores[table_type] = sum(1 for kw in keywords if kw in all_text)

        # Return type with highest score, default to "results"
        if scores:
            best_type = max(scores, key=lambda k: scores[k])
            if scores[best_type] > 0:
                return best_type

        return "results"

    def _table_to_markdown(
        self,
        headers: List[str],
        rows: List[List[str]],
        caption: Optional[str],
    ) -> str:
        """Convert table to markdown format.

        Args:
            headers: Table headers
            rows: Table rows
            caption: Table caption

        Returns:
            Markdown string
        """
        md = ""

        if caption:
            md += f"**{caption}**\n\n"

        # Header row
        md += "| " + " | ".join(headers) + " |\n"

        # Separator
        md += "| " + " | ".join(["---"] * len(headers)) + " |\n"

        # Data rows
        for row in rows:
            # Ensure row has same number of columns as headers
            padded_row = row + [""] * (len(headers) - len(row))
            md += "| " + " | ".join(padded_row[:len(headers)]) + " |\n"

        return md

    def extract_figure_references(self, text: str) -> List[FigureReference]:
        """Extract figure references from text.

        Args:
            text: Full text to search

        Returns:
            List of FigureReference objects
        """
        logger.info("Extracting figure references")
        figures: Dict[str, FigureReference] = {}

        # Split text into pages (approximate)
        pages = text.split("\f") if "\f" in text else [text]

        for page_num, page_text in enumerate(pages):
            for pattern in self.FIGURE_PATTERNS:
                matches = re.finditer(pattern, page_text, re.IGNORECASE)
                for match in matches:
                    fig_id = f"fig_{match.group(1)}"

                    if fig_id not in figures:
                        # Try to find caption
                        caption = self._find_figure_caption(page_text, match.group(1))
                        relevance = self._determine_figure_relevance(page_text, match.start())

                        figures[fig_id] = FigureReference(
                            figure_id=fig_id,
                            caption=caption,
                            page_number=page_num + 1,
                            relevance=relevance,
                        )

        result = list(figures.values())
        logger.info(f"Found {len(result)} figure references")
        return result

    def _find_figure_caption(self, text: str, fig_num: str) -> Optional[str]:
        """Find caption for a figure.

        Args:
            text: Text to search
            fig_num: Figure number

        Returns:
            Caption text or None
        """
        patterns = [
            rf"(?:Figure|Fig\.?)\s*{fig_num}[.:]?\s*([^\n]+)",
            rf"(?:Figure|Fig\.?)\s*{fig_num}\s*\([a-z]\)[.:]?\s*([^\n]+)",
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                caption = match.group(1).strip()
                # Limit caption length
                if len(caption) > 200:
                    caption = caption[:200] + "..."
                return caption

        return None

    def _determine_figure_relevance(self, text: str, position: int) -> str:
        """Determine relevance of a figure reference based on context.

        Args:
            text: Full text
            position: Position of figure reference

        Returns:
            Relevance description
        """
        # Get surrounding context
        start = max(0, position - 200)
        end = min(len(text), position + 200)
        context = text[start:end].lower()

        # Check for relevance keywords
        if any(kw in context for kw in ["result", "show", "demonstrate", "illustrate"]):
            return "results_visualization"
        elif any(kw in context for kw in ["method", "procedure", "workflow", "scheme"]):
            return "methodology_diagram"
        elif any(kw in context for kw in ["structure", "crystal", "lattice", "geometry"]):
            return "structure_visualization"
        elif any(kw in context for kw in ["compare", "comparison", "versus", "vs"]):
            return "comparison_plot"
        else:
            return "general_reference"
