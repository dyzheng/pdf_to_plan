"""Pytest configuration and fixtures."""

import pytest
from pathlib import Path
import tempfile
import shutil


@pytest.fixture
def temp_dir():
    """Create a temporary directory for tests."""
    temp_path = Path(tempfile.mkdtemp())
    yield temp_path
    shutil.rmtree(temp_path)


@pytest.fixture
def sample_doi():
    """Sample DOI for testing."""
    return "10.5772/intechopen.72020"


@pytest.fixture
def mock_paper_metadata():
    """Mock paper metadata."""
    return {
        "doi": "10.5772/intechopen.72020",
        "title": "The DFT+U: Approaches, Accuracy, and Applications",
        "authors": ["Heechae Choi", "Jongseob Kim", "Cheol-Hwan Park"],
        "year": 2018,
        "journal": "IntechOpen",
        "is_oa": True,
        "publisher": "IntechOpen",
    }


@pytest.fixture
def mock_pdf_content():
    """Mock PDF content for testing."""
    return """
1. Introduction

Density functional theory (DFT) has become the most widely used method for
electronic structure calculations in condensed matter physics and quantum chemistry.

2. Computational Methods

We performed DFT+U calculations using the Vienna Ab initio Simulation Package (VASP).
The projector augmented wave (PAW) method was used with a plane-wave basis set.
The exchange-correlation functional was treated using the generalized gradient
approximation (GGA) in the Perdew-Burke-Ernzerhof (PBE) form.

The Hubbard U parameter was set to 4.0 eV for the d orbitals of transition metal atoms.
The energy cutoff was set to 500 eV. The Brillouin zone was sampled using an 8×8×8
Monkhorst-Pack k-point mesh.

3. Results

The calculated lattice parameter was a = 4.05 Å, in good agreement with experimental
values. The band gap was found to be Eg = 2.1 eV.
"""


@pytest.fixture
def mock_sections():
    """Mock parsed sections."""
    return {
        "introduction": "Density functional theory (DFT) has become the most widely used method...",
        "methods": """We performed DFT+U calculations using VASP. The PAW method was used with
a plane-wave basis set. The exchange-correlation functional was GGA-PBE.
U parameter was 4.0 eV. Energy cutoff was 500 eV. K-points: 8×8×8.""",
        "results": "The calculated lattice parameter was a = 4.05 Å. Band gap was Eg = 2.1 eV.",
    }
