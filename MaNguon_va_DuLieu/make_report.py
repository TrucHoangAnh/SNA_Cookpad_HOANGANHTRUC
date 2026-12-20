#!/usr/bin/env python3
"""
make_report.py - Tao trang HTML bao cao mang nguyen lieu (bieu do SVG, khong can internet hay thu vien ngoai).

Cach chay (trong thu muc du an, Windows):
    python make_report.py --analysis cookpad_data\\analysis_v5 --out BaoCao_KetQua_SNA_HOANGANHTRUC.html --cleaning cookpad_data\\clean_v5c\\cleaning_log.json --gephi-dir gephi_xuat --app-url https://sna-cookpad-app-hat.streamlit.app/

Dau vao:
    <analysis>/network_stats.json   (bat buoc)
    <analysis>/gephi_nodes.csv      (bat buoc)
    <analysis>/stability.csv        (tuy chon)
    --cleaning ...\\cleaning_log.json (tuy chon; mac dinh tim o cookpad_data\\clean_v5\\cleaning_log.json)
Dau ra: mot file HTML duy nhat, mo bang trinh duyet.
"""
import argparse
import base64
import csv
import io
import html
import json
import math
import os
from collections import Counter, defaultdict

PALETTE = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
           "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf"]

MEASURES = [
    ("degree", "Bậc (degree)"),
    ("strength", "Sức mạnh (strength)"),
    ("betweenness", "Betweenness"),
    ("eigenvector", "Eigenvector"),
    ("pagerank", "PageRank"),
    ("closeness", "Closeness (chỉ tham khảo)"),
]
LOG_X = {"betweenness", "pagerank"}  # các độ đo có đuôi dài, vẽ trục log

PROPS = [
    ("nodes", "Số nút (nguyên liệu)"),
    ("edges", "Số cạnh (quan hệ)"),
    ("density", "Mật độ"),
    ("connected_components", "Số thành phần liên thông"),
    ("giant_component_nodes", "Số nút của thành phần lớn nhất"),
    ("avg_degree", "Bậc trung bình"),
    ("max_degree", "Bậc lớn nhất"),
    ("median_degree", "Bậc trung vị"),
    ("avg_clustering", "Hệ số gom cụm trung bình"),
    ("transitivity", "Transitivity"),
    ("diameter_giant_hops", "Đường kính (thành phần lớn, số bước)"),
    ("avg_path_length_giant_hops", "Độ dài đường đi trung bình (số bước)"),
    ("degree_assortativity", "Hệ số assortativity theo bậc"),
    ("louvain_communities", "Số cộng đồng (Louvain)"),
    ("louvain_modularity", "Modularity"),
]

CSS = """
:root { --bg:#f7f7f8; --card:#ffffff; --ink:#1d1d1f; --muted:#6e6e73; --line:#e5e5ea; --accent:#1f77b4; --warn:#b45309; --warnbg:#fef3c7; }
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) { --bg:#111214; --card:#1c1d21; --ink:#f2f2f4; --muted:#9a9aa3; --line:#2c2d33; --accent:#5aa9e6; --warn:#fcd34d; --warnbg:#3b2f0b; }
}
:root[data-theme="dark"] { --bg:#111214; --card:#1c1d21; --ink:#f2f2f4; --muted:#9a9aa3; --line:#2c2d33; --accent:#5aa9e6; --warn:#fcd34d; --warnbg:#3b2f0b; }
body { margin:0; background:var(--bg); color:var(--ink); font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; line-height:1.5; }
main { max-width: 1040px; margin: 0 auto; padding: 24px 16px 48px; }
h1 { font-size: 1.6rem; margin: 0 0 4px; }
h2 { font-size: 1.15rem; margin: 32px 0 12px; border-bottom: 1px solid var(--line); padding-bottom: 6px; }
h3 { font-size: 0.98rem; margin: 0 0 8px; color: var(--accent); font-weight: 600; }
p.sub { color: var(--muted); margin: 0 0 16px; }
.card { overflow-x: auto; background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px; }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.grid.one { grid-template-columns: 1fr; }
@media (max-width: 760px) { .grid { grid-template-columns: 1fr; } }
.stat-row { display:grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 16px; }
@media (max-width: 760px) { .stat-row { grid-template-columns: repeat(2, 1fr); } }
.stat { background: var(--card); border:1px solid var(--line); border-radius:10px; padding:12px; }
.stat .k { color: var(--muted); font-size: 0.8rem; }
.stat .v { font-size: 1.35rem; font-weight: 600; font-variant-numeric: tabular-nums; }
table { width: 100%; border-collapse: collapse; font-size: 0.92rem; }
th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }
th { color: var(--muted); font-weight: 600; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.note { color: var(--muted); font-size: 0.86rem; margin: 8px 0 0; }
.warn { background: var(--warnbg); color: var(--warn); border-radius: 8px; padding: 10px 12px; margin-top: 12px; font-size: 0.9rem; }
.btn { display:inline-block; background: var(--accent); color:#fff; padding:8px 14px; border-radius:8px; text-decoration:none; font-weight:600; }
.files code { background: var(--line); padding: 1px 6px; border-radius: 4px; }
svg { display:block; }
img { max-width:100%; height:auto; display:block; border-radius:6px; }
.meta { color: var(--muted); margin: 0 0 14px; font-size: 0.95rem; }
nav.toc { display:flex; flex-wrap:wrap; gap:6px 14px; margin: 0 0 8px; font-size:0.9rem; }
nav.toc a { color: var(--accent); text-decoration:none; }
.kpis { margin: 0; padding-left: 1.2rem; }
.kpis li { margin: 4px 0; }
@media print { body { background:#fff; } .btn { border:1px solid #000; color:#000; background:#fff; } nav.toc { display:none; } .card, .stat { break-inside: avoid; } }
.grid-line { stroke: var(--line); stroke-width: 1; }
.axis-line { stroke: var(--muted); stroke-width: 1; }
.tick { fill: var(--muted); font-size: 11px; }
.axis-title { fill: var(--ink); font-size: 12px; }
.lbl { fill: var(--ink); font-size: 11px; }
.val { fill: var(--muted); font-size: 11px; }
.legend { fill: var(--ink); font-size: 11px; }
"""


