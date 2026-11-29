# -*- coding: utf-8 -*-
"""Dựng slide thuyết trình đề tài Search-o1 & HedgeGate theo skill slide-thuyet-trinh-navy.

Chạy:  python build_deck.py   -> SearchO1_HedgeGate.pptx (cùng thư mục)
"""
import os
import re
import shutil
import zipfile
from pptx import Presentation
from deck_lib import *  # noqa

OUT = os.path.join(HERE, 'SearchO1_HedgeGate.pptx')

DIRECT = 'A7B7CC'   # suy luận trực tiếp (navy nhạt)
SO1 = NAVY2         # Search-o1
HG = RED            # HedgeGate
RAGC = TEAL         # RAG tiêu chuẩn
RAGENT = AMBER      # RAgent

prs = Presentation(TEMPLATE)
BLANK = [l for l in prs.slide_layouts if l.name == 'Blank'][0]


def _new(kicker=None, title=None, kcolor=NAVY2, notes=None):
    sl = prs.slides.add_slide(BLANK)
    set_bg(sl)
    add_logo(sl)
    if kicker:
        tb(sl, ML, 0.44, 9.5, 0.3, kicker, size=11.5, color=kcolor, bold=True, anchor='m', name='Nhãn mục')
    if title:
        tb(sl, ML, 0.74, 10.2, 0.66, title, size=28, color=NAVY, bold=True, anchor='m', name='Tiêu đề')
    footer(sl)
    page_box(sl)
    if notes:
        sl.notes_slide.notes_text_frame.text = notes
    return sl


# =====================================================================  BÌA
def cover():
    sl = prs.slides[0]
    byid = {sh.shape_id: sh for sh in sl.shapes}
    title = byid[26].text_frame.paragraphs
    for p, txt in zip(title, ['SEARCH-O1', 'SUY LUẬN LỚN TĂNG CƯỜNG', 'TÌM KIẾM TÁC TỬ']):
        p.runs[0].text = txt
        for r in p.runs[1:]:
            r.text = ''
    def put(sid, txt, width=None):
        sh = byid[sid]
        ps = sh.text_frame.paragraphs
        ps[0].runs[0].text = txt
        for r in ps[0].runs[1:]:
            r.text = ''
        if width:
            sh.width = I(width)
    put(31, 'TRƯỜNG ĐH KHOA HỌC TỰ NHIÊN', 2.45)
    put(28, 'VÀ HƯỚNG PHÁT TRIỂN HEDGEGATE', 3.4)
    put(29, 'Môn học:  Học máy và Khai phá dữ liệu', 5.6)
    put(30, 'Giảng viên:  PGS.TS Trần Trọng Hiếu', 5.6)
    put(32, 'Nhóm thực hiện: Nguyễn Sơn Tùng · Võ Thị Thúy Ngân · Nguyễn Trang Nhung   |   Hà Nội, 11/2026')
    pg = byid[34]
    PAGE_BOXES.insert(0, pg)
    sl.notes_slide.notes_text_frame.text = (
        'Giới thiệu đề tài: Search-o1 — mô hình suy luận lớn tăng cường tìm kiếm tác tử, '
        'và đề xuất cải tiến HedgeGate. Môn Học máy và Khai phá dữ liệu, GV PGS.TS Trần Trọng Hiếu.')


# =====================================================================  SLIDE CHUYỂN MỤC
def divider(num, name, color, kind, subs, notes=''):
    sl = prs.slides.add_slide(BLANK)
    set_bg(sl)
    box(sl, 0, 0, 8.4, H, fill=NAVY, shape='pent', adj=[0.17])
    light = blend(color, 'FFFFFF', 0.35)
    tb(sl, ML + 0.25, 1.35, 4.5, 1.6, num, size=96, color=light, bold=True, anchor='b')
    tb(sl, ML + 0.25, 3.05, 6.9, 1.0, name, size=40 if len(name) <= 16 else 33, color='FFFFFF', bold=True,
       anchor='m')
    paras = [{'r': [s], 'bullet': True, 'bc': light, 'sa': 6} for s in subs]
    tb(sl, ML + 0.3, 4.3, 6.4, 1.6, paras, size=17, color=LINE)
    tb(sl, ML, 6.86, 6.0, 0.28, 'Search-o1 · HedgeGate', size=9.5, color=LINE, anchor='m')
    # motif lục giác như bìa
    box(sl, 9.15, 1.75, 3.6, 3.6 * 0.87, fill=None, line=LINE, lw=2.25, shape='hex', adj=[0.25, 1.1547])
    box(sl, 9.55, 2.1, 2.8, 2.8 * 0.87, fill=CARD, line=LINE, lw=0.75, shape='hex', adj=[0.25, 1.1547])
    icon(sl, kind, 10.95, 2.1 + 2.8 * 0.87 / 2, 1.25, color)
    for r in range(4):
        for c in range(7):
            box(sl, 10.05 + c * 0.32, 5.55 + r * 0.24, 0.07, 0.07, fill=LINE, shape='oval')
    add_logo(sl)
    page_box(sl)
    sl.notes_slide.notes_text_frame.text = notes or f'Chuyển sang phần {num}: {name}.'
    return sl


# =====================================================================  PHẦN 0
def agenda():
    sl = _new('NỘI DUNG', 'Nội dung trình bày',
              notes='Bài trình bày gồm sáu phần, xoay quanh một câu hỏi: khi nào mô hình suy luận nên tìm kiếm.')
    items = [('01', 'Đặt vấn đề', 'LRM thiếu tri thức, giới hạn của RAG', RED),
             ('02', 'Cơ sở lý thuyết', 'LRM, CoT, RAG, RAG tác tử', TEAL),
             ('03', 'Phương pháp Search-o1', 'RAG tác tử + Reason-in-Documents', BLUE),
             ('04', 'Thực nghiệm', 'Kết quả gốc và tái hiện E1', PURPLE),
             ('05', 'HedgeGate', 'Kích hoạt tìm kiếm theo từ do dự', AMBER),
             ('06', 'Kết luận', 'Đóng góp, hạn chế, hướng tiếp', GREEN)]
    n = len(items)
    step = CW / n
    y_line = 2.75
    hline(sl, ML + step / 2, y_line, XR - step / 2, color=LINE, w=2.25)
    for i, (num, t, d, c) in enumerate(items):
        cx = ML + step * i + step / 2
        num_badge(sl, cx, y_line, 0.95, num, c, size=24)
        tb(sl, cx - step / 2 + 0.1, 3.45, step - 0.2, 0.75, t, size=17, color=NAVY, bold=True, align='c')
        tb(sl, cx - step / 2 + 0.12, 4.2, step - 0.24, 0.8, d, size=12.5, color=MUTED, align='c')
    band(sl, ML, 5.55, CW, 0.8,
         [[('Câu hỏi xuyên suốt:  ', {'color': blend(AMBER, 'FFFFFF', 0.45)}),
           ('Khi nào mô hình suy luận nên tìm kiếm — và dùng kết quả tìm được như thế nào?', {})]],
         size=15.5, icon_kind='chat', icon_color=AMBER)


# =====================================================================  PHẦN 1
K1 = '01 · ĐẶT VẤN ĐỀ'


def s_problem():
    sl = _new(K1, 'LRM suy luận giỏi nhưng tri thức thì tĩnh', RED,
              notes='LRM như o1, QwQ, R1 sinh chuỗi suy luận rất dài. Khi thiếu tri thức, mô hình tự giả định; '
                    'một giả định sai ở bước giữa có thể lan truyền và làm hỏng cả chuỗi. Trên GPQA diamond, '
                    'QwQ-32B dùng từ “perhaps” hơn 30 lần mỗi lần suy luận.')
    rows = [('chat', BLUE, 'Câu hỏi khó: khoa học, toán, lập trình', None),
            ('cpu', TEAL, 'Suy luận nhiều bước bằng tri thức trong tham số', None),
            ('warn', AMBER, [('Gặp khoảng trống tri thức → tự giả định: ', {}),
                             ('“Perhaps…”', {'italic': True, 'bold': True, 'color': AMBER})], AMBER),
            ('layers', CORAL, 'Giả định sai lan truyền sang các bước sau', None),
            ('cross', RED, 'Đáp án sai — một biểu hiện của ảo giác', None)]
    y, h, g = 1.75, 0.76, 0.21
    for i, (k, c, t, acc) in enumerate(rows):
        yy = y + i * (h + g)
        card(sl, ML, yy, 6.55, h, accent=acc)
        icon(sl, k, ML + 0.45, yy + h / 2, 0.5, c)
        tb(sl, ML + 0.9, yy, 5.5, h, [t] if isinstance(t, str) else [t], size=15, color=BODY, anchor='m',
           bold=(i == 2))
        if i < len(rows) - 1:
            arrow(sl, ML + 0.45, yy + h + 0.02, ML + 0.45, yy + h + g - 0.02, color=MUTED, w=1.5)
    card(sl, 7.75, 1.75, 4.83, 3.0)
    tb(sl, 8.05, 1.9, 4.3, 1.2, '>30', size=72, color=NAVY, bold=True, anchor='m')
    tb(sl, 8.05, 3.1, 4.3, 0.75, 'lần từ “perhaps” trong mỗi lần suy luận', size=17, color=BODY, bold=True)
    tb(sl, 8.05, 3.85, 4.3, 0.6, 'QwQ-32B-Preview trên GPQA diamond — mô hình dựa vào tri thức nội tại chưa đủ',
       size=12.5, color=MUTED)
    card(sl, 7.75, 4.97, 4.83, 1.48)
    tb(sl, 8.05, 5.1, 4.3, 0.35, 'Mô hình suy luận lớn (LRM) tiêu biểu', size=12.5, color=MUTED, bold=True)
    for j, t in enumerate(['OpenAI-o1', 'Qwen-QwQ', 'DeepSeek-R1']):
        chip(sl, 8.05 + j * 1.45, 5.6, 1.33, 0.46, t, NAVY2, size=12)


def s_rag_limits():
    sl = _new(K1, 'RAG tiêu chuẩn chưa đủ cho suy luận dài', RED,
              notes='RAG tiêu chuẩn truy xuất một lần theo câu hỏi gốc. Với suy luận nhiều bước, nhu cầu tri thức '
                    'đổi theo từng bước; tài liệu Web dài và nhiễu; và LRM đọc tài liệu dài kém hơn.')
    data = [('search', BLUE, '01', 'Truy xuất chỉ một lần',
             'Truy vấn dựa trên câu hỏi gốc, trong khi nhu cầu tri thức thay đổi theo từng bước suy luận.',
             'Các bước sau vẫn thiếu tri thức'),
            ('doc', AMBER, '02', 'Tài liệu Web dài và nhiễu',
             'Chèn nguyên văn vào ngữ cảnh dễ gây phân tâm và làm gián đoạn mạch suy luận.',
             'Tài liệu có thể gây hại'),
            ('cpu', PURPLE, '03', 'LRM đọc tài liệu dài kém',
             'Tối ưu mạnh cho suy luận làm giảm khả năng hiểu tài liệu dài; thêm tài liệu không tăng hiệu quả tương ứng.',
             'Cần tinh lọc trước khi dùng')]
    w, g = 3.75, (CW - 3 * 3.75) / 2
    for i, (k, c, n, t, d, cons) in enumerate(data):
        x = ML + i * (w + g)
        card(sl, x, 1.75, w, 3.65)
        icon(sl, k, x + 0.62, 2.4, 0.72, c)
        tb(sl, x + w - 1.3, 1.95, 1.0, 0.6, n, size=30, color=LINE, bold=True, align='r', anchor='m')
        tb(sl, x + 0.3, 3.0, w - 0.6, 0.5, t, size=19, color=NAVY, bold=True)
        tb(sl, x + 0.3, 3.55, w - 0.6, 1.1, d, size=14, color=MUTED, ls=1.1)
        hline(sl, x + 0.3, 4.72, x + w - 0.3, LINE, 0.75)
        tb(sl, x + 0.3, 4.78, w - 0.6, 0.5, [[('→  ', {'bold': True}), (cons, {'bold': True})]], size=14,
           color=c, anchor='m')
    band(sl, ML, 5.68, CW, 0.78,
         [[('Cần: ', {'color': blend(GREEN, 'FFFFFF', 0.5)}),
           ('tìm đúng lúc  ·  tìm đúng thứ  ·  tinh lọc trước khi đưa vào chuỗi suy luận', {})]],
         size=17, icon_kind='target', icon_color=GREEN)


def s_goal():
    sl = _new(K1, 'Mục tiêu và cách tiếp cận của đề tài', RED,
              notes='Đề tài đi theo hai bước: tái hiện Search-o1 ở quy mô thu nhỏ có kiểm định thống kê (E1), '
                    'rồi đề xuất HedgeGate và kiểm chứng bằng E2–E4 với giả thuyết đăng ký trước.')
    blocks = [(ML, 'flask', BLUE, 'BƯỚC 1', 'Tái hiện Search-o1 (E1)',
               ['So sánh trực tiếp, RAG tiêu chuẩn, Search-o1 trên cùng mô hình nền',
                'Qwen3-14B-AWQ thay cho QwQ-32B-Preview',
                'KTC bootstrap + McNemar hiệu chỉnh Holm']),
              (7.18, 'bulb', AMBER, 'BƯỚC 2', 'Phát triển HedgeGate (E2–E4)',
               ['Kích hoạt tìm kiếm theo mật độ từ do dự',
                'Không huấn luyện, coi mô hình nền là hộp đen',
                'Giả thuyết đăng ký trước, ngưỡng cố định trên dev'])]
    for x, k, c, lab, t, bl in blocks:
        card(sl, x, 1.72, 5.4, 2.55)
        icon(sl, k, x + 0.55, 2.27, 0.66, c)
        chip(sl, x + 1.05, 1.98, 1.0, 0.36, lab, c, size=11)
        tb(sl, x + 1.05, 2.36, 4.2, 0.45, t, size=18, color=NAVY, bold=True)
        tb(sl, x + 0.35, 2.95, 4.85, 1.3, [{'r': [b], 'bullet': True, 'sa': 3} for b in bl], size=13.5,
           color=BODY, bullet_color=c)
    box(sl, 6.35, 2.7, 0.62, 0.6, fill=LINE, shape='rarrow')
    tb(sl, ML, 4.5, 6, 0.35, 'Năm đóng góp chính', size=15, color=NAVY, bold=True, anchor='m')
    contrib = [('Hệ thống hóa nền tảng & nghiên cứu liên quan', RED),
               ('Đối chiếu phương pháp với mã nguồn công bố', TEAL),
               ('Phân tích lại kết quả thực nghiệm công bố', PURPLE),
               ('Tái hiện có kiểm định thống kê đầy đủ', GREEN),
               ('Đề xuất & kiểm chứng HedgeGate', CORAL)]
    w, g = 2.2, (CW - 5 * 2.2) / 4
    for i, (t, c) in enumerate(contrib):
        x = ML + i * (w + g)
        card(sl, x, 4.95, w, 1.5)
        num_badge(sl, x + 0.42, 5.37, 0.46, str(i + 1), c, size=14)
        tb(sl, x + 0.22, 5.68, w - 0.4, 0.75, t, size=12.5, color=BODY, ls=1.05)


# =====================================================================  PHẦN 2
K2 = '02 · CƠ SỞ LÝ THUYẾT'


