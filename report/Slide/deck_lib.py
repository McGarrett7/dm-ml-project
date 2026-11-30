# -*- coding: utf-8 -*-
"""Thư viện dựng slide theo skill slide-thuyet-trinh-navy (python-pptx)."""
import os
from lxml import etree
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.enum.dml import MSO_LINE
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import (XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION,
                            XL_MARKER_STYLE, XL_TICK_LABEL_POSITION, XL_TICK_MARK)
from pptx.oxml.ns import qn

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(HERE, 'slide-thuyet-trinh-navy')
TEMPLATE = os.path.join(SKILL, 'assets', 'backgrounds', 'template_2.pptx')
LOGO = os.path.join(SKILL, 'assets', 'logo.png')
MASCOT = os.path.join(SKILL, 'assets', 'backgrounds', 'mascot.png')

FONT = 'Sarabun'
BG, CARD, NAVY, NAVY2, LINE, BODY, MUTED = 'F4F7FB', 'FFFFFF', '0A2342', '1B4571', 'C3D2E5', '1D2939', '56657F'
RED, TEAL, AMBER, PURPLE, GREEN, BLUE, CORAL = 'E4002B', '0E9F9F', 'B87400', '6E56CF', '12916B', '2E86DE', 'D9515B'
TINT = {RED: 'FCE9ED', TEAL: 'E4F4F4', AMBER: 'FBF0DA', PURPLE: 'EFEBFB', GREEN: 'E2F2ED', BLUE: 'E5F0FC', CORAL: 'FBEAEB',
        NAVY2: 'E5ECF5', NAVY: 'E5ECF5', MUTED: 'EEF1F5'}
GRID = 'E3EAF3'

W, H = 13.333, 7.5
ML = MR = 0.75
CW = W - ML - MR
XR = W - MR
TOP = 1.68          # đỉnh vùng nội dung
BOT = 6.55          # đáy vùng nội dung
RADIUS = 0.12

PAGE_BOXES = []     # các ô số trang, điền sau khi biết tổng số slide


def rgb(h):
    return RGBColor.from_string(h)


def I(v):
    return Inches(v)


# ---------------------------------------------------------------- hình khối
SHAPES = {
    'rect': MSO_SHAPE.RECTANGLE, 'rrect': MSO_SHAPE.ROUNDED_RECTANGLE, 'oval': MSO_SHAPE.OVAL,
    'donut': MSO_SHAPE.DONUT, 'tri': MSO_SHAPE.ISOSCELES_TRIANGLE, 'fold': MSO_SHAPE.FOLDED_CORNER,
    'gear': MSO_SHAPE.GEAR_6, 'bolt': MSO_SHAPE.LIGHTNING_BOLT, 'can': MSO_SHAPE.CAN,
    'round2': MSO_SHAPE.ROUND_2_SAME_RECTANGLE, 'callout': MSO_SHAPE.ROUNDED_RECTANGULAR_CALLOUT,
    'uparrow': MSO_SHAPE.UP_ARROW, 'para': MSO_SHAPE.PARALLELOGRAM, 'chevron': MSO_SHAPE.CHEVRON,
    'rarrow': MSO_SHAPE.RIGHT_ARROW, 'pent': MSO_SHAPE.PENTAGON, 'hex': MSO_SHAPE.HEXAGON,
    'diamond': MSO_SHAPE.DIAMOND, 'cloud': MSO_SHAPE.CLOUD,
}


def box(sl, x, y, w, h, fill=None, line=None, lw=0.75, shape='rect', radius=RADIUS, rot=0,
        adj=None, shapes=None, name=None):
    target = shapes if shapes is not None else sl.shapes
    st = SHAPES[shape] if isinstance(shape, str) else shape
    sp = target.add_shape(st, I(x), I(y), I(w), I(h))
    if fill:
        sp.fill.solid()
        sp.fill.fore_color.rgb = rgb(fill)
    else:
        sp.fill.background()
    if line:
        sp.line.color.rgb = rgb(line)
        sp.line.width = Pt(lw)
    else:
        sp.line.fill.background()
    if shape == 'rrect' and adj is None:
        sp.adjustments[0] = min(0.5, radius / min(w, h))
    if adj is not None:
        for i, a in enumerate(adj):
            sp.adjustments[i] = a
    sp.shadow.inherit = False
    if rot:
        sp.rotation = rot
    if name:
        sp.name = name
    return sp


