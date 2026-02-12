"""Test vision PDF parser."""

import asyncio
from pathlib import Path

import pytest

from pdf_to_plan.parsing.vision_pdf_parser import VisionPDFParser


@pytest.mark.asyncio
async def test_vision_parser_initialization():
    """Test vision parser initialization."""
    parser = VisionPDFParser(api_key="test_key", model="claude-sonnet-4-5-20250929")
    assert parser.model == "claude-sonnet-4-5-20250929"
    assert parser.dpi == 150


@pytest.mark.asyncio
async def test_image_to_base64(tmp_path):
    """Test image to base64 conversion."""
    from PIL import Image

    parser = VisionPDFParser(api_key="test_key")

    # Create a test image
    img = Image.new("RGB", (100, 100), color="red")

    # Convert to base64
    b64_str = parser._image_to_base64(img)

    assert isinstance(b64_str, str)
    assert len(b64_str) > 0


@pytest.mark.asyncio
async def test_image_resize():
    """Test image resizing for large images."""
    from PIL import Image

    parser = VisionPDFParser(api_key="test_key")

    # Create a large image
    large_img = Image.new("RGB", (2000, 2000), color="blue")

    # Convert (should resize)
    b64_str = parser._image_to_base64(large_img)

    assert isinstance(b64_str, str)
    # Image should be resized, so base64 should be smaller than original


@pytest.mark.asyncio
async def test_quality_score_calculation():
    """Test quality score calculation."""
    parser = VisionPDFParser(api_key="test_key")

    # Good quality text
    good_text = """
    Abstract
    This paper presents a computational study of materials.

    Introduction
    We investigate the properties using DFT calculations.

    Methods
    We used VASP with PBE functional.

    Results
    The band gap was calculated to be 2.5 eV.

    Conclusion
    Our results show good agreement with experiment.
    """ * 10

    score = parser._calculate_quality_score(good_text, num_pages=5)
    assert 0.7 <= score <= 1.0

    # Poor quality text (too short)
    poor_text = "abc def ghi"
    score = parser._calculate_quality_score(poor_text, num_pages=5)
    assert score < 0.7


@pytest.mark.asyncio
async def test_table_to_markdown():
    """Test table to markdown conversion."""
    parser = VisionPDFParser(api_key="test_key")

    headers = ["Property", "Value", "Unit"]
    rows = [
        ["Band gap", "2.5", "eV"],
        ["Lattice constant", "5.43", "Å"],
    ]
    caption = "Table 1: Calculated properties"

    markdown = parser._table_to_markdown(headers, rows, caption)

    assert "**Table 1: Calculated properties**" in markdown
    assert "| Property | Value | Unit |" in markdown
    assert "| Band gap | 2.5 | eV |" in markdown
    assert "| Lattice constant | 5.43 | Å |" in markdown
    assert "| --- | --- | --- |" in markdown
