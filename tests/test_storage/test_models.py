"""Tests for new data models."""

import pytest
from datetime import datetime

from src.pdf_to_plan.storage.models import (
    Material,
    SoftwarePackage,
    CalculationParameter,
    KeyConsideration,
    ExtractedTable,
    FigureReference,
    NumericalResult,
    QualitativeResult,
    ResearchProtocol,
    ImplementationPlan,
    ComputationalMethod,
    TestTarget,
)


class TestMaterial:
    """Tests for Material model."""

    def test_material_creation(self):
        """Test Material model creation."""
        mat = Material(
            name="TiO2",
            material_type="compound",
            chemical_formula="TiO2",
            structure_type="bulk",
            description="Titanium dioxide",
            source_text="TiO2 was studied",
        )
        assert mat.name == "TiO2"
        assert mat.material_type == "compound"
        assert mat.chemical_formula == "TiO2"

    def test_material_optional_fields(self):
        """Test Material with optional fields."""
        mat = Material(
            name="Test",
            material_type="system",
            description="Test material",
            source_text="source",
        )
        assert mat.chemical_formula is None
        assert mat.structure_type is None
        assert mat.lattice_parameters is None

    def test_material_with_lattice_parameters(self):
        """Test Material with lattice parameters."""
        mat = Material(
            name="TiO2",
            material_type="compound",
            description="Rutile TiO2",
            source_text="source",
            lattice_parameters={"a": 4.59, "c": 2.96},
        )
        assert mat.lattice_parameters["a"] == 4.59
        assert mat.lattice_parameters["c"] == 2.96


class TestSoftwarePackage:
    """Tests for SoftwarePackage model."""

    def test_software_package_creation(self):
        """Test SoftwarePackage model creation."""
        sw = SoftwarePackage(name="VASP", version="6.3.0", modules=["PAW", "GGA"])
        assert sw.name == "VASP"
        assert sw.version == "6.3.0"
        assert "PAW" in sw.modules

    def test_software_package_minimal(self):
        """Test SoftwarePackage with minimal fields."""
        sw = SoftwarePackage(name="Quantum ESPRESSO")
        assert sw.name == "Quantum ESPRESSO"
        assert sw.version is None
        assert sw.modules == []


class TestCalculationParameter:
    """Tests for CalculationParameter model."""

    def test_calculation_parameter_creation(self):
        """Test CalculationParameter model creation."""
        param = CalculationParameter(
            name="energy_cutoff",
            value=500,
            unit="eV",
            category="convergence",
            source_text="cutoff of 500 eV",
        )
        assert param.name == "energy_cutoff"
        assert param.value == 500
        assert param.unit == "eV"
        assert param.category == "convergence"

    def test_calculation_parameter_string_value(self):
        """Test CalculationParameter with string value."""
        param = CalculationParameter(
            name="functional",
            value="PBE",
            category="functional",
            source_text="PBE functional",
        )
        assert param.value == "PBE"
        assert param.unit is None


class TestKeyConsideration:
    """Tests for KeyConsideration model."""

    def test_key_consideration_creation(self):
        """Test KeyConsideration model creation."""
        cons = KeyConsideration(
            consideration_type="convergence",
            description="Energy converged to 1e-6 eV",
            impact="High accuracy",
            source_text="converged to 1e-6",
        )
        assert cons.consideration_type == "convergence"
        assert cons.impact == "High accuracy"

    def test_key_consideration_no_impact(self):
        """Test KeyConsideration without impact."""
        cons = KeyConsideration(
            consideration_type="approximation",
            description="Frozen core approximation used",
            source_text="frozen core",
        )
        assert cons.impact is None


class TestExtractedTable:
    """Tests for ExtractedTable model."""

    def test_extracted_table_creation(self):
        """Test ExtractedTable model creation."""
        table = ExtractedTable(
            table_id="table_1_1",
            caption="Lattice parameters",
            headers=["Material", "a (Å)", "c (Å)"],
            rows=[["TiO2", "4.59", "2.96"]],
            page_number=5,
            table_type="results",
            markdown="| Material | a | c |",
        )
        assert table.table_id == "table_1_1"
        assert len(table.headers) == 3
        assert len(table.rows) == 1
        assert table.page_number == 5

    def test_extracted_table_no_caption(self):
        """Test ExtractedTable without caption."""
        table = ExtractedTable(
            table_id="table_2_1",
            headers=["A", "B"],
            rows=[["1", "2"]],
            page_number=3,
            table_type="parameters",
            markdown="| A | B |",
        )
        assert table.caption is None


class TestFigureReference:
    """Tests for FigureReference model."""

    def test_figure_reference_creation(self):
        """Test FigureReference model creation."""
        fig = FigureReference(
            figure_id="fig_1",
            caption="Band structure",
            page_number=7,
            relevance="results_visualization",
        )
        assert fig.figure_id == "fig_1"
        assert fig.page_number == 7
        assert fig.relevance == "results_visualization"


