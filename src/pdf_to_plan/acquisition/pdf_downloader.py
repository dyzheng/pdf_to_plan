"""PDF downloader with async support."""

import logging
from pathlib import Path
from typing import Optional

import aiohttp

from ..utils.retry_utils import async_retry_on_exception

logger = logging.getLogger(__name__)


class PDFDownloader:
    """Download PDFs asynchronously with retry logic."""

    def __init__(self, timeout_seconds: int = 30):
        """Initialize PDF downloader.

        Args:
            timeout_seconds: Timeout for download requests
        """
        self.timeout = aiohttp.ClientTimeout(total=timeout_seconds)
        logger.info("Initialized PDF downloader")

    @async_retry_on_exception(
        max_tries=5,
        exception=(aiohttp.ClientError, TimeoutError),
        backoff_factor=2.0,
    )
    async def download(
        self, url: str, output_path: Path, progress_callback: Optional[callable] = None
    ) -> Path:
        """Download PDF from URL.

        Args:
            url: URL to download from
            output_path: Path to save PDF
            progress_callback: Optional callback for progress updates

        Returns:
            Path to downloaded file

        Raises:
            ValueError: If download fails
        """
        logger.info(f"Downloading PDF from: {url}")

        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)

        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, timeout=self.timeout) as response:
                    if response.status != 200:
                        raise ValueError(
                            f"Download failed with status: {response.status}"
                        )

                    # Get content length for progress tracking
                    total_size = response.content_length or 0

                    # Download in chunks
                    downloaded = 0
                    with open(output_path, "wb") as f:
                        async for chunk in response.content.iter_chunked(8192):
                            f.write(chunk)
                            downloaded += len(chunk)

                            # Call progress callback if provided
                            if progress_callback and total_size > 0:
                                progress = downloaded / total_size
                                progress_callback(progress)

                    # Verify file was created
                    if not output_path.exists():
                        raise ValueError("Downloaded file not found")

                    file_size = output_path.stat().st_size
                    logger.info(
                        f"Downloaded PDF: {file_size / 1024 / 1024:.2f} MB"
                    )

                    # Verify it's a PDF
                    if not self._is_valid_pdf(output_path):
                        output_path.unlink()
                        raise ValueError("Downloaded file is not a valid PDF")

                    return output_path

            except aiohttp.ClientError as e:
                logger.error(f"Network error downloading PDF: {e}")
                if output_path.exists():
                    output_path.unlink()
                raise
            except Exception as e:
                logger.error(f"Error downloading PDF: {e}")
                if output_path.exists():
                    output_path.unlink()
                raise ValueError(f"Download failed: {e}")

    def _is_valid_pdf(self, path: Path) -> bool:
        """Check if file is a valid PDF.

        Args:
            path: Path to file

        Returns:
            True if valid PDF, False otherwise
        """
        try:
            with open(path, "rb") as f:
                header = f.read(5)
                return header == b"%PDF-"
        except Exception:
            return False
