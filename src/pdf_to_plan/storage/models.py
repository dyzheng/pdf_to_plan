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
    parser_used: str  # "text", "vision", "hybrid"
    full_text: str
    sections: Dict[str, str]  # section_name -> content
    quality_score: float = Field(ge=0.0, le=1.0)
    parse_date: datetime
    # Hybrid parser validation report
    validation_report: Optional[Dict[str, Any]] = None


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


class Material(BaseModel):
    """Material subject to calculation."""

    name: str
    material_type: str  # "compound", "structure", "system"
    chemical_formula: Optional[str] = None
    structure_type: Optional[str] = None  # "bulk", "surface", "2D"
    lattice_parameters: Optional[Dict[str, float]] = None
    description: str
    source_text: str  # For verification


class SoftwarePackage(BaseModel):
    """Software employed in calculations."""

    name: str
    version: Optional[str] = None
    modules: List[str] = Field(default_factory=list)


class CalculationParameter(BaseModel):
    """Key parameter configured."""

    name: str  # "energy_cutoff", "k_points"
    value: Any
    unit: Optional[str] = None
    category: str  # "convergence", "functional", "sampling"
    source_text: str


class KeyConsideration(BaseModel):
    """Convergence criteria, approximations, limitations."""

    consideration_type: str  # "convergence", "approximation", "limitation"
    description: str
    impact: Optional[str] = None
    source_text: str


class ExtractedTable(BaseModel):
    """Table extracted from PDF."""

    table_id: str
    caption: Optional[str] = None
    headers: List[str]
    rows: List[List[str]]
    page_number: int
    table_type: str  # "results", "parameters", "comparison"
    markdown: str


class FigureReference(BaseModel):
    """Reference to a figure."""

    figure_id: str
    caption: Optional[str] = None
    page_number: int
    relevance: str


class NumericalResult(BaseModel):
    """Critical result with full context."""

    property_name: str
    property_type: str
    value: float
    unit: str
    uncertainty: Optional[float] = None
    conditions: Optional[str] = None
    comparison_value: Optional[float] = None
    source_text: str
    confidence: float = Field(ge=0.0, le=1.0)


class QualitativeResult(BaseModel):
    """Qualitative analysis and interpretations."""

    finding: str
    interpretation: str
    significance: str
    source_text: str


class ResearchProtocol(BaseModel):
    """Complete research protocol (supports multiple per paper)."""

    protocol_id: str
    protocol_name: str
    description: str
    materials: List[Material] = Field(default_factory=list)
    methods: List[ComputationalMethod] = Field(default_factory=list)
    software_packages: List[SoftwarePackage] = Field(default_factory=list)
    key_parameters: List[CalculationParameter] = Field(default_factory=list)
    considerations: List[KeyConsideration] = Field(default_factory=list)
    numerical_results: List[NumericalResult] = Field(default_factory=list)
    qualitative_results: List[QualitativeResult] = Field(default_factory=list)
    tables: List[ExtractedTable] = Field(default_factory=list)
    figure_references: List[FigureReference] = Field(default_factory=list)
    implementation_steps: List[str] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    estimated_complexity: str  # "LOW", "MEDIUM", "HIGH"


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
    # Enhanced extraction fields
    protocols: List[ResearchProtocol] = Field(default_factory=list)
    all_tables: List[ExtractedTable] = Field(default_factory=list)
    verification_status: Optional[str] = None
    verification_details: Optional[Dict[str, Any]] = None


class BriefPlan(BaseModel):
    """Minimal implementation plan focused on a single material."""

    paper_doi: str
    paper_title: Optional[str] = None
    generation_date: datetime
    llm_model: Optional[str] = None

    # Single target material
    target_material: Material

    # Primary calculation method only
    primary_method: ComputationalMethod

    # Limited key parameters (max 10)
    key_parameters: List[CalculationParameter] = Field(default_factory=list)

    # Key numerical results (max 5)
    key_results: List[NumericalResult] = Field(default_factory=list)

    # Minimal steps (5-7 max)
    implementation_steps: List[str] = Field(default_factory=list)

    # Essential dependencies only
    dependencies: List[str] = Field(default_factory=list)

    estimated_complexity: str  # "LOW", "MEDIUM", "HIGH"
    brief_summary: str  # 2-3 sentences
