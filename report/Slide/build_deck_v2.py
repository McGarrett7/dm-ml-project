# -*- coding: utf-8 -*-
"""Bộ slide rút gọn (~15 slide, 10–15 phút) theo skill slide-thuyet-trinh (phong cách tối giản, đỏ Viettel).

Chạy:  python build_deck_v2.py   -> SearchO1_HedgeGate_15phut.pptx (cùng thư mục)
"""
import copy
import os
import re
import shutil
import zipfile

from pptx import Presentation
from pptx.util import Pt
from pptx.oxml.ns import qn

import deck_lib as L
from deck_lib import (I, rgb, box, tb, shape_text, fill_tf, arrow, hline, bar_chart, blend, table,
                      MSO_CONNECTOR)

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(HERE, 'slide-thuyet-trinh')
A = os.path.join(SKILL, 'assets')
TEMPLATE = os.path.join(A, 'template.pptx')
LOGO = os.path.join(A, 'logo.png')
BG_COVER = os.path.join(A, 'backgrounds', 'viettel_money_system.png')
MASCOT = os.path.join(A, 'backgrounds', 'mascot.png')
ICONS = os.path.join(A, 'icons', 'PNG (Business Icons Pack)')
OUT = os.path.join(HERE, 'SearchO1_HedgeGate_15phut.pptx')

# ----------------------------------------------------------------- bảng màu (60 trắng · 30 xám đậm · 10 đỏ)
RED, DARK, GRAY, LIGHT, LINE, PINK, BASE = 'EE0033', '2B2F36', '666666', 'F4F5F7', 'E1E4E8', 'FDE8EE', 'B9BEC5'
WHITE = 'FFFFFF'
L.FONT = 'Sarabun'
L.BODY, L.MUTED, L.LINE, L.GRID = DARK, GRAY, LINE, 'E9EBEE'
L.TINT.update({RED: PINK, DARK: LIGHT, GRAY: LIGHT})

W, H = 20.0, 11.25
ML = MR = 1.1          # 5.5% chiều rộng
XR = W - MR
CW = W - ML - MR
LOGO_W = 2.6
LOGO_H = LOGO_W * 165 / 425

prs = Presentation(TEMPLATE)
BLANK = [l for l in prs.slide_layouts if l.name == 'Blank'][0]
PROTO = prs.slides[0]
PAGES = []


def icon_png(sl, name, x, y, d=0.9, style='Dark Duo-Tone'):
    alias = {'Light Duo-Tone': {'Documents': 'Docuements', 'Paper': 'Papers'},
             'Gradient Icons': {'Bills': 'Bill', 'Money Bag': 'Mony Bag'},
             'White Icons': {'Award': 'Aword'}, 'Black Icons': {'Award': 'Aword'}}
    fn = alias.get(style, {}).get(name, name)
    p = sl.shapes.add_picture(os.path.join(ICONS, style, fn + '.png'), I(x), I(y), I(d), I(d))
    p.name = 'Icon ' + name
    return p


def add_logo(sl):
    sl.shapes.add_picture(LOGO, I(XR - LOGO_W), I(0.5), I(LOGO_W), I(LOGO_H)).name = 'Logo'


def page_no(sl):
    b = tb(sl, ML, 10.42, 2.0, 0.4, '00', size=15, color=GRAY, bold=True, anchor='m', name='Số trang')
    PAGES.append(b)


def content(title, notes=''):
    sl = prs.slides.add_slide(BLANK)
    L.set_bg(sl, WHITE)
    add_logo(sl)
    tb(sl, ML, 0.62, 14.5, 1.05, title, size=40, color=DARK, bold=True, anchor='m', name='Tiêu đề')
    page_no(sl)
    if notes:
        sl.notes_slide.notes_text_frame.text = notes
    return sl


def panel(sl, x, y, w, h, fill=LIGHT, line=None, lw=1.0, radius=0.22):
    return box(sl, x, y, w, h, fill=fill, line=line, lw=lw, shape='rrect', radius=radius)


def pill(sl, x, y, w, h, text, color=RED, size=16, fill=None, tcolor=None, bold=True):
    b = box(sl, x, y, w, h, fill=fill or (PINK if color == RED else LIGHT), line=None, shape='rrect', adj=[0.5])
    shape_text(b, text, size=size, color=tcolor or color, bold=bold, margin=0.06)
    return b


# ----------------------------------------------------------------- slide chuyển mục (bản sao template)
SECTIONS = ['Bài toán & Search-o1', 'Kết quả thực nghiệm', 'Đề xuất HedgeGate']


def divider(active, notes=''):
    sl = prs.slides.add_slide(BLANK)
    L.set_bg(sl, WHITE)
    src_tree, dst_tree = PROTO.shapes._spTree, sl.shapes._spTree
    for el in list(src_tree):
        if el.tag in (qn('p:nvGrpSpPr'), qn('p:grpSpPr')):
            continue
        new = copy.deepcopy(el)
        for node in new.iter():
            for attr in (qn('r:embed'), qn('r:link'), qn('r:id')):
                rid = node.get(attr)
                if rid:
                    rel = PROTO.part.rels[rid]
                    node.set(attr, sl.part.relate_to(rel.target_part, rel.reltype))
        dst_tree.append(new)
    groups = {sh.name: sh for sh in sl.shapes}
    # logo của template: dóng theo lề phải nội dung như các slide khác
    lg = groups['Group 12']
    lg.left, lg.top, lg.width, lg.height = I(XR - LOGO_W), I(0.5), I(LOGO_W), I(LOGO_H)
    for gi, (gname, idx) in enumerate([('Group 14', 0), ('Group 17', 1), ('Group 20', 2)]):
        g = groups[gname]
        num_tb, name_tb = list(g.shapes)
        color = RED if idx == active else GRAY
        for shp, txt in ((num_tb, '%02d' % (idx + 1)), (name_tb, SECTIONS[idx])):
            p = shp.text_frame.paragraphs[0]
            p.runs[0].text = txt
            for r in p.runs[1:]:
                r.text = ''
            f = p.runs[0].font
            f.name = 'Sarabun'
            f.color.rgb = rgb(color)
            f.bold = (idx == active)
    page_no(sl)
    auto_advance(sl, 3000)
    sl.notes_slide.notes_text_frame.text = notes or (
        'Chuyển sang phần %02d: %s. Slide tự chuyển sau 3 giây khi trình chiếu.' % (active + 1, SECTIONS[active]))
    return sl


def auto_advance(sl, ms):
    """Chuyển cảnh mờ dần và tự sang slide sau `ms` mili-giây (vẫn cho phép bấm để sang sớm)."""
    from lxml import etree
    trans = etree.fromstring(
        '<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="med" '
        'advTm="%d"><p:fade/></p:transition>' % ms)
    sld = sl._element
    anchor = sld.find(qn('p:clrMapOvr'))
    if anchor is None:
        anchor = sld.find(qn('p:cSld'))
    anchor.addnext(trans)


# ----------------------------------------------------------------- 1. BÌA
def cover_art(sl):
    """Minh họa tự dựng: chuỗi suy luận → do dự → tìm kiếm → tinh lọc → đáp án (hình khối native)."""
    box(sl, 11.0, 2.3, 8.0, 8.0, fill='FEF0F3', shape='oval')
    for r in range(4):
        for c in range(8):
            box(sl, 16.1 + c * 0.36, 8.85 + r * 0.34, 0.08, 0.08, fill='F5B5C4', shape='oval')
    nodes = [(11.3 + k * 1.4, 8.9 - k * 0.8) for k in range(6)]
    for (x1, y1), (x2, y2) in zip(nodes, nodes[1:]):
        c = sl.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, I(x1), I(y1), I(x2), I(y2))
        c.line.color.rgb = rgb(BASE)
        c.line.width = Pt(5)
    for k, (cx, cy) in enumerate(nodes):
        if k == 2:
            d, fill, txt = 0.78, RED, '?'
        elif k == 5:
            d, fill, txt = 0.9, RED, '✓'
        else:
            d, fill, txt = 0.5, DARK, ''
        b = box(sl, cx - d / 2, cy - d / 2, d, d, fill=fill, line=WHITE, lw=3.0, shape='oval')
        if txt:
            shape_text(b, txt, size=26, color=WHITE, bold=True, margin=0)
    tb(sl, nodes[0][0] - 0.3, nodes[0][1] + 0.4, 2.6, 0.4, 'chuỗi suy luận', size=15, color=GRAY, bold=True)
    tb(sl, nodes[5][0] - 1.0, nodes[5][1] + 0.55, 2.0, 0.4, 'đáp án', size=15, color=RED, bold=True, align='c')
    # bong bóng do dự
    bb = box(sl, 11.0, 5.75, 2.4, 0.9, fill=WHITE, line=RED, lw=1.5, shape='callout',
             adj=[(13.85 - 12.2) / 2.4, (7.05 - 6.2) / 0.9, 0.16667])
    shape_text(bb, 'perhaps…?', size=21, color=RED, bold=True, margin=0.05)
    bb.text_frame.paragraphs[0].runs[0].font.italic = True
    # nhánh tìm kiếm: tìm → tài liệu → tinh lọc
    y0 = 4.2
    xs = [(14.1, 'search', RED, 'tìm kiếm'), (15.75, 'doc', DARK, 'tài liệu'), (17.4, 'funnel', DARK, 'tinh lọc')]
    for cx, kind, col, lab in xs:
        L.icon(sl, kind, cx, y0, 1.15, col, tint=WHITE)
        tb(sl, cx - 0.9, y0 - 1.05, 1.8, 0.4, lab, size=15, color=GRAY, bold=True, align='c')
    arrow(sl, nodes[2][0], nodes[2][1] - 0.42, 14.1, y0 + 0.62, RED, 2.25)
    arrow(sl, 14.72, y0, 15.13, y0, GRAY, 2.0)
    arrow(sl, 16.37, y0, 16.78, y0, GRAY, 2.0)
    arrow(sl, 17.4, y0 + 0.6, nodes[4][0] + 0.2, nodes[4][1] - 0.27, RED, 2.25)


