"""Test DOI resolver."""

import pytest
from unittest.mock import AsyncMock, patch
from pdf_to_plan.acquisition.doi_resolver import DOIResolver


@pytest.mark.asyncio
async def test_resolve_doi_success(sample_doi, mock_paper_metadata):
    """Test successful DOI resolution."""
    resolver = DOIResolver(email="test@example.com")

    mock_response = {
        "is_oa": True,
        "best_oa_location": {
            "url_for_pdf": "https://example.com/paper.pdf"
        }
    }

    with patch("aiohttp.ClientSession.get") as mock_get:
        mock_get.return_value.__aenter__.return_value.status = 200
        mock_get.return_value.__aenter__.return_value.json = AsyncMock(
            return_value=mock_response
        )

        pdf_url = await resolver.resolve(sample_doi)

        assert pdf_url == "https://example.com/paper.pdf"


@pytest.mark.asyncio
async def test_resolve_doi_not_open_access(sample_doi):
    """Test DOI resolution for non-open access paper."""
    resolver = DOIResolver(email="test@example.com")

    mock_response = {
        "is_oa": False,
        "best_oa_location": None
    }

    with patch("aiohttp.ClientSession.get") as mock_get:
        mock_get.return_value.__aenter__.return_value.status = 200
        mock_get.return_value.__aenter__.return_value.json = AsyncMock(
            return_value=mock_response
        )

        pdf_url = await resolver.resolve(sample_doi)

        assert pdf_url is None


@pytest.mark.asyncio
async def test_resolve_doi_not_found():
    """Test DOI resolution for non-existent DOI."""
    resolver = DOIResolver(email="test@example.com")

    with patch("aiohttp.ClientSession.get") as mock_get:
        mock_get.return_value.__aenter__.return_value.status = 404

        with pytest.raises(ValueError, match="DOI not found"):
            await resolver.resolve("10.1234/invalid")


@pytest.mark.asyncio
async def test_get_metadata_success(sample_doi, mock_paper_metadata):
    """Test successful metadata retrieval."""
    resolver = DOIResolver(email="test@example.com")

    mock_response = {
        "title": mock_paper_metadata["title"],
        "year": mock_paper_metadata["year"],
        "journal_name": mock_paper_metadata["journal"],
        "is_oa": True,
        "publisher": mock_paper_metadata["publisher"],
        "z_authors": [
            {"given": "Heechae", "family": "Choi"},
            {"given": "Jongseob", "family": "Kim"},
        ]
    }

    with patch("aiohttp.ClientSession.get") as mock_get:
        mock_get.return_value.__aenter__.return_value.status = 200
        mock_get.return_value.__aenter__.return_value.json = AsyncMock(
            return_value=mock_response
        )

        metadata = await resolver.get_metadata(sample_doi)

        assert metadata["doi"] == sample_doi
        assert metadata["title"] == mock_paper_metadata["title"]
        assert metadata["year"] == mock_paper_metadata["year"]
        assert len(metadata["authors"]) == 2
