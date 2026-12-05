#!/usr/bin/env python3
"""将 Markdown 文件转换为 PDF"""

import markdown
from weasyprint import HTML, CSS
import sys
from pathlib import Path

def md_to_pdf(md_path, pdf_path):
    """将 Markdown 文件转换为 PDF"""
    
    # 读取 Markdown 文件
    md_file = Path(md_path)
    with open(md_file, 'r', encoding='utf-8') as f:
        md_content = f.read()
    
    # 将 Markdown 转换为 HTML
    html_content = markdown.markdown(
        md_content,
        extensions=['tables', 'fenced_code', 'codehilite', 'toc']
    )
    
    # 添加完整的 HTML 结构
    full_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            @page {{
                size: A4;
                margin: 2cm;
            }}
            body {{
                font-family: "Microsoft YaHei", "SimSun", "Arial", sans-serif;
                font-size: 12pt;
                line-height: 1.6;
                color: #333;
            }}
            h1 {{
                color: #2c3e50;
                border-bottom: 3px solid #3498db;
                padding-bottom: 10px;
                font-size: 24pt;
            }}
            h2 {{
                color: #34495e;
                border-bottom: 2px solid #ecf0f1;
                padding-bottom: 8px;
                font-size: 18pt;
                margin-top: 30px;
            }}
            h3 {{
                color: #7f8c8d;
                font-size: 14pt;
                margin-top: 20px;
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
                margin: 15px 0;
                font-size: 11pt;
            }}
            th, td {{
                border: 1px solid #ddd;
                padding: 10px;
                text-align: left;
            }}
            th {{
                background-color: #3498db;
                color: white;
                font-weight: bold;
            }}
            tr:nth-child(even) {{
                background-color: #f8f9fa;
            }}
            tr:hover {{
                background-color: #e8f4f8;
            }}
            code {{
                background-color: #f4f4f4;
                padding: 2px 6px;
                border-radius: 3px;
                font-family: "Consolas", "Courier New", monospace;
                font-size: 10pt;
            }}
            pre {{
                background-color: #f8f9fa;
                padding: 15px;
                border-radius: 5px;
                border-left: 4px solid #3498db;
                overflow-x: auto;
                font-size: 10pt;
            }}
            blockquote {{
                border-left: 4px solid #3498db;
                padding-left: 15px;
                margin: 15px 0;
                color: #7f8c8d;
                font-style: italic;
            }}
            hr {{
                border: none;
                border-top: 2px solid #ecf0f1;
                margin: 30px 0;
            }}
            p {{
                margin: 10px 0;
            }}
        </style>
    </head>
    <body>
        {html_content}
    </body>
    </html>
    """
    
    # 转换为 PDF
    HTML(string=full_html).write_pdf(pdf_path)
    print(f"✓ PDF 已生成: {pdf_path}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        md_file = sys.argv[1]
    else:
        md_file = "tests/08_日报Agent分析方案.md"
    
    # 生成 PDF 文件名
    md_path = Path(md_file)
    pdf_path = md_path.with_suffix('.pdf')
    
    md_to_pdf(md_file, pdf_path)
