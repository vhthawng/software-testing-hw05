"""Render Markdown with Vietnamese fonts; --include-audit reads the existing audit only."""
from pathlib import Path
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, PageBreak, Image
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon

ROOT = Path(__file__).resolve().parents[2]
FONT_DIR = Path('C:/Windows/Fonts')
pdfmetrics.registerFont(TTFont('VN', str(FONT_DIR/'arial.ttf')))
pdfmetrics.registerFont(TTFont('VN-Bold', str(FONT_DIR/'arialbd.ttf')))
pdfmetrics.registerFontFamily('VN', normal='VN', bold='VN-Bold', italic='VN', boldItalic='VN-Bold')
STYLES = getSampleStyleSheet()
STYLES.add(ParagraphStyle(name='BodyVN', fontName='VN', fontSize=9.5, leading=14.3, spaceAfter=7, splitLongWords=True, allowWidows=0, allowOrphans=0))
STYLES.add(ParagraphStyle(name='CellVN', fontName='VN', fontSize=8, leading=11, spaceAfter=0, splitLongWords=True))
for level, size in [(1, 21), (2, 14), (3, 11)]:
    STYLES.add(ParagraphStyle(name=f'H{level}VN', fontName='VN-Bold', fontSize=size, leading=size*1.3,
                             spaceBefore=14 if level>1 else 0, spaceAfter=9, keepWithNext=True,
                             textColor=colors.HexColor('#17324d')))
STYLES.add(ParagraphStyle(name='CodeVN', fontName='VN', fontSize=8, leading=11, backColor=colors.HexColor('#f1f5f9'), spaceAfter=8, leftIndent=7, rightIndent=7))


