"""Test file manager."""

import pytest
from datetime import datetime
from pdf_to_plan.storage.file_manager import FileManager
from pdf_to_plan.storage.models import (
    ImplementationPlan,
    ComputationalMethod,
    TestTarget,
)


def test_file_manager_initialization(temp_dir):
    """Test file manager initialization."""
    fm = FileManager(temp_dir)
    assert fm.pdfs_dir.exists()
    assert fm.cache_dir.exists()
    assert fm.plans_dir.exists()


def test_get_pdf_path(temp_dir, sample_doi):
    """Test getting PDF path."""
    fm = FileManager(temp_dir)
    pdf_path = fm.get_pdf_path(sample_doi)
    assert pdf_path.parent == fm.pdfs_dir
    assert pdf_path.suffix == ".pdf"


def test_get_cache_dir(temp_dir, sample_doi):
    """Test getting cache directory."""
    fm = FileManager(temp_dir)
    cache_dir = fm.get_cache_dir(sample_doi)
    assert cache_dir.exists()
    assert cache_dir.parent == fm.cache_dir


def test_get_plan_dir(temp_dir, sample_doi):
    """Test getting plan directory."""
    fm = FileManager(temp_dir)
    plan_dir = fm.get_plan_dir(sample_doi)
    assert plan_dir.exists()
    assert plan_dir.parent == fm.plans_dir


def test_save_plan_markdown(temp_dir, sample_doi):
    """Test saving plan as Markdown."""
    fm = FileManager(temp_dir)

    method = ComputationalMethod(
        name="DFT+U",
        description="Test method",
        method_type="DFT",
        parameters={"U": 4.0},
        section_text="Methods",
    )

    plan = ImplementationPlan(
        paper_doi=sample_doi,
        summary="Test summary",
        methods=[method],
        implementation_steps=["Step 1", "Step 2"],
        estimated_complexity="MEDIUM",
        generation_date=datetime.now(),
    )

    md_path = fm.save_plan_markdown(sample_doi, plan)
    assert md_path.exists()
    assert md_path.suffix == ".md"

    content = md_path.read_text()
    assert "Implementation Plan" in content
    assert "DFT+U" in content
    assert "Step 1" in content


def test_save_plan_json(temp_dir, sample_doi):
    """Test saving plan as JSON."""
    fm = FileManager(temp_dir)

    method = ComputationalMethod(
        name="DFT+U",
        description="Test method",
        method_type="DFT",
        parameters={"U": 4.0},
        section_text="Methods",
    )

    plan = ImplementationPlan(
        paper_doi=sample_doi,
        summary="Test summary",
        methods=[method],
        implementation_steps=["Step 1"],
        estimated_complexity="MEDIUM",
        generation_date=datetime.now(),
    )

    json_path = fm.save_plan_json(sample_doi, plan)
    assert json_path.exists()
    assert json_path.suffix == ".json"

    import json
    content = json.loads(json_path.read_text())
    assert content["paper_doi"] == sample_doi
    assert len(content["methods"]) == 1


def test_save_plan_script(temp_dir, sample_doi):
    """Test saving plan as Python script."""
    fm = FileManager(temp_dir)

    method = ComputationalMethod(
        name="DFT+U",
        description="Test method",
        method_type="DFT",
        software="VASP",
        parameters={"U": 4.0, "cutoff": 500},
        section_text="Methods",
    )

    target = TestTarget(
        target_name="lattice_parameter",
        target_type="lattice_param",
        expected_value=4.05,
        unit="Å",
        confidence=0.95,
        source_section="results",
    )

    plan = ImplementationPlan(
        paper_doi=sample_doi,
        summary="Test summary",
        methods=[method],
        implementation_steps=["Step 1", "Step 2"],
        test_targets=[target],
        estimated_complexity="MEDIUM",
        generation_date=datetime.now(),
    )

    script_path = fm.save_plan_script(sample_doi, plan)
    assert script_path.exists()
    assert script_path.suffix == ".py"

    content = script_path.read_text()
    assert "def main():" in content
    assert "DFT+U" in content
    assert "validate_results" in content


def test_clean_cache(temp_dir, sample_doi):
    """Test cleaning cache."""
    fm = FileManager(temp_dir)

    # Create some cache files
    cache_dir = fm.get_cache_dir(sample_doi)
    test_file = cache_dir / "test.txt"
    test_file.write_text("test")

    assert test_file.exists()

    # Clean specific cache
    fm.clean_cache(sample_doi)
    assert not cache_dir.exists()


def test_hash_doi(temp_dir, sample_doi):
    """Test DOI hashing."""
    fm = FileManager(temp_dir)
    hash1 = fm._hash_doi(sample_doi)
    hash2 = fm._hash_doi(sample_doi)

    # Same DOI should produce same hash
    assert hash1 == hash2

    # Different DOI should produce different hash
    hash3 = fm._hash_doi("10.1234/different")
    assert hash1 != hash3

    # Hash should be 16 characters
    assert len(hash1) == 16
