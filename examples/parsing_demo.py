#!/usr/bin/env python3
"""
示例脚本：演示如何使用不同的PDF解析模式

这个脚本展示了如何在代码中直接使用三种解析器：
1. PyMuPDFParser (文本模式)
2. VisionPDFParser (视觉模式)
3. HybridParser (混合模式)
"""

import asyncio
import os
from pathlib import Path

from pdf_to_plan.parsing import PyMuPDFParser, VisionPDFParser, HybridParser


async def example_text_parsing(pdf_path: Path):
    """示例：使用文本模式解析PDF"""
    print("\n" + "=" * 60)
    print("示例 1: 文本模式 (PyMuPDF)")
    print("=" * 60)

    parser = PyMuPDFParser()

    # 解析PDF
    full_text, sections, quality_score = parser.parse(pdf_path)

    print(f"✓ 提取文本: {len(full_text)} 字符")
    print(f"✓ 质量评分: {quality_score:.2f}")
    print(f"✓ 检测到的章节: {list(sections.keys())}")

    # 提取表格
    full_text, sections, quality_score, tables, figures = parser.parse_with_tables(
        pdf_path
    )

    print(f"✓ 提取表格: {len(tables)} 个")
    print(f"✓ 图表引用: {len(figures)} 个")

    return full_text, sections, quality_score


async def example_vision_parsing(pdf_path: Path, api_key: str):
    """示例：使用视觉模式解析PDF"""
    print("\n" + "=" * 60)
    print("示例 2: 视觉模式 (Claude Vision)")
    print("=" * 60)

    parser = VisionPDFParser(
        api_key=api_key,
        model="claude-sonnet-4-5-20250929",
        dpi=150,  # 可以调整DPI以获得更好质量
    )

    # 解析PDF
    print("正在使用Claude Vision分析PDF...")
    full_text, sections, quality_score = await parser.parse(pdf_path)

    print(f"✓ 提取文本: {len(full_text)} 字符")
    print(f"✓ 质量评分: {quality_score:.2f}")
    print(f"✓ 检测到的章节: {list(sections.keys())}")

    # 提取表格（使用视觉理解）
    print("正在提取表格...")
    tables = await parser.extract_tables_with_vision(pdf_path)

    print(f"✓ 提取表格: {len(tables)} 个")

    # 显示第一个表格的内容
    if tables:
        table = tables[0]
        print(f"\n表格示例: {table.table_id}")
        if table.caption:
            print(f"标题: {table.caption}")
        print(f"列: {table.headers}")
        print(f"行数: {len(table.rows)}")

    return full_text, sections, quality_score


async def example_hybrid_parsing(pdf_path: Path, api_key: str):
    """示例：使用混合模式解析PDF（交叉验证）"""
    print("\n" + "=" * 60)
    print("示例 3: 混合模式 (文本 + 视觉 + 交叉验证)")
    print("=" * 60)

    parser = HybridParser(
        api_key=api_key,
        model="claude-sonnet-4-5-20250929",
        use_vision_primary=False,  # 使用文本作为主要方法
    )

    # 解析PDF（自动交叉验证）
    print("正在使用两种方法解析并交叉验证...")
    full_text, sections, quality_score, validation_report = await parser.parse(
        pdf_path, cross_validate=True
    )

    print(f"✓ 提取文本: {len(full_text)} 字符")
    print(f"✓ 质量评分: {quality_score:.2f}")
    print(f"✓ 检测到的章节: {list(sections.keys())}")

    # 显示验证报告
    print("\n交叉验证报告:")
    print(f"  - 一致性评分: {validation_report.get('agreement_score', 0):.2f}")
    print(f"  - 章节一致性: {validation_report.get('section_agreement', 0):.2f}")
    print(f"  - 主要方法: {validation_report.get('primary_method', 'unknown')}")
    print(f"  - 共同章节: {validation_report.get('common_sections', [])}")
    print(f"  - 建议: {validation_report.get('recommendation', 'N/A')}")

    # 提取表格（合并两种方法的结果）
    print("\n正在提取和合并表格...")
    (
        full_text,
        sections,
        quality_score,
        tables,
        figures,
        validation_report,
    ) = await parser.parse_with_tables(pdf_path)

    print(f"✓ 文本方法表格: {validation_report.get('text_tables_count', 0)} 个")
    print(f"✓ 视觉方法表格: {validation_report.get('vision_tables_count', 0)} 个")
    print(f"✓ 合并后表格: {validation_report.get('merged_tables_count', 0)} 个")

    return full_text, sections, quality_score, validation_report


