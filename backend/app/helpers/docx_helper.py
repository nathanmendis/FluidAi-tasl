import re
from docx.shared import Pt, RGBColor

def add_markdown_paragraph(doc, text, style=None):
    """Helper to parse markdown **bold** and *italic* and apply standard styling."""
    if style == 'List Bullet':
        p = doc.add_paragraph(style='List Bullet')
    else:
        p = doc.add_paragraph()
        
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.15
    
    # Parse bold (**) and italic (*)
    pattern = r'(\*\*.*?\*\*|\*.*?\*)'
    parts = re.split(pattern, text)
    for part in parts:
        if part.startswith('**') and part.endswith('**'):
            run = p.add_run(part[2:-2])
            run.bold = True
        elif part.startswith('*') and part.endswith('*'):
            run = p.add_run(part[1:-1])
            run.italic = True
        else:
            p.add_run(part)
    return p

def add_markdown_table(doc, table_lines):
    """Helper to parse markdown table syntax and build native docx tables styled professionally."""
    raw_rows = []
    for line in table_lines:
        clean_line = line.strip()
        # Remove outer pipes
        if clean_line.startswith('|'):
            clean_line = clean_line[1:]
        if clean_line.endswith('|'):
            clean_line = clean_line[:-1]
        
        cells = [c.strip() for c in clean_line.split('|')]
        raw_rows.append(cells)
        
    if len(raw_rows) < 2:
        return
        
    # Check if the second row is a divider (e.g., contains dashes '---')
    has_separator = all(re.match(r'^[\s:-]+$', cell) for cell in raw_rows[1])
    
    header_row = raw_rows[0]
    data_rows = raw_rows[2:] if has_separator else raw_rows[1:]
    
    if not data_rows:
        return
        
    num_cols = len(header_row)
    num_rows = 1 + len(data_rows)
    
    # Create Table Grid
    table = doc.add_table(rows=num_rows, cols=num_cols)
    table.style = 'Table Grid'
    
    # Populate header cells
    hdr_cells = table.rows[0].cells
    for col_idx, text in enumerate(header_row):
        hdr_cells[col_idx].text = text
        # Bold headers
        for p in hdr_cells[col_idx].paragraphs:
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.line_spacing = 1.0
            for run in p.runs:
                run.bold = True
                
    # Populate data cells
    for r_idx, data_row in enumerate(data_rows):
        row_cells = table.rows[r_idx + 1].cells
        for col_idx in range(min(num_cols, len(data_row))):
            row_cells[col_idx].text = data_row[col_idx]
            for p in row_cells[col_idx].paragraphs:
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.line_spacing = 1.0
                
    # Insert tiny spacing paragraph below table
    p_spacer = doc.add_paragraph()
    p_spacer.paragraph_format.space_before = Pt(6)
    p_spacer.paragraph_format.space_after = Pt(0)