def s_cover():
    sl = prs.slides.add_slide(BLANK)
    L.set_bg(sl, WHITE)
    cover_art(sl)
    tb(sl, ML, 1.75, 8.5, 0.45, 'BÁO CÁO MÔN HỌC MÁY VÀ KHAI PHÁ DỮ LIỆU', size=17, color=RED, bold=True,
       anchor='m')
    tb(sl, ML, 2.25, 8.5, 1.35, 'Search-o1', size=80, color=RED, bold=True, anchor='m')
    tb(sl, ML, 3.6, 8.0, 1.3, ['Mô hình suy luận lớn tăng cường', 'tìm kiếm tác tử'], size=30, color=DARK,
       bold=True, ls=1.0)
    pill(sl, ML, 5.05, 5.2, 0.62, 'và hướng phát triển HedgeGate', RED, size=20)
    tb(sl, ML, 6.35, 5.0, 0.9, [[('Giảng viên', {'color': GRAY, 'size': 15})],
                                [('PGS.TS Trần Trọng Hiếu', {'bold': True})]], size=19, color=DARK)
    tb(sl, ML, 7.45, 5.0, 1.6, [[('Nhóm thực hiện', {'color': GRAY, 'size': 15})],
                                'Nguyễn Sơn Tùng · 25007925', 'Võ Thị Thúy Ngân · 25007938',
                                'Nguyễn Trang Nhung · 25007863'], size=17, color=DARK)
    tb(sl, ML, 9.35, 5.0, 0.4, 'Trường ĐH Khoa học Tự nhiên – ĐHQGHN · 11/2026', size=14, color=GRAY)
    page_no(sl)
    sl.notes_slide.notes_text_frame.text = (
        'Đề tài: Search-o1 — mô hình suy luận lớn tăng cường tìm kiếm tác tử, và đề xuất cải tiến HedgeGate. '
        'Bài trình bày khoảng 12 phút, gồm ba phần: bài toán và Search-o1, kết quả thực nghiệm, HedgeGate.')


# ----------------------------------------------------------------- PHẦN 1
def s_problem():
    sl = content('Mô hình suy luận giỏi, nhưng tri thức thì tĩnh',
                 'LRM như o1, QwQ, R1 sinh chuỗi suy luận rất dài. Khi thiếu tri thức, mô hình tự đoán; một giả định '
                 'sai có thể lan truyền cả chuỗi. Trên GPQA diamond, QwQ-32B dùng “perhaps” hơn 30 lần mỗi lần suy '
                 'luận. RAG tiêu chuẩn chỉ tìm một lần theo câu hỏi, tài liệu lại dài và nhiễu.')
    p = panel(sl, ML, 2.1, 7.2, 7.6, fill=DARK)
    icon_png(sl, 'Message', ML + 0.6, 2.65, 1.0, 'White Icons')
    tb(sl, ML + 0.6, 3.9, 6.2, 2.0, '>30', size=120, color=WHITE, bold=True, anchor='m')
    tb(sl, ML + 0.6, 6.0, 6.2, 1.1, [[('lần từ ', {}), ('“perhaps”', {'color': 'FF6A88', 'bold': True}),
                                       (' trong mỗi lần suy luận', {})]], size=26, color=WHITE, bold=True)
    tb(sl, ML + 0.6, 7.6, 6.2, 1.2, 'QwQ-32B-Preview trên GPQA diamond: mô hình phải đoán khi thiếu tri thức',
       size=17, color='C9CDD3')
    x0 = ML + 7.8
    rows = [('Idea Bulb', 'Gặp khoảng trống tri thức', 'Mô hình tự giả định để suy luận tiếp'),
            ('Networking', 'Sai một bước, hỏng cả chuỗi', 'Giả định sai lan sang các bước sau'),
            ('Documents', 'RAG tiêu chuẩn chưa đủ', 'Chỉ tìm một lần; tài liệu Web dài và nhiễu')]
    for i, (ic, t, d) in enumerate(rows):
        y = 2.1 + i * 2.0
        icon_png(sl, ic, x0, y + 0.15, 1.05)
        tb(sl, x0 + 1.45, y + 0.05, XR - x0 - 1.45, 0.6, t, size=25, color=DARK, bold=True, anchor='m')
        tb(sl, x0 + 1.45, y + 0.7, XR - x0 - 1.45, 0.6, d, size=19, color=GRAY, anchor='m')
        if i < 2:
            hline(sl, x0, y + 1.7, XR, LINE, 1.0)
    tb(sl, x0, 8.35, XR - x0, 1.3, [[('Câu hỏi: ', {'color': RED}),
                                     ('khi nào nên tìm — và dùng kết quả tìm được ra sao?', {})]],
       size=24, color=DARK, bold=True, anchor='m')


def s_example():
    sl = content('Ba cách suy luận trên cùng một bài hóa GPQA',
                 'Câu hỏi đếm số nguyên tử C sau ba phản ứng từ trans-cinnamaldehyde; đáp án đúng là 11. Suy luận '
                 'trực tiếp đoán sai cấu trúc nên ra 10. RAG tác tử tìm đúng nhưng tài liệu dài làm rối mạch, ra 14. '
                 'Search-o1 tinh lọc tài liệu thành một câu đúng cấu trúc, ra 11.')
    tb(sl, ML, 1.72, CW, 0.5, [[('Đếm số nguyên tử C sau 3 phản ứng từ trans-cinnamaldehyde · ', {}),
                                ('đáp án đúng: 11', {'color': RED, 'bold': True})]], size=19, color=GRAY,
       anchor='m')
    cols = [('Suy luận trực tiếp', 'Idea Bulb', 'Không tìm kiếm', 'Tự đoán cấu trúc:\n“Perhaps … CH=CH-CO-CH₃”',
             '10 C', False),
            ('RAG tác tử', 'Documents', 'Tìm “structure of trans-cinnamaldehyde”',
             'Tài liệu dài, dư thừa chèn thẳng vào chuỗi', '14 C', False),
            ('Search-o1', 'Settings', 'Tìm “structure of trans-cinnamaldehyde”',
             'Reason-in-Documents rút gọn:\n“C₆H₅CH=CHCHO”', '11 C', True)]
    w, g = 5.6, (CW - 3 * 5.6) / 2
    for i, (t, ic, s1, s2, res, ok) in enumerate(cols):
        x = ML + i * (w + g)
        y = 2.5
        panel(sl, x, y, w, 7.25, fill=WHITE if ok else LIGHT, line=RED if ok else None, lw=2.0)
        icon_png(sl, ic, x + 0.45, y + 0.4, 0.95)
        tb(sl, x + 1.6, y + 0.4, w - 1.8, 0.95, t, size=26, color=RED if ok else DARK, bold=True, anchor='m')
        for j, s in enumerate((s1, s2)):
            yy = y + 1.7 + j * 1.85
            b = box(sl, x + 0.45, yy, w - 0.9, 1.45, fill=WHITE if not ok else LIGHT, line=None, shape='rrect',
                    radius=0.15)
            shape_text(b, s.split('\n'), size=19, color=DARK, margin=0.15)
            arrow(sl, x + w / 2, yy + 1.48, x + w / 2, yy + 1.82, GRAY, 2.0)
        rb = box(sl, x + 0.45, y + 5.45, w - 0.9, 1.35, fill=RED if ok else WHITE, line=None if ok else LINE,
                 lw=1.25, shape='rrect', radius=0.15)
        shape_text(rb, [[(res + '  ', {'size': 34}), ('✓' if ok else '✗', {'size': 28})]],
                   color=WHITE if ok else GRAY, bold=True)


def s_method():
    sl = content('Search-o1 = RAG tác tử + Reason-in-Documents',
                 'Mô hình tự viết truy vấn giữa hai thẻ đặc biệt ngay trong chuỗi suy luận. Hệ thống dừng sinh, tìm web, '
                 'rồi dùng chính LRM tinh lọc tài liệu thành vài câu súc tích trước khi chèn lại. Không cần huấn luyện '
                 'thêm, chỉ dùng chỉ dẫn.')
    steps = [('Idea Bulb', 'Suy luận', 'LRM sinh chuỗi suy luận dài'),
             ('Message', 'Tự viết truy vấn', 'khi thiếu tri thức'),
             ('Networking', 'Tìm web', 'lấy top-k trang'),
             ('Settings', 'Tinh lọc', 'Reason-in-Documents'),
             ('Note', 'Chèn & tiếp tục', 'lặp lại khi cần')]
    n = len(steps)
    w, g = 3.0, (CW - 5 * 3.0) / 4
    for i, (ic, t, d) in enumerate(steps):
        x = ML + i * (w + g)
        hot = (i == 3)
        panel(sl, x, 2.15, w, 3.55, fill=PINK if hot else LIGHT)
        icon_png(sl, ic, x + w / 2 - 0.55, 2.55, 1.1)
        tb(sl, x + 0.15, 3.9, w - 0.3, 0.6, t, size=23, color=RED if hot else DARK, bold=True, align='c',
           anchor='m')
        tb(sl, x + 0.15, 4.55, w - 0.3, 0.8, d, size=17, color=GRAY, align='c')
        if i < n - 1:
            arrow(sl, x + w + 0.08, 3.9, x + w + g - 0.08, 3.9, GRAY, 2.25)
    # vòng lặp quay lại
    xs, xe = ML + w / 2, ML + 4 * (w + g) + w / 2
    for (x1, y1, x2, y2, h) in [(xe, 5.7, xe, 6.05, False), (xe, 6.05, xs, 6.05, False), (xs, 6.05, xs, 5.75, True)]:
        arrow(sl, x1, y1, x2, y2, GRAY, 2.0, head=h, dash=True)
    tb(sl, (xs + xe) / 2 - 2, 6.08, 4, 0.4, 'lặp nhiều lần trong một phiên', size=15, color=GRAY, align='c')
    cards = [('Tài liệu dài → vài câu súc tích', 'Đọc theo ngữ cảnh suy luận và truy vấn, giữ chuỗi chính ngắn, ít nhiễu'),
             ('Không cần huấn luyện', 'Điều khiển hoàn toàn bằng chỉ dẫn; dùng được cho nhiều LRM khác nhau')]
    cw2 = (CW - 0.5) / 2
    for i, (t, d) in enumerate(cards):
        x = ML + i * (cw2 + 0.5)
        panel(sl, x, 6.9, cw2, 2.75, fill=WHITE, line=LINE)
        box(sl, x + 0.45, 7.35, 0.16, 1.85, fill=RED if i == 0 else DARK, shape='rrect', adj=[0.5])
        tb(sl, x + 0.9, 7.25, cw2 - 1.3, 0.7, t, size=24, color=DARK, bold=True, anchor='m')
        tb(sl, x + 0.9, 8.0, cw2 - 1.3, 1.3, d, size=18, color=GRAY)


