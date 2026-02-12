# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

pdf_to_plan extracts computational methods from scientific papers and generates implementation plans. It targets computational science papers (DFT, MD, ML) and produces step-by-step reproduction guides.

## Commands

### Development
```bash
poetry install                    # Install dependencies
poetry run pdf-to-plan init       # Initialize project directories and database
```

### Testing
```bash
poetry run pytest                 # Run all tests with coverage
poetry run pytest tests/test_storage/test_database.py -v  # Run specific test file
poetry run pytest tests/test_storage/test_database.py::test_save_and_get_paper -v  # Run single test
```

### Code Quality
```bash
poetry run ruff check src/        # Lint
poetry run mypy src/              # Type check
```

### CLI Usage
```bash
poetry run pdf-to-plan analyze <doi>     # Full pipeline: download, parse, generate plan
poetry run pdf-to-plan show <doi>        # View generated plan
poetry run pdf-to-plan list              # List processed papers
poetry run pdf-to-plan export <doi> --output plan.json --format json
```

## Architecture

```
src/pdf_to_plan/
├── acquisition/     # DOI resolution (Unpaywall API) and PDF downloading
├── parsing/         # PDF text extraction via PyMuPDF, table/figure extraction
├── generation/      # Claude API client for plan generation (prompts.py has templates)
├── storage/         # SQLite database, file management, Pydantic data models
├── cli/             # Typer CLI commands and configuration
└── utils/           # Retry decorators, logging setup
```

### Data Flow
1. `DOIResolver` resolves DOI via Unpaywall → gets PDF URL
2. `PDFDownloader` fetches PDF with retry logic
3. `PyMuPDFParser` extracts text, detects sections (methods, results, etc.)
4. `TableExtractor` pulls tables and figure references
5. `LLMClient` sends to Claude, receives structured plan
6. `Database` persists papers, parsed content, plans to SQLite
7. `FileManager` exports to MD/JSON/Python in `data/plans/`

### Key Data Models (storage/models.py)
- `Paper` - metadata (DOI, title, authors)
- `ParsedContent` - extracted text and sections
- `ImplementationPlan` - generated plan with methods, steps, test targets
- `ResearchProtocol` - complete protocol with materials, parameters, results

## Configuration

Required environment variables (in `.env`):
- `ANTHROPIC_API_KEY` - Claude API key
- `UNPAYWALL_EMAIL` - Email for Unpaywall API

Optional:
- `DATA_DIR` - Data directory (default: `./data`)
- `ANTHROPIC_MODEL` - Model ID (default: `claude-sonnet-4-5-20250929`)

## Testing Notes

- Tests use `pytest-asyncio` with `asyncio_mode = "auto"`
- Fixtures in `tests/conftest.py` provide `temp_dir`, `sample_doi`, mock data
- Database tests have 86% coverage; CLI/LLM modules have 0% (integration-level)
- `TestTarget` model name causes pytest collection warnings (harmless)

## Code Style

- Line length: 100 (Ruff)
- Type hints required (MyPy strict mode)
- Async/await for all I/O operations
- Retry decorators (`utils/retry_utils.py`) for network calls