def s_lrm():
    sl = _new(K2, 'Từ LLM đến mô hình suy luận lớn (LRM)', TEAL,
              notes='LLM lưu tri thức tĩnh trong tham số. Chain-of-Thought cho mô hình suy luận từng bước. '
                    'LRM dùng thêm tính toán lúc suy luận và học tăng cường quy mô lớn (GRPO) để sinh chuỗi rất dài. '
                    'Ba hạn chế: thiếu tri thức, suy nghĩ quá mức, đọc tài liệu dài kém hơn.')
    tb(sl, ML, 1.75, 5, 0.35, 'Tiến hóa năng lực suy luận', size=13, color=MUTED, bold=True)
    steps = [('cpu', BLUE, 'LLM', 'Transformer, mở rộng quy mô; tri thức nằm tĩnh trong tham số', 2.35),
             ('layers', TEAL, 'Chain-of-Thought', 'Sinh các bước trung gian trước khi trả lời', 3.1),
             ('bulb', GREEN, 'LRM (kiểu o1)', 'Thêm tính toán lúc suy luận; RL quy mô lớn (GRPO); chuỗi suy luận rất dài',
              3.85)]
    w, g, bottom = 2.3, 0.15, 6.45
    for i, (k, c, t, d, h) in enumerate(steps):
        x = ML + i * (w + g)
        y = bottom - h
        card(sl, x, y, w, h, accent=(GREEN if i == 2 else None))
        icon(sl, k, x + 0.47, y + 0.5, 0.58, c)
        tb(sl, x + 0.2, y + 0.92, w - 0.35, 0.42, t, size=16, color=NAVY, bold=True)
        tb(sl, x + 0.2, y + 1.36, w - 0.35, 1.3, d, size=12.5, color=MUTED, ls=1.05)
        if i == 2:
            for j, m in enumerate(['o1', 'QwQ', 'R1']):
                chip(sl, x + 0.2 + j * 0.66, y + h - 0.62, 0.58, 0.36, m, GREEN, size=11)
    x0 = 8.3
    card(sl, x0, 1.75, XR - x0, 4.7)
    tb(sl, x0 + 0.3, 1.92, 3.8, 0.45, 'Hạn chế của LRM', size=18, color=NAVY, bold=True)
    lims = [('warn', RED, 'Thiếu hụt tri thức', 'Tự giả định khi không chắc; sai sót lan truyền'),
            ('clock', AMBER, 'Suy nghĩ quá mức', 'Tốn nhiều token cả với câu hỏi rất đơn giản'),
            ('doc', PURPLE, 'Đọc tài liệu dài kém hơn', 'Động lực cho mô-đun Reason-in-Documents')]
    for i, (k, c, t, d) in enumerate(lims):
        yy = 2.6 + i * 1.25
        icon(sl, k, x0 + 0.6, yy + 0.4, 0.62, c)
        tb(sl, x0 + 1.1, yy + 0.02, 2.95, 0.4, t, size=15, color=BODY, bold=True)
        tb(sl, x0 + 1.1, yy + 0.42, 2.95, 0.7, d, size=12.5, color=MUTED)


def s_agentic():
    sl = _new(K2, 'Từ RAG tiêu chuẩn đến RAG tác tử', TEAL,
              notes='RAG tiêu chuẩn có luồng cố định: truy xuất một lần rồi sinh. RAG tác tử biến truy xuất thành '
                    'hành động mô hình tự gọi nhiều lần: khi nào tìm, tìm gì và khi nào dừng.')
    card(sl, ML, 1.75, 5.2, 3.65)
    icon(sl, 'db', ML + 0.5, 2.25, 0.55, PURPLE)
    tb(sl, ML + 0.95, 2.05, 4, 0.4, 'RAG tiêu chuẩn', size=18, color=NAVY, bold=True, anchor='m')
    flow = ['Câu hỏi', 'Truy xuất một lần (top-k)', 'Ghép tài liệu vào ngữ cảnh', 'Sinh câu trả lời']
    for i, t in enumerate(flow):
        yy = 2.75 + i * 0.66
        b = box(sl, ML + 0.6, yy, 4.0, 0.46, fill=TINT[NAVY2], line=LINE, shape='rrect', adj=[0.5])
        shape_text(b, t, size=13, color=NAVY2, bold=True)
        if i < 3:
            arrow(sl, ML + 2.6, yy + 0.47, ML + 2.6, yy + 0.65, MUTED, 1.5)
    x0 = 6.3
    card(sl, x0, 1.75, XR - x0, 3.65, accent=TEAL)
    tb(sl, x0 + 0.35, 2.05, 5, 0.4, 'RAG tác tử', size=18, color=NAVY, bold=True, anchor='m')
    for (cx, k, c, t) in [(x0 + 1.35, 'cpu', BLUE, 'Suy luận'), (x0 + 4.9, 'search', TEAL, 'Tìm kiếm')]:
        icon(sl, k, cx, 3.05, 0.8, c)
        tb(sl, cx - 0.9, 3.5, 1.8, 0.35, t, size=15, color=NAVY, bold=True, align='c')
    arrow(sl, x0 + 1.9, 2.85, x0 + 4.35, 2.85, MUTED, 1.75)
    arrow(sl, x0 + 4.35, 3.25, x0 + 1.9, 3.25, MUTED, 1.75)
    tb(sl, x0 + 1.9, 2.5, 2.45, 0.3, 'sinh truy vấn', size=11.5, color=MUTED, align='c')
    tb(sl, x0 + 1.9, 3.3, 2.45, 0.3, 'chèn kết quả', size=11.5, color=MUTED, align='c')
    tb(sl, x0 + 0.35, 4.05, 5.5, 0.35, 'Mô hình tự quyết định:', size=13, color=MUTED, bold=True)
    for j, t in enumerate(['Khi nào tìm', 'Tìm gì', 'Khi nào dừng']):
        chip(sl, x0 + 0.35 + j * 1.85, 4.5, 1.7, 0.46, t, TEAL, size=12.5)
    tb(sl, ML, 5.68, 1.4, 0.45, 'Tiêu biểu', size=13, color=MUTED, bold=True, anchor='m')
    ms = ['Self-Ask', 'ReAct', 'IRCoT', 'FLARE', 'DRAGIN', 'Self-RAG', 'Adaptive-RAG']
    for j, t in enumerate(ms):
        chip(sl, ML + 1.35 + j * 1.5, 5.68, 1.38, 0.45, t, NAVY2, size=12, bold=False)
    tb(sl, ML, 6.2, CW, 0.32, 'Còn thiếu: dùng kết quả tìm được thế nào khi tài liệu dài và dư thừa?',
       size=12.5, color=MUTED, italic=True)


def s_related():
    sl = _new(K2, 'Vị trí của Search-o1 giữa các phương pháp', TEAL,
              notes='Search-o1 là phương pháp duy nhất trong bảng vừa dùng trực tiếp cho LRM, không cần huấn luyện, '
                    'vừa có bước tinh lọc điều kiện hóa trên chuỗi suy luận. Các phương pháp RL sau đó học được hành vi '
                    'tìm kiếm nhưng thường chèn thẳng tài liệu.')
    hi = {'fill': TINT[BLUE], 'bold': True, 'color': NAVY2}
    rows = [['Phương pháp', 'Mô hình nền', 'Quyết định truy xuất', 'Tinh lọc tài liệu', 'Huấn luyện'],
            ['RAG tiêu chuẩn', 'LLM', 'Một lần, theo câu hỏi', 'Không', 'Không'],
            ['ReAct', 'LLM', 'Tác tử, qua chỉ dẫn', 'Không', 'Không'],
            ['IRCoT', 'LLM', 'Mỗi câu CoT', 'Không', 'Không'],
            ['FLARE', 'LLM', 'Token xác suất thấp', 'Không', 'Không'],
            ['Self-RAG', 'LLM', 'Token phản tỉnh', 'Tự đánh giá', 'Có'],
            ['RECOMP', 'LLM', 'Một lần', 'Nén tài liệu', 'Có (bộ nén)'],
            ['Search-R1 · R1-Searcher · ReSearch', 'LLM', 'Tác tử, học bằng RL', 'Không', 'Có (RL)'],
            [dict(t='Search-o1', **hi), dict(t='LRM', **hi), dict(t='Tác tử, trong CoT dài', **hi),
             dict(t='Reason-in-Documents', **hi), dict(t='Không', **hi)]]
    table(sl, ML, 1.72, [3.3, 1.5, 2.9, 2.35, 1.78], rows, row_h=0.43, size=13, bold_cols=(0,),
          aligns=['l', 'c', 'l', 'l', 'c'])
    band(sl, ML, 5.82, CW, 0.66,
         'Search-o1: không huấn luyện · dùng trực tiếp cho LRM · tinh lọc điều kiện hóa trên chuỗi suy luận',
         size=15, icon_kind='target', icon_color=GREEN)


# =====================================================================  PHẦN 3
K3 = '03 · PHƯƠNG PHÁP SEARCH-O1'


def s_formal():
    sl = _new(K3, 'Bài toán: suy luận với tri thức truy xuất động', BLUE,
              notes='Đầu vào gồm chỉ dẫn I, câu hỏi q và tập tài liệu D hình thành dần trong lúc suy luận. '
                    'Khác RAG tiêu chuẩn, tập tài liệu phụ thuộc vị trí t: có thể bổ sung bất cứ khi nào mô hình cần.')
    ins = [('I', 'Chỉ dẫn nhiệm vụ'), ('q', 'Câu hỏi'), ('D', 'Tài liệu — hình thành dần')]
    for i, (s, t) in enumerate(ins):
        yy = 1.8 + i * 0.72
        card(sl, ML, yy, 2.75, 0.6)
        tb(sl, ML + 0.15, yy, 0.45, 0.6, s, size=20, color=BLUE, bold=True, italic=True, anchor='m', align='c')
        tb(sl, ML + 0.65, yy, 2.05, 0.6, t, size=13, color=BODY, anchor='m')
    arrow(sl, 3.6, 2.6, 4.15, 2.6, MUTED, 2)
    b = box(sl, 4.2, 2.05, 2.15, 1.1, fill=NAVY, shape='rrect')
    shape_text(b, [{'r': ['LRM'], 'size': 20, 'bold': True}, {'r': ['+ công cụ tìm kiếm'], 'size': 12}],
               color='FFFFFF')
    arrow(sl, 6.4, 2.6, 6.95, 2.6, MUTED, 2)
    outs = [('R', 'Chuỗi suy luận'), ('a', 'Câu trả lời')]
    for i, (s, t) in enumerate(outs):
        yy = 2.0 + i * 0.72
        card(sl, 7.0, yy, 2.25, 0.6)
        tb(sl, 7.12, yy, 0.45, 0.6, s, size=20, color=GREEN, bold=True, italic=True, anchor='m', align='c')
        tb(sl, 7.6, yy, 1.6, 0.6, t, size=13, color=BODY, anchor='m')
    x0 = 9.55
    card(sl, x0, 1.75, XR - x0, 2.3)
    tb(sl, x0 + 0.25, 1.88, 2.7, 0.35, 'Mục tiêu thiết kế', size=14, color=NAVY, bold=True)
    goals = [('Tri thức đúng lúc', RED), ('Hạn chế nội dung dư thừa', TEAL), ('Giữ chuỗi suy luận mạch lạc', PURPLE)]
    for i, (t, c) in enumerate(goals):
        yy = 2.38 + i * 0.52
        num_badge(sl, x0 + 0.42, yy + 0.2, 0.36, str(i + 1), c, size=11)
        tb(sl, x0 + 0.72, yy, 2.25, 0.4, t, size=12.5, color=BODY, anchor='m')
    card(sl, ML, 4.32, CW, 2.13, accent=BLUE)
    f = {'size': 22, 'color': NAVY}
    it = dict(f, italic=True)
    sub = dict(f, sub=True, italic=True)
    runs = [('P(R, a | I, q, D) = ', it), ('∏', f), (' P(R', it), ('t', sub), (' | R', it), ('<t', sub),
            (', I, q, D', it), ('≤t', dict(sub, color=RED, bold=True)), (')  ·  ', it), ('∏', f), (' P(a', it),
            ('t', sub), (' | a', it), ('<t', sub), (', R, I, q)', it)]
    tb(sl, ML + 0.3, 4.48, CW - 0.6, 0.6, [runs], size=22, align='c', anchor='m')
    tb(sl, ML + 0.3, 5.07, CW - 0.6, 0.32, 'quá trình suy luận   ·   sinh câu trả lời', size=12, color=MUTED,
       align='c')
    chip(sl, ML + 0.4, 5.6, 0.95, 0.46, 'D≤t', RED, size=14)
    tb(sl, ML + 1.55, 5.5, CW - 1.9, 0.7,
       [[('Tập tài liệu phụ thuộc vị trí t', {'bold': True, 'color': NAVY}),
         (' → được bổ sung động bất cứ khi nào mô hình cần tri thức mới; RAG tiêu chuẩn cố định tài liệu '
          'trước khi suy luận.', {})]], size=14, anchor='m')


def s_three_modes():
    sl = _new(K3, 'Ba phương thức suy luận trên cùng một bài hóa', BLUE,
              notes='Bài GPQA đếm số nguyên tử carbon. Suy luận trực tiếp đoán sai cấu trúc nên ra 10. RAG tác tử '
                    'tìm đúng nhưng tài liệu dài làm rối mạch suy luận, ra 14. Search-o1 tinh lọc tài liệu thành một '
                    'câu ngắn, đúng cấu trúc, ra 11 — đáp án đúng.')
    card(sl, ML, 1.7, CW, 0.58, fill=TINT[NAVY2])
    tb(sl, ML + 0.25, 1.7, CW - 0.5, 0.58,
       [[('Bài GPQA: ', {'bold': True, 'color': NAVY}),
         ('trans-cinnamaldehyde qua 3 phản ứng → sản phẩm 3 có bao nhiêu nguyên tử C?   ', {}),
         ('Đáp án đúng: 11', {'bold': True, 'color': GREEN})]], size=14, anchor='m')
    cols = [('cpu', RED, '(a) Suy luận trực tiếp',
             ['Cần cấu trúc trans-cinnamaldehyde',
              [('Tự đoán: “Perhaps… ', {'italic': True})] + chem('C_6H_5CH=CH-CO-CH_3', {'italic': True}) + [
                  ('”', {'italic': True})]],
             '10 nguyên tử C  ✗', RED),
            ('search', AMBER, '(b) RAG tác tử',
             ['Tìm: “structure of trans-cinnamaldehyde”',
              'Tài liệu dài, dư thừa chèn thẳng → mạch suy luận bị gián đoạn'],
             '14 nguyên tử C  ✗', RED),
            ('funnel', GREEN, '(c) Search-o1',
             ['Tìm: “structure of trans-cinnamaldehyde”',
              [('Reason-in-Documents: “', {})] + chem('C_6H_5CH=CHCHO') + [('”', {})]],
             '11 nguyên tử C  ✓', GREEN)]
    w, g = 3.75, (CW - 3 * 3.75) / 2
    for i, (k, c, t, steps, res, rc) in enumerate(cols):
        x = ML + i * (w + g)
        y = 2.5
        card(sl, x, y, w, 3.95, accent=(GREEN if i == 2 else None))
        icon(sl, k, x + 0.5, y + 0.45, 0.56, c)
        tb(sl, x + 0.92, y + 0.2, w - 1.1, 0.5, t, size=16, color=NAVY, bold=True, anchor='m')
        ys = [y + 0.95, y + 1.95]
        hs = [0.72, 0.9]
        for j, s in enumerate(steps):
            b = box(sl, x + 0.25, ys[j], w - 0.5, hs[j], fill=BG, line=LINE, shape='rrect')
            shape_text(b, [s] if isinstance(s, str) else [s], size=12.5, color=BODY, margin=0.1)
            arrow(sl, x + w / 2, ys[j] + hs[j] + 0.02, x + w / 2, (ys[j + 1] if j == 0 else y + 3.08) - 0.02,
                  MUTED, 1.5)
        b = box(sl, x + 0.25, y + 3.1, w - 0.5, 0.6, fill=TINT[rc], line=rc, shape='rrect')
        shape_text(b, res, size=15, color=rc, bold=True)