# ----------------------------------------------------------------- PHẦN 2
def s_paper():
    sl = content('Kết quả gốc: lợi ích lớn nhất ở hỏi đáp nhiều bước',
                 'Chênh lệch giữa Search-o1 và suy luận trực tiếp với QwQ-32B theo số liệu công bố. Hỏi đáp nhiều bước '
                 'tăng 7.6 đến 23.6 điểm EM; GPQA tăng 5.5; toán tăng 2.5 đến 3.4; LiveCodeBench không tăng. Bài báo '
                 'chỉ chạy một lần, không có khoảng tin cậy.')
    panel(sl, ML, 2.05, 11.3, 7.65, fill=WHITE, line=LINE)
    tb(sl, ML + 0.45, 2.25, 10.5, 0.5, 'Search-o1 − suy luận trực tiếp (điểm · QwQ-32B)', size=18, color=GRAY,
       bold=True, anchor='m')
    cats = ['2WikiMultihopQA', 'HotpotQA', 'Bamboogle', 'MuSiQue', 'GPQA', 'AIME24', 'MATH500', 'AMC23',
            'LiveCodeBench']
    vals = [23.6, 19.8, 17.6, 7.6, 5.5, 3.4, 3.2, 2.5, 0.0]
    bar_chart(sl, ML + 0.2, 2.8, 10.9, 6.8, cats, [('Mức tăng', vals, BASE)], horizontal=True, ymin=0, ymax=27,
              legend=False, show_val=False, fmt='+0.0;-0.0;0.0', gap=45, label_size=17, axis_size=17,
              point_colors={0: RED, 1: RED, 2: RED, 3: RED}, label_color=DARK)
    x0 = ML + 11.8
    items = [('+7.6 → +23.6', RED, 'điểm EM trên 4 bộ hỏi đáp nhiều bước'),
             ('+5.5', DARK, 'điểm trên GPQA (khoa học)'),
             ('0 → +3.4', GRAY, 'toán và lập trình: cải thiện khiêm tốn')]
    for i, (v, c, t) in enumerate(items):
        y = 2.05 + i * 2.62
        panel(sl, x0, y, XR - x0, 2.35, fill=LIGHT)
        tb(sl, x0 + 0.45, y + 0.25, XR - x0 - 0.7, 1.0, v, size=40, color=c, bold=True, anchor='m')
        tb(sl, x0 + 0.45, y + 1.3, XR - x0 - 0.7, 0.9, t, size=18, color=DARK)


def s_repro_qa():
    sl = content('Tái hiện với Qwen3-14B: hỏi đáp nhiều bước đúng chiều',
                 'Đề tài tái hiện ở quy mô thu nhỏ: Qwen3-14B-AWQ, Google qua Serper cho GPQA và Wikipedia cho hỏi đáp, '
                 '27 câu kiểm tra mỗi bộ. Search-o1 hơn suy luận trực tiếp ở cả bốn bộ, cùng chiều bản gốc. Sau hiệu '
                 'chỉnh Holm chưa chênh lệch nào đạt p < 0.05, gần nhất MuSiQue với p = 0.055.')
    panel(sl, ML, 2.05, 11.3, 7.65, fill=WHITE, line=LINE)
    tb(sl, ML + 0.45, 2.25, 10.5, 0.5, 'EM (%) trên 27 câu kiểm tra mỗi bộ', size=18, color=GRAY, bold=True,
       anchor='m')
    bar_chart(sl, ML + 0.2, 2.8, 10.9, 6.8, ['HotpotQA', '2Wiki', 'MuSiQue', 'Bamboogle'],
              [('Suy luận trực tiếp', [22.2, 22.2, 3.7, 37.0], BASE), ('Search-o1', [44.4, 44.4, 33.3, 44.4], RED)],
              ymin=0, ymax=55, gap=70, overlap=-5, label_size=17, axis_size=17, major=10, label_color=DARK)
    x0 = ML + 11.8
    panel(sl, x0, 2.05, XR - x0, 3.75, fill=DARK)
    tb(sl, x0 + 0.45, 2.4, XR - x0 - 0.8, 0.5, 'Search-o1 hơn ở cả 4 bộ', size=19, color='C9CDD3', bold=True)
    tb(sl, x0 + 0.45, 3.05, XR - x0 - 0.8, 1.3, '+7.4 → +29.6', size=46, color=WHITE, bold=True, anchor='m')
    tb(sl, x0 + 0.45, 4.5, XR - x0 - 0.8, 0.6, 'điểm EM so với suy luận trực tiếp', size=18, color='C9CDD3')
    panel(sl, x0, 6.05, XR - x0, 3.65, fill=PINK)
    tb(sl, x0 + 0.45, 6.4, XR - x0 - 0.8, 0.55, 'Nhưng mẫu còn nhỏ', size=22, color=RED, bold=True)
    tb(sl, x0 + 0.45, 7.05, XR - x0 - 0.8, 2.3, 'Sau hiệu chỉnh Holm chưa có chênh lệch nào đạt p < 0.05 '
       '(gần nhất: MuSiQue, p = 0.055)', size=19, color=DARK)


def s_repro_gpqa():
    sl = content('Trên GPQA, mô hình hiếm khi tự tìm kiếm',
                 'Trên 50 câu GPQA, suy luận trực tiếp đạt 76%, Search-o1 chỉ 68%. Nguyên nhân khả dĩ: Qwen3 chỉ tự '
                 'sinh truy vấn ở 5 trên 50 câu, trong khi ở hỏi đáp là 70 đến 100% số câu. Mô hình biết tìm khi tra '
                 'cứu sự kiện, nhưng gần như bỏ qua công cụ với câu hỏi chuyên môn — đây là điểm xuất phát của HedgeGate.')
    tb(sl, ML, 2.0, 7.4, 0.5, 'Độ chính xác trên 50 câu GPQA', size=18, color=GRAY, bold=True, anchor='m')
    rows = [('Suy luận trực tiếp', 76.0, BASE), ('RAG tiêu chuẩn', 74.0, BASE), ('Search-o1', 68.0, RED)]
    for i, (n, v, c) in enumerate(rows):
        y = 2.75 + i * 1.55
        tb(sl, ML, y, 5.0, 0.55, n, size=21, color=DARK, bold=(c == RED), anchor='m')
        tb(sl, ML + 5.2, y, 2.2, 0.55, '%.0f%%' % v, size=30, color=RED if c == RED else DARK, bold=True,
           align='r', anchor='m')
        box(sl, ML, y + 0.7, 7.4, 0.32, fill=LIGHT, shape='rrect', adj=[0.5])
        box(sl, ML, y + 0.7, 7.4 * v / 100, 0.32, fill=c, shape='rrect', adj=[0.5])
    panel(sl, ML, 7.55, 7.4, 2.15, fill=LIGHT)
    tb(sl, ML + 0.45, 7.75, 2.6, 1.75, '−8', size=60, color=RED, bold=True, anchor='m')
    tb(sl, ML + 2.8, 7.85, 4.4, 0.7, 'điểm: Search-o1 so với trực tiếp', size=20, color=DARK, bold=True,
       anchor='m')
    tb(sl, ML + 2.8, 8.55, 4.4, 0.9, 'KTC 95% [−22, +6] — chứa 0, chưa kết luận được', size=16, color=GRAY)
    x0 = ML + 8.3
    panel(sl, x0, 2.0, XR - x0, 7.7, fill=LIGHT)
    tb(sl, x0 + 0.5, 2.3, XR - x0 - 1.0, 0.6, 'Câu có truy vấn tự phát', size=22, color=DARK, bold=True, anchor='m')
    searched = {3, 11, 22, 31, 44}
    d, sp = 0.5, 0.72
    gx = x0 + 0.55
    for k in range(50):
        r, c = divmod(k, 10)
        box(sl, gx + c * sp, 3.2 + r * sp, d, d, fill=RED if k in searched else 'D5D9DE', shape='oval')
    tb(sl, gx, 6.95, 7.4, 0.6, [[('GPQA: ', {'color': GRAY}), ('5 / 50 câu (10%)', {'color': RED, 'bold': True})]],
       size=22, color=DARK, anchor='m')
    tb(sl, gx, 7.55, 7.4, 0.6, [[('Hỏi đáp: ', {'color': GRAY}), ('70–100% số câu', {'bold': True})]], size=22,
       color=DARK, anchor='m')
    box(sl, gx, 8.4, XR - gx - 0.5, 1.0, fill=WHITE, shape='rrect', radius=0.15)
    tb(sl, gx + 0.3, 8.4, XR - gx - 1.1, 1.0, [[('→ Khoảng trống: ', {'color': RED, 'bold': True}),
                                                ('mô hình ít tự tìm với câu hỏi chuyên môn', {'bold': True})]],
       size=19, color=DARK, anchor='m')


