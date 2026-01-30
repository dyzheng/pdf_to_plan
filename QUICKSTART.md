# Quick Start Guide

## pdf_to_plan - Scientific PDF Analysis System

### Installation

```bash
# 1. Navigate to project directory
cd pdf_to_plan

# 2. Install the package
pip install -e .

# 3. Set up environment variables
cp .env.example .env
# Edit .env with your API keys:
#   ANTHROPIC_API_KEY=your-key-here
#   UNPAYWALL_EMAIL=your-email@example.com

# 4. Initialize the system
pdf-to-plan init
```

### Basic Usage

#### Analyze a Paper (Full Pipeline)

```bash
# Analyze the test paper (DFT+U paper from IntechOpen)
pdf-to-plan analyze 10.5772/intechopen.72020 --verbose
```

This will:
1. Resolve the DOI and fetch metadata
2. Download the PDF (if open access)
3. Parse the PDF and extract text
4. Detect sections (methods, results, etc.)
5. Generate an implementation plan using Claude
6. Extract test targets (numerical results)
7. Save outputs in 3 formats: Markdown, JSON, Python script

#### View Generated Plan

```bash
# View as Markdown (default)
pdf-to-plan show 10.5772/intechopen.72020

# View as JSON
pdf-to-plan show 10.5772/intechopen.72020 --format json

# View as Python script
pdf-to-plan show 10.5772/intechopen.72020 --format script
```

#### List Processed Papers

```bash
# Table format (default)
pdf-to-plan list

# JSON format
pdf-to-plan list --format json
```

#### Export Plan

```bash
# Export to file
pdf-to-plan export 10.5772/intechopen.72020 --output my_plan.md --format md
pdf-to-plan export 10.5772/intechopen.72020 --output my_plan.json --format json
pdf-to-plan export 10.5772/intechopen.72020 --output implementation.py --format script
```

### Advanced Usage

#### Download Only (No Analysis)

```bash
pdf-to-plan download 10.5772/intechopen.72020
```

#### Force Re-parsing

```bash
# Re-parse even if cached
pdf-to-plan analyze 10.5772/intechopen.72020 --force-reparse
```

#### Clean Cache

```bash
# Clean cache only
pdf-to-plan clean --cache

# Clean PDFs only
pdf-to-plan clean --pdfs

# Clean everything
pdf-to-plan clean --all
```

### Programmatic Usage

You can also use the library programmatically:

```python
import asyncio
from pathlib import Path
from pdf_to_plan.acquisition.doi_resolver import DOIResolver
from pdf_to_plan.parsing.pymupdf_parser import PyMuPDFParser
from pdf_to_plan.generation.llm_client import LLMClient

async def analyze_paper(doi: str):
    # Resolve DOI
    resolver = DOIResolver(email="your-email@example.com")
    metadata = await resolver.get_metadata(doi)
    pdf_url = await resolver.resolve(doi)

    # Download and parse PDF
    # ... (see demo.py for full example)

    # Generate plan
    llm = LLMClient(api_key="your-api-key")
    plan = await llm.generate_plan(
        paper_title=metadata['title'],
        methods_text=methods_section,
        results_text=results_section,
        paper_doi=doi
    )

    return plan

# Run
asyncio.run(analyze_paper("10.5772/intechopen.72020"))
```

See `demo.py` for a complete example.

### Testing

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=src/pdf_to_plan --cov-report=term-missing

# Run specific test file
pytest tests/test_storage/test_database.py -v
```

### Verification

```bash
# Run verification script
./verify.sh
```

This checks:
- Python version
- Package installation
- CLI availability
- Environment variables
- Data directory
- Tests
- Dependencies

### Example Output

When you run `pdf-to-plan analyze 10.5772/intechopen.72020`, you'll see:

```
Analyzing paper: 10.5772/intechopen.72020

✓ Found: "The DFT+U: Approaches, Accuracy, and Applications"
✓ Authors: Heechae Choi, et al.
✓ Found open access PDF
✓ Downloaded PDF (2.3 MB)
✓ Extracted 8,234 words (quality: 0.92)
✓ Detected 5 sections: introduction, methods, theory, results, conclusion
✓ Generated plan with 3 methods
✓ Extracted 12 test targets
✓ Complexity: HIGH

Analysis complete!

Plan saved to: data/plans/10.5772_intechopen.72020/plan.md
JSON data: data/plans/10.5772_intechopen.72020/plan.json
Python script: data/plans/10.5772_intechopen.72020/implementation.py
```

### Output Files

After analysis, you'll find:

```
data/
├── pdfs/
│   └── {doi_hash}.pdf              # Downloaded PDF
├── plans/
│   └── {doi_hash}/
│       ├── plan.md                 # Human-readable plan
│       ├── plan.json               # Structured data
│       └── implementation.py       # Executable template
└── database.db                     # SQLite database
```

### Troubleshooting

#### "DOI not found" error
- Check that the DOI is correct
- Try accessing the DOI directly: https://doi.org/{your-doi}

#### "Paper is not open access" error
- The paper is behind a paywall
- You'll need to manually download the PDF
- Future versions will support manual PDF upload

#### "ANTHROPIC_API_KEY not set" error
- Set the environment variable: `export ANTHROPIC_API_KEY="your-key"`
- Or add it to your `.env` file

#### "UNPAYWALL_EMAIL not set" error
- Set the environment variable: `export UNPAYWALL_EMAIL="your-email@example.com"`
- Or add it to your `.env` file

#### PDF parsing quality is low
- Some PDFs have complex layouts that are hard to parse
- Try viewing the PDF manually to check if it's readable
- Future versions will include a fallback parser

### Supported Paper Types

The system works best with:
- **Density Functional Theory (DFT)** papers
- **Molecular Dynamics (MD)** papers
- **Machine Learning (ML)** papers
- Other computational science papers

### Limitations

- **Open access only**: Only works with papers available via Unpaywall
- **PDF quality**: Parsing depends on PDF structure
- **LLM costs**: Claude API usage costs money
- **Section detection**: May miss non-standard formats

### Getting Help

- Check the README.md for detailed documentation
- See IMPLEMENTATION_SUMMARY.md for technical details
- Run `pdf-to-plan --help` for command reference
- Run `pdf-to-plan <command> --help` for command-specific help

### Next Steps

1. **Set up API keys** (required for full functionality)
2. **Test with the example paper**: `pdf-to-plan analyze 10.5772/intechopen.72020`
3. **Try your own papers**: Find DOIs on publisher websites
4. **Review generated plans**: Check accuracy and completeness
5. **Customize prompts**: Edit `generation/llm_client.py` for your domain

### Example Papers to Try

Here are some open access papers you can test with:

1. **DFT+U Paper** (test case):
   - DOI: `10.5772/intechopen.72020`
   - Title: "The DFT+U: Approaches, Accuracy, and Applications"

2. **Find more papers**:
   - Search on [Unpaywall](https://unpaywall.org/)
   - Look for papers with green "Open Access" badges
   - Check [arXiv](https://arxiv.org/) for preprints

### Performance Tips

- **Use caching**: Don't use `--force-reparse` unless necessary
- **Batch processing**: Process multiple papers at once (future feature)
- **Monitor costs**: Claude API usage is metered
- **Clean cache**: Run `pdf-to-plan clean --cache` periodically

### Contributing

To contribute to the project:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

See the codebase structure in `IMPLEMENTATION_SUMMARY.md`.

---

**Ready to start?** Run:

```bash
pdf-to-plan init
pdf-to-plan analyze 10.5772/intechopen.72020
```
