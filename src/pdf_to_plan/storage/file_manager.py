"""File manager for organizing PDFs and outputs."""

import csv
import hashlib
import json
import logging
from pathlib import Path
from typing import Optional

from ..storage.models import BriefPlan, ImplementationPlan

logger = logging.getLogger(__name__)


class FileManager:
    """Manage file storage for PDFs, cache, and outputs."""

    def __init__(self, data_dir: Path):
        """Initialize file manager.

        Args:
            data_dir: Root data directory
        """
        self.data_dir = data_dir
        self.pdfs_dir = data_dir / "pdfs"
        self.cache_dir = data_dir / "cache"
        self.plans_dir = data_dir / "plans"

        # Create directories
        self.pdfs_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.plans_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"Initialized file manager: {data_dir}")

    def get_pdf_path(self, doi: str) -> Path:
        """Get path for storing PDF.

        Args:
            doi: DOI identifier

        Returns:
            Path to PDF file
        """
        doi_hash = self._hash_doi(doi)
        return self.pdfs_dir / f"{doi_hash}.pdf"

    def get_cache_dir(self, doi: str) -> Path:
        """Get cache directory for a paper.

        Args:
            doi: DOI identifier

        Returns:
            Path to cache directory
        """
        doi_hash = self._hash_doi(doi)
        cache_dir = self.cache_dir / doi_hash
        cache_dir.mkdir(parents=True, exist_ok=True)
        return cache_dir

    def get_plan_dir(self, doi: str) -> Path:
        """Get plan directory for a paper.

        Args:
            doi: DOI identifier

        Returns:
            Path to plan directory
        """
        doi_hash = self._hash_doi(doi)
        plan_dir = self.plans_dir / doi_hash
        plan_dir.mkdir(parents=True, exist_ok=True)
        return plan_dir

    def save_plan_markdown(self, doi: str, plan: ImplementationPlan) -> Path:
        """Save plan as Markdown file.

        Args:
            doi: DOI identifier
            plan: ImplementationPlan object

        Returns:
            Path to saved file
        """
        plan_dir = self.get_plan_dir(doi)
        output_path = plan_dir / "plan.md"

        markdown = self._generate_markdown(plan)
        output_path.write_text(markdown)

        logger.info(f"Saved plan markdown: {output_path}")
        return output_path

    def save_plan_json(self, doi: str, plan: ImplementationPlan) -> Path:
        """Save plan as JSON file.

        Args:
            doi: DOI identifier
            plan: ImplementationPlan object

        Returns:
            Path to saved file
        """
        plan_dir = self.get_plan_dir(doi)
        output_path = plan_dir / "plan.json"

        output_path.write_text(plan.model_dump_json(indent=2))

        logger.info(f"Saved plan JSON: {output_path}")
        return output_path

    def save_plan_script(self, doi: str, plan: ImplementationPlan) -> Path:
        """Save plan as Python script.

        Args:
            doi: DOI identifier
            plan: ImplementationPlan object

        Returns:
            Path to saved file
        """
        plan_dir = self.get_plan_dir(doi)
        output_path = plan_dir / "implementation.py"

        script = self._generate_script(plan)
        output_path.write_text(script)

        logger.info(f"Saved plan script: {output_path}")
        return output_path

    def _hash_doi(self, doi: str) -> str:
        """Generate hash from DOI for file naming.

        Args:
            doi: DOI identifier

        Returns:
            Hash string
        """
        # Use first 16 chars of SHA256 hash
        return hashlib.sha256(doi.encode()).hexdigest()[:16]

    def _generate_markdown(self, plan: ImplementationPlan) -> str:
        """Generate Markdown representation of plan.

        Args:
            plan: ImplementationPlan object

        Returns:
            Markdown string
        """
        md = f"""# Implementation Plan

**Paper DOI**: {plan.paper_doi}
**Generated**: {plan.generation_date.strftime('%Y-%m-%d %H:%M:%S')}
**Model**: {plan.llm_model or 'Unknown'}
**Complexity**: {plan.estimated_complexity}
"""

        # Add verification status if available
        if plan.verification_status:
            status_icon = "✓" if plan.verification_status == "verified" else "⚠"
            accuracy = plan.verification_details.get("accuracy_score", "N/A") if plan.verification_details else "N/A"
            md += f"**Verification**: {status_icon} {plan.verification_status} (accuracy: {accuracy}%)\n"

        md += f"""
## Summary

{plan.summary}

"""

        # Add Research Protocols section if available
        if plan.protocols:
            md += "## Research Protocols\n\n"
            for i, protocol in enumerate(plan.protocols, 1):
                md += f"### Protocol {i}: {protocol.protocol_name}\n\n"
                md += f"{protocol.description}\n\n"

                # Materials
                if protocol.materials:
                    md += "#### Materials\n\n"
                    md += "| Name | Type | Formula | Structure |\n"
                    md += "|------|------|---------|----------|\n"
                    for mat in protocol.materials:
                        formula = mat.chemical_formula or "N/A"
                        struct = mat.structure_type or "N/A"
                        md += f"| {mat.name} | {mat.material_type} | {formula} | {struct} |\n"
                    md += "\n"

                # Software packages
                if protocol.software_packages:
                    md += "#### Software Packages\n\n"
                    for sw in protocol.software_packages:
                        version = f" v{sw.version}" if sw.version else ""
                        md += f"- **{sw.name}**{version}\n"
                        if sw.modules:
                            md += f"  - Modules: {', '.join(sw.modules)}\n"
                    md += "\n"

                # Key parameters
                if protocol.key_parameters:
                    md += "#### Key Parameters\n\n"
                    md += "| Parameter | Value | Unit | Category |\n"
                    md += "|-----------|-------|------|----------|\n"
                    for param in protocol.key_parameters:
                        unit = param.unit or "N/A"
                        md += f"| {param.name} | {param.value} | {unit} | {param.category} |\n"
                    md += "\n"

                # Key considerations
                if protocol.considerations:
                    md += "#### Key Considerations\n\n"
                    for cons in protocol.considerations:
                        md += f"- **{cons.consideration_type}**: {cons.description}\n"
                        if cons.impact:
                            md += f"  - Impact: {cons.impact}\n"
                    md += "\n"

                # Numerical results
                if protocol.numerical_results:
                    md += "#### Numerical Results\n\n"
                    md += "| Property | Value | Unit | Uncertainty | Confidence |\n"
                    md += "|----------|-------|------|-------------|------------|\n"
                    for result in protocol.numerical_results:
                        unc = f"±{result.uncertainty}" if result.uncertainty else "N/A"
                        md += f"| {result.property_name} | {result.value} | {result.unit} | {unc} | {result.confidence:.2f} |\n"
                    md += "\n"

                # Qualitative results
                if protocol.qualitative_results:
                    md += "#### Qualitative Findings\n\n"
                    for qual in protocol.qualitative_results:
                        md += f"- **Finding**: {qual.finding}\n"
                        md += f"  - Interpretation: {qual.interpretation}\n"
                        md += f"  - Significance: {qual.significance}\n"
                    md += "\n"

        md += "## Computational Methods\n\n"

        for i, method in enumerate(plan.methods, 1):
            md += f"""### {i}. {method.name}

**Type**: {method.method_type}
**Software**: {method.software or 'Not specified'}

**Description**:
{method.description}

**Parameters**:
"""
            for key, value in method.parameters.items():
                md += f"- **{key}**: {value}\n"

            if method.equations:
                md += "\n**Equations**:\n"
                for eq in method.equations:
                    md += f"- {eq}\n"

            md += "\n"

        md += """## Implementation Steps

"""
        for i, step in enumerate(plan.implementation_steps, 1):
            md += f"{i}. {step}\n"

        if plan.dependencies:
            md += """\n## Dependencies

"""
            for dep in plan.dependencies:
                md += f"- {dep}\n"

        if plan.test_targets:
            md += """\n## Test Targets

These numerical results can be used to validate the implementation:

| Property | Type | Expected Value | Unit | Tolerance | Confidence |
|----------|------|----------------|------|-----------|------------|
"""
            for target in plan.test_targets:
                tolerance = f"{target.tolerance}" if target.tolerance else "N/A"
                md += f"| {target.target_name} | {target.target_type} | {target.expected_value} | {target.unit} | {tolerance} | {target.confidence:.2f} |\n"

        # Add extracted tables section
        if plan.all_tables:
            md += """\n## Extracted Tables

"""
            for table in plan.all_tables:
                md += f"### {table.table_id} (Page {table.page_number})\n\n"
                if table.caption:
                    md += f"*{table.caption}*\n\n"
                md += table.markdown + "\n\n"

        md += """\n---

*Generated by pdf_to_plan*
"""

        return md

    def _generate_script(self, plan: ImplementationPlan) -> str:
        """Generate Python script template from plan.

        Args:
            plan: ImplementationPlan object

        Returns:
            Python script string
        """
        script = f'''"""
Implementation script for: {plan.paper_doi}

Generated: {plan.generation_date.strftime('%Y-%m-%d %H:%M:%S')}
Model: {plan.llm_model or 'Unknown'}

Summary:
{plan.summary}
"""

# Dependencies
# {chr(10).join(f"# - {dep}" for dep in plan.dependencies)}

'''

        # Add imports based on method types
        has_dft = any("DFT" in m.method_type.upper() for m in plan.methods)
        has_md = any("MD" in m.method_type.upper() for m in plan.methods)

        if has_dft:
            script += """# DFT calculation imports
# from ase import Atoms
# from ase.calculators.vasp import Vasp
# or
# from ase.calculators.espresso import Espresso

"""

        if has_md:
            script += """# MD simulation imports
# from ase.md.langevin import Langevin
# from ase import units

"""

        script += """
def main():
    \"\"\"Main implementation function.\"\"\"

    # Implementation steps:
"""

        for i, step in enumerate(plan.implementation_steps, 1):
            script += f"    # {i}. {step}\n"

        script += "\n"

        # Add method-specific code templates
        for method in plan.methods:
            script += f"""
    # {method.name} ({method.method_type})
    # Software: {method.software or 'Not specified'}
    # {method.description}
"""

            if method.parameters:
                script += "    # Parameters:\n"
                for key, value in method.parameters.items():
                    script += f"    # - {key}: {value}\n"

        # Add test targets
        if plan.test_targets:
            script += """

def validate_results():
    \"\"\"Validate results against test targets.\"\"\"
    test_targets = {
"""
            for target in plan.test_targets:
                script += f"""        '{target.target_name}': {{
            'expected': {target.expected_value},
            'unit': '{target.unit}',
            'tolerance': {target.tolerance or 'None'},
            'confidence': {target.confidence}
        }},
"""
            script += """    }

    # TODO: Implement validation logic
    # Compare calculated values with test_targets
    pass
"""

        script += """

if __name__ == '__main__':
    main()
"""

        return script

    def clean_cache(self, doi: Optional[str] = None) -> None:
        """Clean cache directory.

        Args:
            doi: Optional DOI to clean specific cache, or None for all
        """
        if doi:
            cache_dir = self.get_cache_dir(doi)
            if cache_dir.exists():
                for file in cache_dir.iterdir():
                    file.unlink()
                cache_dir.rmdir()
                logger.info(f"Cleaned cache for: {doi}")
        else:
            for cache_dir in self.cache_dir.iterdir():
                if cache_dir.is_dir():
                    for file in cache_dir.iterdir():
                        file.unlink()
                    cache_dir.rmdir()
            logger.info("Cleaned all cache")

    def save_tables_csv(self, doi: str, plan: ImplementationPlan) -> Path:
        """Save extracted tables as CSV files.

        Args:
            doi: DOI identifier
            plan: ImplementationPlan object

        Returns:
            Path to tables directory
        """
        plan_dir = self.get_plan_dir(doi)
        tables_dir = plan_dir / "tables"
        tables_dir.mkdir(parents=True, exist_ok=True)

        for table in plan.all_tables:
            csv_path = tables_dir / f"{table.table_id}.csv"
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(table.headers)
                writer.writerows(table.rows)

            logger.info(f"Saved table CSV: {csv_path}")

        return tables_dir

    def save_verification_report(self, doi: str, plan: ImplementationPlan) -> Path:
        """Save verification report as JSON.

        Args:
            doi: DOI identifier
            plan: ImplementationPlan object

        Returns:
            Path to verification file
        """
        plan_dir = self.get_plan_dir(doi)
        output_path = plan_dir / "verification.json"

        verification_data = {
            "status": plan.verification_status,
            "details": plan.verification_details,
        }

        output_path.write_text(json.dumps(verification_data, indent=2))

        logger.info(f"Saved verification report: {output_path}")
        return output_path

    def generate_brief_plan_markdown(self, plan: BriefPlan) -> str:
        """Generate minimal markdown for brief plan.

        Args:
            plan: BriefPlan object

        Returns:
            Markdown string
        """
        md = f"""# Brief Implementation Plan

**DOI**: {plan.paper_doi} | **Complexity**: {plan.estimated_complexity}
**Generated**: {plan.generation_date.strftime('%Y-%m-%d %H:%M:%S')}
"""
        if plan.llm_model:
            md += f"**Model**: {plan.llm_model}\n"

        md += f"""
## Summary

{plan.brief_summary}

## Target Material

| Property | Value |
|----------|-------|
| Name | {plan.target_material.name} |
| Formula | {plan.target_material.chemical_formula or 'N/A'} |
| Structure | {plan.target_material.structure_type or 'N/A'} |
| Type | {plan.target_material.material_type} |

{plan.target_material.description}

## Method

**{plan.primary_method.name}** ({plan.primary_method.method_type})
"""
        if plan.primary_method.software:
            md += f"- Software: {plan.primary_method.software}\n"

        md += f"\n{plan.primary_method.description}\n"

        if plan.key_parameters:
            md += """
## Key Parameters

| Parameter | Value | Unit | Category |
|-----------|-------|------|----------|
"""
            for param in plan.key_parameters:
                unit = param.unit or "-"
                md += f"| {param.name} | {param.value} | {unit} | {param.category} |\n"

        if plan.key_results:
            md += """
## Expected Results

| Property | Value | Unit | Confidence |
|----------|-------|------|------------|
"""
            for result in plan.key_results:
                md += f"| {result.property_name} | {result.value} | {result.unit} | {result.confidence:.2f} |\n"

        md += """
## Steps

"""
        for i, step in enumerate(plan.implementation_steps, 1):
            md += f"{i}. {step}\n"

        if plan.dependencies:
            md += """
## Dependencies

"""
            for dep in plan.dependencies:
                md += f"- {dep}\n"

        md += """
---

*Generated by pdf_to_plan (brief-plan)*
"""

        return md

    def save_brief_plan_markdown(self, doi: str, plan: BriefPlan) -> Path:
        """Save brief plan as Markdown file.

        Args:
            doi: DOI identifier
            plan: BriefPlan object

        Returns:
            Path to saved file
        """
        plan_dir = self.get_plan_dir(doi)
        output_path = plan_dir / "brief_plan.md"

        markdown = self.generate_brief_plan_markdown(plan)
        output_path.write_text(markdown)

        logger.info(f"Saved brief plan markdown: {output_path}")
        return output_path