# ----------------------------------------------------------------- PHẦN 3
def s_hedgegate():
    sl = content('HedgeGate: chủ động tìm kiếm khi mô hình do dự',
                 'HedgeGate đọc chuỗi suy luận trong lúc mô hình viết. Sau mỗi khối 768 token, nó đo mật độ từ do dự '
                 'như perhaps, maybe, I think trên hai đoạn gần nhất. Vượt ngưỡng 36.4 từ trên 1 000 từ thì chèn câu '
                 'gợi ý để mô hình tự viết truy vấn, rồi xử lý như Search-o1. Không huấn luyện, coi mô hình là hộp đen.')
    panel(sl, ML, 1.95, CW, 1.45, fill=PINK)
    icon_png(sl, 'Idea Bulb', ML + 0.45, 2.17, 1.0)
    tb(sl, ML + 1.75, 1.95, CW - 2.2, 1.45,
       [[('Ý tưởng: ', {'color': RED, 'bold': True}),
         ('khi người giải viết “có lẽ”, “tôi không chắc”… đó thường là lúc nên tra cứu.', {'italic': True})]],
       size=23, color=DARK, anchor='m')
    steps = [('Sinh khối', '≤ 768 token', None),
             ('Đo mật độ do dự', '“perhaps”, “maybe”, “I think”…', None),
             ('Vượt ngưỡng?', 'τ = 36.4 từ / 1 000 từ', RED),
             ('Chèn câu gợi ý', '“…Let me verify it with a quick search.”', None),
             ('Mô hình tự viết truy vấn', '→ tìm & tinh lọc như Search-o1', None)]
    n = len(steps)
    w, g = 3.05, (CW - 5 * 3.05) / 4
    for i, (t, d, acc) in enumerate(steps):
        x = ML + i * (w + g)
        b = panel(sl, x, 4.0, w, 3.15, fill=WHITE, line=acc or LINE, lw=2.0 if acc else 1.0)
        tb(sl, x + 0.25, 4.15, 1.0, 0.75, '%d' % (i + 1), size=34, color=RED if acc else BASE, bold=True,
           anchor='m')
        tb(sl, x + 0.25, 4.95, w - 0.5, 0.95, t, size=22, color=RED if acc else DARK, bold=True, anchor='t')
        tb(sl, x + 0.25, 5.9, w - 0.5, 1.15, d, size=18, color=GRAY)
        if i < n - 1:
            arrow(sl, x + w + 0.06, 5.55, x + w + g - 0.06, 5.55, GRAY, 2.25)
    tb(sl, ML, 7.35, 4.0, 0.5, 'Thiết kế', size=18, color=GRAY, bold=True, anchor='m')
    feats = [('Lock', 'Không huấn luyện', 'mô hình nền là hộp đen'),
             ('Target', 'Ngưỡng cố định trên dev', 'giả thuyết đăng ký trước'),
             ('Paper', 'Lọc truy vấn gần trùng', 'cosine ≥ 0.8 → không tìm lại')]
    w3 = (CW - 1.0) / 3
    for i, (ic, t, d) in enumerate(feats):
        x = ML + i * (w3 + 0.5)
        panel(sl, x, 7.95, w3, 1.75, fill=LIGHT)
        icon_png(sl, ic, x + 0.4, 8.35, 0.95)
        tb(sl, x + 1.6, 8.15, w3 - 1.8, 0.65, t, size=21, color=DARK, bold=True, anchor='m')
        tb(sl, x + 1.6, 8.8, w3 - 1.8, 0.6, d, size=17, color=GRAY, anchor='m')


def s_signal():
    sl = content('Tín hiệu do dự có thật sự mang thông tin?',
                 'E2 dùng lại vết suy luận: mật độ do dự dự báo câu sai với AUROC 0.74 trên GPQA, nhưng riêng độ dài vết '
                 'đã đạt 0.69. Nó báo trước lần mô hình tự tìm với AUROC 0.80 trên GPQA, dù chỉ có 8 nhãn dương. E3 ép '
                 'tìm tại chỗ do dự cao có lợi hơn chỗ do dự thấp 6.2 điểm, nhưng mới có 16 câu nên chưa kết luận được.')
    tiles = [('E2', '0.74', 'AUROC dự báo câu trả lời sai (GPQA)', 'Độ dài vết đã đạt 0.69 → phần thêm nhỏ', DARK),
             ('E2', '0.80', 'AUROC báo trước lần mô hình tự tìm (GPQA)', 'Chỉ 8 nhãn dương — hỏi đáp: 0.54', RED),
             ('E3', '+6.2', 'điểm: ép tìm ở chỗ do dự cao lợi hơn chỗ thấp', '16 câu, KTC chứa 0 → chưa xác nhận', DARK)]
    w, g = 5.6, (CW - 3 * 5.6) / 2
    for i, (e, v, t, d, c) in enumerate(tiles):
        x = ML + i * (w + g)
        hot = c == RED
        panel(sl, x, 2.05, w, 5.0, fill=DARK if hot else LIGHT)
        pill(sl, x + 0.5, 2.5, 1.0, 0.55, e, RED, size=17, fill=RED if hot else PINK, tcolor=WHITE if hot else RED)
        tb(sl, x + 0.5, 3.25, w - 1.0, 1.7, v, size=78, color=WHITE if hot else DARK, bold=True, anchor='m')
        tb(sl, x + 0.5, 5.0, w - 1.0, 1.0, t, size=20, color=WHITE if hot else DARK, bold=True)
        tb(sl, x + 0.5, 6.1, w - 1.0, 0.75, d, size=16, color='C9CDD3' if hot else GRAY)
    panel(sl, ML, 7.4, CW, 2.3, fill=WHITE, line=LINE)
    tb(sl, ML + 0.5, 7.55, 9.0, 0.5, 'Mật độ do dự quanh một lần tự tìm (GPQA, từ / 1 000 từ)', size=18, color=GRAY,
       bold=True, anchor='m')
    pts = [('các đoạn trước', 10.0, BASE), ('ngay trước truy vấn', 15.4, RED), ('sau khi có kết quả', 2.2, BASE)]
    bx = ML + 0.5
    for i, (lab, v, c) in enumerate(pts):
        x = bx + i * 5.9
        tb(sl, x, 8.15, 2.6, 0.5, lab, size=17, color=DARK, anchor='m')
        box(sl, x + 2.65, 8.25, 2.3 * v / 15.4, 0.34, fill=c, shape='rrect', adj=[0.5])
        tb(sl, x + 2.75 + 2.3 * v / 15.4, 8.1, 0.9, 0.6, '%.1f' % v, size=20, color=RED if c == RED else DARK,
           bold=True, anchor='m')
    tb(sl, bx, 8.85, 17, 0.6, 'Do dự tăng ngay trước khi mô hình tự tìm, rồi giảm mạnh sau khi có kết quả', size=17,
       color=GRAY, italic=True, anchor='m')


def s_e4():
    sl = content('E4: HedgeGate gần mức suy luận trực tiếp nhất',
                 'Trên 50 câu GPQA, HedgeGate đạt 72%, hơn Search-o1 4 điểm và hơn bộ kích hoạt ngẫu nhiên có cùng số '
                 'lần kích hoạt kỳ vọng 8 điểm. p sau Holm là 0.79 và 0.44 nên cần mẫu lớn hơn. Suy luận trực tiếp vẫn '
                 'cao nhất (76%). Đổi lại, thời gian trung vị tăng khoảng 2.1 lần, chủ yếu do Reason-in-Documents.')
    panel(sl, ML, 2.05, 10.6, 7.65, fill=WHITE, line=LINE)
    tb(sl, ML + 0.45, 2.25, 10, 0.5, 'Độ chính xác (%) · 50 câu GPQA kiểm tra', size=18, color=GRAY, bold=True,
       anchor='m')
    bar_chart(sl, ML + 0.2, 2.8, 10.2, 6.8, ['Trực tiếp', 'Search-o1', 'HedgeGate', 'Ngẫu nhiên'],
              [('Độ chính xác', [76.0, 68.0, 72.0, 64.0], BASE)], ymin=0, ymax=90, legend=False, fmt='0',
              gap=55, label_size=22, axis_size=18, point_colors={1: DARK, 2: RED}, major=20, label_color=DARK)
    x0 = ML + 11.1
    items = [('+4', 'điểm so với Search-o1', 'KTC [−10, +18] · p Holm 0.79', RED, DARK),
             ('+8', 'điểm so với ngẫu nhiên', 'cùng số lần kích hoạt · p Holm 0.44', DARK, LIGHT),
             ('×2.1', 'thời gian mỗi câu', 'chủ yếu do Reason-in-Documents', DARK, LIGHT)]
    for i, (v, t, d, c, f) in enumerate(items):
        y = 2.05 + i * 2.62
        dark = f == DARK
        panel(sl, x0, y, XR - x0, 2.35, fill=f)
        tb(sl, x0 + 0.45, y + 0.2, 2.6, 1.95, v, size=50, color=WHITE if dark else c, bold=True, anchor='m')
        tb(sl, x0 + 3.1, y + 0.45, XR - x0 - 3.4, 0.7, t, size=21, color=WHITE if dark else DARK, bold=True,
           anchor='m')
        tb(sl, x0 + 3.1, y + 1.15, XR - x0 - 3.4, 0.9, d, size=16, color='C9CDD3' if dark else GRAY)


def s_goal():
    sl = content('Đề tài làm gì?',
                 'Đề tài đi theo hai bước. Bước một: tái hiện Search-o1 ở quy mô thu nhỏ với mô hình nền mới, đánh giá '
                 'bằng khoảng tin cậy và kiểm định thống kê thay vì chỉ so điểm trung bình. Bước hai: đề xuất HedgeGate, '
                 'kích hoạt tìm kiếm theo từ do dự, kiểm chứng bằng ba thí nghiệm có giả thuyết đăng ký trước.')
    steps = [('Presentation', 'BƯỚC 1', 'Tái hiện Search-o1 (E1)',
              ['Mô hình nền mới: Qwen3-14B-AWQ', 'Kiểm định: bootstrap + McNemar–Holm']),
             ('Idea Bulb', 'BƯỚC 2', 'Đề xuất HedgeGate (E2–E4)',
              ['Kích hoạt tìm kiếm theo từ do dự', 'Giả thuyết đăng ký trước, ngưỡng cố định'])]
    w = (CW - 1.3) / 2
    for i, (ic, lab, t, bl) in enumerate(steps):
        x = ML + i * (w + 1.3)
        hot = i == 1
        panel(sl, x, 2.05, w, 4.6, fill=PINK if hot else LIGHT)
        icon_png(sl, ic, x + 0.55, 2.5, 1.2)
        pill(sl, x + 2.05, 2.62, 1.6, 0.55, lab, RED, size=16, fill=RED if hot else WHITE,
             tcolor=WHITE if hot else RED)
        tb(sl, x + 2.05, 3.2, w - 2.4, 0.75, t, size=27, color=DARK, bold=True, anchor='m')
        tb(sl, x + 0.6, 4.35, w - 1.1, 2.2, [{'r': [b], 'bullet': True, 'sa': 16} for b in bl], size=24,
           color=DARK, bullet_color=RED)
    box(sl, ML + w + 0.3, 4.05, 0.7, 0.6, fill=BASE, shape='rarrow')
    tb(sl, ML, 7.05, 10, 0.5, 'Nền tảng cho cả hai bước', size=18, color=GRAY, bold=True, anchor='m')
    base = [('Documents', 'Hệ thống hóa lý thuyết'), ('Settings', 'Đối chiếu bài báo với mã nguồn'),
            ('Calculator', 'Phân tích lại kết quả công bố')]
    w3 = (CW - 1.0) / 3
    for i, (ic, t) in enumerate(base):
        x = ML + i * (w3 + 0.5)
        panel(sl, x, 7.65, w3, 2.05, fill=WHITE, line=LINE)
        icon_png(sl, ic, x + 0.45, 8.2, 0.95)
        tb(sl, x + 1.65, 7.65, w3 - 1.9, 2.05, t, size=21, color=DARK, bold=True, anchor='m')