def _lab(v):
    """Định dạng số kiểu Việt Nam: 1.234 (dấu chấm ngăn nghìn)."""
    a = abs(v)
    if a >= 1000:
        return f"{v:,.0f}".replace(",", ".")
    if a >= 10 or v == int(v):
        return f"{v:.0f}"
    return f"{v:.3g}".replace(".", ",")


def fmt(v):
    if isinstance(v, float):
        return (f"{v:.4f}".rstrip("0").rstrip(".") if abs(v) < 1e6 else f"{v:.2e}").replace(".", ",")
    if isinstance(v, int):
        return _lab(v)
    if isinstance(v, list):
        return ", ".join(str(x) for x in v)
    return html.escape(str(v))


def vn(text):
    """Đổi dấu chấm thập phân thành dấu phẩy trong chuỗi số."""
    return str(text).replace(".", ",")


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _dom(vals):
    lo, hi = min(vals), max(vals)
    if lo == hi:
        lo, hi = lo - 0.5, hi + 0.5
    return lo, hi


def _ticks(lo, hi, log):
    """Trả về danh sách (vị trí trong miền đã biến đổi, nhãn)."""
    if log:
        pos = [k for k in range(math.floor(lo), math.ceil(hi) + 1) if lo <= k <= hi]
        if pos:
            return [(k, _lab(10 ** k)) for k in pos]
        return [(lo + i * (hi - lo) / 4, _lab(10 ** (lo + i * (hi - lo) / 4))) for i in range(5)]
    return [(lo + i * (hi - lo) / 4, None) for i in range(5)]


def line_chart(series, xlabel, ylabel, xlog=False, ylog=False, w=520, h=290, legend=False):
    """
    series: list of dict(pts=[(x,y)], name, color, line(bool), marker(bool), r)
    Vẽ đường, điểm hoặc cả hai. Trục có thể log10.
    """
    prep, allp = [], []
    for s in series:
        p = []
        for x, y in s["pts"]:
            if xlog and x <= 0:
                continue
            if ylog and y <= 0:
                continue
            p.append((math.log10(x) if xlog else x, math.log10(y) if ylog else y))
        p.sort()
        prep.append((s, p))
        allp += p
    if not allp:
        return "<p class='note'>Không đủ dữ liệu để vẽ.</p>"

    x0, x1 = _dom([p[0] for p in allp])
    y0, y1 = _dom([p[1] for p in allp])
    L, R = 52, 12
    T = 28 if legend else 12
    B = 40
    pw, ph = w - L - R, h - T - B
    sx = lambda x: L + (x - x0) / (x1 - x0) * pw
    sy = lambda y: T + ph - (y - y0) / (y1 - y0) * ph

    out = []
    for pos, lab in _ticks(x0, x1, xlog):
        X = sx(pos)
        out.append(f"<line class='grid-line' x1='{X:.1f}' y1='{T}' x2='{X:.1f}' y2='{T + ph}'/>")
        out.append(f"<text class='tick' x='{X:.1f}' y='{T + ph + 14}' text-anchor='middle'>{lab or _lab(pos)}</text>")
    for pos, lab in _ticks(y0, y1, ylog):
        Y = sy(pos)
        out.append(f"<line class='grid-line' x1='{L}' y1='{Y:.1f}' x2='{L + pw}' y2='{Y:.1f}'/>")
        out.append(f"<text class='tick' x='{L - 6}' y='{Y + 4:.1f}' text-anchor='end'>{lab or _lab(pos)}</text>")
    out.append(f"<line class='axis-line' x1='{L}' y1='{T + ph}' x2='{L + pw}' y2='{T + ph}'/>")
    out.append(f"<line class='axis-line' x1='{L}' y1='{T}' x2='{L}' y2='{T + ph}'/>")
    out.append(f"<text class='axis-title' x='{L + pw / 2:.1f}' y='{h - 6}' text-anchor='middle'>{html.escape(xlabel)}</text>")
    out.append(f"<text class='axis-title' transform='translate(14,{T + ph / 2:.1f}) rotate(-90)' text-anchor='middle'>{html.escape(ylabel)}</text>")

    for i, (s, p) in enumerate(prep):
        color = s.get("color", PALETTE[i % len(PALETTE)])
        pts = [(sx(x), sy(y)) for x, y in p]
        if s.get("line") and len(pts) > 1:
            coords = " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)
            out.append(f"<polyline fill='none' stroke='{color}' stroke-width='1.8' points='{coords}'/>")
        if s.get("marker", True):
            r = s.get("r", 3)
            op = s.get("opacity", 1)
            for a, b in pts:
                out.append(f"<circle cx='{a:.1f}' cy='{b:.1f}' r='{r}' fill='{color}' fill-opacity='{op}'/>")

    if legend:
        x = L
        for i, (s, _) in enumerate(prep):
            color = s.get("color", PALETTE[i % len(PALETTE)])
            out.append(f"<rect x='{x}' y='6' width='10' height='10' fill='{color}'/>")
            out.append(f"<text class='legend' x='{x + 14}' y='15'>{html.escape(s['name'])}</text>")
            x += 14 + 7 * len(s["name"]) + 18

    return f"<svg viewBox='0 0 {w} {h}' width='100%' role='img'>{''.join(out)}</svg>"


# Tên nhóm suy từ từ khóa nổi bật trong tên món (khớp slide, báo cáo Word và ứng dụng).
COMMUNITY_NAMES = {
    1: "Gia vị nền",
    2: "Bánh, món chiên, sốt kiểu Tây",
    3: "Canh chua, lẩu chua, món chay",
    4: "Rau củ hầm, súp, hủ tiếu",
    5: "Món nhồi, chả, cháo, canh khổ qua",
    6: "Bún, mì Quảng, món cuốn",
    7: "Chè, sữa hạt, đồ ngọt",
    8: "Nước dùng phở, bò hầm (lẫn biến thể cách viết)",
    9: "Nhóm nhỏ (rau thơm, lá lốt, tía tô)",
    10: "Nhóm nhỏ (rau đay, mướp)",
}
COMMUNITY_SHORT = {1: "Gia vị nền", 2: "Bánh, chiên, sốt Tây", 3: "Canh chua, lẩu, chay", 4: "Rau củ hầm, súp",
                   5: "Nhồi, chả, cháo", 6: "Bún, mì Quảng, cuốn", 7: "Chè, sữa hạt",
                   8: "Nước dùng phở, bò hầm", 9: "Nhóm nhỏ", 10: "Nhóm nhỏ"}