async def compare_all_methods(pdf_path: Path, api_key: str):
    """比较三种方法的结果"""
    print("\n" + "=" * 60)
    print("比较所有三种解析方法")
    print("=" * 60)

    # 1. 文本模式
    text_parser = PyMuPDFParser()
    text_full, text_sections, text_quality = text_parser.parse(pdf_path)

    # 2. 视觉模式
    vision_parser = VisionPDFParser(api_key=api_key)
    vision_full, vision_sections, vision_quality = await vision_parser.parse(pdf_path)

    # 3. 混合模式
    hybrid_parser = HybridParser(api_key=api_key)
    (
        hybrid_full,
        hybrid_sections,
        hybrid_quality,
        validation_report,
    ) = await hybrid_parser.parse(pdf_path, cross_validate=True)

    # 比较结果
    print("\n结果比较:")
    print(f"\n{'方法':<15} {'文本长度':<12} {'质量评分':<12} {'章节数':<10}")
    print("-" * 60)
    print(
        f"{'文本模式':<15} {len(text_full):<12} {text_quality:<12.2f} {len(text_sections):<10}"
    )
    print(
        f"{'视觉模式':<15} {len(vision_full):<12} {vision_quality:<12.2f} {len(vision_sections):<10}"
    )
    print(
        f"{'混合模式':<15} {len(hybrid_full):<12} {hybrid_quality:<12.2f} {len(hybrid_sections):<10}"
    )

    print("\n章节检测比较:")
    all_sections = set(text_sections.keys()) | set(vision_sections.keys())
    for section in sorted(all_sections):
        text_mark = "✓" if section in text_sections else "✗"
        vision_mark = "✓" if section in vision_sections else "✗"
        hybrid_mark = "✓" if section in hybrid_sections else "✗"
        print(f"  {section:<15} 文本:{text_mark}  视觉:{vision_mark}  混合:{hybrid_mark}")

    print(f"\n交叉验证一致性: {validation_report.get('agreement_score', 0):.2f}")
    print(f"建议: {validation_report.get('recommendation', 'N/A')}")


async def main():
    """主函数"""
    print("PDF解析模式演示")
    print("=" * 60)

    # 检查环境变量
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("错误: 请设置 ANTHROPIC_API_KEY 环境变量")
        print("export ANTHROPIC_API_KEY='your-key-here'")
        return

    # 检查PDF文件
    pdf_path = Path("example.pdf")
    if not pdf_path.exists():
        print(f"错误: 找不到PDF文件: {pdf_path}")
        print("\n请提供一个PDF文件，或修改脚本中的路径")
        print("例如: pdf_path = Path('data/pdfs/your_paper.pdf')")
        return

    print(f"PDF文件: {pdf_path}")
    print(f"文件大小: {pdf_path.stat().st_size / 1024 / 1024:.2f} MB")

    # 运行示例
    try:
        # 示例 1: 文本模式（最快）
        await example_text_parsing(pdf_path)

        # 示例 2: 视觉模式（最准确）
        await example_vision_parsing(pdf_path, api_key)

        # 示例 3: 混合模式（最可靠）
        await example_hybrid_parsing(pdf_path, api_key)

        # 比较所有方法
        await compare_all_methods(pdf_path, api_key)

        print("\n" + "=" * 60)
        print("演示完成！")
        print("=" * 60)

    except Exception as e:
        print(f"\n错误: {e}")
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    # 运行异步主函数
    asyncio.run(main())