def s_setup():
    sl = content('Tái hiện: thu nhỏ để vừa tài nguyên tính toán',
                 'Do giới hạn tài nguyên, đề tài đổi mô hình nền, công cụ tìm kiếm và thu nhỏ tập kiểm tra. Vì vậy chỉ '
                 'so thứ tự và chiều chênh lệch giữa các phương pháp, không so giá trị tuyệt đối với bài báo. Mọi tiêu '
                 'chí thành công được cố định trước khi chạy tập kiểm tra.')
    tb(sl, ML + 3.4, 1.95, 5.6, 0.5, 'Bài báo gốc', size=18, color=GRAY, bold=True, anchor='m')
    tb(sl, ML + 10.3, 1.95, 7.0, 0.5, 'Tái hiện của đề tài', size=18, color=RED, bold=True, anchor='m')
    rows = [('Location', 'Mô hình nền', 'QwQ-32B-Preview', 'Qwen3-14B-AWQ · 2 GPU T4'),
            ('Networking', 'Tìm kiếm', 'Bing + Jina Reader', 'Google (Serper) · Wikipedia'),
            ('Paper', 'Tập kiểm tra', 'GPQA 198 câu · hỏi đáp ≤ 500 câu', '50 câu GPQA · 27 câu mỗi bộ'),
            ('Calculator', 'Đánh giá', 'Một lần chạy, không KTC', 'KTC bootstrap + McNemar–Holm')]
    for i, (ic, lab, a, b) in enumerate(rows):
        y = 2.6 + i * 1.45
        icon_png(sl, ic, ML, y + 0.2, 0.85)
        tb(sl, ML + 1.15, y, 2.2, 1.2, lab, size=20, color=DARK, bold=True, anchor='m')
        bx = box(sl, ML + 3.4, y, 5.9, 1.2, fill=LIGHT, shape='rrect', radius=0.15)
        shape_text(bx, a, size=19, color=GRAY, align='l', margin=0.3)
        box(sl, ML + 9.45, y + 0.4, 0.6, 0.42, fill=BASE, shape='rarrow')
        bx = box(sl, ML + 10.3, y, XR - ML - 10.3, 1.2, fill=WHITE, line=RED, lw=1.5, shape='rrect', radius=0.15)
        shape_text(bx, b, size=20, color=DARK, bold=True, align='l', margin=0.3)
    band = box(sl, ML, 8.6, CW, 1.1, fill=DARK, shape='rrect', radius=0.15)
    shape_text(band, [[('Chỉ so chiều chênh lệch ', {'color': 'FF6A88'}),
                       ('giữa các phương pháp — không so giá trị tuyệt đối với bài báo', {})]], size=21,
               color=WHITE, bold=True, align='l', margin=0.45)


def s_cost():
    sl = content('Cái giá của tìm kiếm — điều bài báo chưa đo',
                 'Bài báo gốc không báo cáo số token hay thời gian. Khi đo: tính cả Reason-in-Documents, tổng token gấp '
                 '1.3 đến 2.1 lần; thời gian trung vị mỗi câu ở hỏi đáp gấp 18 đến 47 lần suy luận trực tiếp. Ngoài ra '
                 'chỉ 66 trên 318 thẻ truy vấn nằm trong khối suy nghĩ: Qwen3 thường nghĩ xong rồi mới tìm, khác giả '
                 'định của Search-o1.')
    tiles = [('Coin', '×1.3–2.1', 'tổng token mỗi câu', 'khi tính cả Reason-in-Documents (hỏi đáp)'),
             ('Calculator', '×18–47', 'thời gian mỗi câu', 'so với suy luận trực tiếp (hỏi đáp, trung vị)'),
             ('Message', '66 / 318', 'thẻ truy vấn nằm trong <think>', 'Qwen3 thường nghĩ xong rồi mới tìm')]
    w, g = 5.6, (CW - 3 * 5.6) / 2
    for i, (ic, v, t, d) in enumerate(tiles):
        x = ML + i * (w + g)
        hot = i == 1
        panel(sl, x, 2.05, w, 5.9, fill=DARK if hot else LIGHT)
        icon_png(sl, ic, x + 0.5, 2.5, 1.1, 'White Icons' if hot else 'Dark Duo-Tone')
        tb(sl, x + 0.5, 3.9, w - 1.0, 1.6, v, size=64, color=WHITE if hot else RED, bold=True, anchor='m')
        tb(sl, x + 0.5, 5.6, w - 1.0, 0.7, t, size=23, color=WHITE if hot else DARK, bold=True, anchor='m')
        tb(sl, x + 0.5, 6.35, w - 1.0, 1.3, d, size=18, color='C9CDD3' if hot else GRAY)
    band = box(sl, ML, 8.35, CW, 1.35, fill=PINK, shape='rrect', radius=0.15)
    shape_text(band, [[('Mỗi lần tìm = ', {'color': RED}),
                       ('+1 lần gọi API tìm kiếm  ·  +1 lần tải trang  ·  +1 lượt sinh Reason-in-Documents', {})]],
               size=21, color=DARK, bold=True, align='l', margin=0.45)


def s_novelty():
    sl = content('HedgeGate khác gì các công trình gần nhất?',
                 'Các thành phần đều có tiền lệ: đo độ bất định bằng từ do dự như SELFDOUBT, dùng từ do dự kích hoạt '
                 'hành động như TrigReason, học khi nào truy xuất như ReaLM-Retrieve hay Probe&Prefill. Điểm mới là cách '
                 'kết hợp: từ do dự của LRM kích hoạt tìm kiếm web, không huấn luyện, trong vòng lặp kiểu Search-o1, '
                 'có đối chứng ngẫu nhiên.')
    Y = {'t': '✓', 'color': RED, 'bold': True, 'size': 24}
    N = {'t': '—', 'color': BASE, 'size': 22}
    P = {'t': '(✓)', 'color': RED, 'size': 20}
    Q = {'t': '?', 'color': GRAY, 'bold': True, 'size': 22}
    hi = {'fill': PINK}
    rows = [['Công trình', 'Tín hiệu', 'Không huấn luyện', 'Hộp đen', 'Tìm web', 'Trong Search-o1'],
            ['ReaLM-Retrieve', 'độ tự tin, đếm từ do dự', N, P, N, N],
            ['TrigReason', 'từ do dự', P, Y, N, N],
            ['SELFDOUBT', 'tỉ số do dự / kiểm tra', Y, Y, N, N],
            ['Probe&Prefill', 'trạng thái ẩn', N, N, Q, Y],
            [dict(t='HedgeGate', bold=True, color=RED, **hi), dict(t='mật độ từ do dự', bold=True, **hi),
             dict(Y, **hi), dict(Y, **hi), dict(Y, **hi), dict(Y, **hi)]]
    table(sl, ML, 2.05, [3.6, 4.9, 2.6, 2.1, 2.1, 2.5], rows, row_h=0.95, size=20, header_fill=DARK,
          aligns=['l', 'l', 'c', 'c', 'c', 'c'], bold_cols=(0,), header_size=18)
    tb(sl, ML, 7.85, CW, 0.45, '✓ có · — không · (✓) suy ra từ mô tả trong bài · ? bài không nêu rõ', size=15,
       color=GRAY, anchor='m')
    band = box(sl, ML, 8.5, CW, 1.2, fill=DARK, shape='rrect', radius=0.15)
    shape_text(band, [[('Điểm mới: ', {'color': 'FF6A88'}),
                       ('từ do dự của LRM → tìm web, không huấn luyện, trong vòng lặp Search-o1, có đối chứng ngẫu nhiên',
                        {})]], size=20, color=WHITE, bold=True, align='l', margin=0.45)


def s_conclusion():
    sl = content('Kết luận',
                 'Ba kết luận: lợi ích của Search-o1 tập trung ở hỏi đáp nhiều bước và khoa học; khi đổi mô hình nền, '
                 'hiệu quả phụ thuộc vào việc mô hình có chịu tự tìm hay không; tín hiệu do dự là ứng viên rẻ để quyết '
                 'định khi nào tìm, nhưng cần mẫu lớn hơn để khẳng định.')
    pts = [('Award', '01', 'Search-o1', 'Có lợi nhất ở hỏi đáp nhiều bước và khoa học; toán, lập trình chỉ tăng nhẹ'),
           ('Settings', '02', 'Tái hiện', 'Với Qwen3-14B, hiệu quả phụ thuộc việc mô hình có chịu tự tìm kiếm'),
           ('Idea Bulb', '03', 'HedgeGate', 'Từ do dự là tín hiệu rẻ để quyết định khi nào tìm')]
    w, g = 5.6, (CW - 3 * 5.6) / 2
    for i, (ic, n, t, d) in enumerate(pts):
        x = ML + i * (w + g)
        hot = i == 2
        panel(sl, x, 2.05, w, 5.75, fill=PINK if hot else LIGHT)
        icon_png(sl, ic, x + 0.5, 2.5, 1.15)
        tb(sl, x + w - 2.0, 2.45, 1.5, 1.2, n, size=54, color=RED if hot else BASE, bold=True, align='r',
           anchor='m')
        tb(sl, x + 0.5, 4.0, w - 1.0, 0.8, t, size=28, color=RED if hot else DARK, bold=True, anchor='m')
        tb(sl, x + 0.5, 4.95, w - 1.0, 2.7, d, size=25, color=DARK, ls=1.1)
    band = box(sl, ML, 8.25, CW, 1.45, fill=DARK, shape='rrect', radius=0.15)
    shape_text(band, [[('Tín hiệu do dự: ', {'color': 'FF6A88'}),
                       ('ứng viên rẻ và hợp lý để quyết định khi nào tìm kiếm — cần mẫu lớn hơn để khẳng định', {})]],
               size=22, color=WHITE, bold=True, align='l', margin=0.5)