def hbar(items, color="#1f77b4", w=560, label_w=180, row=22, maxlen=34):
    """Biểu đồ cột ngang. items: list (nhãn, giá trị)."""
    if not items:
        return "<p class='note'>Không có dữ liệu.</p>"
    vmax = max(v for _, v in items) or 1
    plot_w = w - label_w - 64
    h = len(items) * row + 6
    out = []
    for i, (lab, v) in enumerate(items):
        y = 4 + i * row
        bw = max(1.0, plot_w * v / vmax)
        out.append(f"<text class='lbl' x='{label_w - 6}' y='{y + 14}' text-anchor='end'>{html.escape(lab[:maxlen])}</text>")
        out.append(f"<rect x='{label_w}' y='{y + 4}' width='{bw:.1f}' height='{row - 8}' rx='3' fill='{color}'/>")
        out.append(f"<text class='val' x='{label_w + bw + 5:.1f}' y='{y + 14}'>{fmt(float(v) if isinstance(v, float) else v)}</text>")
    return f"<svg viewBox='0 0 {w} {h}' width='100%' role='img'>{''.join(out)}</svg>"


def card(title, body, note=""):
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<div class='card'><h3>{html.escape(title)}</h3>{body}{n}</div>"


def top_items(nodes, measure, n):
    rows = sorted(nodes, key=lambda r: -float(r[measure]))[:n]
    return [(r["Id"], float(r[measure]) if measure != "degree" else int(float(r[measure]))) for r in rows]


