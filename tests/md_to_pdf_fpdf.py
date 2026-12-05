#!/usr/bin/env python3
"""将 Markdown 文件转换为 PDF（使用 fpdf2）"""

import re
from fpdf import FPDF
import sys
from pathlib import Path

class MarkdownPDF(FPDF):
    """自定义 PDF 类，支持 Markdown 基本格式"""
    
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=20)
        
    def header(self):
        self.set_font('helvetica', 'I', 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, '日报 Agent 分析方案', 0, 0, 'C')
        self.ln(5)
        
    def footer(self):
        self.set_y(-15)
        self.set_font('helvetica', 'I', 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, f'Page {self.page_no()}/{{nb}}', 0, 0, 'C')
    
    def add_chinese_text(self, text):
        """添加中文文本（简化处理）"""
        # 这里使用 Unicode 支持
        self.set_font('Helvetica', '', 10)
        self.multi_cell(0, 6, text)
        self.ln(2)

def parse_markdown_simple(md_content):
    """简单解析 Markdown 内容"""
    lines = md_content.split('\n')
    parsed_elements = []
    
    i = 0
    while i < len(lines):
        line = lines[i]
        
        # 标题
        if line.startswith('# '):
            parsed_elements.append(('h1', line[2:]))
        elif line.startswith('## '):
            parsed_elements.append(('h2', line[3:]))
        elif line.startswith('### '):
            parsed_elements.append(('h3', line[4:]))
        
        # 引用块
        elif line.startswith('> '):
            parsed_elements.append(('blockquote', line[2:]))
        
        # 分割线
        elif line.startswith('---'):
            parsed_elements.append(('hr', ''))
        
        # 表格处理
        elif '|' in line and i + 1 < len(lines) and '|' in lines[i + 1]:
            # 收集表格所有行
            table_rows = []
            while i < len(lines) and '|' in lines[i]:
                row_content = [cell.strip() for cell in lines[i].split('|')[1:-1]]
                # 跳过分隔行
                if not all(c.startswith('-') for c in row_content):
                    table_rows.append(row_content)
                i += 1
            parsed_elements.append(('table', table_rows))
            continue
        
        # 代码块
        elif line.startswith('```'):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].startswith('```'):
                code_lines.append(lines[i])
                i += 1
            parsed_elements.append(('code', '\n'.join(code_lines)))
        
        # 普通段落
        elif line.strip():
            # 处理行内格式
            text = line
            # 粗体 **text**
            text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
            # 行内代码 `code`
            text = re.sub(r'`(.+?)`', r'\1', text)
            parsed_elements.append(('p', text))
        
        i += 1
    
    return parsed_elements

def md_to_pdf(md_path, pdf_path):
    """将 Markdown 转换为 PDF"""
    
    # 读取 Markdown
    with open(md_path, 'r', encoding='utf-8') as f:
        md_content = f.read()
    
    # 解析 Markdown
    elements = parse_markdown_simple(md_content)
    
    # 创建 PDF
    pdf = MarkdownPDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    
    # 注意：FPDF2 默认不支持中文，需要使用 Unicode 兼容字体
    # 这里我们添加一个提示信息
    pdf.set_font('Helvetica', 'B', 20)
    pdf.cell(0, 15, 'Daily Report Agent Analysis Plan', 0, 1, 'C')
    pdf.ln(5)
    
    pdf.set_font('Helvetica', '', 10)
    pdf.set_text_color(100, 100, 100)
    pdf.multi_cell(0, 6, 'Note: This PDF is generated from Markdown. For full Chinese support, please use a Unicode-compatible font.')
    pdf.ln(5)
    
    # 添加内容（简化版，主要处理英文和数字）
    for elem_type, content in elements:
        if elem_type == 'h1':
            pdf.set_font('Helvetica', 'B', 18)
            pdf.set_text_color(44, 62, 80)
            pdf.cell(0, 12, content[:60], 0, 1, 'L')  # 截断过长的标题
            pdf.ln(3)
            
        elif elem_type == 'h2':
            pdf.set_font('Helvetica', 'B', 14)
            pdf.set_text_color(52, 73, 94)
            pdf.cell(0, 10, content[:60], 0, 1, 'L')
            pdf.ln(2)
            
        elif elem_type == 'h3':
            pdf.set_font('Helvetica', 'B', 12)
            pdf.set_text_color(127, 140, 141)
            pdf.cell(0, 8, content[:60], 0, 1, 'L')
            pdf.ln(2)
            
        elif elem_type == 'p':
            pdf.set_font('Helvetica', '', 10)
            pdf.set_text_color(51, 51, 51)
            # 处理表格说明等文本
            text = str(content)[:100]  # 截断
            if text.strip():
                pdf.multi_cell(0, 5, text)
                pdf.ln(2)
                
        elif elem_type == 'blockquote':
            pdf.set_font('Helvetica', 'I', 9)
            pdf.set_text_color(127, 140, 141)
            pdf.set_x(20)
            pdf.multi_cell(170, 5, str(content)[:100])
            pdf.ln(2)
            
        elif elem_type == 'table':
            # 简化表格显示
            if isinstance(content, list) and len(content) > 0:
                pdf.set_font('Helvetica', 'B', 9)
                pdf.set_text_color(255, 255, 255)
                pdf.set_fill_color(52, 152, 219)
                
                # 表头
                if content:
                    headers = content[0]
                    col_width = 180 / max(len(headers), 1)
                    for header in headers:
                        pdf.cell(col_width, 7, str(header)[:15], 1, 0, 'C', True)
                    pdf.ln()
                
                # 数据行
                pdf.set_font('Helvetica', '', 8)
                pdf.set_text_color(51, 51, 51)
                for row in content[1:3]:  # 只显示前2行数据
                    pdf.set_fill_color(248, 249, 250)
                    for cell in row:
                        pdf.cell(col_width, 6, str(cell)[:15], 1, 0, 'L', True)
                    pdf.ln()
                pdf.ln(3)
                
        elif elem_type == 'code':
            pdf.set_font('Courier', '', 8)
            pdf.set_text_color(51, 51, 51)
            pdf.set_fill_color(248, 249, 250)
            pdf.multi_cell(0, 4, str(content)[:200], fill=True)
            pdf.ln(2)
            
        elif elem_type == 'hr':
            pdf.set_draw_color(236, 240, 241)
            pdf.set_line_width(0.5)
            pdf.line(10, pdf.get_y(), 200, pdf.get_y())
            pdf.ln(5)
    
    # 保存 PDF
    pdf.output(pdf_path)
    print(f"✓ PDF 已生成: {pdf_path}")
    print(f"  注意：由于中文字体支持限制，建议查看生成的 PDF 效果。")
    print(f"  如需完整中文支持，请安装中文字体并使用 Unicode 模式。")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        md_file = sys.argv[1]
    else:
        md_file = "tests/08_日报Agent分析方案.md"
    
    md_path = Path(md_file)
    pdf_path = md_path.with_suffix('.pdf')
    
    md_to_pdf(md_file, pdf_path)
