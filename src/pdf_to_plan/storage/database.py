"""Database operations for pdf_to_plan."""

import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from ..storage.models import (
    ImplementationPlan,
    Paper,
    ParsedContent,
    TestTarget,
)

logger = logging.getLogger(__name__)


class Database:
    """SQLite database for storing papers and plans."""

    def __init__(self, db_path: Path):
        """Initialize database.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        logger.info(f"Initialized database: {db_path}")

    def _init_db(self) -> None:
        """Initialize database schema."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Papers table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS papers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doi TEXT UNIQUE NOT NULL,
                title TEXT,
                authors TEXT,
                year INTEGER,
                journal TEXT,
                abstract TEXT,
                pdf_path TEXT,
                pdf_hash TEXT,
                download_date TIMESTAMP,
                metadata_json TEXT
            )
        """)

        # Parsed content table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS parsed_content (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                paper_id INTEGER NOT NULL,
                parser_used TEXT NOT NULL,
                full_text TEXT NOT NULL,
                sections_json TEXT,
                parse_date TIMESTAMP NOT NULL,
                quality_score REAL NOT NULL,
                FOREIGN KEY (paper_id) REFERENCES papers(id)
            )
        """)

        # Implementation plans table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS implementation_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                paper_id INTEGER NOT NULL,
                plan_json TEXT NOT NULL,
                plan_markdown TEXT,
                plan_script TEXT,
                llm_model TEXT,
                generation_date TIMESTAMP NOT NULL,
                FOREIGN KEY (paper_id) REFERENCES papers(id)
            )
        """)

        # Test targets table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS test_targets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                paper_id INTEGER NOT NULL,
                target_type TEXT NOT NULL,
                target_name TEXT NOT NULL,
                expected_value REAL NOT NULL,
                unit TEXT NOT NULL,
                tolerance REAL,
                source_section TEXT,
                confidence REAL NOT NULL,
                FOREIGN KEY (paper_id) REFERENCES papers(id)
            )
        """)

        # Create indexes
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_papers_doi ON papers(doi)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_parsed_content_paper_id ON parsed_content(paper_id)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_plans_paper_id ON implementation_plans(paper_id)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_test_targets_paper_id ON test_targets(paper_id)"
        )

        conn.commit()
        conn.close()

    def save_paper(self, paper: Paper) -> int:
        """Save paper to database.

        Args:
            paper: Paper object

        Returns:
            Paper ID

        Raises:
            ValueError: If save fails
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO papers (doi, title, authors, year, journal, abstract,
                                   pdf_path, pdf_hash, download_date, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(doi) DO UPDATE SET
                    title = excluded.title,
                    authors = excluded.authors,
                    year = excluded.year,
                    journal = excluded.journal,
                    abstract = excluded.abstract,
                    pdf_path = excluded.pdf_path,
                    pdf_hash = excluded.pdf_hash,
                    download_date = excluded.download_date,
                    metadata_json = excluded.metadata_json
                """,
                (
                    paper.doi,
                    paper.title,
                    json.dumps(paper.authors) if paper.authors else None,
                    paper.year,
                    paper.journal,
                    paper.abstract,
                    str(paper.pdf_path) if paper.pdf_path else None,
                    paper.pdf_hash,
                    paper.download_date.isoformat()
                    if paper.download_date
                    else None,
                    paper.model_dump_json(),
                ),
            )

            # Get paper ID
            cursor.execute("SELECT id FROM papers WHERE doi = ?", (paper.doi,))
            paper_id = cursor.fetchone()[0]

            conn.commit()
            logger.info(f"Saved paper: {paper.doi} (ID: {paper_id})")
            return paper_id

        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save paper: {e}")
            raise ValueError(f"Failed to save paper: {e}")
        finally:
            conn.close()

    def get_paper_by_doi(self, doi: str) -> Optional[Paper]:
        """Get paper by DOI.

        Args:
            doi: DOI identifier

        Returns:
            Paper object or None if not found
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            cursor.execute(
                "SELECT metadata_json FROM papers WHERE doi = ?", (doi,)
            )
            row = cursor.fetchone()

            if row:
                return Paper.model_validate_json(row[0])
            return None

        finally:
            conn.close()

    def save_parsed_content(
        self, paper_doi: str, content: ParsedContent
    ) -> int:
        """Save parsed content to database.

        Args:
            paper_doi: DOI of the paper
            content: ParsedContent object

        Returns:
            Content ID

        Raises:
            ValueError: If save fails
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            # Get paper ID
            cursor.execute("SELECT id FROM papers WHERE doi = ?", (paper_doi,))
            row = cursor.fetchone()
            if not row:
                raise ValueError(f"Paper not found: {paper_doi}")
            paper_id = row[0]

            cursor.execute(
                """
                INSERT INTO parsed_content (paper_id, parser_used, full_text,
                                           sections_json, parse_date, quality_score)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    paper_id,
                    content.parser_used,
                    content.full_text,
                    json.dumps(content.sections),
                    content.parse_date.isoformat(),
                    content.quality_score,
                ),
            )

            content_id = cursor.lastrowid
            conn.commit()
            logger.info(f"Saved parsed content (ID: {content_id})")
            return content_id

        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save parsed content: {e}")
            raise ValueError(f"Failed to save parsed content: {e}")
        finally:
            conn.close()

    def get_parsed_content(self, paper_doi: str) -> Optional[ParsedContent]:
        """Get parsed content for a paper.

        Args:
            paper_doi: DOI of the paper

        Returns:
            ParsedContent object or None if not found
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            cursor.execute(
                """
                SELECT pc.parser_used, pc.full_text, pc.sections_json,
                       pc.parse_date, pc.quality_score
                FROM parsed_content pc
                JOIN papers p ON pc.paper_id = p.id
                WHERE p.doi = ?
                ORDER BY pc.parse_date DESC
                LIMIT 1
                """,
                (paper_doi,),
            )
            row = cursor.fetchone()

            if row:
                return ParsedContent(
                    paper_doi=paper_doi,
                    parser_used=row[0],
                    full_text=row[1],
                    sections=json.loads(row[2]) if row[2] else {},
                    parse_date=datetime.fromisoformat(row[3]),
                    quality_score=row[4],
                )
            return None

        finally:
            conn.close()

    def save_implementation_plan(
        self, paper_doi: str, plan: ImplementationPlan
    ) -> int:
        """Save implementation plan to database.

        Args:
            paper_doi: DOI of the paper
            plan: ImplementationPlan object

        Returns:
            Plan ID

        Raises:
            ValueError: If save fails
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            # Get paper ID
            cursor.execute("SELECT id FROM papers WHERE doi = ?", (paper_doi,))
            row = cursor.fetchone()
            if not row:
                raise ValueError(f"Paper not found: {paper_doi}")
            paper_id = row[0]

            cursor.execute(
                """
                INSERT INTO implementation_plans (paper_id, plan_json, llm_model, generation_date)
                VALUES (?, ?, ?, ?)
                """,
                (
                    paper_id,
                    plan.model_dump_json(),
                    plan.llm_model,
                    plan.generation_date.isoformat(),
                ),
            )

            plan_id = cursor.lastrowid

            # Save test targets
            for target in plan.test_targets:
                cursor.execute(
                    """
                    INSERT INTO test_targets (paper_id, target_type, target_name,
                                             expected_value, unit, tolerance,
                                             source_section, confidence)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        paper_id,
                        target.target_type,
                        target.target_name,
                        target.expected_value,
                        target.unit,
                        target.tolerance,
                        target.source_section,
                        target.confidence,
                    ),
                )

            conn.commit()
            logger.info(f"Saved implementation plan (ID: {plan_id})")
            return plan_id

        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save implementation plan: {e}")
            raise ValueError(f"Failed to save implementation plan: {e}")
        finally:
            conn.close()

    def get_implementation_plan(
        self, paper_doi: str
    ) -> Optional[ImplementationPlan]:
        """Get implementation plan for a paper.

        Args:
            paper_doi: DOI of the paper

        Returns:
            ImplementationPlan object or None if not found
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            cursor.execute(
                """
                SELECT ip.plan_json
                FROM implementation_plans ip
                JOIN papers p ON ip.paper_id = p.id
                WHERE p.doi = ?
                ORDER BY ip.generation_date DESC
                LIMIT 1
                """,
                (paper_doi,),
            )
            row = cursor.fetchone()

            if row:
                return ImplementationPlan.model_validate_json(row[0])
            return None

        finally:
            conn.close()

    def list_papers(self) -> List[Paper]:
        """List all papers in database.

        Returns:
            List of Paper objects
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            cursor.execute("SELECT metadata_json FROM papers ORDER BY year DESC")
            rows = cursor.fetchall()
            return [Paper.model_validate_json(row[0]) for row in rows]

        finally:
            conn.close()