def cdf_points(values, max_pts=300):
    vals = sorted(values)
    n = len(vals)
    step = max(1, n // max_pts)
    pts = [(vals[i], (i + 1) / n) for i in range(0, n, step)]
    if pts[-1][0] != vals[-1]:
        pts.append((vals[-1], 1.0))
    return pts


def cleaning_section(log):
    raw = log["B0_dong_nguyen_lieu_tho"]
    after_hdr = raw - log["B1_dong_tieu_de_muc_da_bo"]
    after_unsplit = after_hdr - log["B2_dong_khong_tach_duoc_ten"]
    after_split = after_unsplit + log["B3_nguyen_lieu_them_do_tach_dong_gop"]
    after_dup = after_split - log["B4_nguyen_lieu_trung_trong_cung_cong_thuc_da_bo"]
    final = log["KET_QUA_dong_nguyen_lieu_sach"]

    funnel = [
        ("Dòng thô", raw),
        ("Sau bỏ tiêu đề mục", after_hdr),
        ("Sau bỏ dòng không tách được", after_unsplit),
        ("Sau tách dòng gộp (cộng thêm)", after_split),
        ("Sau bỏ trùng trong công thức", after_dup),
        ("Dòng sạch cuối cùng", final),
    ]
    recipes_raw = log["B0_cong_thuc_tho"]
    recipes_final = log["KET_QUA_cong_thuc"]
    b0b = log.get("B0b_cong_thuc_loai_theo_tu_khoa", 0)
    b0c = log.get("B0c_cong_thuc_loai_theo_ten_mon", 0)
    b0d = log.get("B0d_cong_thuc_trung_url", 0)
    b0e = log.get("B0e_cong_thuc_khong_co_dong_nguyen_lieu", 0)
    b5 = log["B5_cong_thuc_bi_loai_vi_qua_it_nguyen_lieu"]
    expected = recipes_raw - b0b - b0c - b0d - b0e - b5

    stats = (
        f"<div class='stat-row'>"
        f"<div class='stat'><div class='k'>Công thức thô</div><div class='v'>{_lab(recipes_raw)}</div></div>"
        f"<div class='stat'><div class='k'>Công thức sạch</div><div class='v'>{_lab(recipes_final)}</div></div>"
        f"<div class='stat'><div class='k'>Dòng sạch</div><div class='v'>{_lab(final)}</div></div>"
        f"<div class='stat'><div class='k'>Nguyên liệu khác nhau</div><div class='v'>{_lab(log['KET_QUA_nguyen_lieu_khac_nhau'])}</div></div>"
        f"</div>"
    )
    warn = ""
    if expected != recipes_final:
        warn = (f"<div class='warn'>Đối chiếu công thức chưa khớp: {_lab(recipes_raw)} − các mục loại = {_lab(expected)}, "
                f"nhưng log ghi {_lab(recipes_final)} (chênh {abs(expected - recipes_final)}). Cần kiểm tra trước khi nộp.</div>")
    b5_dem = log.get("B5b_dong_thuoc_cong_thuc_bi_loai")
    note = (f"Bước B5 loại {_lab(b5)} công thức còn dưới 3 nguyên liệu, gồm {_lab(b5_dem)} dòng. "
            f"Các cột đều bắt đầu từ 0 nên chênh lệch giữa các bước nhìn nhỏ; số chính xác nằm ở nhãn cuối mỗi cột."
            if b5_dem is not None else "")
    rec_rows = [
        ("Công thức thô", recipes_raw),
        ("Loại theo từ khóa (B0b)", b0b),
        ("Loại theo tên món (B0c)", b0c),
        ("Trùng URL (B0d)", b0d),
        ("Không còn nguyên liệu nào (B0e)", b0e),
        ("Loại vì quá ít nguyên liệu (B5)", b5),
        ("Công thức sạch (ghi trong log)", recipes_final),
    ]
    rec_table = "<table><tbody>" + "".join(
        f"<tr><th>{html.escape(k)}</th><td class='num'>{_lab(v)}</td></tr>" for k, v in rec_rows
    ) + "</tbody></table>"
    left = card("Phễu làm sạch dữ liệu (số dòng)", hbar(funnel, "#2ca02c", label_w=210, maxlen=40), note)
    right = card("Đối chiếu công thức", rec_table) + warn
    if CRAWL_END:
        stats += (f"<div class='card' style='margin-bottom:16px'><p><b>Kết thúc crawl dữ liệu thô:</b> {html.escape(CRAWL_END)} "
                  f"(thời điểm ghi cuối của file recipes.jsonl, {_lab(recipes_raw)} công thức).</p></div>")
    stats += (f"<div class='card' style='margin-bottom:16px'><p><b>Định nghĩa record:</b> mỗi record là một dòng nguyên liệu "
              f"(cặp công thức – nguyên liệu) sau làm sạch. Bộ dữ liệu có {_lab(final)} record từ {_lab(recipes_final)} công thức.</p></div>")
    return stats + f"<div class='grid'><div>{left}</div><div>{right}</div></div>"


STAB_HEAD = {
    "measure": "Độ đo",
    "spearman_tren_node_chung": "Spearman (trên các nút chung)",
    "giao_top20": "Số nút chung trong top 20",
    "jaccard_top20": "Jaccard của top 20",
}


def stability_section(stab):
    head = list(stab[0].keys())
    rows = "".join(
        "<tr>" + "".join(
            f"<td class='num'>{vn(html.escape(r[h]))}</td>" if i else f"<td>{html.escape(r[h])}</td>"
            for i, h in enumerate(head)) + "</tr>"
        for r in stab)
    table = (f"<table><thead><tr>" + "".join(
        f"<th class='num'>{html.escape(STAB_HEAD.get(h, h))}</th>" if i else f"<th>{html.escape(STAB_HEAD.get(h, h))}</th>"
        for i, h in enumerate(head)) + f"</tr></thead><tbody>{rows}</tbody></table>")
    rho_items = [(r[head[0]], max(0.0, float(r[head[1]]))) for r in stab]
    chart = hbar(rho_items, "#9467bd", label_w=120)
    stable = [r[head[0]] for r in stab if float(r[head[3]]) >= 0.8]
    return card("Hệ số Spearman giữa hai phiên bản mạng", chart,
                "Gần 1 nghĩa là thứ hạng gần như không đổi khi đổi ngưỡng.") + \
        f"<div class='card' style='margin-top:16px'><h3>Bảng đầy đủ</h3>{table}" \
        f"<p class='note'>Jaccard là tỷ lệ trùng nhau của top 20 giữa hai phiên bản. Coi một độ đo là ổn định khi Jaccard ≥ 0,8: " \
        f"{len(stable)} trên {len(stab)} độ đo đạt ({', '.join(stable)}). Closeness và clustering không đạt nên chỉ dùng để tham khảo.</p></div>"


def gephi_section(gephi_dir):
    """Nhúng 4 hình Gephi (thu nhỏ, JPEG, base64) để trang HTML tự chứa mọi thứ."""
    figs = [
        ("mang_gephi.png", "Hình 1. Toàn mạng", "Màu theo cộng đồng Louvain, kích thước nút theo strength. Nhãn chỉ hiện ở 3 nút mạnh nhất mỗi cộng đồng."),
        ("hinh_cau_noi.png", "Hình 2. Các nguyên liệu cầu nối", "Kích thước nút theo betweenness: nút lớn là nơi nhiều đường đi ngắn nhất giữa các nhóm đi qua."),
        ("hinh_ego_sa.png", "Hình 3. Quanh nguyên liệu “sả”", "Các nguyên liệu đi cùng “sả” mạnh nhất; kích thước nút theo NPMI với “sả”."),
        ("hinh_cong_dong.png", "Hình 4. Quan hệ giữa 10 cộng đồng", "Mỗi nút là một cộng đồng (kích thước theo số nguyên liệu); cạnh càng dày thì tổng NPMI giữa hai cộng đồng càng lớn."),
    ]
    try:
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
    except ImportError:
        return "<p class='note'>Cần thư viện Pillow để nhúng hình Gephi (pip install pillow).</p>"
    cards = []
    for fn, title, cap in figs:
        path = os.path.join(gephi_dir, fn)
        if not os.path.exists(path):
            continue
        im = Image.open(path).convert("RGB")
        # cắt bớt viền trắng quanh hình để hình hiển thị to hơn
        from PIL import ImageChops
        bg = Image.new("RGB", im.size, (255, 255, 255))
        box = ImageChops.difference(im, bg).getbbox()
        if box:
            pad = 60
            box = (max(0, box[0] - pad), max(0, box[1] - pad), min(im.size[0], box[2] + pad), min(im.size[1], box[3] + pad))
            im = im.crop(box)
        im.thumbnail((1100, 1100))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=82, optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        cards.append(f"<div class='card'><h3>{html.escape(title)}</h3>"
                     f"<img alt='{html.escape(title)}' src='data:image/jpeg;base64,{b64}'>"
                     f"<p class='note'>{html.escape(cap)}</p></div>")
    if not cards:
        return ""
    return ("<div class='grid'>" + "".join(cards) + "</div>"
            "<p class='note'>Gephi 0.11.4 dùng để bố trí (ForceAtlas 2, Contraction, Noverlap) và vẽ; các độ đo và cộng đồng "
            "tính bằng Python/NetworkX. Vị trí trên hình chỉ có ý nghĩa tương đối: nút liên kết mạnh có xu hướng ở gần nhau, "
            "khoảng cách không phải một số đo.</p>")


def full_network_section(full_dir, core_stats):
    """Muc bo sung: mang day du (moi nguyen lieu la mot nut), so sanh voi mang loi dung de phan tich."""
    p = os.path.join(full_dir, "full_network_stats.json")
    if not full_dir or not os.path.exists(p):
        return "<p class='note'>Chưa có số liệu mạng đầy đủ. Chạy analyze_full_network.py rồi dùng tham số --full-dir.</p>"
    with open(p, encoding="utf-8") as f:
        fs = json.load(f)
    cs = fs["core"]
    rows = [
        ("Số nút", cs["nodes"], fs["nodes"]),
        ("Số cạnh", cs["edges"], fs["edges"]),
        ("Mật độ", cs["density"], fs["density"]),
        ("Số thành phần liên thông", cs["connected_components"], fs["connected_components"]),
        ("Số nút của thành phần lớn nhất", cs["nodes"], fs["giant_component_nodes"]),
        ("Bậc trung bình", cs["avg_degree"], fs["avg_degree"]),
        ("Bậc trung vị", cs["median_degree"], fs["median_degree"]),
        ("Bậc lớn nhất", cs["max_degree"], fs["max_degree"]),
        ("Hệ số gom cụm trung bình", cs["avg_clustering"], fs["avg_clustering"]),
        ("Assortativity theo bậc", cs["degree_assortativity"], fs["degree_assortativity"]),
        ("Đường kính (thành phần lớn nhất)", cs["diameter_giant_hops"], fs["diameter_giant_hops"]),
        ("Đường đi trung bình (thành phần lớn nhất)", cs["avg_path_length_giant_hops"], fs["avg_path_length_giant_hops"]),
    ]
    body = "".join(f"<tr><th>{html.escape(a)}</th><td class='num'>{fmt(b)}</td><td class='num'>{fmt(c)}</td></tr>"
                   for a, b, c in rows)
    table = ("<table><thead><tr><th></th><th class='num'>Mạng lõi (dùng để phân tích)</th>"
             "<th class='num'>Mạng đầy đủ (bổ sung)</th></tr></thead>"
             f"<tbody>{body}</tbody></table>")

    cc = read_csv(os.path.join(full_dir, "degree_distribution.csv"))
    ser = [
        dict(name="Mạng đầy đủ", color="#1f77b4", marker=True, line=False, r=2.5,
             pts=[(float(r["degree"]), float(r["full_share_deg_ge_k"])) for r in cc if float(r["full_share_deg_ge_k"]) > 0]),
        dict(name="Mạng lõi", color="#d62728", marker=True, line=False, r=2.5,
             pts=[(float(r["degree"]), float(r["core_share_deg_ge_k"])) for r in cc if float(r["core_share_deg_ge_k"]) > 0]),
    ]
    chart = line_chart(ser, "Bậc k (trục log)", "Tỉ lệ nút có bậc ≥ k (trục log)", xlog=True, ylog=True, legend=True)

    top = ", ".join(n for n, _ in fs["top_degree"][:5])
    intro = (
        f"<div class='card'><p>Dữ liệu sạch có <b>{fmt(fs['nodes'])}</b> nguyên liệu khác nhau trong {fmt(fs['recipes'])} công thức. "
        f"Mạng ở các mục trên chỉ giữ nguyên liệu xuất hiện trong ít nhất 5 công thức ({fmt(cs['nodes'])} nút sau khi bỏ tên chung chung "
        f"và nút không có cạnh) để quan hệ đồng xuất hiện đủ tin cậy. Mục này dựng thêm <b>mạng đầy đủ</b>: mỗi nguyên liệu là một nút, "
        f"không lọc theo số công thức; cạnh nối hai nguyên liệu cùng có mặt trong ít nhất 1 công thức và có NPMI &gt; 0. "
        f"Mạng đầy đủ chỉ dùng để mô tả quy mô; cộng đồng, xếp hạng và độ ổn định vẫn tính trên mạng lõi.</p></div>")
    notes = (
        "<div class='card'><ul class='kpis'>"
        f"<li><b>Quy mô:</b> {fmt(fs['nodes'])} nút và {fmt(fs['edges'])} cạnh; {fmt(fs['connected_components'])} thành phần liên thông, "
        f"thành phần lớn nhất có {fmt(fs['giant_component_nodes'])} nút.</li>"
        f"<li><b>Nút hiếm chiếm đa số:</b> {fmt(fs['nodes_in_one_recipe'])} nút ({vn(round(fs['nodes_in_one_recipe_share'] * 100, 1))}%) "
        f"chỉ xuất hiện trong đúng 1 công thức; chỉ {fmt(fs['nodes_in_5plus_recipes'])} nút xuất hiện từ 5 công thức trở lên.</li>"
        f"<li><b>Cạnh yếu chiếm đa số:</b> {fmt(fs['edges_cooc_1'])} cạnh ({vn(round(fs['edges_cooc_1_share'] * 100, 1))}%) chỉ có 1 công thức chung; "
        f"chỉ {fmt(fs['edges_cooc_ge3'])} cạnh có từ 3 công thức chung, tức đạt ngưỡng của mạng lõi. "
        f"{fmt(fs['edges_between_two_single_recipe_nodes'])} cạnh nối hai nguyên liệu mà mỗi nguyên liệu chỉ có 1 công thức; "
        "các cạnh này đều có NPMI bằng 1 vì hai nguyên liệu luôn đi cùng nhau, nên NPMI ở đây không phản ánh quan hệ thật.</li>"
        f"<li><b>Nút bậc cao nhất:</b> {html.escape(top)} (bậc lớn nhất {fmt(fs['max_degree'])}).</li>"
        "<li><b>Vì sao không phân tích cộng đồng trên mạng đầy đủ:</b> mỗi công thức tạo ra một nhóm nút nối chặt với nhau, "
        f"nên hệ số gom cụm trung bình lên {fmt(fs['avg_clustering'])} nhưng transitivity chỉ {fmt(fs['transitivity'])}; "
        "cộng đồng tìm được sẽ phản ánh từng công thức riêng lẻ hơn là nhóm món.</li>"
        "</ul></div>")
    return (intro + f"<div class='card'>{table}</div>"
            f"{card('Phân bố bậc (CCDF, thang log-log)', chart, 'Cả hai mạng đều lệch mạnh: ít nút bậc rất cao (gia vị nền), nhiều nút bậc thấp.')}"
            + notes)


def build(analysis_dir, out_path, top_n, cleaning_path, app_url=None, gephi_dir=None, full_dir=None):
    with open(os.path.join(analysis_dir, "network_stats.json"), encoding="utf-8") as f:
        stats = json.load(f)
    nodes = read_csv(os.path.join(analysis_dir, "gephi_nodes.csv"))
    for r in nodes:
        for m, _ in MEASURES:
            r[m] = float(r[m])
        r["recipes"] = float(r["recipes"])
        r["community"] = int(float(r["community"]))

    stab_path = os.path.join(analysis_dir, "stability.csv")
    stab = read_csv(stab_path) if os.path.exists(stab_path) else []

    # ---- Tóm tắt làm sạch
    if cleaning_path and os.path.exists(cleaning_path):
        with open(cleaning_path, encoding="utf-8") as f:
            clean_html = cleaning_section(json.load(f))
    else:
        clean_html = "<p class='note'>Chưa có cleaning_log.json. Dùng tham số --cleaning để thêm mục này.</p>"

    # ---- Thuoc tinh
    props_rows = "".join(
        f"<tr><th>{label}</th><td class='num'>{fmt(stats[key])}</td></tr>"
        for key, label in PROPS if key in stats)
    props_html = f"<div class='card'><table><tbody>{props_rows}</tbody></table></div>"

    # ---- Phan bo bac: duong (giong mau) va CDF
    degs = [int(r["degree"]) for r in nodes]
    cnt = Counter(degs)
    dvals = sorted(cnt)
    pmf = [(d, cnt[d]) for d in dvals]
    cdf = []
    acc = 0
    for d in dvals:
        acc += cnt[d]
        cdf.append((d, acc / len(degs)))
    deg_charts = (
        card("Phân bố bậc (degree distribution)",
             line_chart([dict(pts=pmf, name="Số nút", line=True, marker=True, r=3.5)],
                        "Bậc (degree)", "Số nguyên liệu"),
             "Mỗi điểm: có bao nhiêu nguyên liệu có đúng bậc đó.") +
        card("Hàm phân phối tích lũy của bậc (degree CDF)",
             line_chart([dict(pts=cdf, name="CDF", line=True, marker=True, r=3.5)],
                        "Bậc (degree)", "Tỷ lệ nút có bậc ≤ x"),
             "Ví dụ: đọc đường cong tại x = 5 để biết bao nhiêu % nguyên liệu có bậc không quá 5."))

    # ---- Moi do do: CDF (trai) va top N (phai)
    measure_rows = []
    for m, label in MEASURES:
        if m == "degree":
            continue
        vals = [r[m] for r in nodes]
        cdf_chart = line_chart(
            [dict(pts=cdf_points(vals), name=label, line=True, marker=False, color="#1f77b4")],
            label, "Tỷ lệ nút ≤ x", xlog=(m in LOG_X))
        top = hbar(top_items(nodes, m, top_n), "#1f77b4", label_w=170)
        note = "Closeness không ổn định giữa các phiên bản mạng, chỉ dùng tham khảo." if m == "closeness" else ""
        scale = "trục log" if m in LOG_X else "trục thường"
        measure_rows.append(
            f"<div class='grid' style='margin-bottom:16px'>"
            f"{card(f'{label}: phân phối tích lũy', cdf_chart, f'Đường CDF, {scale}. {note}'.strip())}"
            f"{card(f'Top {top_n} theo {label}', top)}"
            f"</div>")

    # ---- Scatter theo cong dong
    groups = defaultdict(list)
    for r in nodes:
        groups[r["community"]].append(r)
    comm_series = []
    for c in sorted(groups):
        comm_series.append(dict(name=f"Cộng đồng {c}", color=PALETTE[(c - 1) % len(PALETTE)], marker=True,
                                line=False, r=3, opacity=0.8,
                                pts=[(float(r["degree"]), float(r["betweenness"])) for r in groups[c]]))
    sc1 = line_chart(comm_series, "Bậc (degree)", "Betweenness (trục log)", ylog=True, legend=False)
    comm_series2 = []
    for c in sorted(groups):
        comm_series2.append(dict(name=f"Cộng đồng {c}", color=PALETTE[(c - 1) % len(PALETTE)], marker=True,
                                 line=False, r=3, opacity=0.8,
                                 pts=[(float(r["strength"]), float(r["pagerank"])) for r in groups[c]]))
    sc2 = line_chart(comm_series2, "Sức mạnh (strength)", "PageRank", legend=False)
    scatter_html = (
        f"<div class='grid'>"
        f"{card('Bậc và betweenness', sc1, 'Nút ở góc trên bên phải vừa nhiều đối tác vừa là cầu nối. Màu theo cộng đồng.')}"
        f"{card('Sức mạnh và PageRank', sc2, 'Hai độ đo này thường đi cùng nhau. Màu theo cộng đồng.')}"
        f"</div>")

    # ---- Cong dong: kich thuoc
    csize = Counter(r["community"] for r in nodes)
    comm_items = [(f"{c}. {COMMUNITY_SHORT.get(int(c), 'Cộng đồng')}", n)
                  for c, n in sorted(csize.items(), key=lambda kv: -kv[1])]
    comm_chart = hbar(comm_items, "#ff7f0e", label_w=200)
    comm_table_rows = []
    comm_path = os.path.join(analysis_dir, "communities.csv")
    if os.path.exists(comm_path):
        for r in read_csv(comm_path)[:12]:
            comm_table_rows.append(
                f"<tr><td class='num'>{html.escape(r['community'])}</td>"
                f"<td>{html.escape(COMMUNITY_NAMES.get(int(float(r['community'])), ''))}</td>"
                f"<td class='num'>{html.escape(r['size'])}</td>"
                f"<td>{html.escape(r['top_nguyen_lieu_theo_strength'].replace(' | ', ', '))}</td></tr>")
    comm_table = ("<table><thead><tr><th class='num'>Cộng đồng</th><th>Tên nhóm</th><th class='num'>Số nút</th>"
                  "<th>Nguyên liệu tiêu biểu (theo sức mạnh)</th></tr></thead>"
                  f"<tbody>{''.join(comm_table_rows)}</tbody></table>") if comm_table_rows else ""
    comm_html = (f"<div class='grid'>{card('Kích thước cộng đồng', comm_chart)}"
                 f"{card('Nguyên liệu tiêu biểu', comm_table) if comm_table else ''}</div>")

    # ---- Do on dinh
    stab_html = stability_section(stab) if stab else \
        "<p class='note'>Chưa có stability.csv (chạy analyze_graph.py với --compare để tạo).</p>"

    if app_url:
        app_html = (f"<p>Ứng dụng có 6 phần: <b>Tổng quan</b> (số liệu và bản đồ cộng đồng), <b>Tra cứu</b> (nguyên liệu đi cùng một nguyên liệu), <b>So sánh</b> (hai nguyên liệu liên hệ với nhau thế nào), "
                    f"<b>Xếp hạng</b> (trung tâm, cầu nối và biểu đồ bậc – betweenness), <b>Cộng đồng</b> (thẻ từng nhóm và thành viên) và <b>Gợi ý</b> "
                    f"(nguyên liệu nên thêm và công thức gần nhất). Địa chỉ:</p>"
                    f"<p><a class='btn' href='{html.escape(app_url, quote=True)}' target='_blank' rel='noopener'>Mở ứng dụng demo</a> "
                    f"<span class='note'>{html.escape(app_url)}</span></p>"
                    f"<p class='note'>Ứng dụng chạy trên Streamlit Community Cloud nên có thể mất vài giây để khởi động lại nếu lâu không có người truy cập.</p>")
    else:
        app_html = ("<p class='note'>Chưa có đường link ứng dụng. Chạy lại script với "
                    "<code>--app-url đường_link</code> để thêm nút mở ứng dụng.</p>")

    full_html = full_network_section(full_dir, stats)

    gephi_html = gephi_section(gephi_dir) if gephi_dir and os.path.isdir(gephi_dir) else \
        "<p class='note'>Chưa có hình Gephi. Dùng tham số --gephi-dir để thêm mục này.</p>"

    # ---- Kết quả chính (tính trực tiếp từ dữ liệu, không gõ tay)
    def names(measure, n=4):
        return ", ".join(x for x, _ in top_items(nodes, measure, n))
    stable_n = stable_total = 0
    if stab:
        hk = list(stab[0].keys())
        stable_total = len(stab)
        stable_n = sum(1 for r in stab if float(r[hk[3]]) >= 0.8)
    summary_html = (
        "<div class='card'><ul class='kpis'>"
        f"<li><b>Mạng:</b> {fmt(stats['nodes'])} nút (nguyên liệu) và {fmt(stats['edges'])} cạnh; liên thông hoàn toàn; "
        f"đường đi trung bình {fmt(stats['avg_path_length_giant_hops'])} bước, đường kính {fmt(stats['diameter_giant_hops'])}.</li>"
        f"<li><b>Trung tâm (strength cao nhất):</b> {html.escape(names('strength'))}.</li>"
        f"<li><b>Cầu nối (betweenness cao nhất):</b> {html.escape(names('betweenness', 5))}.</li>"
        f"<li><b>Cộng đồng (Louvain):</b> {fmt(stats['louvain_communities'])} nhóm, modularity {fmt(stats['louvain_modularity'])}.</li>"
        + (f"<li><b>Mạng đầy đủ (bổ sung):</b> {fmt(json.load(open(os.path.join(full_dir, 'full_network_stats.json'), encoding='utf-8'))['nodes'])} nguyên liệu khác nhau, "
           f"{fmt(json.load(open(os.path.join(full_dir, 'full_network_stats.json'), encoding='utf-8'))['edges'])} cạnh khi không đặt ngưỡng; xem mục 4.</li>"
           if full_dir and os.path.exists(os.path.join(full_dir, 'full_network_stats.json')) else "")
        + (f"<li><b>Độ ổn định:</b> {stable_n} trên {stable_total} độ đo giữ được thứ hạng khi đổi ngưỡng dựng mạng.</li>" if stab else "")
        + "</ul></div>")

    method_html = (
        "<div class='card'><ul class='kpis'>"
        "<li><b>Nút:</b> một nguyên liệu đã chuẩn hóa, xuất hiện trong ít nhất 5 công thức (mạng lõi, dùng để phân tích). Mạng đầy đủ không đặt ngưỡng này, xem mục 4.</li>"
        "<li><b>Cạnh:</b> hai nguyên liệu cùng xuất hiện trong ít nhất 3 công thức và có NPMI &gt; 0. Mạng vô hướng, có trọng số.</li>"
        "<li><b>Trọng số NPMI</b> (normalized pointwise mutual information) = PMI / (−log p(x,y)), với PMI = log [p(x,y) / (p(x)·p(y))]. "
        "Giá trị nằm trong khoảng −1 đến 1; dùng NPMI thay cho số lần đếm thô để gia vị có mặt ở gần như mọi công thức (muối, đường, tỏi) "
        "không áp đảo mọi quan hệ.</li>"
        "<li><b>Độ đo trung tâm:</b> bậc, strength (tổng trọng số cạnh), betweenness, eigenvector, PageRank; closeness chỉ để tham khảo. "
        "Với các độ đo theo đường đi, khoảng cách cạnh lấy bằng 1/NPMI.</li>"
        "<li><b>Cộng đồng:</b> thuật toán Louvain có trọng số, hạt giống ngẫu nhiên 42 (chạy 20 hạt giống cho 8 đến 11 cộng đồng, modularity 0,378 đến 0,393).</li>"
        "<li><b>Gợi ý nguyên liệu:</b> kết hợp Adamic-Adar và tổng NPMI với các nguyên liệu đã chọn.</li>"
        "</ul></div>")

    props_note = (
        "<p class='note'>Cách đọc: bậc trung vị "
        f"{fmt(stats['median_degree'])} so với bậc lớn nhất {fmt(stats['max_degree'])} cho thấy mạng có ít nút trung tâm và nhiều nút nhỏ. "
        "Assortativity âm nghĩa là nút bậc cao (gia vị nền) có xu hướng nối với nhiều nút bậc thấp. "
        "Hệ số gom cụm trung bình cao hơn nhiều so với transitivity vì hai chỉ số này tính khác nhau: một chỉ số lấy trung bình theo nút, "
        "chỉ số kia đếm theo toàn bộ bộ ba nút.</p>")

    page = f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mạng đồng xuất hiện nguyên liệu trong công thức Việt Nam - Báo cáo kết quả - Hoàng Anh Trúc</title>
<style>{CSS}</style>
</head>
<body>
<main>
<h1>Mạng đồng xuất hiện nguyên liệu trong công thức Việt Nam</h1>
<p class="meta"><b>Báo cáo kết quả phân tích (bản HTML)</b> · Học phần Phân tích mạng xã hội · Học viên: Hoàng Anh Trúc, 1001260029, lớp CH10CNTTUD01 ·
Giảng viên: TS. Phạm Nguyễn Huy Phương · Tháng 12/2026</p>
<p class="sub">Nguồn dữ liệu: Cookpad Việt Nam. Nút là nguyên liệu, cạnh nối hai nguyên liệu cùng xuất hiện trong một công thức, trọng số là NPMI.</p>
<nav class="toc">
<a href="#kq">Kết quả chính</a><a href="#s1">1. Dữ liệu</a><a href="#s2">2. Phương pháp</a><a href="#s3">3. Thuộc tính mạng</a>
<a href="#s4">4. Mạng đầy đủ</a><a href="#s5">5. Phân bố bậc</a><a href="#s6">6. Centrality</a><a href="#s7">7. Quan hệ giữa các độ đo</a><a href="#s8">8. Cộng đồng</a>
<a href="#s9">9. Độ ổn định</a><a href="#s10">10. Gephi</a><a href="#s11">11. Ứng dụng</a><a href="#s12">12. Hạn chế</a><a href="#s13">13. Tệp kèm theo</a>
</nav>

<h2 id="kq">Kết quả chính</h2>
{summary_html}

<h2 id="s1">1. Dữ liệu và làm sạch</h2>
{clean_html}

<h2 id="s2">2. Phương pháp xây dựng mạng</h2>
{method_html}

<h2 id="s3">3. Thuộc tính mạng</h2>
{props_html}
{props_note}

<h2 id="s4">4. Mạng đầy đủ (bổ sung)</h2>
{full_html}

<h2 id="s5">5. Phân bố bậc</h2>
<div class="grid">{deg_charts}</div>

<h2 id="s6">6. Phân phối các độ đo centrality</h2>
{''.join(measure_rows)}

<h2 id="s7">7. Quan hệ giữa các độ đo</h2>
{scatter_html}

<h2 id="s8">8. Cộng đồng (Louvain)</h2>
{comm_html}
<p class='note'><b>Cách đặt tên nhóm:</b> tên không do thuật toán đặt. Mỗi công thức được gán cho cộng đồng chiếm ưu thế trong các nguyên liệu của nó (trừ cộng đồng 1, nhóm gia vị nền), rồi tên lấy từ các từ khóa nổi bật trong tên món. Cộng đồng 8 khó diễn giải nhất vì lẫn biến thể cách viết của nguyên liệu (hành khô, giá đỗ, mỳ chính). Cộng đồng 9 và 10 rất nhỏ (10 và 3 nút) nên chưa đủ cơ sở gắn loại món. Các cách viết khác nhau của một nguyên liệu (hành tím và hành khô, sả và xả, giấm và dấm) là các nút riêng, không công thức nào dùng cả hai, nên rơi vào các cộng đồng khác nhau.</p>

<h2 id="s9">9. Độ ổn định giữa hai phiên bản mạng</h2>
{stab_html}

<h2 id="s10">10. Trực quan hóa bằng Gephi</h2>
{gephi_html}

<h2 id="s11">11. Ứng dụng demo</h2>
<div class="card">{app_html}
<p><b>Gợi ý công thức:</b> món được xếp theo số nguyên liệu khớp trước, bằng nhau thì xét tỷ lệ khớp. Mỗi món có link tới công thức gốc trên Cookpad.</p>
<p><b>Dữ liệu của bản online:</b> file rút gọn chỉ gồm mã công thức, tên món và nguyên liệu (không có tên tác giả, định lượng), đặt trong kho GitHub riêng tư. Ứng dụng mở công khai nên người dùng xem được kết quả tìm món.</p>
</div>

<h2 id="s12">12. Hạn chế</h2>
<div class="card"><ul>
<li>Dữ liệu lấy mẫu theo từ khóa tìm kiếm, từ một nguồn duy nhất (Cookpad Việt Nam), nên cân bằng theo từ khóa chứ không theo tỷ lệ thật của ẩm thực Việt. Đây là lựa chọn có chủ đích để mạng có đủ nhiều nhóm món cho việc tìm cộng đồng.</li>
<li>Nút là tên nguyên liệu cụ thể như người viết công thức ghi, ví dụ “gà” và “thịt gà” là hai nút.</li>
<li>Một số biến thể cách viết chưa được gộp: hành tím và hành khô, giá và giá đỗ, bột ngọt và mỳ chính, hạt nêm và bột nêm, sả và xả, giấm và dấm. Với các cặp này không công thức nào dùng cả hai, nên chúng rơi vào các cộng đồng khác nhau.</li>
<li>“carrot” và “cà rốt” cũng là hai nút riêng (không công thức nào dùng cả hai, cùng thuộc cộng đồng 4). Điểm này được phát hiện ở bước chạy ứng dụng, sau khi đã làm sạch và phân tích, nên được ghi nhận ở đây thay vì gộp lại rồi chạy lại toàn bộ.</li>
<li>Còn một vài nút nhiễu như “chảo inox”, “gia vị cơ bản”, “con dầu ăn”, “ăn cơm đường”, “nước sôi để nguội”.</li>
<li>Closeness và clustering không ổn định giữa hai ngưỡng dựng mạng, chỉ dùng để tham khảo.</li>
<li>Đồng xuất hiện không phải quan hệ nhân quả hay khẳng định hai nguyên liệu hợp vị.</li>
</ul></div>

<h2 id="s13">13. Tệp kèm theo</h2>
<div class="card files">
  <p>Thư mục nộp bài gồm các phần: báo cáo Word và PDF (<code>BaoCao</code>), slide (<code>Slide</code>), trang HTML này (<code>BaoCao_HTML</code>),
  mã nguồn và dữ liệu (<code>MaNguon_va_DuLieu</code>: các tệp <code>.py</code>, <code>cookpad_data</code>, <code>gephi_xuat</code>).
  Kết quả tái lập từ <code>network_stats.json</code>, <code>gephi_nodes.csv</code>, <code>communities.csv</code>, <code>edges.csv</code>, <code>full_network_stats.json</code>.
  Dữ liệu chỉ dùng cho học tập, có ghi nguồn Cookpad Việt Nam; ứng dụng không phải sản phẩm chính thức của Cookpad.</p>
</div>
</main>
</body>
</html>
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"Da ghi bao cao vao {out_path}")