def s_agentic_mech():
    sl = _new(K3, 'Cơ chế RAG tác tử: mô hình tự quyết khi nào tìm', BLUE,
              notes='Mô hình sinh truy vấn giữa hai thẻ đặc biệt. Khi gặp thẻ đóng, hệ thống dừng sinh, tìm kiếm, '
                    'tinh lọc rồi chèn kết quả lại và suy luận tiếp. Truy vấn phụ thuộc ngữ cảnh suy luận tích lũy.')
    steps = [('cpu', BLUE, 'LRM suy luận', 'Sinh chuỗi suy luận dài'),
             ('chat', TEAL, 'Sinh truy vấn', 'Giữa hai thẻ begin/end_search_query'),
             ('search', PURPLE, 'Tạm dừng & tìm', 'Search(q) → top-k tài liệu'),
             ('funnel', AMBER, 'Tinh lọc', [[('Reason-in-Documents → r', {}), ('final', {'sub': True})]]),
             ('loop', GREEN, 'Chèn & tiếp tục', 'Lặp lại khi cần, tới EOS')]
    w, g = 2.08, (CW - 5 * 2.08) / 4
    for i, (k, c, t, d) in enumerate(steps):
        x = ML + i * (w + g)
        card(sl, x, 1.75, w, 2.2)
        num_badge(sl, x + 0.3, 2.03, 0.32, str(i + 1), c, size=10, filled=False)
        icon(sl, k, x + w / 2, 2.38, 0.66, c)
        tb(sl, x + 0.1, 2.85, w - 0.2, 0.4, t, size=15, color=NAVY, bold=True, align='c')
        tb(sl, x + 0.12, 3.25, w - 0.24, 0.62, d, size=12, color=MUTED, align='c')
        if i < 4:
            box(sl, x + w + 0.07, 2.7, g - 0.14, 0.3, fill=LINE, shape='rarrow')
    card(sl, ML, 4.2, CW, 1.72)
    tb(sl, ML + 0.3, 4.3, 8, 0.32, 'Ví dụ trong chuỗi suy luận (GPQA)', size=12, color=MUTED, bold=True)
    tag = {'bold': True, 'color': TEAL}
    tag2 = {'bold': True, 'color': AMBER}
    runs = [('…Wait, maybe I should look up what happens when a Grignard reagent reacts with an aldehyde. ',
             {'italic': True}),
            ('<|begin_search_query|>', tag), (' reaction of grignard reagent with aldehyde ', {}),
            ('<|end_search_query|>', tag), ('  ', {}), ('<|begin_search_result|>', tag2),
            (' Grignard + aldehyde → ancol bậc hai, thêm 1 nguyên tử C ', {}), ('<|end_search_result|>', tag2),
            (' …', {})]
    tb(sl, ML + 0.3, 4.65, CW - 0.6, 1.2, [runs], size=14, color=BODY, ls=1.15)
    tb(sl, ML, 6.08, CW, 0.38,
       'vLLM dừng sinh ngay tại <|end_search_query|> · tối đa MAX_SEARCH_LIMIT lần tìm · truy vấn phụ thuộc toàn bộ '
       'ngữ cảnh đã suy luận', size=12, color=MUTED)


def s_rid():
    sl = _new(K3, 'Reason-in-Documents: tinh lọc hai giai đoạn', BLUE,
              notes='Mô-đun dùng chính LRM với chỉ dẫn riêng. Giai đoạn 1 phân tích tài liệu theo chuỗi suy luận trước '
                    'và truy vấn; giai đoạn 2 viết phần Final Information ngắn gọn. Trong cài đặt, hai giai đoạn nằm '
                    'trong cùng một lần sinh.')
    cx = ML + 3.15
    layers = [(6.3, BLUE, [[('Tài liệu thô ', {'bold': True}), ('D', {'italic': True, 'bold': True}),
                            ('(i)', {'sup': True, 'bold': True})],
                           'top-k trang Web, mỗi trang ~3 000 ký tự quanh đoạn trích']),
              (5.1, TEAL, [[('Giai đoạn 1 · r', {'bold': True}), ('docs', {'sub': True, 'bold': True})],
                           'Phân tích theo chuỗi suy luận trước + truy vấn hiện tại']),
              (3.9, GREEN, [[('Giai đoạn 2 · r', {'bold': True}), ('final', {'sub': True, 'bold': True})],
                            '“Final Information” ngắn gọn'])]
    for i, (w, c, txt) in enumerate(layers):
        y = 1.78 + i * 1.18
        b = box(sl, cx - w / 2, y, w, 0.95, fill=TINT[c], line=c, lw=1.25, shape='rrect')
        shape_text(b, [{'r': txt[0], 'size': 15, 'color': NAVY}, {'r': [txt[1]], 'size': 12.5, 'color': BODY}],
                   margin=0.12)
        if i < 2:
            arrow(sl, cx, y + 0.97, cx, y + 1.16, MUTED, 1.75)
    arrow(sl, cx, 1.78 + 2 * 1.18 + 0.97, cx, 5.4, MUTED, 1.75)
    chip(sl, cx - 3.15, 5.45, 3.05, 0.52, 'Chèn vào chuỗi suy luận chính', GREEN, size=13)
    chip(sl, cx + 0.1, 5.45, 3.05, 0.52, 'hoặc “No helpful information found.”', MUTED, size=12, bold=False)
    x0 = 7.45
    card(sl, x0, 1.75, XR - x0, 3.2)
    tb(sl, x0 + 0.3, 1.9, 4.5, 0.4, 'Khác RECOMP ở ba điểm', size=17, color=NAVY, bold=True)
    pts = [('cpu', TEAL, 'Bộ nén là chính LRM — không cần huấn luyện thêm'),
           ('layers', PURPLE, 'Điều kiện hóa trên cả chuỗi suy luận, không chỉ truy vấn'),
           ('up', CORAL, 'Tách khỏi chuỗi chính → ngữ cảnh chính ngắn, ít nhiễu')]
    for i, (k, c, t) in enumerate(pts):
        yy = 2.45 + i * 0.8
        icon(sl, k, x0 + 0.6, yy + 0.3, 0.52, c)
        tb(sl, x0 + 1.05, yy, 3.95, 0.6, t, size=13.5, color=BODY, anchor='m')
    card(sl, x0, 5.15, XR - x0, 1.3, accent=AMBER)
    icon(sl, 'warn', x0 + 0.6, 5.8, 0.52, AMBER)
    tb(sl, x0 + 1.05, 5.22, 3.95, 1.16,
       [[('Đổi lại: ', {'bold': True, 'color': AMBER}),
         ('thêm 1 lượt sinh LRM mỗi lần tìm; mô-đun có thể tự suy diễn sai.', {})]], size=13.5, anchor='m')


