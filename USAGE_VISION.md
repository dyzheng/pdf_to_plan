# 视觉解析功能使用指南

## 概述

pdf_to_plan 现在支持三种PDF解析方案：

1. **文本模式 (text)** - 使用PyMuPDF快速提取文本（默认）
2. **视觉模式 (vision)** - 使用Claude的视觉能力分析PDF图像
3. **混合模式 (hybrid)** - 同时使用两种方法并进行交叉校验

## 为什么使用视觉方案？

视觉解析相比传统文本提取有以下优势：

- ✅ 更好地理解复杂的论文布局
- ✅ 准确识别数学公式和方程（LaTeX格式）
- ✅ 理解表格的语义而不仅仅是结构
- ✅ 识别图表和可视化内容
- ✅ 处理扫描的PDF文档
- ✅ 更准确地提取Methods和Results章节的参数

## 安装依赖

```bash
# 安装新增的依赖
poetry install

# 或者手动安装
pip install pdf2image pillow
```

**注意**: pdf2image 需要系统安装 poppler-utils：

```bash
# Ubuntu/Debian
sudo apt-get install poppler-utils

# macOS
brew install poppler

# Windows
# 下载 poppler 并添加到 PATH
```

## 使用方法

### 1. 文本模式（默认，最快）

```bash
# 使用传统文本提取
poetry run pdf-to-plan analyze 10.1234/example

# 或明确指定
poetry run pdf-to-plan analyze 10.1234/example --parser text
```

**适用场景**：
- 文本清晰的PDF
- 需要快速处理
- 简单的表格结构

### 2. 视觉模式（最准确）

```bash
# 使用Claude视觉能力分析
poetry run pdf-to-plan analyze 10.1234/example --parser vision
```

**适用场景**：
- 复杂的科学论文布局
- 包含大量数学公式
- 扫描的PDF文档
- 需要理解图表内容
- 表格结构复杂

**注意**：视觉模式会消耗更多API tokens，处理时间较长。

### 3. 混合模式（最可靠）

```bash
# 同时使用两种方法并交叉校验
poetry run pdf-to-plan analyze 10.1234/example --parser hybrid
```

**适用场景**：
- 关键论文需要最高准确度
- 需要验证提取结果
- 不确定哪种方法更适合

**输出示例**：
```
✓ Extracted 5,234 words (quality: 0.92)
✓ Detected 5 sections: abstract, introduction, methods, results, conclusion
✓ Extracted 3 tables, 8 figure references
ℹ Cross-validation: agreement=0.87, method=text
```

## 交叉校验报告

混合模式会生成详细的校验报告，包括：

- **agreement_score**: 两种方法的一致性评分（0-1）
- **section_agreement**: 章节检测的一致性
- **common_sections**: 两种方法都识别的章节
- **text_only_sections**: 仅文本方法识别的章节
- **vision_only_sections**: 仅视觉方法识别的章节
- **recommendation**: 基于一致性的建议

校验报告会保存在输出目录中。

## 性能对比

| 方案 | 速度 | 准确度 | API消耗 | 适用场景 |
|------|------|--------|---------|----------|
| text | ⚡⚡⚡ 最快 | ⭐⭐⭐ 良好 | 💰 低 | 清晰文本PDF |
| vision | ⚡ 较慢 | ⭐⭐⭐⭐⭐ 最高 | 💰💰💰 高 | 复杂布局/公式 |
| hybrid | ⚡⚡ 中等 | ⭐⭐⭐⭐⭐ 最高 | 💰💰💰💰 最高 | 关键论文 |

## 示例：处理复杂DFT论文

```bash
# 使用视觉模式处理包含大量公式的DFT论文
poetry run pdf-to-plan analyze 10.1103/PhysRevB.XX.XXXXXX --parser vision

# 使用混合模式确保准确性
poetry run pdf-to-plan analyze 10.1103/PhysRevB.XX.XXXXXX --parser hybrid
```

## 批量处理

```bash
# 创建DOI列表文件
cat > dois.txt << EOF
10.1234/paper1
10.1234/paper2
10.1234/paper3
EOF

# 使用视觉模式批量处理
poetry run pdf-to-plan batch dois.txt --parser vision
```

## 配置建议

在 `.env` 文件中可以配置：

```bash
# API配置
ANTHROPIC_API_KEY=your_key_here
ANTHROPIC_MODEL=claude-sonnet-4-5-20250929

# 视觉解析配置（可选）
PDF_DPI=150  # 图像DPI，默认150，可提高到200以获得更好质量
```

## 故障排除

### 1. pdf2image 错误

```
Error: Unable to get page count. Is poppler installed and in PATH?
```

**解决方案**：安装 poppler-utils（见上文安装说明）

### 2. API限流

```
Error: Rate limit exceeded
```

**解决方案**：
- 降低批量处理的并发数
- 使用文本模式处理简单PDF
- 为关键论文保留视觉/混合模式

### 3. 内存不足

```
Error: Out of memory
```

**解决方案**：
- 降低PDF_DPI设置
- 分批处理大型PDF
- 使用文本模式

## 最佳实践

1. **首次尝试使用文本模式**：大多数PDF可以很好地工作
2. **质量评分低时切换到视觉模式**：如果 quality_score < 0.7
3. **关键论文使用混合模式**：需要发表或引用的结果
4. **检查交叉校验报告**：agreement_score < 0.6 时需要人工审查
5. **合理使用API配额**：视觉模式消耗更多tokens

## API消耗估算

以10页论文为例：

- **文本模式**: ~500 tokens (仅生成计划)
- **视觉模式**: ~15,000 tokens (图像分析 + 生成计划)
- **混合模式**: ~16,000 tokens (两种方法 + 交叉校验)

## 示例输出

### 文本模式输出
```
✓ Extracted 4,521 words (quality: 0.85)
✓ Detected 4 sections: abstract, methods, results, conclusion
✓ Extracted 2 tables, 5 figure references
```

### 视觉模式输出
```
✓ Vision extraction complete: 18,234 chars, 5 sections (quality: 0.92)
✓ Extracted 4,521 words (quality: 0.92)
✓ Detected 5 sections: abstract, introduction, methods, results, conclusion
✓ Extracted 3 tables, 8 figure references
```

### 混合模式输出
```
✓ Text extraction: 4,521 words, quality=0.85
✓ Vision extraction: 4,687 words, quality=0.92
✓ Cross-validation: agreement=0.87, method=text
✓ Extracted 4,604 words (quality: 0.92)
✓ Detected 5 sections: abstract, introduction, methods, results, conclusion
✓ Extracted 3 tables, 8 figure references
ℹ Cross-validation: agreement=0.87, method=text
```

## 技术细节

### 视觉解析流程

1. PDF → 图像转换（pdf2image，150 DPI）
2. 图像优化（调整大小以符合Claude限制）
3. 批量分析（每次3页）
4. 结构检测（前5页识别章节）
5. 内容提取（所有页面）
6. 表格专项提取（视觉理解表格语义）

### 混合解析流程

1. 并行执行文本和视觉提取
2. 比较章节检测结果
3. 计算一致性评分
4. 合并结果（优先使用质量更高的方法）
5. 生成交叉校验报告

## 未来改进

- [ ] 支持增量解析（仅重新分析低质量页面）
- [ ] 缓存视觉分析结果
- [ ] 自动选择最佳解析方案
- [ ] 支持自定义DPI和图像质量
- [ ] 并行处理多个PDF页面

## 反馈

如果遇到问题或有改进建议，请提交issue或联系开发团队。