def card(sl, x, y, w, h, accent=None, fill=CARD, radius=RADIUS):
    """Thẻ trắng viền 0.75pt C3D2E5; thẻ nhấn mạnh viền 1.25pt theo màu nhấn."""
    if accent:
        return box(sl, x, y, w, h, fill=fill, line=accent, lw=1.25, shape='rrect', radius=radius)
    return box(sl, x, y, w, h, fill=fill, line=LINE, lw=0.75, shape='rrect', radius=radius)


# ---------------------------------------------------------------- chữ
def _run_fmt(r, size, color, bold, italic=False, sub=False, sup=False, font=FONT):
    f = r.font
    f.name = font
    f.size = Pt(size)
    f.bold = bold
    f.italic = italic
    f.color.rgb = rgb(color)
    if sub or sup:
        r._r.get_or_add_rPr().set('baseline', '-25000' if sub else '30000')


def _norm_paras(content):
    if isinstance(content, str):
        return [{'r': [content]}]
    out = []
    for p in content:
        if isinstance(p, str):
            out.append({'r': [p]})
        elif isinstance(p, dict):
            q = dict(p)
            if isinstance(q.get('r'), str):
                q['r'] = [q['r']]
            out.append(q)
        else:  # list các run
            out.append({'r': list(p)})
    return out


def _bullet(p, color, indent=0.24, char='•'):
    pPr = p._p.get_or_add_pPr()
    pPr.set('marL', str(int(Inches(indent))))
    pPr.set('indent', str(-int(Inches(indent))))
    for tag in ('a:buClr', 'a:buFont', 'a:buChar', 'a:buNone'):
        for e in pPr.findall(qn(tag)):
            pPr.remove(e)
    buClr = etree.SubElement(pPr, qn('a:buClr'))
    etree.SubElement(buClr, qn('a:srgbClr'), val=color)
    etree.SubElement(pPr, qn('a:buFont'), typeface='Arial')
    etree.SubElement(pPr, qn('a:buChar'), char=char)


def fill_tf(tf, content, size=14, color=BODY, bold=False, align='l', anchor='t', ls=None, sa=0,
            italic=False, bullet_color=None):
    al = {'l': PP_ALIGN.LEFT, 'c': PP_ALIGN.CENTER, 'r': PP_ALIGN.RIGHT}
    tf.vertical_anchor = {'t': MSO_ANCHOR.TOP, 'm': MSO_ANCHOR.MIDDLE, 'b': MSO_ANCHOR.BOTTOM}[anchor]
    paras = _norm_paras(content)
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = al[p.get('align', align)]
        if p.get('ls', ls):
            para.line_spacing = p.get('ls', ls)
        spa = p.get('sa', sa)
        if spa:
            para.space_after = Pt(spa)
        if p.get('sb'):
            para.space_before = Pt(p['sb'])
        psize = p.get('size', size)
        pcolor = p.get('color', color)
        pbold = p.get('bold', bold)
        pital = p.get('italic', italic)
        for run in p['r']:
            if isinstance(run, str):
                txt, o = run, {}
            else:
                txt, o = run
            r = para.add_run()
            r.text = txt
            _run_fmt(r, o.get('size', psize), o.get('color', pcolor), o.get('bold', pbold),
                     o.get('italic', pital), o.get('sub', False), o.get('sup', False), o.get('font', FONT))
        if p.get('bullet'):
            _bullet(para, p.get('bc', bullet_color or pcolor), p.get('indent', 0.24))


def tb(sl, x, y, w, h, content, size=14, color=BODY, bold=False, align='l', anchor='t', ls=None,
       sa=0, wrap=True, italic=False, margin=0, bullet_color=None, shapes=None, name=None):
    target = shapes if shapes is not None else sl.shapes
    shp = target.add_textbox(I(x), I(y), I(w), I(h))
    tf = shp.text_frame
    tf.word_wrap = wrap
    tf.auto_size = MSO_AUTO_SIZE.NONE
    m = I(margin)
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = m
    fill_tf(tf, content, size, color, bold, align, anchor, ls, sa, italic, bullet_color)
    if name:
        shp.name = name
    return shp


