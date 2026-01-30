"""Core data models for pdf_to_plan."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class Paper(BaseModel):
    """Represents a scientific paper."""

    doi: str
    title: Optional[str] = None
    authors: Optional[List[str]] = None
    year: Optional[int] = None
    journal: Optional[str] = None
    abstract: Optional[str] = None
    pdf_path: Optional[str] = None
    pdf_hash: Optional[str] = None
    download_date: Optional[datetime] = None


class ParsedContent(BaseModel):
    """Represents parsed content from a PDF."""

    paper_doi: str
    parser_used: str
    full_text: str
    sections: Dict[str, str]  # section_name -> content
    quality_score: float = Field(ge=0.0, le=1.0)
    parse_date: datetime


class ComputationalMethod(BaseModel):
    """Represents a computational method extracted from a paper."""

    name: str
    description: str
    method_type: str  # "DFT", "MD", "ML", etc.
    software: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)
    equations: List[str] = Field(default_factory=list)
    section_text: str


class TestTarget(BaseModel):
    """Represents a numerical result that can be used as a test target."""

    target_name: str
    target_type: str  # "lattice_param", "band_gap", etc.
    expected_value: float
    unit: str
    tolerance: Optional[float] = None
    source_section: str
    confidence: float = Field(ge=0.0, le=1.0)


class ImplementationPlan(BaseModel):
    """Represents a complete implementation plan for reproducing computational methods."""

    paper_doi: str
    summary: str
    methods: List[ComputationalMethod]
    implementation_steps: List[str]
    dependencies: List[str] = Field(default_factory=list)
    test_targets: List[TestTarget] = Field(default_factory=list)
    estimated_complexity: str  # "LOW", "MEDIUM", "HIGH"
    generation_date: datetime
    llm_model: Optional[str] = None
