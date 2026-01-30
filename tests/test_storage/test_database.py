"""Test database operations."""

import pytest
from datetime import datetime
from pdf_to_plan.storage.database import Database
from pdf_to_plan.storage.models import (
    Paper,
    ParsedContent,
    ImplementationPlan,
    ComputationalMethod,
    TestTarget,
)


def test_database_initialization(temp_dir):
    """Test database initialization."""
    db_path = temp_dir / "test.db"
    db = Database(db_path)
    assert db_path.exists()


def test_save_and_get_paper(temp_dir, sample_doi, mock_paper_metadata):
    """Test saving and retrieving a paper."""
    db = Database(temp_dir / "test.db")

    paper = Paper(
        doi=sample_doi,
        title=mock_paper_metadata["title"],
        authors=mock_paper_metadata["authors"],
        year=mock_paper_metadata["year"],
        journal=mock_paper_metadata["journal"],
        download_date=datetime.now(),
    )

    paper_id = db.save_paper(paper)
    assert paper_id > 0

    retrieved = db.get_paper_by_doi(sample_doi)
    assert retrieved is not None
    assert retrieved.doi == sample_doi
    assert retrieved.title == mock_paper_metadata["title"]


def test_save_and_get_parsed_content(temp_dir, sample_doi, mock_sections):
    """Test saving and retrieving parsed content."""
    db = Database(temp_dir / "test.db")

    # First save a paper
    paper = Paper(doi=sample_doi, title="Test Paper")
    db.save_paper(paper)

    # Save parsed content
    content = ParsedContent(
        paper_doi=sample_doi,
        parser_used="pymupdf",
        full_text="Full text content",
        sections=mock_sections,
        quality_score=0.9,
        parse_date=datetime.now(),
    )

    content_id = db.save_parsed_content(sample_doi, content)
    assert content_id > 0

    retrieved = db.get_parsed_content(sample_doi)
    assert retrieved is not None
    assert retrieved.paper_doi == sample_doi
    assert retrieved.quality_score == 0.9
    assert "methods" in retrieved.sections


def test_save_and_get_implementation_plan(temp_dir, sample_doi):
    """Test saving and retrieving implementation plan."""
    db = Database(temp_dir / "test.db")

    # First save a paper
    paper = Paper(doi=sample_doi, title="Test Paper")
    db.save_paper(paper)

    # Create implementation plan
    method = ComputationalMethod(
        name="DFT+U",
        description="Density functional theory with Hubbard U correction",
        method_type="DFT",
        software="VASP",
        parameters={"U": 4.0, "cutoff": 500},
        section_text="Methods section",
    )

    target = TestTarget(
        target_name="lattice_parameter",
        target_type="lattice_param",
        expected_value=4.05,
        unit="Å",
        tolerance=0.01,
        source_section="results",
        confidence=0.95,
    )

    plan = ImplementationPlan(
        paper_doi=sample_doi,
        summary="Test plan",
        methods=[method],
        implementation_steps=["Step 1", "Step 2"],
        dependencies=["VASP", "ASE"],
        test_targets=[target],
        estimated_complexity="MEDIUM",
        generation_date=datetime.now(),
        llm_model="claude-sonnet-4-5",
    )

    plan_id = db.save_implementation_plan(sample_doi, plan)
    assert plan_id > 0

    retrieved = db.get_implementation_plan(sample_doi)
    assert retrieved is not None
    assert retrieved.paper_doi == sample_doi
    assert len(retrieved.methods) == 1
    assert len(retrieved.test_targets) == 1
    assert retrieved.methods[0].name == "DFT+U"


def test_list_papers(temp_dir):
    """Test listing papers."""
    db = Database(temp_dir / "test.db")

    # Save multiple papers
    for i in range(3):
        paper = Paper(
            doi=f"10.1234/test{i}",
            title=f"Test Paper {i}",
            year=2020 + i,
        )
        db.save_paper(paper)

    papers = db.list_papers()
    assert len(papers) == 3
    # Should be sorted by year descending
    assert papers[0].year >= papers[1].year