CRAWL_END = ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analysis", required=True, help="thu muc analysis, vi du cookpad_data\\analysis_v5")
    ap.add_argument("--out", default="report.html")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--cleaning", help="duong dan cleaning_log.json (tuy chon)")
    ap.add_argument("--crawl-end", default="25/10/2026 01:57:07, giờ Việt Nam UTC+7",
                    help="ngay gio ket thuc crawl du lieu tho; de rong de an")
    ap.add_argument("--app-url", help="duong link ung dung Streamlit da trien khai (tuy chon)")
    ap.add_argument("--full-dir", help="thu muc full_network (ket qua analyze_full_network.py) de them muc mang day du (tuy chon)")
    ap.add_argument("--gephi-dir", help="thu muc chua hinh Gephi (mang_gephi.png, hinh_cau_noi.png, ...) de nhung vao trang (tuy chon)")
    args = ap.parse_args()
    global CRAWL_END
    CRAWL_END = args.crawl_end
    cleaning = args.cleaning
    if not cleaning:
        guess = os.path.join(os.path.dirname(os.path.normpath(args.analysis)), "clean_v5", "cleaning_log.json")
        cleaning = guess if os.path.exists(guess) else None
    full = args.full_dir
    if not full:
        guess = os.path.join(os.path.dirname(os.path.normpath(args.analysis)), "full_network")
        full = guess if os.path.isdir(guess) else None
    build(args.analysis, args.out, args.top, cleaning, args.app_url, args.gephi_dir, full)


if __name__ == "__main__":
    main()
