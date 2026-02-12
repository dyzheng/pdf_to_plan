"""Domain-specific extraction prompts for research protocol extraction."""

COMPREHENSIVE_EXTRACTION_PROMPT = """You are analyzing a scientific paper about computational methods.

Paper Title: {paper_title}

Methods Section:
{methods_text}

Results Section:
{results_text}

Tables Extracted:
{tables_text}

Figure References:
{figures_text}

Extract the following information and create comprehensive research protocols:

1. **Materials Subject to Calculation**
   - Specific compounds, structures, systems studied
   - Chemical formulas and structure types (bulk, surface, 2D, etc.)
   - Lattice parameters if provided
   - Any special configurations or defects

2. **Modeling Methodologies**
   - DFT, MD, ML approaches with full details
   - Exchange-correlation functionals (PBE, HSE, SCAN, etc.)
   - Basis sets or pseudopotentials used
   - Method-specific parameters and settings

3. **Key Considerations**
   - Convergence criteria and tests performed
   - Approximations made (e.g., frozen core, PAW)
   - Known limitations acknowledged
   - Validation approaches used

4. **Software Employed**
   - Package names with versions if mentioned
   - Specific modules or features used
   - Any custom scripts or tools

5. **Key Parameters Configured**
   - Energy cutoffs (plane-wave, etc.)
   - K-point meshes and sampling schemes
   - Convergence thresholds
   - Smearing parameters
   - SCF settings

6. **Critical Result Data**
   - Numerical values with units and uncertainties
   - Comparison with experimental or literature values
   - Statistical measures if applicable

7. **Qualitative Analysis**
   - Key interpretations and conclusions
   - Comparisons between methods or materials
   - Significance of findings

8. **Implementation Steps**
   - Step-by-step procedure to reproduce calculations
   - Order of operations
   - Dependencies between steps

Identify if this paper contains MULTIPLE distinct research protocols (e.g., different materials studied with different methods, or comparison of multiple computational approaches).

Provide comprehensive extraction that a computational scientist could use to reproduce the work.
"""

VERIFICATION_PROMPT = """Verify the extracted protocol against the original text.

Extracted Protocol:
{protocol_json}

Original Text:
{original_text}

Provide a verification report with:

1. **Accuracy Score** (0-100): How accurately does the extraction match the source?

2. **Verified Items**: List items that are correctly extracted with source references

3. **Corrections Needed**: List any items that need correction with:
   - Field name
   - Extracted value
   - Correct value from source
   - Source quote

4. **Missing Information**: List important information from the source that was not extracted

5. **Confidence Assessment**: For each major section, rate confidence (high/medium/low)

Return a structured verification report.
"""

MULTI_PROTOCOL_DETECTION_PROMPT = """Analyze this paper to determine if it contains multiple distinct research protocols.

Paper Title: {paper_title}

Methods Section:
{methods_text}

A paper may have multiple protocols if it:
- Studies multiple materials with different computational methods
- Compares different computational approaches (e.g., DFT vs ML)
- Has distinct workflows for calculating different properties
- Uses different software packages for different calculations
- Applies different levels of theory to the same system

For each distinct protocol identified, provide:
1. Protocol name/identifier
2. Brief description
3. Materials involved
4. Methods used
5. Key distinguishing features

If only one protocol exists, indicate that clearly.
"""

MATERIAL_EXTRACTION_PROMPT = """Extract all materials studied in this computational paper.

Text:
{text}

For each material, extract:
1. **Name**: Common name or identifier
2. **Type**: compound, structure, system, molecule, etc.
3. **Chemical Formula**: If provided (e.g., TiO2, Fe3O4)
4. **Structure Type**: bulk, surface, 2D, nanoparticle, interface, etc.
5. **Lattice Parameters**: a, b, c, alpha, beta, gamma if mentioned
6. **Space Group**: If mentioned
7. **Special Features**: Defects, dopants, strain, etc.
8. **Source Text**: Quote from paper describing this material

Be thorough - include all materials mentioned, even if only briefly.
"""

SOFTWARE_EXTRACTION_PROMPT = """Extract all software packages and tools mentioned in this computational paper.

Text:
{text}

For each software package, extract:
1. **Name**: Package name (VASP, Quantum ESPRESSO, LAMMPS, etc.)
2. **Version**: If mentioned
3. **Modules**: Specific modules or features used
4. **Purpose**: What it was used for in this study
5. **Settings**: Any package-specific settings mentioned

Also identify:
- Visualization tools (VESTA, VMD, etc.)
- Analysis scripts or libraries
- Data processing tools
"""

PARAMETER_EXTRACTION_PROMPT = """Extract all computational parameters from this methods section.

Text:
{text}

Extract parameters in these categories:

**Convergence Parameters**:
- Energy cutoff (plane-wave, basis set)
- K-point mesh and sampling
- SCF convergence threshold
- Force convergence threshold
- Stress convergence threshold

**Functional/Method Parameters**:
- Exchange-correlation functional
- Hubbard U values
- Dispersion correction settings
- Spin polarization settings

**Sampling Parameters**:
- Temperature
- Pressure
- Time step (for MD)
- Ensemble type

**System Parameters**:
- Supercell size
- Vacuum spacing
- Slab thickness

For each parameter provide:
- Name
- Value
- Unit
- Category
- Source quote from text
"""

RESULTS_EXTRACTION_PROMPT = """Extract all numerical and qualitative results from this paper.

Text:
{text}

**Numerical Results**:
For each numerical result, extract:
- Property name (band gap, lattice parameter, formation energy, etc.)
- Property type category
- Value
- Unit
- Uncertainty/error if provided
- Conditions (temperature, pressure, etc.)
- Comparison value (experimental or literature)
- Confidence (how clearly stated: high/medium/low)
- Source quote

**Qualitative Results**:
For each qualitative finding, extract:
- Finding statement
- Interpretation
- Significance
- Source quote

Focus on results that could be used to validate a reproduction of this work.
"""

BRIEF_EXTRACTION_PROMPT = """You are analyzing a scientific paper to extract a MINIMAL, FOCUSED implementation plan for a single target material.

Paper Title: {paper_title}

Methods Section:
{methods_text}

Results Section:
{results_text}

{target_material_instruction}

Create a BRIEF, CONCISE plan focused on ONE material:

1. **Target Material** (ONE only) - name, formula, structure type, brief description
2. **Primary Method** (ONE only) - main computational method, software, core parameters
3. **Key Parameters** (max 10) - only critical parameters for reproduction
4. **Key Results** (max 5) - numerical values for validation
5. **Implementation Steps** (5-7 max) - essential actionable steps only
6. **Dependencies** (max 5) - essential software/tools only
7. **Brief Summary** (2-3 sentences)

Be CONCISE. This is a quick-reference guide, not a comprehensive protocol.
"""

TARGET_MATERIAL_AUTO = """Identify the PRIMARY material - the main focus with most detailed parameters and results."""

TARGET_MATERIAL_SPECIFIED = """Focus ONLY on this material: {material_name}"""
