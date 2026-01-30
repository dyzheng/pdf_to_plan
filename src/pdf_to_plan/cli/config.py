"""Configuration management for pdf_to_plan."""

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field


class APIConfig(BaseModel):
    """API configuration."""

    anthropic_api_key: str
    anthropic_model: str = "claude-sonnet-4-5-20250929"
    anthropic_max_tokens: int = 4000
    anthropic_temperature: float = 0.1
    unpaywall_email: str
    crossref_mailto: Optional[str] = None


class ParsingConfig(BaseModel):
    """Parsing configuration."""

    primary_parser: str = "pymupdf"
    fallback_parser: str = "marker"
    quality_threshold: float = 0.8


class ProcessingConfig(BaseModel):
    """Processing configuration."""

    max_concurrent_downloads: int = 5
    max_retries: int = 5
    timeout_seconds: int = 30


class StorageConfig(BaseModel):
    """Storage configuration."""

    data_dir: Path
    cache_enabled: bool = True
    cache_ttl_days: int = 30


class Config(BaseModel):
    """Main configuration."""

    api: APIConfig
    parsing: ParsingConfig = Field(default_factory=ParsingConfig)
    processing: ProcessingConfig = Field(default_factory=ProcessingConfig)
    storage: StorageConfig
    log_level: str = "INFO"


def load_config() -> Config:
    """Load configuration from environment variables.

    Returns:
        Config instance

    Raises:
        ValueError: If required environment variables are missing
    """
    # Load .env file if it exists
    load_dotenv()

    # Get required environment variables
    anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")
    if not anthropic_api_key:
        raise ValueError("ANTHROPIC_API_KEY environment variable is required")

    unpaywall_email = os.getenv("UNPAYWALL_EMAIL")
    if not unpaywall_email:
        raise ValueError("UNPAYWALL_EMAIL environment variable is required")

    # Get optional environment variables
    data_dir = Path(os.getenv("DATA_DIR", "./data"))
    log_level = os.getenv("LOG_LEVEL", "INFO")

    # Build configuration
    api_config = APIConfig(
        anthropic_api_key=anthropic_api_key,
        anthropic_model=os.getenv(
            "ANTHROPIC_MODEL", "claude-sonnet-4-5-20250929"
        ),
        anthropic_max_tokens=int(os.getenv("ANTHROPIC_MAX_TOKENS", "4000")),
        anthropic_temperature=float(os.getenv("ANTHROPIC_TEMPERATURE", "0.1")),
        unpaywall_email=unpaywall_email,
        crossref_mailto=os.getenv("CROSSREF_MAILTO"),
    )

    storage_config = StorageConfig(
        data_dir=data_dir,
        cache_enabled=os.getenv("CACHE_ENABLED", "true").lower() == "true",
        cache_ttl_days=int(os.getenv("CACHE_TTL_DAYS", "30")),
    )

    processing_config = ProcessingConfig(
        max_concurrent_downloads=int(
            os.getenv("MAX_CONCURRENT_DOWNLOADS", "5")
        ),
        max_retries=int(os.getenv("MAX_RETRIES", "5")),
        timeout_seconds=int(os.getenv("TIMEOUT_SECONDS", "30")),
    )

    return Config(
        api=api_config,
        storage=storage_config,
        processing=processing_config,
        log_level=log_level,
    )
