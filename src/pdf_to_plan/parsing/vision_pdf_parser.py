"""Vision-based PDF parser using Claude's multimodal capabilities."""

import base64
import logging
from io import BytesIO
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from anthropic import Anthropic
from pdf2image import convert_from_path
from PIL import Image

from ..storage.models import ExtractedTable, FigureReference

logger = logging.getLogger(__name__)


class VisionPDFParser:
    """PDF parser using Claude's vision capabilities."""

    def __init__(
        self,
        api_key: str,
        model: str = "claude-sonnet-4-5-20250929",
        max_tokens: int = 4000,
        dpi: int = 150,
    ):
        """Initialize vision-based PDF parser.

        Args:
            api_key: Anthropic API key
            model: Model identifier
            max_tokens: Maximum tokens in response
            dpi: DPI for PDF to image conversion
        """
        self.client = Anthropic(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens
        self.dpi = dpi
        logger.info(f"Initialized VisionPDFParser with model: {model}")

    async def parse(self, pdf_path: Path) -> Tuple[str, Dict[str, str], float]:
        """Parse PDF using vision analysis.

        Args:
            pdf_path: Path to PDF file

        Returns:
            Tuple of (full_text, sections_dict, quality_score)

        Raises:
            ValueError: If PDF cannot be parsed
        """
        logger.info(f"Vision parsing PDF: {pdf_path}")

        try:
            # Convert PDF to images
            images = convert_from_path(str(pdf_path), dpi=self.dpi)
            logger.info(f"Converted PDF to {len(images)} images")

            # Analyze pages in batches
            all_content = []
            sections = {}

            # Process first few pages for structure detection
            structure_result = await self._analyze_structure(images[:min(5, len(images))])
            sections.update(structure_result.get("sections", {}))

            # Process all pages for content
            batch_size = 3
            for i in range(0, len(images), batch_size):
                batch = images[i:i + batch_size]
                content = await self._analyze_pages(batch, i + 1)
                all_content.append(content)

            full_text = "\n\n".join(all_content)

            # Calculate quality score
            quality_score = self._calculate_quality_score(full_text, len(images))

            logger.info(
                f"Vision extraction complete: {len(full_text)} chars, "
                f"{len(sections)} sections (quality: {quality_score:.2f})"
            )

            return full_text, sections, quality_score

        except Exception as e:
            logger.error(f"Failed to parse PDF with vision: {e}")
            raise ValueError(f"Vision PDF parsing failed: {e}")

    async def _analyze_structure(self, images: List[Image.Image]) -> Dict:
        """Analyze PDF structure from first few pages.

        Args:
            images: List of PIL images

        Returns:
            Dictionary with detected sections
        """
        logger.info("Analyzing document structure")

        # Convert images to base64
        image_contents = []
        for img in images:
            image_contents.append(self._image_to_base64(img))

        # Build message with images
        content = [
            {
                "type": "text",
                "text": """分析这篇科学论文的结构。识别以下章节：
- Abstract（摘要）
- Introduction（引言）
- Methods/Methodology（方法）
- Results（结果）
- Theory/Theoretical Background（理论）
- Conclusion（结论）

对于每个章节，提取其完整内容。特别注意：
1. 识别章节标题（可能是数字编号或纯文本）
2. 提取章节的完整文本内容
3. 识别数学公式和方程
4. 识别表格和图表引用

以JSON格式返回：
{
  "sections": {
    "abstract": "内容...",
    "methods": "内容...",
    ...
  }
}"""
            }
        ]

        for img_b64 in image_contents:
            content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/png",
                    "data": img_b64,
                }
            })

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                messages=[{"role": "user", "content": content}],
            )

            # Extract text response
            result_text = ""
            for block in response.content:
                if hasattr(block, "text"):
                    result_text += block.text

            # Parse JSON response
            import json
            result = json.loads(result_text)
            return result

        except Exception as e:
            logger.warning(f"Structure analysis failed: {e}")
            return {"sections": {}}

    async def _analyze_pages(
        self, images: List[Image.Image], start_page: int
    ) -> str:
        """Analyze a batch of pages for content extraction.

        Args:
            images: List of PIL images
            start_page: Starting page number

        Returns:
            Extracted text content
        """
        logger.info(f"Analyzing pages {start_page}-{start_page + len(images) - 1}")

        # Convert images to base64
        image_contents = []
        for img in images:
            image_contents.append(self._image_to_base64(img))

        # Build message
        content = [
            {
                "type": "text",
                "text": f"""提取这些页面（第{start_page}页开始）的所有文本内容。

要求：
1. 保持原文的段落结构
2. 准确识别数学公式和方程（使用LaTeX格式）
3. 识别表格内容并保持结构
4. 标注图表引用（如"Figure 1", "Table 2"）
5. 特别注意Methods和Results章节的数值参数

直接返回提取的文本，不需要额外说明。"""
            }
        ]

        for img_b64 in image_contents:
            content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/png",
                    "data": img_b64,
                }
            })

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                messages=[{"role": "user", "content": content}],
            )

            # Extract text
            result_text = ""
            for block in response.content:
                if hasattr(block, "text"):
                    result_text += block.text

            return result_text

        except Exception as e:
            logger.error(f"Page analysis failed: {e}")
            return ""

    async def extract_tables_with_vision(
        self, pdf_path: Path
    ) -> List[ExtractedTable]:
        """Extract tables using vision analysis.

        Args:
            pdf_path: Path to PDF file

        Returns:
            List of ExtractedTable objects
        """
        logger.info(f"Extracting tables with vision: {pdf_path}")

        try:
            images = convert_from_path(str(pdf_path), dpi=self.dpi)
            tables = []

            for page_num, img in enumerate(images):
                page_tables = await self._extract_tables_from_page(img, page_num + 1)
                tables.extend(page_tables)

            logger.info(f"Extracted {len(tables)} tables with vision")
            return tables

        except Exception as e:
            logger.error(f"Vision table extraction failed: {e}")
            return []

    async def _extract_tables_from_page(
        self, image: Image.Image, page_num: int
    ) -> List[ExtractedTable]:
        """Extract tables from a single page image.

        Args:
            image: PIL image of the page
            page_num: Page number

        Returns:
            List of ExtractedTable objects
        """
        img_b64 = self._image_to_base64(image)

        content = [
            {
                "type": "text",
                "text": """识别这一页中的所有表格。对于每个表格：
1. 提取表格标题/说明
2. 识别列标题
3. 提取所有行数据
4. 判断表格类型（results/parameters/comparison/properties）

以JSON格式返回：
{
  "tables": [
    {
      "caption": "表格标题",
      "headers": ["列1", "列2", ...],
      "rows": [["值1", "值2", ...], ...],
      "table_type": "results"
    }
  ]
}

如果没有表格，返回空数组。"""
            },
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/png",
                    "data": img_b64,
                }
            }
        ]

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=2000,
                messages=[{"role": "user", "content": content}],
            )

            # Extract and parse response
            result_text = ""
            for block in response.content:
                if hasattr(block, "text"):
                    result_text += block.text

            import json
            result = json.loads(result_text)

            # Convert to ExtractedTable objects
            tables = []
            for idx, table_data in enumerate(result.get("tables", [])):
                # Generate markdown
                markdown = self._table_to_markdown(
                    table_data.get("headers", []),
                    table_data.get("rows", []),
                    table_data.get("caption")
                )

                table = ExtractedTable(
                    table_id=f"vision_table_{page_num}_{idx + 1}",
                    caption=table_data.get("caption"),
                    headers=table_data.get("headers", []),
                    rows=table_data.get("rows", []),
                    page_number=page_num,
                    table_type=table_data.get("table_type", "results"),
                    markdown=markdown,
                )
                tables.append(table)

            return tables

        except Exception as e:
            logger.warning(f"Failed to extract tables from page {page_num}: {e}")
            return []

    def _image_to_base64(self, image: Image.Image) -> str:
        """Convert PIL image to base64 string.

        Args:
            image: PIL Image object

        Returns:
            Base64 encoded string
        """
        # Resize if too large
        max_size = 1568  # Claude's recommended max dimension
        if max(image.size) > max_size:
            ratio = max_size / max(image.size)
            new_size = tuple(int(dim * ratio) for dim in image.size)
            image = image.resize(new_size, Image.Resampling.LANCZOS)

        # Convert to PNG bytes
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        img_bytes = buffer.getvalue()

        # Encode to base64
        return base64.b64encode(img_bytes).decode("utf-8")

    def _table_to_markdown(
        self,
        headers: List[str],
        rows: List[List[str]],
        caption: Optional[str],
    ) -> str:
        """Convert table to markdown format.

        Args:
            headers: Table headers
            rows: Table rows
            caption: Table caption

        Returns:
            Markdown string
        """
        md = ""

        if caption:
            md += f"**{caption}**\n\n"

        if not headers:
            return md

        # Header row
        md += "| " + " | ".join(headers) + " |\n"

        # Separator
        md += "| " + " | ".join(["---"] * len(headers)) + " |\n"

        # Data rows
        for row in rows:
            padded_row = row + [""] * (len(headers) - len(row))
            md += "| " + " | ".join(padded_row[:len(headers)]) + " |\n"

        return md

    def _calculate_quality_score(self, text: str, num_pages: int) -> float:
        """Calculate quality score for vision-extracted text.

        Args:
            text: Extracted text
            num_pages: Number of pages

        Returns:
            Quality score between 0.0 and 1.0
        """
        score = 1.0

        # Check text length
        chars_per_page = len(text) / num_pages if num_pages > 0 else 0

        # Vision extraction should have reasonable content
        if chars_per_page < 500:
            score *= 0.6
        elif chars_per_page < 1000:
            score *= 0.8

        # Check for common section keywords
        keywords = ["abstract", "introduction", "method", "result", "conclusion"]
        found_keywords = sum(1 for kw in keywords if kw in text.lower())
        if found_keywords < 2:
            score *= 0.7

        return max(0.0, min(1.0, score))
