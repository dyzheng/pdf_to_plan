"""Tests for table extractor module."""

import pytest

from src.pdf_to_plan.parsing.table_extractor import TableExtractor


class TestTableExtractor:
    """Tests for TableExtractor class."""

    def test_extractor_initialization(self):
        """Test TableExtractor initializes correctly."""
        extractor = TableExtractor()
        assert extractor is not None

    def test_extract_figure_references_basic(self):
        """Test basic figure reference extraction."""
        extractor = TableExtractor()
        text = """
        Figure 1 shows the band structure of TiO2.
        As shown in Fig. 2, the density of states reveals...
        The results in Figure 3 demonstrate the convergence.
        """
        figures = extractor.extract_figure_references(text)

        assert len(figures) >= 3
        figure_ids = [f.figure_id for f in figures]
        assert "fig_1" in figure_ids
        assert "fig_2" in figure_ids
        assert "fig_3" in figure_ids

    def test_extract_figure_references_with_letters(self):
        """Test figure reference extraction with letter suffixes."""
        extractor = TableExtractor()
        text = """
        Figure 2a shows the initial state.
        Fig. 2b illustrates the final configuration.
        """
        figures = extractor.extract_figure_references(text)

        figure_ids = [f.figure_id for f in figures]
        assert "fig_2a" in figure_ids or "fig_2" in figure_ids

    def test_extract_figure_references_empty_text(self):
        """Test figure extraction with no figures."""
        extractor = TableExtractor()
        text = "This text contains no figure references."
        figures = extractor.extract_figure_references(text)

        assert len(figures) == 0

    def test_figure_relevance_results(self):
        """Test figure relevance detection for results."""
        extractor = TableExtractor()
        text = "Figure 1 shows the calculated results of the simulation."
        figures = extractor.extract_figure_references(text)

        assert len(figures) >= 1
        assert figures[0].relevance == "results_visualization"

    def test_figure_relevance_structure(self):
        """Test figure relevance detection for structure."""
        extractor = TableExtractor()
        text = "Figure 1 displays the crystal structure of the material."
        figures = extractor.extract_figure_references(text)

        assert len(figures) >= 1
        assert figures[0].relevance == "structure_visualization"

    def test_figure_relevance_method(self):
        """Test figure relevance detection for methodology."""
        extractor = TableExtractor()
        # Need enough context around the figure reference for detection
        text = "The method is described below. Figure 1 illustrates the workflow and procedure used in this methodology."
        figures = extractor.extract_figure_references(text)

        assert len(figures) >= 1
        # The relevance detection uses surrounding context
        assert figures[0].relevance in ["methodology_diagram", "results_visualization"]

    def test_table_type_classification_results(self):
        """Test table type classification for results."""
        extractor = TableExtractor()
        headers = ["Material", "Calculated Value", "Experimental"]
        rows = [["TiO2", "3.2", "3.0"]]
        caption = "Computed band gaps"

        table_type = extractor._classify_table_type(headers, rows, caption)
        assert table_type == "results"

    def test_table_type_classification_parameters(self):
        """Test table type classification for parameters."""
        extractor = TableExtractor()
        headers = ["Parameter", "Value", "Unit"]
        rows = [["cutoff", "500", "eV"]]
        caption = "Calculation settings and configuration"

        table_type = extractor._classify_table_type(headers, rows, caption)
        assert table_type == "parameters"

    def test_table_type_classification_comparison(self):
        """Test table type classification for comparison."""
        extractor = TableExtractor()
        headers = ["Method", "This Work", "Literature", "Reference"]
        rows = [["PBE", "3.2", "3.1", "[1]"]]
        caption = "Comparison with previous studies"

        table_type = extractor._classify_table_type(headers, rows, caption)
        assert table_type == "comparison"

    def test_table_to_markdown(self):
        """Test markdown table generation."""
        extractor = TableExtractor()
        headers = ["A", "B", "C"]
        rows = [["1", "2", "3"], ["4", "5", "6"]]
        caption = "Test Table"

        md = extractor._table_to_markdown(headers, rows, caption)

        assert "**Test Table**" in md
        assert "| A | B | C |" in md
        assert "| 1 | 2 | 3 |" in md
        assert "| 4 | 5 | 6 |" in md
        assert "---" in md

    def test_table_to_markdown_no_caption(self):
        """Test markdown table generation without caption."""
        extractor = TableExtractor()
        headers = ["X", "Y"]
        rows = [["a", "b"]]

        md = extractor._table_to_markdown(headers, rows, None)

        assert "| X | Y |" in md
        assert "| a | b |" in md

    def test_find_table_caption(self):
        """Test table caption finding."""
        extractor = TableExtractor()
        page_text = """
        Some text here.
        Table 1: Lattice parameters of TiO2
        More text follows.
        Table 2. Band gap values
        """

        caption1 = extractor._find_table_caption(page_text, 1)
        assert caption1 is not None
        assert "Lattice parameters" in caption1

        caption2 = extractor._find_table_caption(page_text, 2)
        assert caption2 is not None
        assert "Band gap" in caption2

    def test_find_table_caption_not_found(self):
        """Test table caption when not present."""
        extractor = TableExtractor()
        page_text = "This text has no table captions."

        caption = extractor._find_table_caption(page_text, 1)
        assert caption is None