def s_limits():
    sl = content('Hạn chế và hướng phát triển',
                 'Hạn chế chính là cỡ mẫu nhỏ, nhãn tự giám sát chỉ là proxy, bộ từ do dự phụ thuộc mô hình nền, và '
                 'trên GPQA suy luận trực tiếp vẫn cao nhất. Bước tiếp theo: mở rộng E4, giảm chi phí tinh lọc, thử '
                 'học tăng cường thu nhỏ và mở rộng sang tiếng Việt.')
    tb(sl, ML, 1.95, 10, 0.55, 'Hạn chế', size=22, color=RED, bold=True, anchor='m')
    lims = [('Lock', 'Cỡ mẫu nhỏ (50 và 27 câu) → khoảng tin cậy rộng'),
            ('Target', 'Nhãn tự giám sát chỉ là proxy (8 nhãn dương trên GPQA)'),
            ('Message', 'Bộ từ do dự phụ thuộc mô hình nền'),
            ('Presentation', 'GPQA: suy luận trực tiếp vẫn cao nhất (76%)')]
    for i, (ic, t) in enumerate(lims):
        y = 2.7 + i * 1.75
        icon_png(sl, ic, ML, y + 0.2, 0.95)
        tb(sl, ML + 1.4, y, 9.6, 1.35, t, size=22, color=DARK, anchor='m')
        if i < 3:
            hline(sl, ML + 1.4, y + 1.55, ML + 11.0, LINE, 1.0)
    x0 = ML + 11.9
    panel(sl, x0, 1.95, XR - x0, 7.75, fill=DARK)
    icon_png(sl, 'Direction', x0 + 0.5, 2.35, 0.95, 'White Icons')
    tb(sl, x0 + 1.65, 2.35, XR - x0 - 2.0, 0.95, 'Hướng tiếp theo', size=24, color=WHITE, bold=True, anchor='m')
    nxt = [('Mở rộng E4', 'hỏi đáp, đối chứng, mẫu lớn hơn'),
           ('Search-o1-Lite', 'bộ tinh lọc nhẹ để giảm chi phí'),
           ('Học tăng cường thu nhỏ', 'mô hình 1.5B, GRPO + LoRA'),
           ('Tiếng Việt', 'VIMQA, UIT-ViQuAD 2.0')]
    for i, (t, d) in enumerate(nxt):
        y = 3.75 + i * 1.45
        tb(sl, x0 + 0.5, y, 0.8, 0.6, '%02d' % (i + 1), size=22, color='FF6A88', bold=True, anchor='m')
        tb(sl, x0 + 1.4, y, XR - x0 - 1.8, 0.6, t, size=21, color=WHITE, bold=True, anchor='m')
        tb(sl, x0 + 1.4, y + 0.58, XR - x0 - 1.8, 0.55, d, size=16, color='C9CDD3', anchor='m')


# ----------------------------------------------------------------- SLIDE BỔ SUNG
def s_lrm():
    sl = content('Từ LLM đến mô hình suy luận lớn (LRM)',
                 'LLM lưu tri thức tĩnh trong tham số. Chain-of-Thought cho mô hình suy luận từng bước. LRM như o1, QwQ, '
                 'R1 dùng thêm tính toán lúc suy luận và học tăng cường quy mô lớn để sinh chuỗi rất dài. Ba hạn chế: '
                 'thiếu tri thức, suy nghĩ quá mức, và đọc tài liệu dài kém hơn — động lực của Search-o1.')
    steps = [('Documents', 'LLM', 'Tri thức nằm tĩnh trong tham số', 3.2),
             ('Note', 'CoT', 'Chain-of-Thought: suy luận từng bước trước khi trả lời', 4.9),
             ('Idea Bulb', 'LRM', 'Thêm tính toán lúc suy luận, RL quy mô lớn, chuỗi suy luận rất dài', 6.6)]
    w, g, bottom = 3.7, 0.3, 9.7
    for i, (ic, t, d, h) in enumerate(steps):
        x = ML + i * (w + g)
        y = bottom - h
        hot = i == 2
        panel(sl, x, y, w, h, fill=PINK if hot else LIGHT)
        icon_png(sl, ic, x + 0.45, y + 0.45, 1.0)
        tb(sl, x + 0.45, y + 1.65, w - 0.8, 0.7, t, size=27, color=RED if hot else DARK, bold=True, anchor='m')
        tb(sl, x + 0.45, y + 2.4, w - 0.8, 1.6, d, size=19, color=GRAY)
        if hot:
            for j, m in enumerate(['o1', 'QwQ', 'R1']):
                pill(sl, x + 0.45 + j * 1.0, y + h - 1.0, 0.85, 0.55, m, RED, size=16, fill=WHITE)
    tb(sl, ML, 2.05, 7.5, 0.6, 'Năng lực suy luận tăng dần', size=19, color=GRAY, bold=True, anchor='m')
    x0 = ML + 12.3
    panel(sl, x0, 2.05, XR - x0, 7.65, fill=DARK)
    tb(sl, x0 + 0.5, 2.4, XR - x0 - 1.0, 0.7, 'Hạn chế của LRM', size=26, color=WHITE, bold=True, anchor='m')
    lims = [('Thiếu tri thức', 'đoán khi không chắc, sai lan cả chuỗi'),
            ('Suy nghĩ quá mức', 'tốn token cả với câu rất dễ'),
            ('Đọc tài liệu dài kém', 'chèn tài liệu thô dễ gây nhiễu')]
    for i, (t, d) in enumerate(lims):
        y = 3.55 + i * 2.0
        tb(sl, x0 + 0.5, y, 0.9, 0.7, '%02d' % (i + 1), size=26, color='FF6A88', bold=True, anchor='m')
        tb(sl, x0 + 1.45, y, XR - x0 - 1.8, 0.7, t, size=23, color=WHITE, bold=True, anchor='m')
        tb(sl, x0 + 1.45, y + 0.7, XR - x0 - 1.8, 0.9, d, size=18, color='C9CDD3')


def s_rag():
    sl = content('Từ RAG tiêu chuẩn đến RAG tác tử',
                 'RAG tiêu chuẩn có luồng cố định: truy xuất một lần theo câu hỏi rồi sinh câu trả lời. RAG tác tử biến '
                 'truy xuất thành hành động mà mô hình tự gọi nhiều lần: khi nào tìm, tìm gì, khi nào dừng. Nhưng tài '
                 'liệu Web dài và nhiễu vẫn là vấn đề — Search-o1 giải bằng Reason-in-Documents.')
    w = (CW - 0.6) / 2
    panel(sl, ML, 2.05, w, 6.0, fill=LIGHT)
    tb(sl, ML + 0.5, 2.35, w - 1, 0.7, 'RAG tiêu chuẩn', size=26, color=DARK, bold=True, anchor='m')
    for i, t in enumerate(['Câu hỏi', 'Truy xuất một lần', 'Ghép tài liệu vào ngữ cảnh', 'Sinh câu trả lời']):
        y = 3.35 + i * 1.15
        b = box(sl, ML + 1.2, y, w - 2.4, 0.75, fill=WHITE, shape='rrect', adj=[0.5])
        shape_text(b, t, size=19, color=DARK, bold=True)
        if i < 3:
            arrow(sl, ML + w / 2, y + 0.78, ML + w / 2, y + 1.12, GRAY, 2.0)
    x = ML + w + 0.6
    panel(sl, x, 2.05, w, 6.0, fill=PINK)
    tb(sl, x + 0.5, 2.35, w - 1, 0.7, 'RAG tác tử', size=26, color=RED, bold=True, anchor='m')
    for cx, ic, t in [(x + 2.1, 'Idea Bulb', 'Suy luận'), (x + w - 2.1, 'Networking', 'Tìm kiếm')]:
        b = box(sl, cx - 0.9, 3.55, 1.8, 1.8, fill=WHITE, shape='oval')
        icon_png(sl, ic, cx - 0.55, 3.9, 1.1)
        tb(sl, cx - 1.3, 5.45, 2.6, 0.55, t, size=21, color=DARK, bold=True, align='c', anchor='m')
    arrow(sl, x + 3.1, 4.1, x + w - 3.1, 4.1, RED, 2.5)
    arrow(sl, x + w - 3.1, 4.8, x + 3.1, 4.8, GRAY, 2.5)
    tb(sl, x + 3.1, 3.55, w - 6.2, 0.5, 'sinh truy vấn', size=16, color=RED, align='c', anchor='m')
    tb(sl, x + 3.1, 4.85, w - 6.2, 0.5, 'chèn kết quả', size=16, color=GRAY, align='c', anchor='m')
    for j, t in enumerate(['Khi nào tìm', 'Tìm gì', 'Khi nào dừng']):
        pill(sl, x + 0.5 + j * ((w - 1.0) / 3), 6.55, (w - 1.0) / 3 - 0.2, 0.7, t, RED, size=18, fill=WHITE)
    band = box(sl, ML, 8.45, CW, 1.25, fill=DARK, shape='rrect', radius=0.15)
    shape_text(band, [[('Còn thiếu: ', {'color': 'FF6A88'}),
                       ('tài liệu Web dài và nhiễu thì dùng thế nào?  →  Reason-in-Documents', {})]], size=22,
               color=WHITE, bold=True, align='l', margin=0.45)