def shape_text(sp, content, size=14, color=BODY, bold=False, align='c', anchor='m', margin=0.08,
               ls=None, sa=0, mx=None, my=None):
    tf = sp.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = I(mx if mx is not None else margin)
    tf.margin_top = tf.margin_bottom = I(my if my is not None else margin * 0.6)
    fill_tf(tf, content, size, color, bold, align, anchor, ls, sa)
    return sp


def chem(s, base=None):
    """'C_6H_5CH=CHCHO' -> danh sách run có chỉ số dưới."""
    base = base or {}
    runs, buf, i = [], '', 0
    while i < len(s):
        if s[i] == '_' and i + 1 < len(s):
            if buf:
                runs.append((buf, dict(base)))
                buf = ''
            j = i + 1
            while j < len(s) and (s[j].isdigit() or s[j] in '<≤t'):
                j += 1
            d = dict(base)
            d['sub'] = True
            runs.append((s[i + 1:j], d))
            i = j
        else:
            buf += s[i]
            i += 1
    if buf:
        runs.append((buf, dict(base)))
    return runs


# ---------------------------------------------------------------- đường, mũi tên
def _arrowhead(conn, head=True, tail_start=False):
    ln = conn.line._get_or_add_ln()
    if tail_start:
        etree.SubElement(ln, qn('a:headEnd'), type='triangle', w='med', len='med')
    if head:
        etree.SubElement(ln, qn('a:tailEnd'), type='triangle', w='med', len='med')