class TestNumericalResult:
    """Tests for NumericalResult model."""

    def test_numerical_result_creation(self):
        """Test NumericalResult model creation."""
        result = NumericalResult(
            property_name="band_gap",
            property_type="electronic",
            value=3.2,
            unit="eV",
            uncertainty=0.1,
            source_text="band gap of 3.2 eV",
            confidence=0.9,
        )
        assert result.property_name == "band_gap"
        assert result.value == 3.2
        assert result.uncertainty == 0.1
        assert result.confidence == 0.9

    def test_numerical_result_confidence_bounds(self):
        """Test NumericalResult confidence bounds."""
        result = NumericalResult(
            property_name="test",
            property_type="test",
            value=1.0,
            unit="unit",
            source_text="source",
            confidence=0.0,
        )
        assert result.confidence == 0.0

        result2 = NumericalResult(
            property_name="test",
            property_type="test",
            value=1.0,
            unit="unit",
            source_text="source",
            confidence=1.0,
        )
        assert result2.confidence == 1.0


class TestQualitativeResult:
    """Tests for QualitativeResult model."""

    def test_qualitative_result_creation(self):
        """Test QualitativeResult model creation."""
        qual = QualitativeResult(
            finding="TiO2 shows indirect band gap",
            interpretation="Consistent with experiment",
            significance="Validates methodology",
            source_text="The indirect nature...",
        )
        assert "indirect" in qual.finding
        assert qual.significance == "Validates methodology"


class TestResearchProtocol:
    """Tests for ResearchProtocol model."""

    def test_research_protocol_creation(self):
        """Test ResearchProtocol model creation."""
        protocol = ResearchProtocol(
            protocol_id="protocol_1",
            protocol_name="DFT Calculation",
            description="DFT band structure calculation",
            estimated_complexity="MEDIUM",
        )
        assert protocol.protocol_id == "protocol_1"
        assert protocol.protocol_name == "DFT Calculation"
        assert protocol.materials == []
        assert protocol.software_packages == []

    def test_research_protocol_with_materials(self):
        """Test ResearchProtocol with materials."""
        mat = Material(
            name="TiO2",
            material_type="compound",
            description="Test",
            source_text="source",
        )
        protocol = ResearchProtocol(
            protocol_id="p1",
            protocol_name="Test",
            description="Test protocol",
            materials=[mat],
            estimated_complexity="LOW",
        )
        assert len(protocol.materials) == 1
        assert protocol.materials[0].name == "TiO2"


class TestImplementationPlanEnhanced:
    """Tests for enhanced ImplementationPlan model."""

    def test_implementation_plan_with_protocols(self):
        """Test ImplementationPlan with protocols."""
        protocol = ResearchProtocol(
            protocol_id="p1",
            protocol_name="Test Protocol",
            description="Test",
            estimated_complexity="LOW",
        )
        method = ComputationalMethod(
            name="DFT",
            description="DFT calculation",
            method_type="DFT",
            section_text="DFT was used",
        )
        plan = ImplementationPlan(
            paper_doi="10.1234/test",
            summary="Test plan",
            methods=[method],
            implementation_steps=["Step 1"],
            estimated_complexity="MEDIUM",
            generation_date=datetime.now(),
            protocols=[protocol],
        )
        assert len(plan.protocols) == 1
        assert plan.protocols[0].protocol_name == "Test Protocol"

    def test_implementation_plan_with_tables(self):
        """Test ImplementationPlan with extracted tables."""
        table = ExtractedTable(
            table_id="t1",
            headers=["A"],
            rows=[["1"]],
            page_number=1,
            table_type="results",
            markdown="| A |",
        )
        method = ComputationalMethod(
            name="DFT",
            description="DFT",
            method_type="DFT",
            section_text="text",
        )
        plan = ImplementationPlan(
            paper_doi="10.1234/test",
            summary="Test",
            methods=[method],
            implementation_steps=[],
            estimated_complexity="LOW",
            generation_date=datetime.now(),
            all_tables=[table],
        )
        assert len(plan.all_tables) == 1

    def test_implementation_plan_verification_fields(self):
        """Test ImplementationPlan verification fields."""
        method = ComputationalMethod(
            name="DFT",
            description="DFT",
            method_type="DFT",
            section_text="text",
        )
        plan = ImplementationPlan(
            paper_doi="10.1234/test",
            summary="Test",
            methods=[method],
            implementation_steps=[],
            estimated_complexity="LOW",
            generation_date=datetime.now(),
            verification_status="verified",
            verification_details={"accuracy_score": 85},
        )
        assert plan.verification_status == "verified"
        assert plan.verification_details["accuracy_score"] == 85