def s_rid():
    sl = content('Reason-in-Documents: tinh lọc hai giai đoạn',
                 'Mô-đun dùng chính LRM với chỉ dẫn riêng. Giai đoạn một phân tích tài liệu dựa trên chuỗi suy luận trước '
                 'và truy vấn hiện tại; giai đoạn hai viết phần “Final Information” ngắn gọn để chèn lại. Ưu điểm: không '
                 'huấn luyện, giữ chuỗi chính ngắn. Đổi lại: thêm một lượt sinh mỗi lần tìm và có thể tự suy diễn sai.')
    cx = ML + 5.3
    layers = [(10.6, LIGHT, DARK, 'Tài liệu thô', 'top-k trang Web, ~3 000 ký tự mỗi trang'),
              (8.6, 'FBD3DD', DARK, 'Giai đoạn 1 · phân tích', 'theo chuỗi suy luận trước + truy vấn hiện tại'),
              (6.6, RED, WHITE, 'Giai đoạn 2 · “Final Information”', 'vài câu ngắn gọn, đúng trọng tâm')]
    for i, (w, f, tc, t, d) in enumerate(layers):
        y = 2.05 + i * 2.0
        b = box(sl, cx - w / 2, y, w, 1.6, fill=f, shape='rrect', radius=0.2)
        shape_text(b, [{'r': [t], 'size': 23, 'bold': True}, {'r': [d], 'size': 18}], color=tc, margin=0.2)
        arrow(sl, cx, y + 1.63, cx, y + 1.97, GRAY, 2.25)
    b = box(sl, cx - 3.3, 8.05, 6.6, 0.95, fill=WHITE, line=RED, lw=2.0, shape='rrect', adj=[0.5])
    shape_text(b, 'Chèn vào chuỗi suy luận chính', size=21, color=RED, bold=True)
    tb(sl, cx - 5.3, 9.1, 10.6, 0.5, 'hoặc “No helpful information found.” nếu tài liệu không có ích', size=16,
       color=GRAY, align='c', anchor='m')
    x0 = ML + 11.3
    panel(sl, x0, 2.05, XR - x0, 4.3, fill=LIGHT)
    tb(sl, x0 + 0.5, 2.35, 5, 0.6, 'Ưu điểm', size=23, color=DARK, bold=True, anchor='m')
    tb(sl, x0 + 0.5, 3.1, XR - x0 - 0.9, 3.1,
       [{'r': [t], 'bullet': True, 'sa': 12} for t in
        ['Không cần huấn luyện thêm', 'Đọc theo ngữ cảnh suy luận, không chỉ truy vấn', 'Chuỗi suy luận chính ngắn, ít nhiễu']],
       size=20, color=DARK, bullet_color=RED)
    panel(sl, x0, 6.6, XR - x0, 3.1, fill=PINK)
    tb(sl, x0 + 0.5, 6.85, 5, 0.6, 'Đổi lại', size=23, color=RED, bold=True, anchor='m')
    tb(sl, x0 + 0.5, 7.55, XR - x0 - 0.9, 2.0,
       [{'r': [t], 'bullet': True, 'sa': 12} for t in ['+1 lượt sinh LRM mỗi lần tìm', 'Có thể tự suy diễn sai']],
       size=20, color=DARK, bullet_color=RED)


def s_ablation():
    sl = content('Đóng góp riêng của từng thành phần',
                 'Chênh lệch Pass@1 giữa các cấu hình cùng dùng QwQ-32B, tính từ bảng của bài báo. RAG tiêu chuẩn có thể '
                 'gây hại trên AIME24 và LiveCodeBench. Hàng Search-o1 so với RAgent gần như ablation của '
                 'Reason-in-Documents: chỉ rõ trên LiveCodeBench; +2.0 trên GPQA chỉ khoảng 4 câu.')
    cols = ['GPQA', 'MATH500', 'AMC23', 'AIME24', 'LCB', 'TB']
    rows = [('RAG so với trực tiếp', [0.5, 1.6, 0.0, -3.3, -8.9, -2.0]),
            ('RAgent so với trực tiếp', [3.5, 1.8, 2.5, 3.4, -6.2, 1.0]),
            ('Search-o1 so với RAgent', [2.0, 1.4, 0.0, 0.0, 6.2, 1.9]),
            ('Search-o1 so với trực tiếp', [5.5, 3.2, 2.5, 3.4, 0.0, 2.9])]
    lw = 5.0
    cw, cg = 2.0, (CW - lw - 6 * 2.0) / 6
    tb(sl, ML, 2.05, lw, 0.6, 'Δ Pass@1 (điểm · QwQ-32B)', size=18, color=GRAY, bold=True, anchor='m')
    for j, c in enumerate(cols):
        tb(sl, ML + lw + cg + j * (cw + cg), 2.05, cw, 0.6, c, size=19, color=DARK, bold=True, align='c', anchor='m')
    for i, (lab, vals) in enumerate(rows):
        y = 2.85 + i * 1.12
        tb(sl, ML, y, lw, 1.0, lab, size=21, color=DARK, bold=(i >= 2), anchor='m')
        for j, v in enumerate(vals):
            x = ML + lw + cg + j * (cw + cg)
            t = min(abs(v) / 9.0, 1.0)
            fill = blend('FFFFFF', DARK if v > 0 else RED, 0.12 + 0.8 * t) if v else LIGHT
            b = box(sl, x, y, cw, 1.0, fill=fill, shape='rrect', radius=0.12)
            txt = ('+%.1f' % v) if v > 0 else ('−%.1f' % abs(v) if v < 0 else '0.0')
            shape_text(b, txt, size=22, color=WHITE if t > 0.4 else DARK, bold=True)
    notes = [('RAG có thể gây hại', '−3.3 trên AIME24, −8.9 trên LiveCodeBench', RED),
             ('Tinh lọc chỉ rõ ở lập trình', 'Search-o1 vs RAgent: +6.2 trên LCB', DARK),
             ('+2.0 trên GPQA ≈ 4 câu', 'chưa đủ để kết luận thứ tự', GRAY)]
    w3 = (CW - 1.0) / 3
    for i, (t, d, c) in enumerate(notes):
        x = ML + i * (w3 + 0.5)
        panel(sl, x, 7.6, w3, 2.1, fill=PINK if c == RED else LIGHT)
        tb(sl, x + 0.45, 7.85, w3 - 0.8, 0.7, t, size=22, color=c if c != GRAY else DARK, bold=True, anchor='m')
        tb(sl, x + 0.45, 8.6, w3 - 0.8, 0.9, d, size=18, color=GRAY)


def s_hedgewords():
    sl = content('Từ do dự: Qwen3 khác QwQ',
                 'Qwen3 dùng “perhaps” ít hơn 3 đến 6 lần nhưng “wait” nhiều hơn khoảng 3 lần so với QwQ. Với Qwen3, '
                 'Search-o1 có ít “wait” và “alternatively” hơn suy luận trực tiếp theo số đếm, nhưng tính trên 1 000 từ '
                 'thì không giảm: mức giảm chỉ do đầu ra ngắn hơn. Vì vậy bộ từ do dự cần chọn theo từng mô hình nền.')
    panel(sl, ML, 2.05, 11.3, 7.65, fill=WHITE, line=LINE)
    tb(sl, ML + 0.45, 2.25, 10.5, 0.5, 'Số lần mỗi đầu ra · suy luận trực tiếp trên GPQA', size=18, color=GRAY,
       bold=True, anchor='m')
    bar_chart(sl, ML + 0.2, 2.8, 10.9, 6.8, ['perhaps', 'alternatively', 'wait', 'likely'],
              [('QwQ-32B (bài báo)', [30.4, 27.1, 7.8, 2.8], DARK), ('Qwen3-14B (tái hiện)', [5.0, 11.8, 23.1, 1.9], RED)],
              ymin=0, ymax=35, gap=70, overlap=-5, label_size=17, axis_size=17, major=5, label_color=DARK)
    x0 = ML + 11.8
    panel(sl, x0, 2.05, XR - x0, 4.6, fill=LIGHT)
    tb(sl, x0 + 0.45, 2.3, XR - x0 - 0.8, 0.6, 'Qwen3: trực tiếp → Search-o1', size=20, color=DARK, bold=True,
       anchor='m')
    tb(sl, x0 + 0.45, 3.0, 2.0, 0.5, 'từ', size=15, color=GRAY, bold=True, anchor='m')
    tb(sl, x0 + 2.4, 3.0, 2.0, 0.5, 'số đếm', size=15, color=GRAY, bold=True, anchor='m')
    tb(sl, x0 + 4.5, 3.0, 2.0, 0.5, '/ 1 000 từ', size=15, color=GRAY, bold=True, anchor='m')
    for i, (wd, a, b) in enumerate([('wait', '23.1 → 19.4', '6.52 → 6.50'),
                                    ('alternatively', '11.8 → 10.5', '3.34 → 3.53')]):
        y = 3.6 + i * 1.3
        tb(sl, x0 + 0.45, y, 2.0, 0.9, wd, size=19, color=DARK, bold=True, anchor='m')
        tb(sl, x0 + 2.4, y, 2.1, 0.9, a, size=19, color=RED, bold=True, anchor='m')
        tb(sl, x0 + 4.5, y, 2.0, 0.9, b, size=19, color=DARK, anchor='m')
    panel(sl, x0, 6.9, XR - x0, 2.8, fill=DARK)
    tb(sl, x0 + 0.45, 7.1, XR - x0 - 0.8, 2.4,
       [[('Số đếm giảm vì đầu ra ngắn hơn', {'color': 'FF6A88'})],
        [('→ bộ từ do dự cần chọn theo từng mô hình nền', {})]], size=21, color=WHITE, bold=True, anchor='m')