def arrow(sl, x1, y1, x2, y2, color=MUTED, w=1.75, head=True, kind='straight', dash=False):
    t = {'straight': MSO_CONNECTOR.STRAIGHT, 'elbow': MSO_CONNECTOR.ELBOW}[kind]
    c = sl.shapes.add_connector(t, I(x1), I(y1), I(x2), I(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(w)
    if dash:
        c.line.dash_style = MSO_LINE.DASH
    _arrowhead(c, head)
    return c


def polyline(sl, pts, color=MUTED, w=1.75, head=True):
    out = []
    for k in range(len(pts) - 1):
        (x1, y1), (x2, y2) = pts[k], pts[k + 1]
        out.append(arrow(sl, x1, y1, x2, y2, color, w, head=(head and k == len(pts) - 2)))
    return out


def hline(sl, x1, y, x2, color=LINE, w=1.0):
    c = sl.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, I(x1), I(y), I(x2), I(y))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(w)
    return c


# ---------------------------------------------------------------- icon ghép primitive
# (shape, dx, dy, w, h, 'c'|'b', rot, adj) — toạ độ theo đơn vị cạnh glyph, quanh tâm
GLYPHS = {
    'search': [('donut', -.12, -.12, .70, .70, 'c', 0, [.2]), ('rect', .24, .24, .17, .46, 'c', -45, None)],
    'doc': [('fold', 0, 0, .74, .94, 'c', 0, None), ('rect', -.05, -.20, .42, .1, 'b', 0, None),
            ('rect', -.05, 0, .42, .1, 'b', 0, None), ('rect', -.10, .20, .32, .1, 'b', 0, None)],
    'cpu': [('rrect', 0, 0, .88, .88, 'c', 0, [.2]), ('rrect', 0, 0, .46, .46, 'b', 0, [.15]),
            ('oval', 0, 0, .2, .2, 'c', 0, None)],
    'warn': [('tri', 0, 0, 1.0, .9, 'c', 0, None), ('rect', 0, .05, .13, .30, 'b', 0, None),
             ('oval', 0, .31, .14, .14, 'b', 0, None)],
    'check': [('oval', 0, 0, 1, 1, 'c', 0, None), ('rect', -.15, .07, .16, .34, 'b', -45, None),
              ('rect', .09, -.03, .16, .56, 'b', 38, None)],
    'cross': [('oval', 0, 0, 1, 1, 'c', 0, None), ('rect', 0, 0, .16, .6, 'b', 45, None),
              ('rect', 0, 0, .16, .6, 'b', -45, None)],
    'bolt': [('donut', 0, 0, 1, 1, 'c', 0, [.1]), ('bolt', 0, 0, .52, .64, 'c', 0, None)],
    'gear': [('gear', 0, 0, 1, 1, 'c', 0, None), ('oval', 0, 0, .36, .36, 'b', 0, None)],
    'chart': [('rect', -.30, .17, .2, .42, 'c', 0, None), ('rect', 0, .05, .2, .66, 'c', 0, None),
              ('rect', .30, -.07, .2, .90, 'c', 0, None), ('rect', 0, .45, 1.0, .1, 'c', 0, None)],
    'target': [('donut', 0, 0, 1, 1, 'c', 0, [.12]), ('donut', 0, 0, .6, .6, 'c', 0, [.2]),
               ('oval', 0, 0, .2, .2, 'c', 0, None)],
    'clock': [('oval', 0, 0, 1, 1, 'c', 0, None), ('rect', 0, -.15, .12, .34, 'b', 0, None),
              ('rect', .13, 0, .32, .12, 'b', 0, None)],
    'db': [('can', 0, 0, .8, 1.0, 'c', 0, None), ('rect', 0, .06, .8, .08, 'b', 0, None),
           ('rect', 0, .28, .8, .08, 'b', 0, None)],
    'globe': [('oval', 0, 0, 1, 1, 'c', 0, None), ('donut', 0, 0, .46, 1, 'b', 0, [.09]),
              ('rect', 0, 0, 1, .09, 'b', 0, None)],
    'funnel': [('tri', 0, -.13, 1.0, .62, 'c', 180, None), ('rect', 0, .3, .22, .4, 'c', 0, None)],
    'users': [('oval', 0, -.24, .44, .44, 'c', 0, None), ('round2', 0, .29, .86, .42, 'c', 0, None)],
    'dice': [('rrect', 0, 0, .92, .92, 'c', 0, [.2]), ('oval', -.22, -.22, .18, .18, 'b', 0, None),
             ('oval', 0, 0, .18, .18, 'b', 0, None), ('oval', .22, .22, .18, .18, 'b', 0, None)],
    'flask': [('rect', 0, -.32, .26, .36, 'c', 0, None), ('tri', 0, .2, .92, .68, 'c', 0, None),
              ('rect', 0, .33, .52, .08, 'b', 0, None)],
    'book': [('rect', -.25, -.03, .44, .8, 'c', 0, None), ('rect', .25, -.03, .44, .8, 'c', 0, None),
             ('rect', 0, .44, 1.0, .1, 'c', 0, None)],
    'loop': [('donut', 0, 0, .92, .92, 'c', 0, [.17]), ('rect', .38, -.17, .24, .16, 'b', 0, None),
             ('tri', .38, -.03, .36, .26, 'c', 180, None)],
    'chat': [('callout', 0, -.06, 1.0, .78, 'c', 0, None), ('oval', -.25, -.1, .14, .14, 'b', 0, None),
             ('oval', 0, -.1, .14, .14, 'b', 0, None), ('oval', .25, -.1, .14, .14, 'b', 0, None)],
    'flag': [('rect', -.36, 0, .11, 1.0, 'c', 0, None), ('rect', .07, -.25, .76, .48, 'c', 0, None)],
    'up': [('uparrow', 0, -.07, .7, .78, 'c', 0, None), ('rect', 0, .44, .92, .1, 'c', 0, None)],
    'layers': [('para', 0, -.3, .94, .24, 'c', 0, None), ('para', 0, 0, .94, .24, 'c', 0, None),
               ('para', 0, .3, .94, .24, 'c', 0, None)],
    'bulb': [('oval', 0, -.13, .76, .76, 'c', 0, None), ('rect', 0, .36, .36, .24, 'c', 0, None),
             ('rect', 0, .27, .36, .06, 'b', 0, None)],
    'code': [('chevron', -.2, 0, .36, .72, 'c', 180, [.5]), ('chevron', .2, 0, .36, .72, 'c', 0, [.5])],
    'split': [('rect', 0, .22, .14, .56, 'c', 0, None), ('rect', -.2, -.18, .14, .56, 'c', -35, None),
              ('rect', .2, -.18, .14, .56, 'c', 35, None)],
    'play': [('oval', 0, 0, 1, 1, 'c', 0, None), ('tri', .05, 0, .42, .44, 'b', 90, None)],
    'cloud': [('cloud', 0, .03, 1.0, .72, 'c', 0, None), ('uparrow', 0, .1, .3, .42, 'b', 0, None)],
    'scale': [('tri', 0, .32, .4, .34, 'c', 0, None), ('rect', 0, -.18, 1.0, .1, 'c', 0, None),
              ('rect', -.35, .04, .3, .14, 'c', 0, None), ('rect', .35, .04, .3, .14, 'c', 0, None)],
    'hourglass': [('tri', 0, -.24, .8, .48, 'c', 180, None), ('tri', 0, .24, .8, .48, 'c', 0, None)],
}


def icon(sl, kind, cx, cy, d=0.56, color=BLUE, tint=None, badge=True, ratio=0.58):
    tint = tint or TINT.get(color, 'EEF1F5')
    grp = sl.shapes.add_group_shape()
    if badge:
        box(sl, cx - d / 2, cy - d / 2, d, d, fill=tint, line=color, lw=0.75, shape='oval', shapes=grp.shapes)
        s = d * ratio
        bgc = tint
    else:
        s = d
        bgc = BG
    for (shp, dx, dy, w, h, c, rot, adj) in GLYPHS[kind]:
        fill = color if c == 'c' else bgc
        box(sl, cx + dx * s - w * s / 2, cy + dy * s - h * s / 2, w * s, h * s, fill=fill,
            shape=shp, rot=rot, adj=adj, shapes=grp.shapes)
    grp.name = 'Icon ' + kind
    return grp


# ---------------------------------------------------------------- khung slide
def set_bg(sl, color=BG):
    f = sl.background.fill
    f.solid()
    f.fore_color.rgb = rgb(color)


def add_logo(sl):
    w = 1.3
    h = w * 165 / 425
    sl.shapes.add_picture(LOGO, I(XR - w), I(0.42), I(w), I(h)).name = 'Logo'


def page_box(sl, color=NAVY2):
    b = tb(sl, XR - 1.6, 6.86, 1.6, 0.28, '00 / 00', size=10, color=color, bold=True, align='r',
           anchor='m', name='Số trang')
    PAGE_BOXES.append(b)
    return b


def footer(sl, text='Search-o1 · HedgeGate', color=MUTED):
    tb(sl, ML, 6.86, 6.0, 0.28, text, size=9.5, color=color, anchor='m', name='Chân trang')


def new_slide(prs, kicker=None, title=None, kcolor=NAVY2, notes=None):
    sl = prs.slides.add_slide(prs.slide_layouts[6])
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


def band(sl, x, y, w, h, content, size=15, fill=NAVY, color='FFFFFF', icon_kind=None, icon_color=None,
         bold=True, align='l'):
    """Dải thông điệp nền navy."""
    b = box(sl, x, y, w, h, fill=fill, shape='rrect')
    tx = x + 0.3
    if icon_kind:
        icon(sl, icon_kind, x + 0.25 + 0.21, y + h / 2, 0.42, icon_color or AMBER)
        tx = x + 0.95
    tb(sl, tx, y, w - (tx - x) - 0.25, h, content, size=size, color=color, bold=bold, anchor='m', align=align)
    return b


def chip(sl, x, y, w, h, text, color=BLUE, size=11, bold=True, fill=None, tcolor=None):
    b = box(sl, x, y, w, h, fill=fill or TINT.get(color, 'EEF1F5'), line=color, lw=0.75, shape='rrect',
            adj=[0.5])
    shape_text(b, text, size=size, color=tcolor or color, bold=bold, margin=0.04)
    return b


def num_badge(sl, cx, cy, d, text, color=BLUE, size=14, filled=True):
    if filled:
        b = box(sl, cx - d / 2, cy - d / 2, d, d, fill=color, shape='oval')
        shape_text(b, text, size=size, color='FFFFFF', bold=True, margin=0)
    else:
        b = box(sl, cx - d / 2, cy - d / 2, d, d, fill=TINT.get(color), line=color, lw=0.75, shape='oval')
        shape_text(b, text, size=size, color=color, bold=True, margin=0)
    return b


# ---------------------------------------------------------------- biểu đồ native
def _axes_style(ch, axis_size, ymin, ymax, show_val=True, major=None):
    va = ch.value_axis
    va.has_major_gridlines = show_val
    if show_val:
        va.major_gridlines.format.line.color.rgb = rgb(GRID)
        va.major_gridlines.format.line.width = Pt(0.75)
    va.format.line.fill.background()
    va.tick_labels.font.size = Pt(axis_size - 1)
    va.tick_labels.font.color.rgb = rgb(MUTED)
    va.tick_labels.font.name = FONT
    va.major_tick_mark = XL_TICK_MARK.NONE
    if not show_val:
        va.tick_label_position = XL_TICK_LABEL_POSITION.NONE
    if ymax is not None:
        va.maximum_scale = ymax
    if ymin is not None:
        va.minimum_scale = ymin
    if major:
        va.major_unit = major
    ca = ch.category_axis
    ca.format.line.color.rgb = rgb(LINE)
    ca.tick_labels.font.size = Pt(axis_size)
    ca.tick_labels.font.color.rgb = rgb(BODY)
    ca.tick_labels.font.name = FONT
    ca.has_major_gridlines = False
    ca.major_tick_mark = XL_TICK_MARK.NONE


def bar_chart(sl, x, y, w, h, cats, series, horizontal=False, labels=True, fmt='0.0', ymin=None, ymax=None,
              legend=True, gap=60, overlap=-8, label_size=10, axis_size=11, show_val=True, point_colors=None,
              major=None, label_color=BODY):
    cd = CategoryChartData()
    cd.categories = cats
    for name, vals, _ in series:
        cd.add_series(name, vals)
    ct = XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED
    gf = sl.shapes.add_chart(ct, I(x), I(y), I(w), I(h), cd)
    ch = gf.chart
    ch.font.name = FONT
    ch.font.size = Pt(axis_size)
    ch.font.color.rgb = rgb(MUTED)
    ch.has_title = False
    plot = ch.plots[0]
    plot.gap_width = gap
    plot.overlap = overlap
    plot.vary_by_categories = False
    for s, (name, vals, color) in zip(plot.series, series):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = rgb(color)
        s.format.line.fill.background()
        s.invert_if_negative = False
    if point_colors:
        s = plot.series[0]
        for i, c in point_colors.items():
            pt = s.points[i]
            pt.format.fill.solid()
            pt.format.fill.fore_color.rgb = rgb(c)
            pt.format.line.fill.background()
    if labels:
        plot.has_data_labels = True
        dl = plot.data_labels
        dl.number_format = fmt
        dl.number_format_is_linked = False
        dl.position = XL_LABEL_POSITION.OUTSIDE_END
        dl.font.size = Pt(label_size)
        dl.font.color.rgb = rgb(label_color)
        dl.font.name = FONT
        dl.font.bold = True
    _axes_style(ch, axis_size, ymin, ymax, show_val, major)
    if horizontal:
        ch.category_axis.reverse_order = True
    ch.has_legend = legend
    if legend:
        ch.legend.position = XL_LEGEND_POSITION.TOP
        ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(axis_size)
        ch.legend.font.color.rgb = rgb(BODY)
        ch.legend.font.name = FONT
    return ch


def line_chart(sl, x, y, w, h, cats, series, ymin=None, ymax=None, axis_size=11, label_size=10, major=None):
    """series: (name, values, color, style) với style 'main'|'dash'|'dashdot'."""
    cd = CategoryChartData()
    cd.categories = cats
    for name, vals, _, _ in series:
        cd.add_series(name, vals)
    gf = sl.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, I(x), I(y), I(w), I(h), cd)
    ch = gf.chart
    ch.font.name = FONT
    ch.font.size = Pt(axis_size)
    ch.has_title = False
    for s, (name, vals, color, style) in zip(ch.plots[0].series, series):
        s.smooth = False
        s.format.line.color.rgb = rgb(color)
        if style == 'main':
            s.format.line.width = Pt(2.75)
            s.marker.style = XL_MARKER_STYLE.CIRCLE
            s.marker.size = 9
            s.marker.format.fill.solid()
            s.marker.format.fill.fore_color.rgb = rgb(color)
            s.marker.format.line.color.rgb = rgb('FFFFFF')
            s.data_labels.show_value = True
            s.data_labels.number_format = '0.0'
            s.data_labels.number_format_is_linked = False
            s.data_labels.position = XL_LABEL_POSITION.ABOVE
            s.data_labels.font.size = Pt(label_size)
            s.data_labels.font.bold = True
            s.data_labels.font.color.rgb = rgb(color)
            s.data_labels.font.name = FONT
        else:
            s.format.line.width = Pt(2)
            s.format.line.dash_style = MSO_LINE.DASH if style == 'dash' else MSO_LINE.LONG_DASH_DOT
            s.marker.style = XL_MARKER_STYLE.NONE
    _axes_style(ch, axis_size, ymin, ymax, True, major)
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(axis_size)
    ch.legend.font.color.rgb = rgb(BODY)
    ch.legend.font.name = FONT
    return ch