def s_impl():
    sl = _new(K3, 'Suy luận theo lô và các chi tiết cài đặt', BLUE,
              notes='Các chi tiết lấy từ mã nguồn công khai. Đáng chú ý: bài báo nêu 32 768 token, nhưng mã nguồn chỉ '
                    'dùng mức này cho AIME, AMC và LiveCodeBench; các bộ khác 20 480 token — cần lưu ý khi tái lập.')
    tiles = [('search', BLUE, '5 / 10', 26, 'MAX_SEARCH_LIMIT',
              'Số lần tìm tối đa: mặc định / hỏi đáp nhiều bước; vượt giới hạn → buộc tự kết luận', None),
             ('loop', TEAL, '15', 26, 'MAX_TURN', 'Số vòng sinh – truy xuất tối đa với hỏi đáp nhiều bước', None),
             ('warn', AMBER, '32 768 ≠ 20 480', 21, 'Ngân sách token',
              'Bài báo nêu 32 768; mã nguồn chỉ dùng cho AIME, AMC, LCB → lưu ý khi tái lập', AMBER),
             ('doc', PURPLE, '3 000', 26, 'max_doc_len (ký tự)',
              'Cửa sổ quanh câu khớp đoạn trích nhất (F1 ≥ 0.2), trang cắt ở 50 000 ký tự', None),
             ('db', GREEN, 'Bộ đệm', 24, 'Theo truy vấn & URL', 'Tránh gọi API lặp lại, giảm chi phí, bảo đảm tái lập',
              None),
             ('layers', CORAL, 'Theo lô', 24, 'Suy luận batch (vLLM)',
              'Gom mọi chuỗi chờ tìm trong một vòng → gọi Search và Reason-in-Documents một lần', None)]
    w, g = 3.75, (CW - 3 * 3.75) / 2
    for i, (k, c, v, vs, lab, d, acc) in enumerate(tiles):
        x = ML + (i % 3) * (w + g)
        y = 1.75 + (i // 3) * 2.42
        card(sl, x, y, w, 2.22, accent=acc)
        icon(sl, k, x + 0.5, y + 0.52, 0.56, c)
        tb(sl, x + 0.95, y + 0.17, w - 1.1, 0.7, v, size=vs, color=NAVY, bold=True, anchor='m')
        tb(sl, x + 0.3, y + 1.0, w - 0.5, 0.36, lab, size=14, color=c if c != AMBER else AMBER, bold=True)
        tb(sl, x + 0.3, y + 1.38, w - 0.5, 0.8, d, size=12, color=MUTED, ls=1.05)


# =====================================================================  PHẦN 4
K4 = '04 · THỰC NGHIỆM & ĐÁNH GIÁ'


def s_setup():
    sl = _new(K4, 'Thiết lập gốc: 11 bộ dữ liệu, hai nhóm nhiệm vụ', PURPLE,
              notes='Công trình gốc đánh giá trên năm bộ suy luận khó chấm bằng Pass@1, và sáu bộ hỏi đáp miền mở chấm '
                    'bằng EM và F1. GPQA được thiết kế để “chống tra Google”, phù hợp để thử kết hợp tìm kiếm với suy '
                    'luận chuyên sâu.')
    panels = [(ML, 'flask', BLUE, 'Suy luận khó', 'Pass@1',
               [('GPQA diamond', 'khoa học trình độ tiến sĩ', '198'), ('MATH500', 'toán, từ tập kiểm tra MATH', '500'),
                ('AMC23', 'đề thi toán 2023', '40'), ('AIME24', 'đề thi toán 2024, khó hơn', '30'),
                ('LiveCodeBench', 'lập trình 08–11/2024', '112')]),
              (6.78, 'chat', TEAL, 'Hỏi đáp miền mở', 'EM · F1',
               [('NQ', 'một bước, tra cứu sự kiện', '≤500'), ('TriviaQA', 'một bước', '≤500'),
                ('HotpotQA', 'nhiều bước, nhiều đoạn Wikipedia', '≤500'),
                ('2WikiMultihopQA', 'có đường suy luận tường minh', '≤500'),
                ('MuSiQue', '2–4 bước ghép từ câu một bước', '≤500'),
                ('Bamboogle', 'câu Google trả lời sai', '125')])]
    for x, k, c, t, m, rows in panels:
        w = 5.8
        card(sl, x, 1.72, w, 3.95)
        icon(sl, k, x + 0.5, 2.2, 0.56, c)
        tb(sl, x + 0.95, 1.98, 3, 0.45, t, size=18, color=NAVY, bold=True, anchor='m')
        chip(sl, x + w - 1.45, 2.02, 1.2, 0.38, m, c, size=12)
        rh = 3.0 / len(rows)
        for j, (n, d, cnt) in enumerate(rows):
            yy = 2.6 + j * rh
            if j:
                hline(sl, x + 0.3, yy, x + w - 0.3, LINE, 0.75)
            tb(sl, x + 0.3, yy, 4.6, rh, [[(n, {'bold': True, 'color': NAVY}), ('  ·  ' + d, {'color': MUTED})]],
               size=13, anchor='m')
            tb(sl, x + w - 1.2, yy, 0.9, rh, cnt, size=14, color=c, bold=True, align='r', anchor='m')
    band(sl, ML, 5.88, CW, 0.62,
         'Đối chứng: suy luận trực tiếp · RAG tiêu chuẩn (10 tài liệu) · RAgent kiểu ReAct   |   Bing (k = 10) + Jina Reader',
         size=14, icon_kind='search', icon_color=PURPLE)


def s_metrics():
    sl = _new(K4, 'Đọc kết quả đúng cách: độ đo và kiểm định', PURPLE,
              notes='Báo cáo dùng EM, F1 và Pass@1 như bản gốc, thêm KTC bootstrap ghép cặp và McNemar chính xác với '
                    'hiệu chỉnh Holm. Ví dụ: +2.0 điểm trên GPQA chỉ khoảng 4 câu; kể cả khi 4 câu đều nghiêng một '
                    'phía, p vẫn bằng 0.125.')
    ms = [('target', BLUE, 'EM / F1 — hỏi đáp', 'Khớp chính xác sau chuẩn hóa; F1 cho điểm một phần theo token'),
          ('check', TEAL, 'Pass@1 — suy luận khó', 'Tỉ lệ đúng, mỗi câu sinh một lần ở nhiệt độ 0.7'),
          ('dice', PURPLE, 'Bootstrap ghép cặp', '10 000 lượt lấy mẫu lại theo câu → KTC 95% của chênh lệch'),
          ('scale', GREEN, 'McNemar chính xác + Holm', 'Kiểm định cặp bất đồng; hiệu chỉnh khi so nhiều cặp')]
    for i, (k, c, t, d) in enumerate(ms):
        y = 1.75 + i * 1.19
        card(sl, ML, y, 6.2, 1.04)
        icon(sl, k, ML + 0.52, y + 0.52, 0.56, c)
        tb(sl, ML + 1.0, y + 0.1, 5.0, 0.4, t, size=15, color=NAVY, bold=True)
        tb(sl, ML + 1.0, y + 0.5, 5.0, 0.45, d, size=12.5, color=MUTED)
    x0 = 7.3
    card(sl, x0, 1.75, XR - x0, 4.7, accent=AMBER)
    tb(sl, x0 + 0.35, 1.95, 4.6, 0.38, 'Ví dụ: vì sao cần kiểm định?', size=14, color=AMBER, bold=True)
    tb(sl, x0 + 0.35, 2.35, 4.6, 0.85, '+2.0 điểm', size=40, color=NAVY, bold=True, anchor='m')
    tb(sl, x0 + 0.35, 3.2, 4.6, 0.6, 'Search-o1 so với RAgent trên GPQA ≈ 4 / 198 câu', size=14, color=BODY)
    hline(sl, x0 + 0.35, 3.9, XR - 0.35, LINE, 0.75)
    tb(sl, x0 + 0.35, 4.0, 4.6, 0.4, 'Kể cả khi cả 4 câu đều nghiêng về Search-o1:', size=13, color=MUTED)
    tb(sl, x0 + 0.35, 4.4, 4.6, 0.7, [[('p = 2 · 2', {}), ('−4', {'sup': True}), (' = 0.125', {})]], size=28,
       color=AMBER, bold=True, anchor='m')
    tb(sl, x0 + 0.35, 5.2, 4.6, 1.1, 'Chênh lệch nhỏ chưa đủ để kết luận thứ tự giữa hai phương pháp', size=14,
       color=NAVY, bold=True)


def notes_col(sl, x, items, y=1.75, h=1.45, gap=0.17):
    """Cột chú thích số lớn bên phải biểu đồ."""
    w = XR - x
    for i, (big, c, text) in enumerate(items):
        yy = y + i * (h + gap)
        card(sl, x, yy, w, h)
        tb(sl, x + 0.25, yy + 0.1, w - 0.4, 0.6, big, size=24, color=c, bold=True, anchor='m')
        tb(sl, x + 0.25, yy + 0.68, w - 0.4, h - 0.75, text, size=12.5, color=BODY, ls=1.05)


def s_res_reasoning():
    sl = _new(K4, 'Kết quả gốc: suy luận khó (Pass@1, QwQ-32B)', PURPLE,
              notes='Search-o1 tốt nhất hoặc ngang tốt nhất trên phần lớn bộ. Trên GPQA hơn suy luận trực tiếp 5.5 điểm; '
                    'trên toán chỉ tăng 2.5 đến 3.4; trên LiveCodeBench bằng suy luận trực tiếp.')
    card(sl, ML, 1.72, 8.0, 4.75)
    bar_chart(sl, ML + 0.1, 1.8, 7.8, 4.6, ['GPQA', 'MATH500', 'AMC23', 'AIME24', 'LiveCodeBench'],
              [('Trực tiếp', [58.1, 83.2, 82.5, 53.3, 33.0], DIRECT),
               ('RAG', [58.6, 84.8, 82.5, 50.0, 24.1], RAGC),
               ('RAgent', [61.6, 85.0, 85.0, 56.7, 26.8], RAGENT),
               ('Search-o1', [63.6, 86.4, 85.0, 56.7, 33.0], SO1)],
              ymin=0, ymax=100, label_size=8.5, gap=45, overlap=-5, major=20)
    notes_col(sl, 9.0, [('+5.5', GREEN, 'GPQA: Search-o1 so với suy luận trực tiếp (RAG chỉ +0.5)'),
                        ('+2.5 → +3.4', AMBER, 'Toán (MATH500, AMC23, AIME24): mức tăng khiêm tốn'),
                        ('±0.0', MUTED, 'LiveCodeBench: Search-o1 chỉ bằng suy luận trực tiếp (33.0)')])


def s_ablation():
    sl = _new(K4, 'Đóng góp riêng của từng thành phần (Δ Pass@1)', PURPLE,
              notes='Bảng chênh lệch giữa các cấu hình cùng dùng QwQ-32B. RAG tiêu chuẩn có thể gây hại trên AIME24 và '
                    'LiveCodeBench. Hàng Search-o1 so với RAgent gần như ablation của Reason-in-Documents: chỉ rõ trên '
                    'LiveCodeBench; +2.0 trên GPQA chỉ khoảng 4 câu.')
    cols = ['GPQA', 'MATH500', 'AMC23', 'AIME24', 'LCB', 'TB']
    rows = [('RAG so với trực tiếp', [0.5, 1.6, 0.0, -3.3, -8.9, -2.0]),
            ('RAgent so với trực tiếp', [3.5, 1.8, 2.5, 3.4, -6.2, 1.0]),
            ('Search-o1 so với RAgent', [2.0, 1.4, 0.0, 0.0, 6.2, 1.9]),
            ('Search-o1 so với trực tiếp', [5.5, 3.2, 2.5, 3.4, 0.0, 2.9])]
    lx, lw = ML, 3.2
    cw, cg = 1.4, (CW - lw - 6 * 1.4) / 6
    for j, c in enumerate(cols):
        x = lx + lw + cg + j * (cw + cg)
        tb(sl, x, 1.72, cw, 0.4, c, size=13, color=NAVY, bold=True, align='c', anchor='m')
    for i, (lab, vals) in enumerate(rows):
        y = 2.18 + i * 0.68
        tb(sl, lx, y, lw, 0.62, lab, size=14, color=BODY, bold=(i >= 2), anchor='m')
        for j, v in enumerate(vals):
            x = lx + lw + cg + j * (cw + cg)
            t = min(abs(v) / 9.0, 1.0)
            if v > 0:
                fill = blend('FFFFFF', GREEN, 0.12 + 0.8 * t)
            elif v < 0:
                fill = blend('FFFFFF', RED, 0.12 + 0.8 * t)
            else:
                fill = 'FFFFFF'
            dark = t > 0.45
            b = box(sl, x, y, cw, 0.62, fill=fill, line=LINE if v == 0 else None, shape='rrect', radius=0.08)
            txt = ('+%.1f' % v) if v > 0 else ('−%.1f' % abs(v) if v < 0 else '0.0')
            shape_text(b, txt, size=15, color='FFFFFF' if dark else BODY, bold=True)
    notes = [('warn', RED, 'RAG tiêu chuẩn có thể gây hại: −3.3 (AIME24), −8.9 (LiveCodeBench)'),
             ('funnel', TEAL, 'Search-o1 vs RAgent chỉ rõ ở LiveCodeBench: +6.2 ≈ 7 / 112 bài'),
             ('scale', PURPLE, '+2.0 trên GPQA ≈ 4 câu — chưa đủ để kết luận')]
    w, g = 3.75, (CW - 3 * 3.75) / 2
    for i, (k, c, t) in enumerate(notes):
        x = ML + i * (w + g)
        card(sl, x, 5.15, w, 1.3)
        icon(sl, k, x + 0.48, 5.8, 0.5, c)
        tb(sl, x + 0.9, 5.2, w - 1.1, 1.2, t, size=13, color=BODY, anchor='m')


def s_res_qa():
    sl = _new(K4, 'Kết quả gốc: hỏi đáp nhiều bước (EM, QwQ-32B)', PURPLE,
              notes='Trên bốn bộ nhiều bước, Search-o1 đạt EM trung bình 43.95, cao hơn RAgent 41.75 và RAG 33.9. '
                    'Hạn chế: trên TriviaQA một bước, Search-o1 kém cả RAG tiêu chuẩn — tinh lọc có thể làm mất chi tiết.')
    card(sl, ML, 1.72, 8.0, 4.75)
    bar_chart(sl, ML + 0.1, 1.8, 7.8, 4.6, ['HotpotQA', '2WikiMultihopQA', 'MuSiQue', 'Bamboogle'],
              [('Trực tiếp', [25.4, 34.4, 9.0, 38.4], DIRECT),
               ('RAG', [34.2, 35.6, 10.6, 55.2], RAGC),
               ('RAgent', [43.0, 58.4, 13.6, 52.0], RAGENT),
               ('Search-o1', [45.2, 58.0, 16.6, 56.0], SO1)],
              ymin=0, ymax=70, label_size=9, gap=50, overlap=-5, major=10)
    notes_col(sl, 9.0, [('43.95', NAVY2, 'EM trung bình 4 bộ nhiều bước (RAgent 41.75 · RAG 33.9)'),
                        ('+7.6 → +23.6', GREEN, 'EM so với suy luận trực tiếp trên các bộ nhiều bước'),
                        ('63.4 < 65.8', RED, 'TriviaQA một bước: Search-o1 kém RAG — tinh lọc có thể làm mất chi tiết')])


def s_topk():
    sl = _new(K4, 'Số tài liệu truy xuất và tính tổng quát', PURPLE,
              notes='Pass@1 tổng thể của Search-o1 trên GPQA tăng theo số tài liệu k và cao nhất ở k = 10; ngay với k = 1 '
                    'đã vượt RAG tiêu chuẩn dùng 10 tài liệu. Giá trị k = 2, 3, 5 đọc từ hình của bài báo. Với mô hình '
                    'nền mạnh hơn, lợi ích của tìm kiếm giảm.')
    card(sl, ML, 1.72, 7.6, 4.75)
    tb(sl, ML + 0.3, 1.82, 7, 0.35, 'Pass@1 tổng thể trên GPQA theo số tài liệu k mỗi lần truy xuất', size=13,
       color=MUTED, bold=True)
    line_chart(sl, ML + 0.1, 2.15, 7.4, 4.25, ['k = 1', 'k = 2', 'k = 3', 'k = 5', 'k = 10'],
               [('Search-o1', [59.6, 61.1, 61.1, 62.1, 63.6], SO1, 'main'),
                ('Trực tiếp', [58.1] * 5, DIRECT, 'dash'),
                ('RAG (k = 10)', [58.6] * 5, RAGC, 'dashdot')], ymin=56, ymax=65, major=1)
    x0 = 8.65
    card(sl, x0, 1.72, XR - x0, 1.75, accent=GREEN)
    tb(sl, x0 + 0.25, 1.85, 3.6, 0.6, 'k = 1 đã vượt', size=22, color=GREEN, bold=True, anchor='m')
    tb(sl, x0 + 0.25, 2.45, 3.5, 0.95, 'RAG dùng 10 tài liệu (59.6 so với 58.6) — phù hợp giả thuyết tinh lọc giúp '
       'tận dụng tài liệu', size=12, color=BODY)
    card(sl, x0, 3.65, XR - x0, 2.82)
    tb(sl, x0 + 0.25, 3.75, 3.6, 0.38, 'Mô hình nền khác (GPQA)', size=14, color=NAVY, bold=True)
    for i, (m, a, b, d) in enumerate([('Sky-T1-32B', '57.6', '60.6', '+3.0'),
                                      ('R1-Distill-Qwen-32B', '65.7', '67.2', '+1.5')]):
        yy = 4.2 + i * 0.68
        tb(sl, x0 + 0.25, yy, 2.2, 0.6, [m, [(a + ' → ' + b, {'color': MUTED, 'size': 11.5})]], size=12.5,
           color=BODY, bold=True)
        tb(sl, XR - 1.1, yy, 0.85, 0.6, d, size=18, color=GREEN, bold=True, align='r', anchor='m')
    tb(sl, x0 + 0.25, 5.62, 3.55, 0.8, 'Mô hình nền càng mạnh, lợi ích biên của tìm kiếm càng giảm', size=12,
       color=MUTED, italic=True)


def s_expert():
    sl = _new(K4, 'So với chuyên gia người trên GPQA extended', PURPLE,
              notes='Điểm tổng của Search-o1 (57.9) vượt chuyên gia tốt nhất (48.9), nhưng so theo đúng chuyên ngành thì '
                    'chỉ vượt rõ ở vật lý, ngang ở sinh học và thấp hơn nhiều ở hóa học.')
    card(sl, ML, 1.72, 7.6, 4.75)
    tb(sl, ML + 0.3, 1.82, 7, 0.35, 'Độ chính xác (%) · chuyên gia đúng chuyên ngành so với Search-o1', size=13,
       color=MUTED, bold=True)
    bar_chart(sl, ML + 0.1, 2.15, 7.4, 4.25, ['Vật lý', 'Hóa học', 'Sinh học', 'Tổng'],
              [('Chuyên gia (đúng ngành / tốt nhất)', [57.9, 72.6, 68.9, 48.9], PURPLE),
               ('Search-o1', [68.7, 40.7, 69.5, 57.9], SO1)],
              horizontal=True, ymin=0, ymax=85, show_val=False, gap=55, overlap=-10, label_size=11)
    notes_col(sl, 8.65, [('+10.8', GREEN, 'Vật lý: vượt rõ nhà vật lý (68.7 so với 57.9)'),
                         ('+0.6', AMBER, 'Sinh học: về thực chất ngang nhà sinh học'),
                         ('−31.9', RED, 'Hóa học: thấp hơn nhiều nhà hóa học (40.7 so với 72.6)')])


def s_repro_setup():
    sl = _new(K4, 'Tái hiện E1: thay đổi so với thiết lập gốc', PURPLE,
              notes='Đề tài thay mô hình nền, công cụ tìm kiếm và thu nhỏ tập kiểm tra cho vừa tài nguyên. Vì vậy chỉ so '
                    'thứ tự và chiều chênh lệch giữa các phương pháp. Một lỗi chèn token <|im_end|> ở bản cài đặt ban đầu '
                    'đã được sửa và toàn bộ lượt Search-o1 được chạy lại.')
    tb(sl, 3.25, 1.68, 3.9, 0.3, 'Công trình gốc', size=12.5, color=MUTED, bold=True, anchor='m')
    tb(sl, 7.85, 1.68, 4.5, 0.3, 'Tái hiện của đề tài', size=12.5, color=PURPLE, bold=True, anchor='m')
    rows = [('cpu', BLUE, 'Mô hình nền', 'QwQ-32B-Preview', 'Qwen3-14B-AWQ, chế độ suy nghĩ, 2 GPU T4'),
            ('search', TEAL, 'Tìm kiếm', 'Bing (US-EN) + Jina Reader',
             'Serper/Google (GPQA) · Wikipedia (hỏi đáp)'),
            ('db', PURPLE, 'Tập kiểm tra', 'GPQA 198 câu · hỏi đáp ≤500 câu/bộ', '50 câu GPQA · 27 câu mỗi bộ hỏi đáp'),
            ('scale', GREEN, 'So sánh', 'Trực tiếp · RAG · RAgent · Search-o1', 'Trực tiếp · RAG (GPQA) · Search-o1'),
            ('gear', CORAL, 'Thực thi', 'Sinh theo lô, ngoại tuyến', 'Bộ điều phối bất đồng bộ; sửa lỗi <|im_end|>')]
    for i, (k, c, lab, a, b) in enumerate(rows):
        y = 2.05 + i * 0.77
        icon(sl, k, ML + 0.3, y + 0.33, 0.48, c)
        tb(sl, ML + 0.68, y, 1.8, 0.66, lab, size=14, color=NAVY, bold=True, anchor='m')
        bb = box(sl, 3.15, y, 4.0, 0.66, fill=CARD, line=LINE, shape='rrect')
        shape_text(bb, a, size=13, color=MUTED, align='l', margin=0.15)
        box(sl, 7.25, y + 0.2, 0.42, 0.26, fill=LINE, shape='rarrow')
        bb = box(sl, 7.78, y, XR - 7.78, 0.66, fill=CARD, line=PURPLE, lw=1.25, shape='rrect')
        shape_text(bb, b, size=13, color=BODY, bold=True, align='l', margin=0.15)
    band(sl, ML, 5.98, CW, 0.56,
         'Chỉ so thứ tự & chiều chênh lệch, không so giá trị tuyệt đối · tiêu chí thành công cố định trước',
         size=14, icon_kind='flag', icon_color=AMBER)


def s_repro_qa():
    sl = _new(K4, 'E1 – hỏi đáp nhiều bước: Search-o1 hơn ở cả bốn bộ', PURPLE,
              notes='Với Qwen3-14B, Search-o1 có EM cao hơn suy luận trực tiếp ở cả bốn bộ, cùng chiều bản gốc. KTC ở '
                    'HotpotQA, 2Wiki và MuSiQue không chứa 0, nhưng sau hiệu chỉnh Holm cho bảy phép so sánh chưa có '
                    'chênh lệch nào đạt ý nghĩa; gần nhất là MuSiQue với p = 0.055.')
    card(sl, ML, 1.72, 7.4, 4.75)
    tb(sl, ML + 0.3, 1.82, 7, 0.35, 'EM (%) trên 27 câu kiểm tra mỗi bộ · Qwen3-14B-AWQ', size=13, color=MUTED,
       bold=True)
    bar_chart(sl, ML + 0.1, 2.15, 7.2, 4.25, ['HotpotQA', '2Wiki', 'MuSiQue', 'Bamboogle'],
              [('Trực tiếp', [22.2, 22.2, 3.7, 37.0], DIRECT), ('Search-o1', [44.4, 44.4, 33.3, 44.4], SO1)],
              ymin=0, ymax=55, gap=70, overlap=-5, label_size=11, major=10)
    x0 = 8.45
    card(sl, x0, 1.72, XR - x0, 4.75)
    tb(sl, x0 + 0.3, 1.85, 3.8, 0.38, 'Chênh lệch EM [KTC 95%]', size=14, color=NAVY, bold=True)
    ds = [('HotpotQA', '+22.2', '[+7.4, +37.0]', GREEN), ('2Wiki', '+22.2', '[+3.7, +40.7]', GREEN),
          ('MuSiQue', '+29.6', '[+14.8, +48.1]', GREEN), ('Bamboogle', '+7.4', '[−11.1, +25.9]', AMBER)]
    for i, (n, d, ci, c) in enumerate(ds):
        y = 2.35 + i * 0.66
        if i:
            hline(sl, x0 + 0.3, y, XR - 0.3, LINE, 0.75)
        tb(sl, x0 + 0.3, y, 1.4, 0.62, n, size=13, color=BODY, bold=True, anchor='m')
        tb(sl, x0 + 1.6, y, 0.95, 0.62, d, size=16, color=c, bold=True, anchor='m', align='r')
        tb(sl, x0 + 2.6, y, 1.5, 0.62, ci, size=11.5, color=MUTED, anchor='m')
    box(sl, x0 + 0.3, 5.1, XR - x0 - 0.6, 1.18, fill=TINT[AMBER], shape='rrect')
    tb(sl, x0 + 0.45, 5.1, XR - x0 - 0.9, 1.18,
       [[('Sau Holm: ', {'bold': True, 'color': AMBER}),
         ('chưa chênh lệch nào có ý nghĩa ở mức 0.05 (gần nhất MuSiQue, p = 0.055)', {})]], size=12.5,
       anchor='m')


def s_repro_gpqa():
    sl = _new(K4, 'E1 – GPQA: Search-o1 chưa phát huy lợi thế', PURPLE,
              notes='Trên 50 câu GPQA, suy luận trực tiếp đạt 76%, Search-o1 68%. KTC của chênh lệch từ −22 đến +6, '
                    'chứa cả 0 lẫn +5.5 của bản gốc. Nguyên nhân khả dĩ: Qwen3 chỉ tự tìm ở 5 trong 50 câu.')
    data = [('Suy luận trực tiếp', 76.0, '[64.0, 88.0]', DIRECT), ('RAG tiêu chuẩn', 74.0, '[62.0, 86.0]', RAGC),
            ('Search-o1', 68.0, '[56.0, 80.0]', SO1)]
    for i, (n, v, ci, c) in enumerate(data):
        y = 1.72 + i * 1.33
        card(sl, ML, y, 5.0, 1.18)
        tb(sl, ML + 0.25, y + 0.08, 2.8, 0.42, n, size=14, color=BODY, bold=True, anchor='m')
        tb(sl, ML + 3.0, y + 0.04, 1.8, 0.55, '%.1f%%' % v, size=24, color=NAVY, bold=True, align='r', anchor='m')
        box(sl, ML + 0.25, y + 0.72, 3.4, 0.16, fill=GRID, shape='rrect', adj=[0.5])
        box(sl, ML + 0.25, y + 0.72, 3.4 * v / 100, 0.16, fill=c, shape='rrect', adj=[0.5])
        tb(sl, ML + 3.75, y + 0.62, 1.1, 0.36, ci, size=11, color=MUTED, align='r', anchor='m')
    tb(sl, ML, 5.78, 5.0, 0.68,
       [[('Search-o1 − Trực tiếp: −8.0 điểm ', {'bold': True, 'color': NAVY}),
         ('[−22, +6] — chứa cả 0 lẫn +5.5 của bản gốc', {'color': MUTED})]], size=12.5, anchor='m')
    x0 = 6.1
    card(sl, x0, 1.72, XR - x0, 4.75)
    tb(sl, x0 + 0.35, 1.88, 5.8, 0.4, 'Qwen3 hiếm khi tự tìm trên GPQA', size=17, color=NAVY, bold=True)
    searched = {3, 11, 22, 31, 44}
    d, sp = 0.32, 0.46
    gx = x0 + (XR - x0 - (9 * sp + d)) / 2
    for k in range(50):
        r, c = divmod(k, 10)
        box(sl, gx + c * sp, 2.5 + r * sp, d, d, fill=SO1 if k in searched else GRID, shape='oval')
    tb(sl, x0 + 0.35, 4.85, 5.8, 0.36,
       [[('●', {'color': SO1}), ('  có truy vấn: 5 / 50 câu (10%)', {'bold': True})]], size=13, color=BODY,
       align='c')
    tb(sl, x0 + 0.4, 5.3, 5.7, 1.1,
       [{'r': ['45 câu không tìm: đổi kết quả 5 ↔ 4 câu, gần cân bằng'], 'bullet': True, 'sa': 3},
        {'r': ['Trực tiếp đã đạt 76% (QwQ gốc: 58.1%) → ít chỗ để cải thiện'], 'bullet': True}],
       size=12.5, color=BODY, bullet_color=SO1)


def s_forest():
    sl = _new(K4, 'Chênh lệch tái hiện so với kết quả gốc', PURPLE,
              notes='Mỗi hàng là một phép so sánh ghép cặp. Hình thoi là chênh lệch của bản gốc, chấm tròn kèm thanh là '
                    'chênh lệch tái hiện với KTC 95%. Bốn hàng hỏi đáp cùng chiều bản gốc; ba hàng GPQA ngược chiều. '
                    'Sau Holm không hàng nào đạt p < 0.05.')
    rows = [('GPQA', 'Search-o1 − Trực tiếp', 5.5, -8.0, -22.0, 6.0, '1.000', False),
            ('GPQA', 'Search-o1 − RAG', 5.0, -6.0, -18.0, 6.0, '1.000', False),
            ('GPQA', 'RAG − Trực tiếp', 0.5, -2.0, -16.0, 10.0, '1.000', False),
            ('HotpotQA', 'Search-o1 − Trực tiếp', 19.8, 22.2, 7.4, 37.0, '0.188', True),
            ('2Wiki', 'Search-o1 − Trực tiếp', 23.6, 22.2, 3.7, 40.7, '0.352', True),
            ('MuSiQue', 'Search-o1 − Trực tiếp', 7.6, 29.6, 14.8, 48.1, '0.055', True),
            ('Bamboogle', 'Search-o1 − Trực tiếp', 17.6, 7.4, -11.1, 25.9, '1.000', True)]
    card(sl, ML, 1.65, CW, 4.22)
    px0, px1, vmin, vmax = 4.35, 9.75, -25.0, 50.0
    X = lambda v: px0 + (v - vmin) / (vmax - vmin) * (px1 - px0)
    tb(sl, ML + 0.25, 1.75, 3.3, 0.35, 'Bộ dữ liệu · so sánh', size=12, color=MUTED, bold=True, anchor='m')
    tb(sl, px0, 1.75, px1 - px0, 0.35,
       [[('◆', {'color': AMBER}), (' gốc     ', {}), ('●', {'color': SO1}), (' tái hiện + KTC 95%', {})]],
       size=12, color=MUTED, bold=True, align='c', anchor='m')
    tb(sl, 9.95, 1.75, 1.0, 0.35, 'p (Holm)', size=12, color=MUTED, bold=True, align='c', anchor='m')
    tb(sl, 11.1, 1.75, 1.35, 0.35, 'Cùng chiều', size=12, color=MUTED, bold=True, align='c', anchor='m')
    y0, rh = 2.15, 0.47
    for v in (-20, 0, 20, 40):
        x = X(v)
        c = sl.shapes.add_connector(1, I(x), I(y0 - 0.02), I(x), I(y0 + 7 * rh + 0.02))
        c.line.color.rgb = rgb(MUTED if v == 0 else GRID)
        c.line.width = Pt(1.25 if v == 0 else 0.75)
        if v == 0:
            c.line.dash_style = MSO_LINE.DASH
        tb(sl, x - 0.4, y0 + 7 * rh + 0.04, 0.8, 0.28, ('+%d' % v) if v > 0 else ('−%d' % -v if v else '0'),
           size=11, color=MUTED, align='c', anchor='m')
    for i, (ds, cmp_, orig, rep, lo, hi, p, same) in enumerate(rows):
        cy = y0 + i * rh + rh / 2
        if i == 3:
            hline(sl, ML + 0.2, y0 + i * rh, XR - 0.2, LINE, 0.75)
        tb(sl, ML + 0.25, cy - rh / 2, 3.4, rh, [[(ds, {'bold': True, 'color': NAVY}), ('  ' + cmp_, {})]],
           size=12, color=BODY, anchor='m')
        box(sl, X(lo), cy - 0.04, X(hi) - X(lo), 0.08, fill=blend(SO1, 'FFFFFF', 0.45), shape='rrect', adj=[0.5])
        box(sl, X(rep) - 0.09, cy - 0.09, 0.18, 0.18, fill=SO1, shape='oval')
        box(sl, X(orig) - 0.11, cy - 0.11, 0.22, 0.22, fill=AMBER, shape='diamond')
        tb(sl, 9.95, cy - rh / 2, 1.0, rh, p, size=12, color=BODY, align='c', anchor='m')
        chip(sl, 11.25, cy - 0.16, 1.05, 0.32, 'có' if same else 'không', GREEN if same else RED, size=11)
    band(sl, ML, 6.0, CW, 0.55,
         'Tiêu chí đặt trước: (1) hỏi đáp đúng chiều, chưa đạt ý nghĩa · (2) GPQA không đạt · (3) chỉ đạt với '
         '“alternatively”', size=13, bold=False)


def s_behavior():
    sl = _new(K4, 'Hành vi tìm kiếm và chi phí — điều bản gốc chưa đo', PURPLE,
              notes='Ở hỏi đáp, 70 đến 100% số câu có truy vấn, ở GPQA chỉ 10%. Tính cả Reason-in-Documents, tổng token '
                    'gấp 1.3 đến 2.1 lần; thời gian trung vị gấp 18 đến 47 lần suy luận trực tiếp. Chỉ 66/318 thẻ truy vấn '
                    'nằm trong khối suy nghĩ: Qwen3 thường nghĩ xong mới tìm.')
    card(sl, ML, 1.72, 6.75, 4.75)
    tb(sl, ML + 0.3, 1.82, 6.2, 0.35, 'Tỉ lệ câu Search-o1 có ít nhất một truy vấn (%)', size=13, color=MUTED,
       bold=True)
    bar_chart(sl, ML + 0.1, 2.15, 6.55, 4.25, ['GPQA', 'HotpotQA', '2Wiki', 'MuSiQue', 'Bamboogle'],
              [('Tỉ lệ có truy vấn', [10, 85, 100, 89, 70], SO1)], ymin=0, ymax=115, legend=False, fmt='0"%"',
              gap=70, label_size=12, point_colors={0: RED}, major=20, show_val=False)
    items = [('chart', TEAL, '×1.3–2.1', 'Tổng token khi tính cả Reason-in-Documents (hỏi đáp)'),
             ('clock', AMBER, '×18–47', 'Thời gian trung vị mỗi câu so với suy luận trực tiếp (hỏi đáp)'),
             ('cpu', PURPLE, '66 / 318', 'thẻ truy vấn nằm trong <think> → Qwen3 thường nghĩ xong mới tìm')]
    x0 = 7.8
    for i, (k, c, big, t) in enumerate(items):
        y = 1.72 + i * 1.62
        card(sl, x0, y, XR - x0, 1.45)
        icon(sl, k, x0 + 0.5, y + 0.5, 0.54, c)
        tb(sl, x0 + 0.95, y + 0.12, 3.6, 0.6, big, size=24, color=NAVY, bold=True, anchor='m')
        tb(sl, x0 + 0.3, y + 0.8, XR - x0 - 0.5, 0.6, t, size=12.5, color=BODY)


def s_hedgewords():
    sl = _new(K4, 'Từ do dự: Qwen3 khác QwQ', PURPLE,
              notes='Qwen3 dùng “perhaps” ít hơn 3 đến 6 lần nhưng “wait” nhiều hơn 2 đến 3 lần so với QwQ. Search-o1 '
                    'giảm số đếm “wait” và “alternatively”, nhưng tính trên 1 000 từ thì không giảm: mức giảm chỉ do đầu '
                    'ra ngắn hơn. Bộ từ do dự cần chọn theo từng mô hình nền.')
    card(sl, ML, 1.72, 6.9, 4.75)
    tb(sl, ML + 0.3, 1.82, 6.4, 0.35, 'Số lần mỗi đầu ra · suy luận trực tiếp trên GPQA', size=13, color=MUTED,
       bold=True)
    bar_chart(sl, ML + 0.1, 2.15, 6.7, 4.25, ['perhaps', 'alternatively', 'wait', 'likely'],
              [('QwQ-32B (gốc)', [30.4, 27.1, 7.8, 2.8], AMBER), ('Qwen3-14B (tái hiện)', [5.0, 11.8, 23.1, 1.9], SO1)],
              ymin=0, ymax=35, gap=60, overlap=-5, label_size=11, major=5)
    x0 = 7.95
    card(sl, x0, 1.72, XR - x0, 3.25)
    tb(sl, x0 + 0.25, 1.82, 4.2, 0.38, 'Qwen3: trực tiếp → Search-o1', size=14, color=NAVY, bold=True)
    rows = [['Từ', 'Số đếm', '/ 1 000 từ'],
            ['wait', '23.1 → 19.4', '6.52 → 6.50'],
            ['alternatively', '11.8 → 10.5', '3.34 → 3.53'],
            ['perhaps', '5.0 → 5.3', '1.40 → 1.78']]
    table(sl, x0 + 0.2, 2.3, [1.45, 1.4, 1.38], rows, row_h=0.52, size=12.5, header_fill=NAVY2,
          aligns=['l', 'c', 'c'], bold_cols=(0,))
    card(sl, x0, 5.15, XR - x0, 1.32, accent=AMBER)
    tb(sl, x0 + 0.25, 5.2, XR - x0 - 0.45, 1.22,
       [[('Số đếm giảm vì đầu ra ngắn hơn', {'bold': True, 'color': AMBER}),
         (' — không phải bớt do dự → bộ từ cần chọn theo mô hình nền', {})]], size=13, anchor='m')


# =====================================================================  PHẦN 5
K5 = '05 · HEDGEGATE'


def s_gap():
    sl = _new(K5, 'Khoảng trống: mô hình ít tự tìm với câu hỏi chuyên môn', AMBER,
              notes='Chạy thử ba cỡ Qwen3 trên 12 câu dev: trên GPQA gần như không tự tìm (0, 2, 3 câu), trong khi trên '
                    'Bamboogle 8 đến 10 câu có truy vấn. Mô hình biết tìm khi câu hỏi là tra cứu sự kiện, nhưng bỏ qua công '
                    'cụ với câu hỏi chuyên môn. HedgeGate nhắm vào đúng khoảng trống này.')
    card(sl, ML, 1.72, 6.75, 4.75)
    tb(sl, ML + 0.3, 1.85, 6.2, 0.38, 'Số câu có truy vấn tự phát (12 câu dev mỗi lượt)', size=14, color=NAVY,
       bold=True)
    rows = [('GPQA · Qwen3-4B', 0, 0, RED), ('GPQA · Qwen3-8B', 2, 0, RED), ('GPQA · Qwen3-14B', 3, 0, RED),
            ('Bamboogle · 3 cỡ', 8, 2, TEAL)]
    d, sp, gx = 0.24, 0.3, ML + 2.3
    for i, (lab, full, half, c) in enumerate(rows):
        y = 2.5 + i * 0.75 + (0.3 if i == 3 else 0)
        tb(sl, ML + 0.3, y - 0.07, 2.0, 0.38, lab, size=12.5, color=BODY, bold=True, anchor='m')
        for k in range(12):
            f = c if k < full else (blend(c, 'FFFFFF', 0.6) if k < full + half else GRID)
            box(sl, gx + k * sp, y, d, d, fill=f, shape='rrect', radius=0.05)
        txt = ('%d / 12' % full) if not half else '8–10 / 12'
        tb(sl, gx + 12 * sp + 0.08, y - 0.07, 0.9, 0.38, txt, size=12, color=c, bold=True, anchor='m')
    hline(sl, ML + 0.3, 4.75, ML + 6.45, LINE, 0.75)
    tb(sl, ML + 0.3, 5.45, 6.2, 0.9,
       [[('Mô hình tự tìm khi tra cứu sự kiện, ', {}), ('nhưng gần như bỏ qua công cụ với câu hỏi chuyên môn', {
           'bold': True, 'color': NAVY})]], size=14, anchor='m')
    x0 = 7.8
    b = box(sl, x0, 1.72, XR - x0, 2.45, fill=CARD, line=AMBER, lw=1.25, shape='callout',
            adj=[-0.2, 0.62, 0.16667])
    icon(sl, 'bulb', x0 + 0.55, 2.27, 0.6, AMBER)
    tb(sl, x0 + 1.05, 1.9, XR - x0 - 1.3, 2.1,
       [[('“Khi người giải viết ', {}), ('“có lẽ”, “tôi không chắc”', {'bold': True, 'color': AMBER}),
         (' — đó thường là lúc nên tra cứu.”', {})]], size=16, color=NAVY, italic=True, anchor='m')
    card(sl, x0, 4.45, XR - x0, 2.0, accent=RED)
    tb(sl, x0 + 0.3, 4.6, XR - x0 - 0.5, 0.45, 'HedgeGate', size=20, color=RED, bold=True)
    tb(sl, x0 + 0.3, 5.1, XR - x0 - 0.5, 1.25,
       'Chủ động gợi ý tìm kiếm khi mật độ từ do dự vượt ngưỡng — không huấn luyện, coi mô hình là hộp đen',
       size=13.5, color=BODY)


def s_prior():
    sl = _new(K5, 'HedgeGate so với các công trình gần nhất', AMBER,
              notes='Các thành phần đều có tiền lệ: đo độ bất định bằng từ do dự, dùng từ do dự kích hoạt hành động, và '
                    'học khi nào truy xuất. Điểm mới là cách kết hợp: từ do dự của LRM kích hoạt tìm kiếm web, không huấn '
                    'luyện, trong vòng lặp kiểu Search-o1, có đối chứng ngẫu nhiên.')
    Y = {'t': '✓', 'color': GREEN, 'bold': True}
    N = {'t': '✗', 'color': MUTED}
    P = {'t': '(✓)', 'color': GREEN}
    Q = {'t': '?', 'color': MUTED, 'bold': True}

    def r(*xs):
        return [dict(x) if isinstance(x, dict) else x for x in xs]
    hi = {'fill': TINT[RED]}
    rows = [['Công trình', 'Tín hiệu', 'Hành động', 'Không huấn luyện', 'Hộp đen', 'Tìm web', 'So với Search-o1'],
            r('ReaLM-Retrieve', 'độ tự tin, đếm từ do dự', 'truy xuất', N, P, N, N),
            r('UGL', 'từ do dự', 'nhìn lại ảnh', Y, Y, N, N),
            r('TrigReason', 'từ do dự', 'chuyển LRM lớn hơn', P, Y, N, N),
            r('START', '“Wait”', 'gợi ý dùng Python', Y, Y, N, N),
            r('SELFDOUBT', 'HVR trên cả vết', 'chỉ đo', Y, Y, N, N),
            r('Probe&Prefill', 'trạng thái ẩn', 'quyết định gọi công cụ', N, N, Q, Y),
            [dict(t='HedgeGate', bold=True, color=RED, **hi), dict(t='mật độ do dự', bold=True, **hi),
             dict(t='gợi ý tìm web', bold=True, **hi), dict(Y, **hi), dict(Y, **hi), dict(Y, **hi), dict(Y, **hi)]]
    table(sl, ML, 1.72, [2.25, 2.45, 2.5, 1.25, 1.03, 1.03, 1.32], rows, row_h=0.47, size=13,
          aligns=['l', 'l', 'l', 'c', 'c', 'c', 'c'], bold_cols=(0,), header_size=11.5)
    tb(sl, ML, 5.55, CW, 0.3, '✓ có · ✗ không · (✓) suy ra từ mô tả trong bài · ? bài không nêu rõ', size=11,
       color=MUTED)
    band(sl, ML, 5.95, CW, 0.58, 'Điểm mới nằm ở cách kết hợp: từ do dự của LRM → tìm web, không huấn luyện, trong '
         'vòng lặp kiểu Search-o1', size=14, icon_kind='target', icon_color=GREEN)


def s_hg_flow():
    sl = _new(K5, 'Vòng lặp HedgeGate cho một câu hỏi', AMBER,
              notes='Bộ điều phối sinh từng khối tối đa 768 token. Nếu mô hình tự viết truy vấn thì đi nhánh Search-o1 '
                    'gốc. Nếu khối dừng vì đủ 768 token, HedgeGate tính mật độ do dự trên hai đoạn gần nhất; vượt ngưỡng '
                    'và thỏa điều kiện an toàn thì chèn câu gợi ý để mô hình viết truy vấn. Mọi truy vấn qua bộ lọc gần '
                    'trùng trước khi tìm web.')
    lx = 2.92
    lanes = [(1.72, 1.32, TINT[BLUE], BLUE, 'NHÁNH GỐC SEARCH-O1 (giữ nguyên)'),
             (3.17, 1.62, TINT[AMBER], AMBER, 'NHÁNH HEDGEGATE THÊM VÀO'),
             (4.92, 1.12, CARD, MUTED, 'KẾT THÚC')]
    for y, h, f, c, t in lanes:
        box(sl, lx, y, XR - lx, h, fill=f, line=LINE, shape='rrect')
        tb(sl, lx + 0.15, y + 0.04, 3.2, 0.25, t, size=9.5, color=c, bold=True, anchor='m')
    S = box(sl, ML, 3.37, 1.85, 1.22, fill=NAVY, shape='rrect')
    shape_text(S, [{'r': ['Sinh tiếp'], 'bold': True, 'size': 15}, {'r': ['≤ 768 token / khối'], 'size': 12}],
               color='FFFFFF')

    def node(x, y, w, h, txt, kind='proc', c=BLUE, size=12):
        if kind == 'dec':
            b = box(sl, x, y, w, h, fill=CARD, line=AMBER, lw=1.25, shape='hex', adj=[0.18, 1.1547])
        else:
            b = box(sl, x, y, w, h, fill=CARD, line=LINE, shape='rrect')
        shape_text(b, txt, size=size, color=BODY, margin=0.1)
        return b
    c1, c2, c3, c4 = 3.1, 5.55, 7.95, 10.5
    node(c1, 1.98, 2.15, 0.75, 'Mô hình tự viết truy vấn')
    node(c3, 1.98, 2.05, 0.75, [[('Bộ lọc gần trùng: ', {}), ('cos ≥ 0.8?', {'bold': True})]], 'dec')
    node(c4, 1.98, XR - c4 - 0.12, 0.75, [[('Tìm web + ', {}), ('Reason-in-Documents', {'bold': True})]])
    tb(sl, c3, 2.74, 2.4, 0.26, 'trùng → báo “đã tìm”', size=9.5, color=MUTED, align='c', anchor='m')
    node(c1, 3.55, 2.15, 0.92, [[('Đủ 768 token → tính ', {}), ('mật độ do dự s', {'bold': True}),
                                  ('t', {'bold': True, 'sub': True})]])
    node(c2, 3.55, 2.05, 0.92, [[('s', {'bold': True}), ('t', {'bold': True, 'sub': True}),
                                  (' ≥ τ và đủ điều kiện an toàn?', {'bold': True})]], 'dec', size=11.5)
    node(c3, 3.55, 2.05, 0.92, [[('Chèn câu gợi ý + thẻ truy vấn → mô hình viết ', {}), ('q′', {'bold': True})]],
         size=11.5)
    node(c1, 5.24, 2.15, 0.66, 'EOS / hết ngân sách')
    node(c2, 5.24, 2.05, 0.66, [[('Trích ', {}), ('đáp án cuối', {'bold': True})]])
    sx, sy = ML + 1.85, 3.98
    for ty in (2.355, 4.01, 5.57):
        arrow(sl, sx, sy, c1, ty, MUTED, 1.5, kind='elbow')
    arrow(sl, c1 + 2.15, 2.355, c3, 2.355, MUTED, 1.5)
    arrow(sl, c3 + 2.05, 2.355, c4, 2.355, MUTED, 1.5)
    tb(sl, c3 + 2.05, 2.06, 0.5, 0.25, 'mới', size=9.5, color=MUTED, align='c')
    arrow(sl, c1 + 2.15, 4.01, c2, 4.01, MUTED, 1.5)
    arrow(sl, c2 + 2.05, 4.01, c3, 4.01, MUTED, 1.5)
    tb(sl, c2 + 2.0, 3.72, 0.45, 0.25, 'có', size=9.5, color=AMBER, bold=True, align='c')
    arrow(sl, c3 + 1.025, 3.55, c3 + 1.025, 2.73 + 0.27, MUTED, 1.5)
    tb(sl, c3 + 1.1, 3.05, 0.4, 0.26, 'q′', size=11, color=MUTED, bold=True)
    polyline(sl, [(c2 + 1.025, 4.47), (c2 + 1.025, 4.68), (ML + 0.93, 4.68), (ML + 0.93, 4.59)], MUTED, 1.5)
    tb(sl, c2 + 1.08, 4.45, 1.5, 0.24, 'không → sinh tiếp', size=9.5, color=MUTED)
    gx = c4 + (XR - c4 - 0.12) / 2
    polyline(sl, [(gx, 1.98), (gx, 1.6), (ML + 0.93, 1.6), (ML + 0.93, 3.37)], MUTED, 1.5)
    tb(sl, 5.6, 1.75, 2.3, 0.22, '↑ chèn khối kết quả, sinh tiếp', size=9.5, color=MUTED, anchor='m')
    arrow(sl, c1 + 2.15, 5.57, c2, 5.57, MUTED, 1.5)
    tb(sl, ML, 6.15, CW, 0.34,
       'τ = 36.4 từ / 1 000 từ (phân vị 95 trên dev)  ·  tối đa M = 3 lần kích hoạt  ·  chờ C = 600 token sau mỗi lần tìm',
       size=12, color=MUTED)


def s_signal():
    sl = _new(K5, 'Tín hiệu do dự: ba lớp từ điển và mật độ', AMBER,
              notes='Ba lớp từ điển tiếng Anh, khớp theo ranh giới từ: do dự nhận thức (25 mẫu), kiểm tra (11 mẫu) và '
                    'phản tư (7 mẫu). Điểm là mật độ trên 1 000 từ trong cửa sổ hai đoạn gần nhất, mẫu số tối thiểu 50 từ.')
    cls = [('chat', RED, 'Do dự nhận thức', '25 mẫu', '“perhaps”, “likely”, “maybe”, “I think”, “not sure”…',
            'Dùng cho HedgeGate (h_epi)', RED),
           ('check', TEAL, 'Kiểm tra', '11 mẫu', '“check”, “verify”, “double-check”… (theo SELFDOUBT)', None, None),
           ('loop', PURPLE, 'Phản tư', '7 mẫu', '“wait”, “hmm”, “alternatively”…', 'Tách riêng vì vai trò của “wait” '
            'chưa thống nhất', None)]
    w, g = 3.75, (CW - 3 * 3.75) / 2
    for i, (k, c, t, n, ex, note, acc) in enumerate(cls):
        x = ML + i * (w + g)
        card(sl, x, 1.72, w, 2.35, accent=acc)
        icon(sl, k, x + 0.5, 2.22, 0.56, c)
        tb(sl, x + 0.95, 1.98, 2.0, 0.45, t, size=16, color=NAVY, bold=True, anchor='m')
        chip(sl, x + w - 1.05, 2.04, 0.85, 0.34, n, c, size=11)
        tb(sl, x + 0.3, 2.7, w - 0.55, 0.8, ex, size=13, color=BODY, italic=True)
        if note:
            if c == RED:
                note = [[('Dùng cho HedgeGate (h', {}), ('epi', {'sub': True}), (')', {})]]
            tb(sl, x + 0.3, 3.5, w - 0.55, 0.5, note, size=11.5, color=c if c == RED else MUTED, bold=(c == RED))
    card(sl, ML, 4.3, 7.4, 2.15, accent=AMBER)
    tb(sl, ML + 0.3, 4.4, 6.9, 0.35, 'Mật độ trên cửa sổ w (hai đoạn gần nhất, bỏ khối kết quả tìm kiếm)', size=12.5,
       color=MUTED, bold=True)
    it = {'italic': True}
    runs = [('h', it), ('c', {'italic': True, 'sub': True}), ('(w) = ', it), ('1000 · n', it),
            ('c', {'italic': True, 'sub': True}), ('(w)  /  max(50, |w|)', it)]
    tb(sl, ML + 0.3, 4.8, 6.9, 0.75, [runs], size=26, color=NAVY, bold=True, align='c', anchor='m')
    tb(sl, ML + 0.3, 5.62, 6.9, 0.75, 'Mẫu số tối thiểu 50 từ: tránh đoạn rất ngắn chỉ có một chữ “maybe” bị điểm '
       'quá cao', size=12.5, color=BODY)
    x0 = 8.4
    card(sl, x0, 4.3, XR - x0, 2.15)
    tb(sl, x0 + 0.25, 4.4, 3.8, 0.35, 'Tín hiệu bổ sung', size=13, color=NAVY, bold=True)
    tb(sl, x0 + 0.25, 4.8, 3.8, 0.5, [[('HVR = h', it), ('epi', {'italic': True, 'sub': True}), (' / (h', it),
                                        ('ver', {'italic': True, 'sub': True}), (' + 1)', it)]], size=16,
       color=NAVY, bold=True, anchor='m')
    tb(sl, x0 + 0.25, 5.35, 3.75, 1.05,
       [{'r': ['Entropy top-5, NLL của token'], 'bullet': True, 'sa': 2},
        {'r': ['20 đặc trưng → hồi quy logistic'], 'bullet': True}], size=12.5, color=BODY,
       bullet_color=AMBER)


def s_policy():
    sl = _new(K5, 'Chính sách kích hoạt và đối chứng', AMBER,
              notes='Bộ kích hoạt chỉ bật khi thỏa đồng thời năm điều kiện. Khi kích hoạt, phần sau đoạn t bị bỏ, câu gợi '
                    'ý cố định được nối vào cùng thẻ mở truy vấn. Để tách lợi ích của thời điểm khỏi việc tìm nhiều hơn, '
                    'HedgeGate được so với bộ kích hoạt ngẫu nhiên có cùng số lần kích hoạt kỳ vọng.')
    card(sl, ML, 1.72, 6.0, 4.75)
    tb(sl, ML + 0.3, 1.88, 5.5, 0.4, 'Kích hoạt khi thỏa cả năm điều kiện', size=17, color=NAVY, bold=True)
    conds = [[('s', {'bold': True}), ('t', {'bold': True, 'sub': True}),
              (' ≥ τ = 36.4', {'bold': True}), (' từ / 1 000 từ (phân vị 95 trên dev)', {})],
             'Số lần tìm < giới hạn N của Search-o1',
             [('Số lần kích hoạt < ', {}), ('M = 3', {'bold': True})],
             [('Cách lần tìm gần nhất ≥ ', {}), ('C = 600', {'bold': True}), (' token', {})],
             'Chưa có </think> hay \\boxed{ — chưa viết đáp án']
    cols = [RED, TEAL, PURPLE, GREEN, CORAL]
    for i, t in enumerate(conds):
        y = 2.5 + i * 0.77
        num_badge(sl, ML + 0.55, y + 0.28, 0.44, str(i + 1), cols[i], size=13)
        tb(sl, ML + 0.95, y, 4.85, 0.58, [t] if isinstance(t, str) else [t], size=13.5, color=BODY, anchor='m')
    x0 = 7.1
    card(sl, x0, 1.72, XR - x0, 1.7, accent=BLUE)
    icon(sl, 'chat', x0 + 0.5, 2.2, 0.54, BLUE)
    tb(sl, x0 + 0.95, 1.85, 4.3, 0.38, 'Câu gợi ý được chèn', size=14, color=NAVY, bold=True, anchor='m')
    tb(sl, x0 + 0.3, 2.35, XR - x0 - 0.5, 1.0,
       [[('“Hmm, I am not fully certain about this. Let me verify it with a quick search.” ', {'italic': True}),
         ('<|begin_search_query|>', {'bold': True, 'color': TEAL})]], size=13, color=BODY)
    for i, (k, c, t, d) in enumerate([
            ('funnel', AMBER, 'Bộ lọc truy vấn gần trùng',
             'n-gram ký tự 3–5, cosine ≥ 0.8 → báo “đã tìm”, không tốn lượt tìm'),
            ('dice', PURPLE, 'Đối chứng ngẫu nhiên',
             'Kích hoạt mỗi ranh giới với p = 0.0232 ≈ 1 lần/câu, cùng các điều kiện (ii)–(v)')]):
        y = 3.6 + i * 1.47
        card(sl, x0, y, XR - x0, 1.32)
        icon(sl, k, x0 + 0.5, y + 0.45, 0.54, c)
        tb(sl, x0 + 0.95, y + 0.12, 4.3, 0.4, t, size=14, color=NAVY, bold=True, anchor='m')
        tb(sl, x0 + 0.95, y + 0.55, 4.4, 0.72, d, size=12.5, color=MUTED)


def s_design():
    sl = _new(K5, 'Thiết kế thí nghiệm E2 – E3 – E4', AMBER,
              notes='E2 dùng lại vết E1 để kiểm tra tín hiệu có báo trước câu sai và lần tự tìm hay không. E3 rẽ nhánh từ '
                    'cùng tiền tố, ép tìm ở chỗ do dự cao và thấp. E4 chạy trực tuyến trên 50 câu GPQA. Mọi giả thuyết '
                    'đăng ký trước và mọi ngưỡng cố định trên dev.')
    exps = [('chart', BLUE, 'E2', 'Độ hợp lệ của tín hiệu', 'Từ do dự có báo trước câu sai và lần mô hình tự tìm?',
             'Vết E1 trên dev — không tốn thêm GPU', 'H1 · H2 · H3'),
            ('split', TEAL, 'E3', 'Can thiệp rẽ nhánh', 'Ép tìm ở chỗ do dự cao có lợi hơn chỗ do dự thấp?',
             '16 câu GPQA dev · hai nhánh cont / force', 'H4 (thăm dò)'),
            ('play', PURPLE, 'E4', 'Thử nghiệm trực tuyến', 'HedgeGate có hơn Search-o1 và ngẫu nhiên khớp số lần?',
             '50 câu GPQA kiểm tra', 'H5 (H6, H7 chưa chạy)')]
    w, g = 3.75, (CW - 3 * 3.75) / 2
    for i, (k, c, e, t, q, dta, hy) in enumerate(exps):
        x = ML + i * (w + g)
        card(sl, x, 1.72, w, 3.95)
        icon(sl, k, x + 0.52, 2.25, 0.62, c)
        chip(sl, x + w - 0.95, 2.05, 0.7, 0.36, e, c, size=12)
        tb(sl, x + 0.3, 2.75, w - 0.5, 0.45, t, size=17, color=NAVY, bold=True)
        for j, (lab, val) in enumerate([('Câu hỏi', q), ('Dữ liệu', dta), ('Giả thuyết', hy)]):
            yy = 3.25 + j * 0.78
            tb(sl, x + 0.3, yy, w - 0.5, 0.26, lab.upper(), size=9.5, color=c, bold=True)
            tb(sl, x + 0.3, yy + 0.25, w - 0.5, 0.52, val, size=12.5, color=BODY)
    band(sl, ML, 5.88, CW, 0.62, 'Giả thuyết đăng ký trước · mọi ngưỡng cố định trên dev (129 câu) trước khi chạy '
         'tập kiểm tra', size=14.5, icon_kind='flag', icon_color=GREEN)


def s_e2():
    sl = _new(K5, 'E2: từ do dự báo trước câu sai — gần bằng độ dài vết', AMBER,
              notes='Với nhãn câu sai, h_epi đạt AUROC 0.74 trên GPQA và 0.72 trên hỏi đáp, nhưng riêng độ dài vết đã '
                    'đạt 0.69 và 0.67: phần thêm chỉ khoảng 0.05. Với nhãn lần tự tìm, h_epi đạt 0.80 trên GPQA (chỉ 8 '
                    'nhãn dương) nhưng 0.54 trên hỏi đáp. Mật độ do dự tăng ngay trước truy vấn rồi giảm sau kết quả.')
    card(sl, ML, 1.72, 7.0, 4.75)
    tb(sl, ML + 0.3, 1.82, 6.5, 0.35, 'AUROC dự báo câu trả lời sai (H1) · 0.5 = ngẫu nhiên', size=13, color=MUTED,
       bold=True)
    bar_chart(sl, ML + 0.1, 2.15, 6.8, 4.25, ['h_epi (do dự)', 'HVR', 'h_ref (phản tư)', 'Entropy TB',
                                              'Độ dài vết (mốc)'],
              [('GPQA', [0.74, 0.74, 0.68, 0.75, 0.69], SO1), ('Hỏi đáp', [0.72, 0.66, 0.76, 0.66, 0.67], AMBER)],
              horizontal=True, ymin=0.4, ymax=0.85, fmt='0.00', show_val=False, gap=45, overlap=-5, label_size=10.5)
    x0 = 8.05
    card(sl, x0, 1.72, XR - x0, 2.05)
    tb(sl, x0 + 0.25, 1.82, 4.2, 0.36, 'Báo trước lần tự tìm (H3, mức đoạn)', size=13, color=NAVY, bold=True)
    for j, (v, lab, c) in enumerate([('0.80', 'GPQA · 8 nhãn dương / 2 825 đoạn', GREEN),
                                     ('0.54', 'Hỏi đáp · gần như không có tín hiệu', RED)]):
        xx = x0 + 0.25 + j * 2.2
        tb(sl, xx, 2.25, 2.0, 0.6, v, size=28, color=c, bold=True, anchor='m')
        tb(sl, xx, 2.88, 2.0, 0.8, lab, size=11.5, color=MUTED)
    card(sl, x0, 3.95, XR - x0, 2.5)
    tb(sl, x0 + 0.25, 4.03, 4.2, 0.36, 'Mật độ do dự quanh truy vấn tự phát (GPQA)', size=13, color=NAVY, bold=True)
    bar_chart(sl, x0 + 0.1, 4.35, XR - x0 - 0.2, 2.05, ['các đoạn trước', 'ngay trước', 'sau kết quả'],
              [('từ / 1 000 từ', [10.0, 15.4, 2.2], AMBER)], ymin=0, ymax=19, legend=False, show_val=False,
              gap=60, label_size=11, axis_size=10.5, point_colors={1: RED})


def s_e3():
    sl = _new(K5, 'E3: ép tìm tại chỗ do dự cao hay thấp?', AMBER,
              notes='Từ cùng một tiền tố, nhánh cont sinh tiếp như Search-o1, nhánh force chèn câu gợi ý tìm kiếm. Ép tìm '
                    'có ước lượng dương ở cả hai loại ranh giới: +12.5 ở chỗ do dự cao và +6.2 ở chỗ do dự thấp. Hiệu '
                    'ứng tương tác +6.2 cùng chiều H4 nhưng KTC chứa 0, p = 1.0 với 16 câu.')
    gx, gy, cw, chh = 3.0, 2.25, 2.25, 1.42
    tb(sl, gx, 1.75, cw, 0.42, 'Sinh tiếp (cont)', size=14, color=MUTED, bold=True, align='c', anchor='m')
    tb(sl, gx + cw + 0.15, 1.75, cw, 0.42, 'Ép tìm (force)', size=14, color=GREEN, bold=True, align='c', anchor='m')
    tb(sl, gx + 2 * cw + 0.3, 1.75, 1.6, 0.42, 'force − cont', size=14, color=NAVY, bold=True, align='c', anchor='m')
    data = [('Ranh giới do dự CAO', [('h', {}), ('epi', {'sub': True}), (' lớn nhất', {})], 50.0, 62.5, '+12.5',
             '[−12.5, +37.5]'),
            ('Ranh giới do dự THẤP', ['dưới trung vị'], 50.0, 56.2, '+6.2', '[−12.5, +25.0]')]
    for i, (lab, sub, cont, force, dd, ci) in enumerate(data):
        y = gy + i * (chh + 0.15)
        tb(sl, ML, y, gx - ML - 0.15, chh, [{'r': [lab], 'bold': True, 'color': NAVY, 'size': 14},
                                             {'r': sub, 'color': MUTED, 'size': 12}], anchor='m', align='r')
        b = box(sl, gx, y, cw, chh, fill=CARD, line=LINE, shape='rrect')
        shape_text(b, '%.1f%%' % cont, size=28, color=MUTED, bold=True)
        b = box(sl, gx + cw + 0.15, y, cw, chh, fill=TINT[GREEN], line=GREEN, lw=1.25, shape='rrect')
        shape_text(b, '%.1f%%' % force, size=28, color=GREEN, bold=True)
        tb(sl, gx + 2 * cw + 0.3, y + 0.25, 1.6, 0.6, dd, size=24, color=NAVY, bold=True, align='c', anchor='m')
        tb(sl, gx + 2 * cw + 0.3, y + 0.85, 1.6, 0.35, ci, size=11, color=MUTED, align='c', anchor='m')
    tb(sl, ML, 5.5, 8.5, 0.5, [[('Δ = (force − cont)', {}), ('cao', {'sub': True}), ('  −  (force − cont)', {}),
                                 ('thấp', {'sub': True})]], size=17, color=NAVY, italic=True, anchor='m',
       align='c')
    x0 = 9.35
    card(sl, x0, 1.75, XR - x0, 4.7, accent=AMBER)
    tb(sl, x0 + 0.3, 1.95, 2.7, 0.38, 'Hiệu ứng tương tác Δ', size=14, color=AMBER, bold=True)
    tb(sl, x0 + 0.3, 2.4, 2.7, 0.9, '+6.2', size=44, color=NAVY, bold=True, anchor='m')
    tb(sl, x0 + 0.3, 3.3, 2.7, 0.35, 'điểm phần trăm', size=13, color=MUTED)
    tb(sl, x0 + 0.3, 3.8, 2.7, 0.65, [['KTC 95% [−12.5, +25.0]'], ['p = 1.0 (hoán vị đổi dấu)']], size=12.5,
       color=BODY)
    hline(sl, x0 + 0.3, 4.6, XR - 0.3, LINE, 0.75)
    tb(sl, x0 + 0.3, 4.7, 2.7, 1.6, 'Cùng chiều H4, chưa xác nhận — 16 câu, một mẫu mỗi nhánh', size=13,
       color=NAVY, bold=True)


def s_e4():
    sl = _new(K5, 'E4: HedgeGate trên 50 câu GPQA kiểm tra', AMBER,
              notes='HedgeGate đạt 72%, hơn Search-o1 4 điểm và hơn đối chứng ngẫu nhiên 8 điểm; cả hai KTC chạm hoặc '
                    'chứa 0 và p sau Holm là 0.79 và 0.44. Suy luận trực tiếp vẫn cao nhất (76%); HedgeGate là nhánh có '
                    'tìm kiếm gần mức này nhất.')
    card(sl, ML, 1.72, 6.9, 4.75)
    tb(sl, ML + 0.3, 1.82, 6.4, 0.35, 'Độ chính xác (%) trên 50 câu đầu tập kiểm tra GPQA', size=13, color=MUTED,
       bold=True)
    bar_chart(sl, ML + 0.1, 2.15, 6.7, 4.25, ['Trực tiếp', 'Search-o1', 'HedgeGate', 'Ngẫu nhiên'],
              [('Độ chính xác', [76.0, 68.0, 72.0, 64.0], DIRECT)], ymin=0, ymax=90, legend=False,
              fmt='0.0', gap=55, label_size=14, point_colors={1: SO1, 2: HG, 3: PURPLE}, major=20)
    x0 = 7.95
    items = [('So với Search-o1', '+4.0', 'KTC [−10, +18] · p Holm 0.79 · 8 vs 6 câu bất đồng', RED),
             ('So với ngẫu nhiên khớp số lần', '+8.0', 'KTC [0, +18] · p Holm 0.44', PURPLE),
             ('Kích hoạt / câu', '0.74 vs 1.14', 'HedgeGate vs ngẫu nhiên · tìm / câu: 1.04 vs 1.18', TEAL)]
    for i, (t, v, d, c) in enumerate(items):
        y = 1.72 + i * 1.62
        card(sl, x0, y, XR - x0, 1.45, accent=(RED if i == 0 else None))
        tb(sl, x0 + 0.25, y + 0.1, 4.2, 0.32, t, size=12.5, color=MUTED, bold=True)
        tb(sl, x0 + 0.25, y + 0.42, 4.2, 0.55, v, size=24, color=c, bold=True, anchor='m')
        tb(sl, x0 + 0.25, y + 0.98, 4.4, 0.4, d, size=11.5, color=BODY)


def s_cost():
    sl = _new(K5, 'Chi phí của HedgeGate', AMBER,
              notes='Chuỗi chính của HedgeGate dài gần bằng Search-o1. Chi phí tăng ở token đầu vào của Reason-in-Documents '
                    '(khoảng 3.3 lần), số lời gọi mô hình (8.2 so với 1.4) và thời gian trung vị (khoảng 2.1 lần). Tính cả '
                    'token đầu vào, số token trên mỗi câu đúng tăng khoảng 63%.')
    tiles = [('doc', BLUE, 'Token vào Reason-in-Documents', '2 014 → 6 723', '×3.3'),
             ('cpu', TEAL, 'Lời gọi mô hình / câu', '1.4 → 8.2', '×5.9'),
             ('clock', PURPLE, 'Thời gian trung vị / câu', '897 → 1 879 giây', '×2.1'),
             ('chart', GREEN, 'Token sinh / câu đúng (TPC)', '7 983 → 8 506', '+6.6%')]
    w, g = 2.8, (CW - 4 * 2.8) / 3
    for i, (k, c, lab, fr, mul) in enumerate(tiles):
        x = ML + i * (w + g)
        card(sl, x, 1.72, w, 2.75)
        icon(sl, k, x + 0.5, 2.2, 0.54, c)
        tb(sl, x + 0.25, 2.65, w - 0.4, 0.6, lab, size=13, color=MUTED, bold=True)
        tb(sl, x + 0.25, 3.15, w - 0.4, 0.75, mul, size=34, color=NAVY, bold=True, anchor='m')
        tb(sl, x + 0.25, 3.9, w - 0.4, 0.4, fr, size=13, color=BODY)
    tb(sl, ML, 4.6, CW, 0.3, 'Search-o1 → HedgeGate, trung bình mỗi câu trên 50 câu GPQA (thời gian lấy trung vị)',
       size=11.5, color=MUTED, italic=True)
    card(sl, ML, 5.0, CW, 0.72)
    tb(sl, ML + 0.3, 5.0, CW - 0.6, 0.72,
       [[('Tính cả token đầu vào R-i-D: ', {'bold': True, 'color': NAVY}),
         ('~10 900 → ~17 800 token / câu đúng (+63%)  ·  chuỗi chính gần như không đổi (5 096 vs 5 067)', {})]],
       size=14, anchor='m')
    band(sl, ML, 5.9, CW, 0.6, 'Phần tăng chủ yếu ở Reason-in-Documents → có thể giảm bằng bộ tinh lọc nhẹ hơn '
         '(Search-o1-Lite)', size=14.5, icon_kind='funnel', icon_color=AMBER)


def s_verdict():
    sl = _new(K5, 'Đối chiếu với các giả thuyết đăng ký trước', AMBER,
              notes='H1 và H3 được ủng hộ có điều kiện; H2 không được ủng hộ sau chuẩn hóa độ dài. H4 và H5 có ước lượng '
                    'cùng chiều nhưng chưa xác nhận. H6, H7 chưa kiểm định vì các nhánh tương ứng chưa chạy.')

    def v(t, c):
        return {'t': t, 'color': c, 'bold': True, 'fill': TINT.get(c, 'EEF1F5')}
    rows = [['', 'Kết quả chính', 'Đánh giá'],
            ['H1', 'AUROC 0.74 và 0.72; độ dài vết 0.69 và 0.67', v('Ủng hộ yếu', AMBER)],
            ['H2', 'Số đếm “wait”, “alternatively” giảm; mật độ không giảm', v('Không ủng hộ sau chuẩn hóa', RED)],
            ['H3', 'AUROC 0.80 (GPQA, 8 nhãn dương) · 0.54 (hỏi đáp)', v('Ủng hộ trên GPQA', TEAL)],
            ['H4', 'Δ = +6.2 điểm, KTC [−12.5, +25.0], p = 1.0', v('Cùng chiều, chưa xác nhận', BLUE)],
            ['H5', '+4 và +8 điểm; cận dưới −10 và 0; p Holm 0.79 và 0.44', v('Cùng chiều, chưa xác nhận', BLUE)],
            ['H6', 'Chưa chạy biến thể chỉ bật bộ lọc gần trùng', v('Chưa kiểm định', MUTED)],
            ['H7', 'Nhánh AIME24, AMC23 dự kiến nhưng chưa chạy', v('Chưa kiểm định', MUTED)],
            ['Khác', 'GPQA: trực tiếp 76% · Search-o1 68% · HedgeGate 72% · ngẫu nhiên 64%',
             v('HedgeGate gần trực tiếp nhất', PURPLE)]]
    table(sl, ML, 1.72, [1.0, 7.1, 3.73], rows, row_h=0.52, size=13, aligns=['c', 'l', 'l'], bold_cols=(0,))


# =====================================================================  PHẦN 6
K6 = '06 · KẾT LUẬN'


def s_conclude():
    sl = _new(K6, 'Kết luận', GREEN,
              notes='Ba kết quả chính: phân tích lại kết quả gốc, tái hiện trên mô hình nền và công cụ mới, và đề xuất '
                    'HedgeGate. Tín hiệu do dự là ứng viên rẻ và hợp lý cho việc quyết định thời điểm tìm kiếm, đặc biệt '
                    'với câu hỏi chuyên môn mà mô hình ít tự tìm.')
    cols = [('book', BLUE, '1', 'Kết quả gốc',
             ['Lợi ích tập trung ở khoa học chuyên sâu & hỏi đáp nhiều bước', 'Toán, lập trình: cải thiện khiêm tốn',
              'Chênh lệch nhỏ chưa được kiểm định']),
            ('flask', TEAL, '2', 'Tái hiện Qwen3-14B',
             ['Hỏi đáp nhiều bước: EM +7.4 → +29.6 điểm', 'GPQA: chưa có lợi thế — mô hình hiếm tự tìm',
              'Hiệu quả phụ thuộc mức tuân thủ thẻ tìm kiếm']),
            ('bulb', RED, '3', 'HedgeGate',
             ['GPQA: +4 so với Search-o1, +8 so với ngẫu nhiên', 'Không huấn luyện, coi mô hình là hộp đen',
              'Chi phí tăng chủ yếu ở Reason-in-Documents'])]
    w, g = 3.75, (CW - 3 * 3.75) / 2
    for i, (k, c, n, t, bl) in enumerate(cols):
        x = ML + i * (w + g)
        card(sl, x, 1.72, w, 3.8)
        icon(sl, k, x + 0.55, 2.3, 0.66, c)
        tb(sl, x + w - 1.1, 1.85, 0.85, 0.75, n, size=40, color=TINT[c] if False else blend(c, 'FFFFFF', 0.55),
           bold=True, align='r', anchor='m')
        tb(sl, x + 0.3, 2.85, w - 0.5, 0.45, t, size=18, color=NAVY, bold=True)
        tb(sl, x + 0.3, 3.38, w - 0.5, 2.1, [{'r': [b], 'bullet': True, 'sa': 5} for b in bl], size=13.5,
           color=BODY, bullet_color=c)
    band(sl, ML, 5.75, CW, 0.75,
         [[('Tín hiệu do dự', {'color': blend(GREEN, 'FFFFFF', 0.5)}),
           (' là ứng viên rẻ, hợp lý để quyết định khi nào tìm kiếm — cần mẫu lớn hơn để khẳng định', {})]],
         size=16, icon_kind='target', icon_color=GREEN)


def s_future():
    sl = _new(K6, 'Hạn chế và hướng phát triển', GREEN,
              notes='Hạn chế chính là cỡ mẫu nhỏ và nhãn tự giám sát chỉ là proxy. Bước tiếp theo là hoàn tất E4 trên hỏi '
                    'đáp và các đối chứng còn thiếu, thử Search-o1-Lite, học tăng cường thu nhỏ và mở rộng sang tiếng Việt.')
    card(sl, ML, 1.72, 5.55, 4.75)
    icon(sl, 'warn', ML + 0.52, 2.22, 0.56, RED)
    tb(sl, ML + 0.98, 1.98, 4, 0.45, 'Hạn chế', size=18, color=NAVY, bold=True, anchor='m')
    lims = ['Cỡ mẫu nhỏ → KTC rộng, kết luận dừng ở chiều ước lượng',
            'Nhãn tự giám sát chỉ là proxy (8 nhãn dương trên GPQA)',
            'Bộ từ do dự phụ thuộc mô hình nền',
            'Cần chèn văn bản vào giữa phần suy nghĩ — API ẩn suy nghĩ không cho phép',
            'GPQA: suy luận trực tiếp vẫn cao nhất (76%); chi phí tăng']
    tb(sl, ML + 0.35, 2.8, 4.95, 3.6, [{'r': [t], 'bullet': True, 'sa': 13} for t in lims], size=14.5,
       color=BODY, bullet_color=RED)
    x0 = 6.7
    tb(sl, x0, 1.72, 5, 0.4, 'Lộ trình tiếp theo', size=18, color=NAVY, bold=True, anchor='m')
    steps = [('play', BLUE, 'Hoàn tất E4 & tăng cỡ mẫu', 'Hỏi đáp, 3 đối chứng mô tả, H6 (bộ lọc), H7 (AIME, AMC)'),
             ('funnel', TEAL, 'Search-o1-Lite', 'Thay Reason-in-Documents bằng bộ chọn câu hoặc mô hình nhỏ'),
             ('up', PURPLE, 'Học tăng cường thu nhỏ', 'Mô hình 1.5B, GRPO + LoRA, BM25 trên CPU (~2 400 mẫu)'),
             ('globe', GREEN, 'Tiếng Việt', 'VIMQA, UIT-ViQuAD 2.0; chuẩn hóa EM/F1 theo âm tiết')]
    c = sl.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,I(x0 + 0.38), I(2.65), I(x0 + 0.38), I(6.0))
    c.line.color.rgb = rgb(LINE)
    c.line.width = Pt(2.25)
    for i, (k, col, t, d) in enumerate(steps):
        y = 2.25 + i * 1.07
        icon(sl, k, x0 + 0.38, y + 0.47, 0.62, col)
        card(sl, x0 + 0.85, y, XR - x0 - 0.85, 0.95)
        tb(sl, x0 + 1.05, y + 0.07, 4.5, 0.36, t, size=14, color=NAVY, bold=True, anchor='m')
        tb(sl, x0 + 1.05, y + 0.45, 4.6, 0.45, d, size=12, color=MUTED)


