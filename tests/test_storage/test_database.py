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
    ResearchProtocol,
    Material,
    ExtractedTable,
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


def test_save_and_get_protocols(temp_dir, sample_doi):
    """Test saving and retrieving research protocols."""
    db = Database(temp_dir / "test.db")

    # First save a paper
    paper = Paper(doi=sample_doi, title="Test Paper")
    db.save_paper(paper)

    # Create protocol with materials
    material = Material(
        name="TiO2",
        material_type="compound",
        chemical_formula="TiO2",
        structure_type="bulk",
        description="Titanium dioxide",
        source_text="TiO2 was studied",
    )

    protocol = ResearchProtocol(
        protocol_id="protocol_1",
        protocol_name="DFT Band Structure",
        description="Calculate band structure using DFT",
        materials=[material],
        estimated_complexity="MEDIUM",
    )

    protocol_ids = db.save_protocols(sample_doi, [protocol])
    assert len(protocol_ids) == 1
    assert protocol_ids[0] > 0

    # Retrieve protocols
    retrieved = db.get_protocols(sample_doi)
    assert len(retrieved) == 1
    assert retrieved[0].protocol_name == "DFT Band Structure"
    assert len(retrieved[0].materials) == 1
    assert retrieved[0].materials[0].name == "TiO2"


def test_save_and_get_extracted_tables(temp_dir, sample_doi):
    """Test saving and retrieving extracted tables."""
    db = Database(temp_dir / "test.db")

    # First save a paper
    paper = Paper(doi=sample_doi, title="Test Paper")
    db.save_paper(paper)

    # Create extracted table
    table = ExtractedTable(
        table_id="table_1_1",
        caption="Lattice parameters",
        headers=["Material", "a (Å)", "c (Å)"],
        rows=[["TiO2", "4.59", "2.96"]],
        page_number=5,
        table_type="results",
        markdown="| Material | a | c |",
    )

    table_ids = db.save_extracted_tables(sample_doi, [table])
    assert len(table_ids) == 1
    assert table_ids[0] > 0

    # Retrieve tables
    retrieved = db.get_extracted_tables(sample_doi)
    assert len(retrieved) == 1
    assert retrieved[0].table_id == "table_1_1"
    assert retrieved[0].caption == "Lattice parameters"
    assert len(retrieved[0].headers) == 3
    assert len(retrieved[0].rows) == 1


def test_save_and_get_verification_result(temp_dir, sample_doi):
    """Test saving and retrieving verification results."""
    db = Database(temp_dir / "test.db")

    # First save a paper
    paper = Paper(doi=sample_doi, title="Test Paper")
    db.save_paper(paper)

    # Create verification result
    verification = {
        "accuracy_score": 85,
        "verified_items": [{"field": "band_gap", "value": "3.2 eV"}],
        "corrections": [],
        "missing_info": ["spin polarization details"],
    }

    verification_id = db.save_verification_result(sample_doi, verification)
    assert verification_id > 0


def test_get_materials(temp_dir, sample_doi):
    """Test retrieving materials for a paper."""
    db = Database(temp_dir / "test.db")

    # First save a paper
    paper = Paper(doi=sample_doi, title="Test Paper")
    db.save_paper(paper)

    # Create and save protocol with materials
    material1 = Material(
        name="TiO2",
        material_type="compound",
        chemical_formula="TiO2",
        structure_type="bulk",
        description="Titanium dioxide",
        source_text="TiO2 source",
    )
    material2 = Material(
        name="Fe3O4",
        material_type="compound",
        chemical_formula="Fe3O4",
        structure_type="bulk",
        description="Magnetite",
        source_text="Fe3O4 source",
    )

    protocol = ResearchProtocol(
        protocol_id="p1",
        protocol_name="Test",
        description="Test protocol",
        materials=[material1, material2],
        estimated_complexity="LOW",
    )

    db.save_protocols(sample_doi, [protocol])

    # Retrieve materials
    materials = db.get_materials(sample_doi)
    assert len(materials) == 2
    names = [m.name for m in materials]
    assert "TiO2" in names
    assert "Fe3O4" in names


def test_database_new_tables_exist(temp_dir):
    """Test that new database tables are created."""
    import sqlite3

    db_path = temp_dir / "test.db"
    db = Database(db_path)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cursor.fetchall()]
    conn.close()

    # Check new tables exist
    assert "protocols" in tables
    assert "materials" in tables
    assert "extracted_tables" in tables
    assert "verification_results" in tables