# ---------------------------------------------------------------- bảng native
def _cell_border(cell, sides, color=LINE, w=0.75):
    tcPr = cell._tc.get_or_add_tcPr()
    for s in ('L', 'R', 'T', 'B'):
        for e in tcPr.findall(qn('a:ln' + s)):
            tcPr.remove(e)
    # thứ tự schema: lnL, lnR, lnT, lnB phải đứng trước fill
    first = tcPr[0] if len(tcPr) else None
    for s in ('L', 'R', 'T', 'B'):
        ln = etree.Element(qn('a:ln' + s), w=str(int(w * 12700)), cap='flat', cmpd='sng', algn='ctr')
        if s in sides:
            sf = etree.SubElement(ln, qn('a:solidFill'))
            etree.SubElement(sf, qn('a:srgbClr'), val=color)
            etree.SubElement(ln, qn('a:prstDash'), val='solid')
        else:
            etree.SubElement(ln, qn('a:noFill'))
        if first is not None:
            first.addprevious(ln)
        else:
            tcPr.append(ln)


def table(sl, x, y, col_w, rows, row_h=0.42, size=12, header_fill=NAVY, header_color='FFFFFF',
          fills=None, aligns=None, bold_cols=(), header_size=None):
    """rows[i][j]: str hoặc dict(t=..., color=..., bold=..., fill=...)"""
    nr, nc = len(rows), len(rows[0])
    rh = row_h if isinstance(row_h, (list, tuple)) else [row_h] * nr
    gf = sl.shapes.add_table(nr, nc, I(x), I(y), I(sum(col_w)), I(sum(rh)))
    t = gf.table
    tblPr = t._tbl.tblPr
    for a in ('firstRow', 'bandRow', 'firstCol', 'lastRow', 'lastCol', 'bandCol'):
        tblPr.set(a, '0')
    for j, cw in enumerate(col_w):
        t.columns[j].width = I(cw)
    for i in range(nr):
        t.rows[i].height = I(rh[i])
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            c = t.cell(i, j)
            v = val if isinstance(val, dict) else {'t': val}
            _cell_border(c, 'B' if i < nr - 1 else 'B', color=LINE if i > 0 else header_fill)
            fill = v.get('fill') or (header_fill if i == 0 else (fills[i] if fills and fills[i] else CARD))
            c.fill.solid()
            c.fill.fore_color.rgb = rgb(fill)
            c.margin_left = c.margin_right = I(0.1)
            c.margin_top = c.margin_bottom = I(0.03)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = c.text_frame
            tf.word_wrap = True
            al = v.get('align') or (aligns[j] if aligns else 'l')
            if i == 0:
                fill_tf(tf, v.get('content', v['t']), size=header_size or size, color=header_color, bold=True,
                        align=al, anchor='m')
            else:
                fill_tf(tf, v.get('content', v['t']), size=v.get('size', size), color=v.get('color', BODY),
                        bold=v.get('bold', j in bold_cols), align=al, anchor='m')
    return t


def blend(hex_a, hex_b, t):
    a = [int(hex_a[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(hex_b[i:i + 2], 16) for i in (0, 2, 4)]
    return ''.join('%02X' % round(a[k] + (b[k] - a[k]) * t) for k in range(3))
