"""PDF parser using PyMuPDF."""

import hashlib
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import fitz  # PyMuPDF

from ..storage.models import ExtractedTable, FigureReference
from .table_extractor import TableExtractor

logger = logging.getLogger(__name__)


class PyMuPDFParser:
    """PDF parser using PyMuPDF library."""

    # Section header patterns
    SECTION_PATTERNS = {
        "abstract": [
            r"^\s*abstract\s*$",
            r"^\s*\d+\.?\s*abstract\s*$",
        ],
        "introduction": [
            r"^\s*introduction\s*$",
            r"^\s*\d+\.?\s*introduction\s*$",
        ],
        "methods": [
            r"^\s*\d+\.?\s*(computational\s+)?methods?\s*$",
            r"^\s*\d+\.?\s*methodology\s*$",
            r"^\s*\d+\.?\s*materials?\s+and\s+methods?\s*$",
            r"^\s*\d+\.?\s*dft\s+calculations?\s*$",
            r"^\s*\d+\.?\s*theoretical\s+methods?\s*$",
            r"^\s*\d+\.?\s*computational\s+details?\s*$",
        ],
        "results": [
            r"^\s*\d+\.?\s*results?\s*$",
            r"^\s*\d+\.?\s*results?\s+and\s+discussion\s*$",
            r"^\s*\d+\.?\s*computational\s+results?\s*$",
        ],
        "theory": [
            r"^\s*\d+\.?\s*theoretical?\s+(background|framework)\s*$",
            r"^\s*\d+\.?\s*theory\s*$",
        ],
        "conclusion": [
            r"^\s*\d+\.?\s*conclusions?\s*$",
            r"^\s*\d+\.?\s*summary\s*$",
        ],
    }

    def __init__(self) -> None:
        """Initialize PyMuPDF parser."""
        logger.info("Initialized PyMuPDF parser")

    def parse(self, pdf_path: Path) -> Tuple[str, Dict[str, str], float]:
        """Parse PDF and extract text with sections.

        Args:
            pdf_path: Path to PDF file

        Returns:
            Tuple of (full_text, sections_dict, quality_score)

        Raises:
            ValueError: If PDF cannot be parsed
        """
        logger.info(f"Parsing PDF: {pdf_path}")

        try:
            doc = fitz.open(pdf_path)
            full_text = ""
            pages_text = []
            num_pages = len(doc)

            # Extract text from all pages
            for page_num in range(num_pages):
                page = doc[page_num]
                text = page.get_text()
                pages_text.append(text)
                full_text += text + "\n"

            doc.close()

            # Clean text
            full_text = self._clean_text(full_text)

            # Calculate quality score
            quality_score = self._calculate_quality_score(full_text, num_pages)

            # Detect sections
            sections = self._detect_sections(full_text)

            word_count = len(full_text.split())
            logger.info(
                f"Extracted {word_count} words from {num_pages} pages "
                f"(quality: {quality_score:.2f})"
            )

            return full_text, sections, quality_score

        except Exception as e:
            logger.error(f"Failed to parse PDF: {e}")
            raise ValueError(f"PDF parsing failed: {e}")

    def _clean_text(self, text: str) -> str:
        """Clean extracted text.

        Args:
            text: Raw extracted text

        Returns:
            Cleaned text
        """
        # Remove excessive whitespace
        text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)
        text = re.sub(r" +", " ", text)

        # Remove page numbers (simple heuristic)
        text = re.sub(r"\n\d+\n", "\n", text)

        # Remove hyphenation at line breaks
        text = re.sub(r"-\n", "", text)

        return text.strip()

    def _calculate_quality_score(self, text: str, num_pages: int) -> float:
        """Calculate quality score for extracted text.

        Args:
            text: Extracted text
            num_pages: Number of pages in PDF

        Returns:
            Quality score between 0.0 and 1.0
        """
        score = 1.0

        # Check text length
        words = text.split()
        words_per_page = len(words) / num_pages if num_pages > 0 else 0

        # Penalize if too few words per page (likely extraction issues)
        if words_per_page < 100:
            score *= 0.5
        elif words_per_page < 200:
            score *= 0.8

        # Check for encoding issues
        non_ascii_ratio = sum(1 for c in text if ord(c) > 127) / len(text) if text else 0
        if non_ascii_ratio > 0.3:
            score *= 0.7

        # Check for excessive special characters
        special_char_ratio = sum(1 for c in text if not c.isalnum() and not c.isspace()) / len(
            text
        ) if text else 0
        if special_char_ratio > 0.2:
            score *= 0.8

        # Check if we found any section headers
        found_sections = sum(
            1 for section_type in self.SECTION_PATTERNS
            for pattern in self.SECTION_PATTERNS[section_type]
            if re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        )
        if found_sections == 0:
            score *= 0.6

        return max(0.0, min(1.0, score))

    def _detect_sections(self, text: str) -> Dict[str, str]:
        """Detect and extract sections from text.

        Args:
            text: Full text

        Returns:
            Dictionary mapping section names to content
        """
        sections: Dict[str, str] = {}
        lines = text.split("\n")

        # Find section boundaries
        section_starts: list[Tuple[int, str]] = []

        for i, line in enumerate(lines):
            line_lower = line.lower().strip()
            for section_type, patterns in self.SECTION_PATTERNS.items():
                for pattern in patterns:
                    if re.match(pattern, line_lower):
                        section_starts.append((i, section_type))
                        break

        # Extract section content
        for idx, (start_line, section_type) in enumerate(section_starts):
            # Find end of section (start of next section or end of document)
            if idx + 1 < len(section_starts):
                end_line = section_starts[idx + 1][0]
            else:
                end_line = len(lines)

            # Extract content
            content_lines = lines[start_line + 1 : end_line]
            content = "\n".join(content_lines).strip()

            # Store section (use first occurrence if duplicate)
            if section_type not in sections:
                sections[section_type] = content

        logger.info(f"Detected {len(sections)} sections: {list(sections.keys())}")
        return sections

    def calculate_hash(self, pdf_path: Path) -> str:
        """Calculate SHA256 hash of PDF file.

        Args:
            pdf_path: Path to PDF file

        Returns:
            Hex digest of file hash
        """
        sha256_hash = hashlib.sha256()
        with open(pdf_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()

    def parse_with_tables(
        self, pdf_path: Path
    ) -> Tuple[str, Dict[str, str], float, List[ExtractedTable], List[FigureReference]]:
        """Parse PDF with table and figure extraction.

        Args:
            pdf_path: Path to PDF file

        Returns:
            Tuple of (full_text, sections_dict, quality_score, tables, figures)

        Raises:
            ValueError: If PDF cannot be parsed
        """
        logger.info(f"Parsing PDF with tables: {pdf_path}")

        # First do standard parsing
        full_text, sections, quality_score = self.parse(pdf_path)

        # Extract tables and figures
        table_extractor = TableExtractor()
        tables = table_extractor.extract_tables(str(pdf_path))
        figures = table_extractor.extract_figure_references(full_text)

        logger.info(f"Extracted {len(tables)} tables and {len(figures)} figure references")

        return full_text, sections, quality_score, tables, figures
