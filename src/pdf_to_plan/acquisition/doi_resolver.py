"""DOI resolver using Unpaywall API."""

import logging
from typing import Optional

import aiohttp

from ..utils.retry_utils import async_retry_on_exception

logger = logging.getLogger(__name__)


class DOIResolver:
    """Resolve DOI to PDF URL using Unpaywall API."""

    UNPAYWALL_API_URL = "https://api.unpaywall.org/v2"

    def __init__(self, email: str):
        """Initialize DOI resolver.

        Args:
            email: Email address for Unpaywall API (required)
        """
        self.email = email
        logger.info("Initialized DOI resolver")

    @async_retry_on_exception(
        max_tries=3,
        exception=(aiohttp.ClientError, TimeoutError),
        backoff_factor=2.0,
    )
    async def resolve(self, doi: str) -> Optional[str]:
        """Resolve DOI to open access PDF URL.

        Args:
            doi: DOI identifier (e.g., "10.5772/intechopen.72020")

        Returns:
            PDF URL if available, None otherwise

        Raises:
            ValueError: If DOI is invalid or not found
        """
        logger.info(f"Resolving DOI: {doi}")

        # Clean DOI
        doi = doi.strip()
        if doi.startswith("https://doi.org/"):
            doi = doi.replace("https://doi.org/", "")
        elif doi.startswith("http://dx.doi.org/"):
            doi = doi.replace("http://dx.doi.org/", "")

        url = f"{self.UNPAYWALL_API_URL}/{doi}"
        params = {"email": self.email}

        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(
                    url, params=params, timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if response.status == 404:
                        raise ValueError(f"DOI not found: {doi}")
                    elif response.status == 422:
                        raise ValueError(
                            "Unpaywall API rejected the email address. "
                            "Please set UNPAYWALL_EMAIL to your real email address in .env "
                            "(see https://unpaywall.org/products/api)"
                        )
                    elif response.status != 200:
                        raise ValueError(
                            f"Unpaywall API error: {response.status}"
                        )

                    data = await response.json()

                    # Check if open access
                    if not data.get("is_oa", False):
                        logger.warning(f"Paper is not open access: {doi}")
                        return None

                    # Get best OA location
                    best_oa = data.get("best_oa_location")
                    if not best_oa:
                        logger.warning(f"No OA location found: {doi}")
                        return None

                    pdf_url = best_oa.get("url_for_pdf")
                    if not pdf_url:
                        logger.warning(f"No PDF URL found: {doi}")
                        return None

                    logger.info(f"Found PDF URL: {pdf_url}")
                    return pdf_url

            except aiohttp.ClientError as e:
                logger.error(f"Network error resolving DOI: {e}")
                raise
            except Exception as e:
                logger.error(f"Error resolving DOI: {e}")
                raise ValueError(f"Failed to resolve DOI: {e}")

    async def get_metadata(self, doi: str) -> dict:
        """Get metadata for a DOI from Unpaywall.

        Args:
            doi: DOI identifier

        Returns:
            Metadata dictionary

        Raises:
            ValueError: If DOI is invalid or not found
        """
        logger.info(f"Fetching metadata for DOI: {doi}")

        # Clean DOI
        doi = doi.strip()
        if doi.startswith("https://doi.org/"):
            doi = doi.replace("https://doi.org/", "")
        elif doi.startswith("http://dx.doi.org/"):
            doi = doi.replace("http://dx.doi.org/", "")

        url = f"{self.UNPAYWALL_API_URL}/{doi}"
        params = {"email": self.email}

        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(
                    url, params=params, timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if response.status == 404:
                        raise ValueError(f"DOI not found: {doi}")
                    elif response.status == 422:
                        raise ValueError(
                            "Unpaywall API rejected the email address. "
                            "Please set UNPAYWALL_EMAIL to your real email address in .env "
                            "(see https://unpaywall.org/products/api)"
                        )
                    elif response.status != 200:
                        raise ValueError(
                            f"Unpaywall API error: {response.status}"
                        )

                    data = await response.json()

                    # Extract relevant metadata
                    metadata = {
                        "doi": doi,
                        "title": data.get("title"),
                        "year": data.get("year"),
                        "journal": data.get("journal_name"),
                        "is_oa": data.get("is_oa", False),
                        "publisher": data.get("publisher"),
                    }

                    # Extract authors
                    authors = []
                    for author in data.get("z_authors", []):
                        if "family" in author:
                            name = author.get("given", "") + " " + author["family"]
                            authors.append(name.strip())
                    metadata["authors"] = authors

                    logger.info(f"Retrieved metadata: {metadata.get('title')}")
                    return metadata

            except aiohttp.ClientError as e:
                logger.error(f"Network error fetching metadata: {e}")
                raise
            except Exception as e:
                logger.error(f"Error fetching metadata: {e}")
                raise ValueError(f"Failed to fetch metadata: {e}")