def s_thanks():
    sl = prs.slides.add_slide(BLANK)
    set_bg(sl)
    add_logo(sl)
    box(sl, 8.0, 1.25, 4.6, 4.6 * 0.87 * 1.15, fill=TINT[NAVY2], shape='hex', adj=[0.25, 1.1547])
    mh = 4.1
    mw = mh * 1230 / 1278
    sl.shapes.add_picture(MASCOT, I(8.0 + (4.6 - mw) / 2), I(1.55), I(mw), I(mh)).name = 'Mascot'
    tb(sl, ML, 1.75, 7.0, 1.2, 'CẢM ƠN', size=66, color=NAVY, bold=True, anchor='m')
    tb(sl, ML, 2.95, 7.0, 0.7, 'THẦY VÀ CÁC BẠN ĐÃ LẮNG NGHE!', size=26, color=NAVY2, bold=True, anchor='m')
    chip(sl, ML, 3.85, 2.3, 0.5, 'Hỏi & đáp', RED, size=15)
    card(sl, ML, 4.65, 6.6, 1.8)
    tb(sl, ML + 0.3, 4.75, 6, 0.35, 'Nhóm thực hiện', size=12.5, color=MUTED, bold=True)
    mem = [('Nguyễn Sơn Tùng', '25007925'), ('Võ Thị Thúy Ngân', '25007938'), ('Nguyễn Trang Nhung', '25007863')]
    for i, (n, m) in enumerate(mem):
        y = 5.12 + i * 0.42
        tb(sl, ML + 0.3, y, 3.6, 0.38, n, size=15, color=NAVY, bold=True, anchor='m')
        tb(sl, ML + 4.0, y, 2.2, 0.38, m, size=14, color=MUTED, anchor='m')
    footer(sl)
    page_box(sl)
    sl.notes_slide.notes_text_frame.text = 'Cảm ơn thầy và các bạn. Nhóm sẵn sàng trả lời câu hỏi.'