def s_policy():
    sl = content('Khi nào HedgeGate kích hoạt?',
                 'Bộ kích hoạt chỉ bật khi thỏa đồng thời năm điều kiện, trong đó ngưỡng mật độ do dự 36.4 từ trên 1 000 '
                 'từ được hiệu chỉnh trên tập dev. Khi kích hoạt, một câu gợi ý cố định được chèn để mô hình tự viết truy '
                 'vấn. Đối chứng là bộ kích hoạt ngẫu nhiên có cùng số lần kích hoạt kỳ vọng, khoảng một lần mỗi câu.')
    tb(sl, ML, 2.05, 10, 0.6, 'Kích hoạt khi thỏa cả 5 điều kiện', size=20, color=GRAY, bold=True, anchor='m')
    conds = [('Mật độ do dự ≥ τ = 36.4', '/ 1 000 từ, phân vị 95 trên dev'),
             ('Còn lượt tìm kiếm', 'chưa vượt giới hạn của Search-o1'),
             ('Kích hoạt < 3 lần', 'mỗi câu hỏi'),
             ('Cách lần tìm trước ≥ 600 token', 'tránh tìm dồn dập'),
             ('Chưa viết đáp án', 'chưa có </think> hay \\boxed{')]
    for i, (t, d) in enumerate(conds):
        y = 2.8 + i * 1.38
        tb(sl, ML, y, 1.1, 1.1, '%d' % (i + 1), size=40, color=RED if i == 0 else BASE, bold=True, anchor='m')
        tb(sl, ML + 1.2, y + 0.05, 9.0, 0.6, t, size=23, color=DARK, bold=True, anchor='m')
        tb(sl, ML + 1.2, y + 0.62, 9.0, 0.5, d, size=17, color=GRAY, anchor='m')
    x0 = ML + 10.9
    b = box(sl, x0, 2.05, XR - x0, 3.6, fill=PINK, shape='callout', adj=[-0.12, 0.25, 0.16667])
    tb(sl, x0 + 0.5, 2.3, XR - x0 - 1.0, 0.6, 'Câu gợi ý được chèn', size=19, color=RED, bold=True, anchor='m')
    tb(sl, x0 + 0.5, 2.95, XR - x0 - 1.0, 2.5,
       [[('“Hmm, I am not fully certain about this. Let me verify it with a quick search.”', {'italic': True})]],
       size=22, color=DARK, bold=True, anchor='m')
    for i, (ic, t, d) in enumerate([('Paper', 'Lọc truy vấn gần trùng', 'cosine ≥ 0.8 → báo “đã tìm”, không tốn lượt'),
                                    ('Target', 'Đối chứng ngẫu nhiên', 'cùng số lần kích hoạt kỳ vọng ≈ 1 lần/câu')]):
        y = 5.95 + i * 1.95
        panel(sl, x0, y, XR - x0, 1.75, fill=LIGHT)
        icon_png(sl, ic, x0 + 0.4, y + 0.4, 0.95)
        tb(sl, x0 + 1.6, y + 0.2, XR - x0 - 1.9, 0.65, t, size=21, color=DARK, bold=True, anchor='m')
        tb(sl, x0 + 1.6, y + 0.85, XR - x0 - 1.9, 0.75, d, size=17, color=GRAY)


def s_design():
    sl = content('Ba thí nghiệm kiểm chứng HedgeGate',
                 'E2 dùng lại vết suy luận để hỏi: từ do dự có báo trước câu sai và lần mô hình tự tìm không. E3 rẽ nhánh '
                 'từ cùng một tiền tố, ép tìm ở chỗ do dự cao và thấp. E4 chạy trực tuyến trên 50 câu GPQA. Mọi giả '
                 'thuyết được viết trước khi có kết quả và mọi ngưỡng được cố định trên dev.')
    exps = [('Presentation', 'E2', 'Tín hiệu có ý nghĩa?', 'Từ do dự có báo trước câu sai và lần tự tìm?',
             'Vết suy luận E1 trên dev'),
            ('Direction', 'E3', 'Ép tìm có lợi?', 'Ép tìm ở chỗ do dự cao có lợi hơn chỗ thấp?', '16 câu GPQA dev'),
            ('Target', 'E4', 'Chạy thật', 'Hơn Search-o1 và đối chứng ngẫu nhiên?', '50 câu GPQA kiểm tra')]
    w, g = 5.6, (CW - 3 * 5.6) / 2
    for i, (ic, e, t, q, dta) in enumerate(exps):
        x = ML + i * (w + g)
        hot = i == 2
        panel(sl, x, 2.05, w, 6.0, fill=PINK if hot else LIGHT)
        icon_png(sl, ic, x + 0.5, 2.5, 1.05)
        pill(sl, x + w - 1.6, 2.7, 1.1, 0.6, e, RED, size=19, fill=RED if hot else WHITE, tcolor=WHITE if hot else RED)
        tb(sl, x + 0.5, 3.85, w - 1.0, 0.75, t, size=27, color=RED if hot else DARK, bold=True, anchor='m')
        tb(sl, x + 0.5, 4.75, w - 1.0, 1.6, q, size=21, color=DARK)
        hline(sl, x + 0.5, 6.55, x + w - 0.5, 'D5D9DE', 1.0)
        tb(sl, x + 0.5, 6.75, w - 1.0, 0.45, 'DỮ LIỆU', size=14, color=RED, bold=True, anchor='m')
        tb(sl, x + 0.5, 7.2, w - 1.0, 0.6, dta, size=19, color=GRAY, anchor='m')
    band = box(sl, ML, 8.45, CW, 1.25, fill=DARK, shape='rrect', radius=0.15)
    shape_text(band, [[('Giả thuyết đăng ký trước  ·  ', {'color': 'FF6A88'}),
                       ('mọi ngưỡng cố định trên dev (129 câu) trước khi chạy tập kiểm tra', {})]], size=21,
               color=WHITE, bold=True, align='l', margin=0.45)


def s_verdict():
    sl = content('Đối chiếu với giả thuyết đăng ký trước',
                 'H1 và H3 được ủng hộ có điều kiện; H2 không được ủng hộ sau chuẩn hóa độ dài. H4 và H5 có ước lượng '
                 'cùng chiều dự đoán nhưng chưa xác nhận do cỡ mẫu nhỏ. H6, H7 chưa kiểm định vì các nhánh tương ứng '
                 'chưa chạy.')

    def v(t, c, f):
        return {'t': t, 'color': c, 'bold': True, 'fill': f}
    rows = [['', 'Giả thuyết', 'Kết quả', 'Đánh giá'],
            ['H1', 'Do dự báo trước câu sai', 'AUROC 0.74 / 0.72', v('Ủng hộ yếu', DARK, LIGHT)],
            ['H2', 'Search-o1 bớt từ do dự', 'Mật độ không giảm', v('Không ủng hộ', RED, PINK)],
            ['H3', 'Do dự báo trước lần tự tìm', 'GPQA 0.80 · hỏi đáp 0.54', v('Ủng hộ trên GPQA', WHITE, DARK)],
            ['H4', 'Ép tìm chỗ do dự cao lợi hơn', 'Δ = +6.2, p = 1.0', v('Cùng chiều, chưa xác nhận', DARK, WHITE)],
            ['H5', 'HedgeGate ≥ Search-o1, > ngẫu nhiên', '+4 và +8 điểm', v('Cùng chiều, chưa xác nhận', DARK, WHITE)],
            ['H6', 'Bộ lọc gần trùng giảm số lần tìm', 'Chưa chạy', v('Chưa kiểm định', GRAY, WHITE)],
            ['H7', 'Ít kích hoạt trên toán (AIME, AMC)', 'Chưa chạy', v('Chưa kiểm định', GRAY, WHITE)]]
    table(sl, ML, 2.05, [1.2, 6.4, 5.0, 5.2], rows, row_h=0.88, size=20, header_fill=DARK,
          aligns=['c', 'l', 'l', 'l'], bold_cols=(0,), header_size=18)
    tb(sl, ML, 9.2, CW, 0.5, 'Kết quả cùng chiều nhưng mẫu nhỏ → cần kiểm chứng trên nhiều câu hơn', size=17,
       color=GRAY, italic=True, anchor='m')


def s_thanks():
    sl = prs.slides.add_slide(BLANK)
    L.set_bg(sl, WHITE)
    add_logo(sl)
    box(sl, 11.3, 2.0, 7.4, 7.4, fill=PINK, shape='oval')
    mh = 6.6
    mw = mh * 412 / 366
    sl.shapes.add_picture(MASCOT, I(15.0 - mw / 2), I(2.5), I(mw), I(mh)).name = 'Mascot'
    tb(sl, ML, 2.9, 9.8, 1.7, 'Cảm ơn', size=100, color=RED, bold=True, anchor='m')
    tb(sl, ML, 4.65, 9.8, 0.9, 'thầy và các bạn đã lắng nghe!', size=38, color=DARK, bold=True, anchor='m')
    pill(sl, ML, 6.0, 3.4, 0.8, 'Hỏi & đáp', RED, size=24, fill=RED, tcolor=WHITE)
    tb(sl, ML, 7.4, 9.5, 1.2, [[('Search-o1 & HedgeGate', {'bold': True, 'color': DARK})],
                               'Nguyễn Sơn Tùng · Võ Thị Thúy Ngân · Nguyễn Trang Nhung'], size=18, color=GRAY)
    page_no(sl)
    sl.notes_slide.notes_text_frame.text = 'Cảm ơn thầy và các bạn. Nhóm sẵn sàng trả lời câu hỏi.'


# ----------------------------------------------------------------- DỰNG
def build():
    s_cover()
    divider(0)
    s_problem(); s_lrm(); s_rag(); s_goal(); s_example(); s_method(); s_rid()
    divider(1)
    s_paper(); s_ablation(); s_setup(); s_repro_qa(); s_cost(); s_repro_gpqa(); s_hedgewords()
    divider(2)
    s_hedgegate(); s_policy(); s_novelty(); s_design(); s_signal(); s_e4(); s_verdict()
    s_conclusion(); s_limits()
    s_thanks()
    # bỏ slide mẫu của template
    sld = prs.slides._sldIdLst
    first = list(sld)[0]
    prs.part.drop_rel(first.rId)
    sld.remove(first)
    total = len(prs.slides)
    assert len(PAGES) == total, (len(PAGES), total)
    for i, b in enumerate(PAGES):
        b.text_frame.paragraphs[0].runs[0].text = '%02d / %02d' % (i + 1, total)
    from script_v2 import SCRIPT
    assert len(SCRIPT) == total, (len(SCRIPT), total)
    for sl, (_, sec, text) in zip(prs.slides, SCRIPT):
        sl.notes_slide.notes_text_frame.text = text
    prs.save(OUT)
    _theme_fonts(OUT)
    print('Saved', OUT, total, 'slides')


def _theme_fonts(path):
    tmp = path + '.tmp'
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if re.match(r'ppt/theme/theme\d+\.xml', item.filename):
                s = data.decode('utf-8')
                s = re.sub(r'(<a:(?:majorFont|minorFont)>\s*)<a:latin [^>]*/>', r'\1<a:latin typeface="Sarabun"/>', s)
                data = s.encode('utf-8')
            zout.writestr(item, data)
    shutil.move(tmp, path)


if __name__ == '__main__':
    build()