def inline(text):
    text = escape(text)
    text = text.replace('&lt;br&gt;', '<br/>').replace('&lt;br/&gt;', '<br/>')
    text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', lambda m: f'<link href="{m[2]}" color="#146c94">{m[1]}</link>', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'`([^`]+)`', r'<font color="#7c2d12">\1</font>', text)
    return text


def pipeline_drawing(detailed=False):
    if detailed:
        drawing=Drawing(491,580)
        main=[
            'Poll SUT SHA / sự kiện / chạy tay', 'SHA mới hoặc thay đổi test?',
            'Diff ảnh hưởng backend / DB / workload?', 'Pin SHA và khóa runner độc quyền',
            'Deploy test riêng, reset seed, ghi môi trường', 'Readiness và collector hợp lệ?',
            'Smoke: 1 VU, 3 iterations', 'Assertions đạt?',
            'Warm-up 60s + đo 180s tại 5 workflow/s', 'Run liên tục và tải phát đủ?',
            'Correctness và SLO đạt?', 'Có baseline tương thích?',
            'So p95 theo endpoint và delta', 'Có nghi regression?',
            'Tối đa 1 lượt xác nhận; giữ cả hai', 'Confirmed / inconclusive; human review',
            'Lưu artifact và cleanup',
        ]
        for index,label in enumerate(main):
            y=548-index*33
            drawing.add(Rect(5,y,321,25,fillColor=colors.HexColor('#edf5fa'),strokeColor=colors.HexColor('#33708f'),rx=3,ry=3))
            drawing.add(String(165.5,y+9,label,fontName='VN',fontSize=8,textAnchor='middle'))
            if index<len(main)-1:
                drawing.add(Line(165.5,y,165.5,y-8,strokeColor=colors.HexColor('#33708f')))
        branches=[(1,'Không','Ghi lý do bỏ qua',False),(2,'Không','Ghi lý do bỏ qua',False),
                  (5,'Không','ENVIRONMENT INVALID',True),(7,'Không','FUNCTIONAL FAIL',True),
                  (9,'Không','Phân loại drop / interruption',True),(10,'Không','PERFORMANCE / BUSINESS FAIL',True),
                  (11,'Không','Thu reference; chưa kết luận',True),(13,'Không','PASS trong phạm vi đo',True)]
        for index,decision,label,to_cleanup in branches:
            y=548-index*33
            drawing.add(Line(326,y+12.5,352,y+12.5,strokeColor=colors.grey))
            drawing.add(String(339,y+18,decision,fontName='VN',fontSize=5.5,textAnchor='middle'))
            drawing.add(Rect(352,y,132,25,fillColor=colors.HexColor('#fff3df'),strokeColor=colors.HexColor('#b36b00')))
            drawing.add(String(418,y+9,label,fontName='VN',fontSize=6.6,textAnchor='middle'))
            if to_cleanup:
                drawing.add(Line(484,y+12.5,489,y+12.5,strokeColor=colors.grey))
        drawing.add(Line(489,548-5*33+12.5,489,10,strokeColor=colors.grey))
        drawing.add(Line(489,10,165.5,10,strokeColor=colors.grey))
        drawing.add(Line(165.5,10,165.5,20,strokeColor=colors.grey))
        return drawing
    drawing = Drawing(485, 370)
    labels = [
        'Commit SUT / bộ kiểm thử', 'Diff có ảnh hưởng hiệu năng?',
        'Pin SHA, khóa runner, reset seed', 'Readiness + Smoke 1 VU / 3 iterations',
        'Môi trường hợp lệ, nghiệp vụ đúng?', 'Warm-up 60s + đo 180s tại 5 workflow/s',
        'Tải thực + correctness + SLO + p95', 'PASS / FAIL / INCONCLUSIVE + artifact',
    ]
    for i, label in enumerate(labels):
        y = 333-i*44
        drawing.add(Rect(70, y, 305, 30, fillColor=colors.HexColor('#edf5fa'), strokeColor=colors.HexColor('#33708f'), rx=5, ry=5))
        drawing.add(String(222.5, y+11, label, fontName='VN', fontSize=8.8, textAnchor='middle'))
        if i<7:
            drawing.add(Line(222.5, y, 222.5, y-13, strokeColor=colors.HexColor('#33708f')))
            drawing.add(Polygon([219, y-9, 226, y-9, 222.5, y-14], fillColor=colors.HexColor('#33708f')))
    for index, label in [(1, 'Bỏ qua'), (4, 'Giữ failure')]:
        y=333-index*44
        drawing.add(Line(375, y+15, 395, y+15, strokeColor=colors.grey))
        drawing.add(Rect(395, y, 85, 30, fillColor=colors.HexColor('#fff3df'), strokeColor=colors.HexColor('#b36b00')))
        drawing.add(String(437.5, y+11, label, fontName='VN', fontSize=8.4, textAnchor='middle'))
        drawing.add(String(383, y+22, 'Không', fontName='VN', fontSize=6.5, textAnchor='middle'))
    return drawing


def parse_markdown(source):
    lines = source.splitlines()
    story=[]
    i=0
    while i<len(lines):
        line=lines[i].strip()
        if not line:
            i+=1;continue
        if line=='<!-- pagebreak -->':
            story.append(PageBreak());i+=1;continue
        anchor=re.fullmatch(r'<a id="([^"]+)"></a>',line)
        if anchor:
            story.append(Paragraph(f'<a name="{anchor[1]}"/>',STYLES['BodyVN']));i+=1;continue
        picture=re.fullmatch(r'!\[[^]]*\]\(([^)]+)\)',line)
        if picture:
            path=ROOT/picture[1]
            if path.exists():
                image=Image(str(path));scale=min(491/image.imageWidth,490/image.imageHeight,1)
                image.drawWidth=image.imageWidth*scale;image.drawHeight=image.imageHeight*scale
                story.append(image);i+=1;continue
        if line.startswith('```'):
            fence=re.match(r'^`+',line)[0]
            language=line[len(fence):];code=[];i+=1
            while i<len(lines) and lines[i].strip()!=fence:
                code.append(lines[i]);i+=1
            story.append(pipeline_drawing(detailed='Poll SUT SHA' in '\n'.join(code)) if language=='mermaid' else Paragraph('<br/>'.join(escape(v) for v in code), STYLES['CodeVN']))
            i+=1;continue
        if line.startswith('|'):
            rows=[];raw_rows=[]
            while i<len(lines) and lines[i].strip().startswith('|'):
                cells=[c.strip() for c in lines[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?',c) for c in cells):
                    raw_rows.append(cells)
                    rows.append([Paragraph(inline(c),STYLES['CellVN']) for c in cells])
                i+=1
            if raw_rows[0][0]=='Artifact' and len(raw_rows[0])==6:
                for cells in raw_rows[1:]:
                    story.append(Paragraph(inline(f'{cells[0]} — {cells[3]}'),STYLES['H3VN']))
                    for label,value in zip(['Prompt / công cụ','Output','Verdict','Lý do / căn cứ','Bản dùng / sửa'],cells[1:]):
                        story.append(Paragraph(f'<b>{label}:</b> '+inline(value),STYLES['BodyVN']))
                continue
            count=max(map(len,rows))
            for row in rows:
                row.extend([Paragraph('',STYLES['CellVN'])]*(count-len(row)))
            widths=[491/count]*count
            table=Table(rows,colWidths=widths,repeatRows=1,hAlign='LEFT')
            table.setStyle(TableStyle([
                ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dfebf3')),
                ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f7f9fb')]),
                ('GRID',(0,0),(-1,-1),0.35,colors.HexColor('#afc0ce')),
                ('VALIGN',(0,0),(-1,-1),'TOP'),
                ('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),
                ('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),
            ]))
            story.extend([table,Spacer(1,9)])
            continue
        heading=re.match(r'^(#{1,3}) (.+)',line)
        if heading:
            story.append(Paragraph(inline(heading[2]),STYLES[f'H{len(heading[1])}VN']));i+=1;continue
        if line.startswith('- '):
            story.append(Paragraph('• '+inline(line[2:]),STYLES['BodyVN']));i+=1;continue
        if line.startswith('> '):line=line[2:]
        paragraph=[line]
        i+=1
        while i<len(lines) and lines[i].strip() and not lines[i].lstrip().startswith(('#','|','- ','```','> ','<a ','<!--')):
            paragraph.append(lines[i].strip());i+=1
        paragraph_flow=Paragraph(inline(' '.join(paragraph)),STYLES['BodyVN'])
        if paragraph[0].startswith('Đoạn dưới giữ nguyên bản sinh viên'):
            paragraph_flow.keepWithNext=True
        story.append(KeepTogether([paragraph_flow]) if paragraph[0].startswith('AI giúp tổ chức workload') else paragraph_flow)
    return story


def footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor('#ccd7e0'))
    canvas.line(52,40,A4[0]-52,40)
    canvas.setFont('VN',8)
    canvas.setFillColor(colors.HexColor('#526272'))
    canvas.drawString(52,27,'23120355 · Võ Hữu Thắng · HW05 Performance Testing')
    canvas.drawRightString(A4[0]-52,27,str(doc.page))
    canvas.restoreState()


def build(relative):
    source=ROOT/relative
    output=source.with_suffix('.pdf')
    doc=SimpleDocTemplate(str(output),pagesize=A4,leftMargin=52,rightMargin=52,topMargin=45,bottomMargin=55,
                          title=source.stem,author='Võ Hữu Thắng — 23120355')
    doc.build(parse_markdown(source.read_text(encoding='utf-8')),onFirstPage=footer,onLaterPages=footer)
    print(output)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--include-audit',action='store_true')
    args=parser.parse_args()
    for relative in ['report.md','docs/ai-critique.md','docs/phase10-continuous-performance-proposal.md']:
        build(relative)
    if args.include_audit:
        build('ai-audit.md')