# =====================================================================  DỰNG
def build():
    cover()
    agenda()
    divider('01', 'ĐẶT VẤN ĐỀ', RED, 'warn',
            ['LRM và nguy cơ thiếu hụt tri thức', 'Giới hạn của RAG tiêu chuẩn', 'Mục tiêu và cách tiếp cận'])
    s_problem(); s_rag_limits(); s_goal()
    divider('02', 'CƠ SỞ LÝ THUYẾT', TEAL, 'book',
            ['Từ LLM đến LRM', 'RAG và RAG tác tử', 'Các nghiên cứu liên quan'])
    s_lrm(); s_agentic(); s_related()
    divider('03', 'PHƯƠNG PHÁP SEARCH-O1', BLUE, 'search',
            ['Phát biểu bài toán', 'Cơ chế RAG tác tử', 'Reason-in-Documents và cài đặt'])
    s_formal(); s_three_modes(); s_agentic_mech(); s_rid(); s_impl()
    divider('04', 'THỰC NGHIỆM & ĐÁNH GIÁ', PURPLE, 'chart',
            ['Kết quả công bố của Search-o1', 'Tái hiện E1 với Qwen3-14B', 'Hành vi tìm kiếm và từ do dự'])
    s_setup(); s_metrics(); s_res_reasoning(); s_ablation(); s_res_qa(); s_topk(); s_expert()
    s_repro_setup(); s_repro_qa(); s_repro_gpqa(); s_forest(); s_behavior(); s_hedgewords()
    divider('05', 'HEDGEGATE', AMBER, 'bulb',
            ['Động lực và công trình liên quan', 'Tín hiệu do dự & chính sách kích hoạt', 'Thí nghiệm E2 – E4'])
    s_gap(); s_prior(); s_hg_flow(); s_signal(); s_policy(); s_design(); s_e2(); s_e3(); s_e4(); s_cost(); s_verdict()
    divider('06', 'KẾT LUẬN', GREEN, 'flag', ['Kết quả chính', 'Hạn chế', 'Hướng phát triển'])
    s_conclude(); s_future(); s_thanks()

    total = len(prs.slides)
    for i, b in enumerate(PAGE_BOXES):
        p = b.text_frame.paragraphs[0]
        p.runs[0].text = '%02d / %02d' % (i + 1, total)
        for r in p.runs[1:]:
            r.text = ''
    assert len(PAGE_BOXES) == total, (len(PAGE_BOXES), total)
    prs.save(OUT)
    _theme_fonts(OUT)
    print('Saved', OUT, total, 'slides')


def _theme_fonts(path):
    """Đặt phông chủ đề (tiêu đề + nội dung) thành Sarabun để chỉnh một chỗ."""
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
