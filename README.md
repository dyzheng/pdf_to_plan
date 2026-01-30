# pdf_to_plan

Automatically extract computational methods from scientific papers and generate implementation plans.

## Features

- **Download papers via DOI**: Automatically fetch open access PDFs using Unpaywall API
- **Parse PDFs with high accuracy**: Extract text and detect document structure using PyMuPDF
- **Extract computational methods using AI**: Identify methods, parameters, and equations using Claude Sonnet 4.5
- **Generate implementation plans**: Create step-by-step plans to reproduce computational work
- **Extract test targets**: Identify numerical results for validation
- **Export to multiple formats**: Markdown, JSON, and Python scripts

## Installation

### Prerequisites

- Python 3.11 or higher
- Poetry (for dependency management)

### Setup

1. Clone the repository:
```bash
git clone <repository-url>
cd pdf_to_plan
```

2. Install dependencies with Poetry:
```bash
poetry install
```

3. Set up environment variables:
```bash
cp .env.example .env
# Edit .env and add your API keys
```

Required environment variables:
- `ANTHROPIC_API_KEY`: Your Anthropic API key for Claude
- `UNPAYWALL_EMAIL`: Your email for Unpaywall API access

Optional environment variables:
- `DATA_DIR`: Directory for storing data (default: `./data`)
- `LOG_LEVEL`: Logging level (default: `INFO`)

4. Initialize the project:
```bash
poetry run pdf-to-plan init
```

## Quick Start

### Analyze a paper

```bash
poetry run pdf-to-plan analyze 10.5772/intechopen.72020
```

This will:
1. Resolve the DOI and fetch metadata
2. Download the PDF (if open access)
3. Parse the PDF and extract text
4. Identify computational methods sections
5. Generate an implementation plan using Claude
6. Extract numerical test targets
7. Save outputs in Markdown, JSON, and Python script formats

### View the generated plan

```bash
poetry run pdf-to-plan show 10.5772/intechopen.72020
```

### List all processed papers

```bash
poetry run pdf-to-plan list
```

### Export a plan

```bash
poetry run pdf-to-plan export 10.5772/intechopen.72020 --output plan.md --format md
```

## Commands

### `init`
Initialize project directories and database.

```bash
pdf-to-plan init
```

### `analyze`
Analyze a paper end-to-end (download, parse, generate plan).

```bash
pdf-to-plan analyze <doi> [--verbose] [--force-reparse]
```

Options:
- `--verbose, -v`: Enable verbose output
- `--force-reparse, -f`: Force re-parsing even if cached

### `download`
Download paper PDF only.

```bash
pdf-to-plan download <doi>
```

### `show`
Show implementation plan for a paper.

```bash
pdf-to-plan show <doi> [--format md|json|script]
```

### `list`
List all processed papers.

```bash
pdf-to-plan list [--format table|json]
```

### `export`
Export implementation plan to file.

```bash
pdf-to-plan export <doi> --output <path> [--format md|json|script]
```

### `clean`
Clean cache and/or PDFs.

```bash
pdf-to-plan clean [--cache] [--pdfs] [--all]
```

## Example Output

When analyzing a DFT paper (e.g., DOI 10.5772/intechopen.72020), the system generates:

### Markdown Plan (`plan.md`)
A human-readable implementation plan with:
- Summary of the paper
- Computational methods identified
- Implementation steps
- Dependencies required
- Test targets for validation

### JSON Data (`plan.json`)
Structured data containing:
- All extracted methods with parameters
- Implementation steps
- Test targets with expected values
- Metadata

### Python Script (`implementation.py`)
An executable template with:
- Import statements for relevant libraries
- Parameter configurations
- Implementation skeleton
- Validation function with test targets

## Architecture

```
pdf_to_plan/
├── acquisition/     # DOI resolution and PDF downloading
├── parsing/         # PDF parsing and text extraction
├── analysis/        # Section detection and method extraction
├── generation/      # LLM-based plan generation
├── storage/         # Database and file management
├── cli/             # Command-line interface
└── utils/           # Utilities (logging, retry logic)
```

## Supported Paper Types

The system is designed for computational science papers, particularly:
- **Density Functional Theory (DFT)** calculations
- **Molecular Dynamics (MD)** simulations
- **Machine Learning (ML)** models
- Other computational methods in physics, chemistry, and materials science

## Limitations

- Only works with **open access** papers (uses Unpaywall API)
- PDF parsing quality depends on document structure
- LLM extraction accuracy varies by paper clarity
- Requires valid Anthropic API key (paid service)

## Development

### Running tests

```bash
poetry run pytest
```

### Code formatting

```bash
poetry run ruff check src/
poetry run mypy src/
```

## Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

[Add license information]

## Citation

If you use this tool in your research, please cite:

```
[Add citation information]
```

## Support

For issues and questions:
- GitHub Issues: [repository-url]/issues
- Email: [contact-email]

## Acknowledgments

- Unpaywall API for open access paper discovery
- Anthropic Claude for LLM capabilities
- PyMuPDF for PDF parsing
