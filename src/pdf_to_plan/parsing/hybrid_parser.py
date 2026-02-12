"""Hybrid PDF parser combining text extraction and vision analysis."""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ..storage.models import ExtractedTable, FigureReference, ParsedContent
from .pymupdf_parser import PyMuPDFParser
from .table_extractor import TableExtractor
from .vision_pdf_parser import VisionPDFParser

logger = logging.getLogger(__name__)


class HybridParser:
    """Hybrid parser combining text extraction and vision analysis for cross-validation."""

    def __init__(
        self,
        api_key: str,
        model: str = "claude-sonnet-4-5-20250929",
        use_vision_primary: bool = False,
    ):
        """Initialize hybrid parser.

        Args:
            api_key: Anthropic API key for vision parser
            model: Model identifier
            use_vision_primary: If True, use vision as primary method
        """
        self.text_parser = PyMuPDFParser()
        self.vision_parser = VisionPDFParser(api_key=api_key, model=model)
        self.table_extractor = TableExtractor()
        self.use_vision_primary = use_vision_primary
        logger.info(
            f"Initialized HybridParser (primary: {'vision' if use_vision_primary else 'text'})"
        )

    async def parse(
        self, pdf_path: Path, cross_validate: bool = True
    ) -> Tuple[str, Dict[str, str], float, Dict[str, any]]:
        """Parse PDF using both methods and optionally cross-validate.

        Args:
            pdf_path: Path to PDF file
            cross_validate: If True, compare results from both methods

        Returns:
            Tuple of (full_text, sections, quality_score, validation_report)

        Raises:
            ValueError: If both parsing methods fail
        """
        logger.info(f"Hybrid parsing PDF: {pdf_path}")

        text_result = None
        vision_result = None
        validation_report = {}

        # Try text extraction
        try:
            text_full, text_sections, text_quality = self.text_parser.parse(pdf_path)
            text_result = (text_full, text_sections, text_quality)
            logger.info(f"Text extraction: {len(text_full)} chars, quality={text_quality:.2f}")
        except Exception as e:
            logger.warning(f"Text extraction failed: {e}")

        # Try vision extraction
        try:
            vision_full, vision_sections, vision_quality = await self.vision_parser.parse(
                pdf_path
            )
            vision_result = (vision_full, vision_sections, vision_quality)
            logger.info(
                f"Vision extraction: {len(vision_full)} chars, quality={vision_quality:.2f}"
            )
        except Exception as e:
            logger.warning(f"Vision extraction failed: {e}")

        # Check if at least one method succeeded
        if not text_result and not vision_result:
            raise ValueError("Both text and vision extraction failed")

        # Cross-validate if both succeeded
        if cross_validate and text_result and vision_result:
            validation_report = self._cross_validate(text_result, vision_result)
            logger.info(
                f"Cross-validation: agreement={validation_report.get('agreement_score', 0):.2f}"
            )

        # Choose primary result
        if self.use_vision_primary and vision_result:
            primary_result = vision_result
            fallback_result = text_result
            primary_method = "vision"
        elif text_result:
            primary_result = text_result
            fallback_result = vision_result
            primary_method = "text"
        else:
            primary_result = vision_result
            fallback_result = None
            primary_method = "vision"

        # Merge sections if both available
        if fallback_result and cross_validate:
            merged_sections = self._merge_sections(
                primary_result[1], fallback_result[1], validation_report
            )
            full_text = primary_result[0]
            quality_score = max(primary_result[2], fallback_result[2])
        else:
            full_text, merged_sections, quality_score = primary_result

        validation_report["primary_method"] = primary_method
        validation_report["text_available"] = text_result is not None
        validation_report["vision_available"] = vision_result is not None

        logger.info(
            f"Hybrid parsing complete: {len(full_text)} chars, "
            f"quality={quality_score:.2f}, method={primary_method}"
        )

        return full_text, merged_sections, quality_score, validation_report

    async def parse_with_tables(
        self, pdf_path: Path
    ) -> Tuple[str, Dict[str, str], float, List[ExtractedTable], List[FigureReference], Dict]:
        """Parse PDF with table extraction using both methods.

        Args:
            pdf_path: Path to PDF file

        Returns:
            Tuple of (full_text, sections, quality_score, tables, figures, validation_report)
        """
        logger.info(f"Hybrid parsing with tables: {pdf_path}")

        # Get basic parsing results
        full_text, sections, quality_score, validation_report = await self.parse(
            pdf_path, cross_validate=True
        )

        # Extract tables using both methods
        text_tables = []
        vision_tables = []

        try:
            text_tables = self.table_extractor.extract_tables(str(pdf_path))
            logger.info(f"Text method extracted {len(text_tables)} tables")
        except Exception as e:
            logger.warning(f"Text table extraction failed: {e}")

        try:
            vision_tables = await self.vision_parser.extract_tables_with_vision(pdf_path)
            logger.info(f"Vision method extracted {len(vision_tables)} tables")
        except Exception as e:
            logger.warning(f"Vision table extraction failed: {e}")

        # Merge and deduplicate tables
        merged_tables = self._merge_tables(text_tables, vision_tables)
        logger.info(f"Merged to {len(merged_tables)} unique tables")

        # Extract figure references (text-based)
        figures = self.table_extractor.extract_figure_references(full_text)

        validation_report["text_tables_count"] = len(text_tables)
        validation_report["vision_tables_count"] = len(vision_tables)
        validation_report["merged_tables_count"] = len(merged_tables)

        return full_text, sections, quality_score, merged_tables, figures, validation_report

    def _cross_validate(
        self,
        text_result: Tuple[str, Dict[str, str], float],
        vision_result: Tuple[str, Dict[str, str], float],
    ) -> Dict[str, any]:
        """Cross-validate results from text and vision extraction.

        Args:
            text_result: Result from text extraction
            vision_result: Result from vision extraction

        Returns:
            Validation report with agreement scores and discrepancies
        """
        text_full, text_sections, text_quality = text_result
        vision_full, vision_sections, vision_quality = vision_result

        report = {
            "text_quality": text_quality,
            "vision_quality": vision_quality,
            "text_length": len(text_full),
            "vision_length": len(vision_full),
            "text_sections": list(text_sections.keys()),
            "vision_sections": list(vision_sections.keys()),
        }

        # Compare section detection
        text_section_set = set(text_sections.keys())
        vision_section_set = set(vision_sections.keys())
        common_sections = text_section_set & vision_section_set
        all_sections = text_section_set | vision_section_set

        if all_sections:
            section_agreement = len(common_sections) / len(all_sections)
        else:
            section_agreement = 0.0

        report["section_agreement"] = section_agreement
        report["common_sections"] = list(common_sections)
        report["text_only_sections"] = list(text_section_set - vision_section_set)
        report["vision_only_sections"] = list(vision_section_set - text_section_set)

        # Compare content length for common sections
        section_length_ratios = {}
        for section in common_sections:
            text_len = len(text_sections[section])
            vision_len = len(vision_sections[section])
            if text_len > 0 and vision_len > 0:
                ratio = min(text_len, vision_len) / max(text_len, vision_len)
                section_length_ratios[section] = ratio

        if section_length_ratios:
            avg_length_agreement = sum(section_length_ratios.values()) / len(
                section_length_ratios
            )
        else:
            avg_length_agreement = 0.0

        report["section_length_ratios"] = section_length_ratios
        report["avg_length_agreement"] = avg_length_agreement

        # Overall agreement score
        agreement_score = (section_agreement + avg_length_agreement) / 2
        report["agreement_score"] = agreement_score

        # Recommendations
        if agreement_score > 0.8:
            report["recommendation"] = "High agreement - both methods reliable"
        elif agreement_score > 0.6:
            report["recommendation"] = "Moderate agreement - prefer higher quality method"
        else:
            report["recommendation"] = "Low agreement - manual review recommended"

        return report

    def _merge_sections(
        self,
        primary_sections: Dict[str, str],
        fallback_sections: Dict[str, str],
        validation_report: Dict,
    ) -> Dict[str, str]:
        """Merge sections from two parsing methods.

        Args:
            primary_sections: Sections from primary method
            fallback_sections: Sections from fallback method
            validation_report: Validation report with agreement scores

        Returns:
            Merged sections dictionary
        """
        merged = primary_sections.copy()

        # Add missing sections from fallback
        for section, content in fallback_sections.items():
            if section not in merged:
                merged[section] = content
                logger.info(f"Added missing section '{section}' from fallback method")
            elif len(content) > len(merged[section]) * 1.5:
                # If fallback has significantly more content, consider using it
                logger.info(
                    f"Fallback has more content for '{section}' "
                    f"({len(content)} vs {len(merged[section])} chars)"
                )
                # Keep primary but log the discrepancy

        return merged

    def _merge_tables(
        self,
        text_tables: List[ExtractedTable],
        vision_tables: List[ExtractedTable],
    ) -> List[ExtractedTable]:
        """Merge and deduplicate tables from both methods.

        Args:
            text_tables: Tables from text extraction
            vision_tables: Tables from vision extraction

        Returns:
            Merged list of unique tables
        """
        # Start with text tables as base
        merged = text_tables.copy()

        # Add vision tables that don't overlap
        for v_table in vision_tables:
            # Check if this table is similar to any existing table
            is_duplicate = False
            for t_table in text_tables:
                if self._tables_similar(t_table, v_table):
                    is_duplicate = True
                    # If vision table has better quality, replace
                    if len(v_table.rows) > len(t_table.rows):
                        logger.info(
                            f"Vision table {v_table.table_id} has more rows, "
                            f"replacing {t_table.table_id}"
                        )
                        merged.remove(t_table)
                        merged.append(v_table)
                    break

            if not is_duplicate:
                merged.append(v_table)
                logger.info(f"Added unique vision table {v_table.table_id}")

        return merged

    def _tables_similar(
        self, table1: ExtractedTable, table2: ExtractedTable, threshold: float = 0.7
    ) -> bool:
        """Check if two tables are similar (likely the same table).

        Args:
            table1: First table
            table2: Second table
            threshold: Similarity threshold

        Returns:
            True if tables are similar
        """
        # Check page number proximity
        if abs(table1.page_number - table2.page_number) > 1:
            return False

        # Check header similarity
        if not table1.headers or not table2.headers:
            return False

        common_headers = set(table1.headers) & set(table2.headers)
        all_headers = set(table1.headers) | set(table2.headers)

        if not all_headers:
            return False

        header_similarity = len(common_headers) / len(all_headers)

        # Check row count similarity
        if table1.rows and table2.rows:
            row_count_ratio = min(len(table1.rows), len(table2.rows)) / max(
                len(table1.rows), len(table2.rows)
            )
        else:
            row_count_ratio = 0.0

        # Combined similarity
        similarity = (header_similarity + row_count_ratio) / 2

        return similarity >= threshold
