"""
app.py - Ứng dụng demo: khám phá mạng đồng xuất hiện nguyên liệu trong công thức Cookpad Việt Nam.

Cách chạy (trong thư mục chứa app.py, sna_core.py và thư mục cookpad_data):
    streamlit run app.py
"""
import os

import networkx as nx
import plotly.graph_objects as go
import streamlit as st

import sna_core as core

# Bảng màu ấm, lấy cảm hứng từ tông cam - kem - nâu của các trang ẩm thực.
ORANGE = "#FF9933"
PALETTE = ["#FF9933", "#8D5524", "#6A994E", "#D1495B", "#E9B44C",
           "#2E86AB", "#264653", "#7A6C9D", "#3C887E", "#767676"]
CHART_FONT = dict(family="Noto Sans, sans-serif", color="#4A4A4A")

STYLE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans:wght@400;600;700&display=swap');

/* Chỉ đổi font phần chữ, không đụng tới font biểu tượng của Streamlit */
.stApp, .stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp li,
.stApp label, .stApp input, .stApp button, [data-testid="stMetricValue"] {
    font-family: 'Noto Sans', system-ui, 'Segoe UI', sans-serif !important;
}
.stApp h2, .stApp h3 { color: #2F1A12; font-weight: 700; }

.hero {
    background: #FFFFFF; border: 1px solid #ECEBE9; border-top: 5px solid #FF9933;
    border-radius: 12px; padding: 20px 24px; margin-bottom: 14px; text-align: center;
}
.hero .icon { font-size: 2.4rem; line-height: 1.2; }
.hero h1 { color: #2F1A12; font-size: 1.7rem; font-weight: 700; padding: 6px 0; margin: 0; }
.hero p { color: #767676; font-size: 0.92rem; margin: 0; }

[data-testid="stMetric"] {
    background: #FFFFFF; border: 1px solid #ECEBE9; border-radius: 10px; padding: 12px 16px;
}
[data-testid="stMetricValue"] { color: #E67E17; }

.stTabs [data-baseweb="tab-list"] { gap: 6px; overflow-x: auto; }
.stTabs [data-baseweb="tab"] { white-space: nowrap; }
.cname { font-weight: 700; color: #2F1A12; font-size: 0.98rem; line-height: 1.3; min-height: 2.5em; }
.cmeta { color: #767676; font-size: 0.82rem; }
.cdot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; }
.stTabs [data-baseweb="tab"] { padding: 6px 14px; border-radius: 8px 8px 0 0; }
.stTabs [aria-selected="true"] { background: #FFF3D8; font-weight: 600; }

[data-testid="stSidebar"] { border-right: 1px solid #ECEBE9; }
.footer {
    color: #767676; font-size: 0.82rem; text-align: center;
    border-top: 1px solid #ECEBE9; margin-top: 32px; padding-top: 12px;
}
</style>
"""

st.set_page_config(page_title="Bếp nguyên liệu Việt", page_icon="🍲", layout="wide")
st.markdown(STYLE, unsafe_allow_html=True)
st.markdown(
    '<div class="hero"><div class="icon">🍲 🥕 🌿</div>'
    '<h1>Mạng đồng xuất hiện nguyên liệu trong công thức Việt Nam</h1>'
    '<p>Nguồn dữ liệu: Cookpad Việt Nam. Mỗi nút là một nguyên liệu, mỗi cạnh nối hai nguyên liệu '
    'cùng xuất hiện trong một công thức (trọng số NPMI).</p></div>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("ℹ️ Cách dùng")
    st.markdown(
        "- **Tổng quan**: số liệu mạng và bản đồ các cộng đồng.\n"
        "- **Tra cứu**: nguyên liệu nào hay đi cùng một nguyên liệu.\n"
        "- **So sánh**: hai nguyên liệu có liên hệ với nhau thế nào.\n"
        "- **Xếp hạng**: nguyên liệu trung tâm và cầu nối.\n"
        "- **Cộng đồng**: các nhóm món và thành viên.\n"
        "- **Gợi ý**: chọn nguyên liệu đang có để xem nên thêm gì."
    )
    with st.expander("📂 Nguồn dữ liệu (nâng cao)"):
        edges_path = st.text_input("File cạnh", "cookpad_data/graph_v5/edges.csv")
        nodes_path = st.text_input("File node và chỉ số", "cookpad_data/analysis_v5/gephi_nodes.csv")
        # Ưu tiên file đầy đủ (chạy trên máy); nếu không có thì dùng file rút gọn (bản online).
        rec_default = "cookpad_data/clean_v5/recipe_ingredients.csv"
        if not os.path.exists(rec_default):
            rec_default = "recipes_app.csv"
        rec_path = st.text_input("File công thức sạch (tuỳ chọn)", rec_default)
        st.caption("Đường dẫn tương đối tính từ thư mục chạy lệnh streamlit.")


@st.cache_resource(show_spinner="Đang nạp mạng...")
def get_data(edges_file, nodes_file, rec_file):
    G, nodes = core.load_network(edges_file, nodes_file)
    rec = core.load_recipes(rec_file)
    return G, nodes, rec


try:
    G, nodes, rec = get_data(edges_path, nodes_path, rec_path)
except (FileNotFoundError, KeyError, ValueError) as ex:
    st.error(f"Không nạp được dữ liệu: {ex}. Mở mục “Nguồn dữ liệu (nâng cao)” ở thanh bên để kiểm tra đường dẫn.")
    st.stop()


def plot_subgraph(members, highlight=(), path=None):
    """Vẽ mạng con gồm `members`. Nút trong `highlight` được phóng to; cạnh trên `path` được tô đậm."""
    highlight = set(highlight)
    path_edges = {frozenset(e) for e in zip(path, path[1:])} if path else set()
    H = G.subgraph(members)
    pos = nx.spring_layout(H, weight="weight", seed=42)
    max_strength = max(float(H.nodes[n]["strength"]) for n in H.nodes) or 1.0

    edge_x, edge_y = [], []
    path_x, path_y = [], []
    for a, b in H.edges():
        if frozenset((a, b)) in path_edges:
            path_x += [pos[a][0], pos[b][0], None]
            path_y += [pos[a][1], pos[b][1], None]
        else:
            edge_x += [pos[a][0], pos[b][0], None]
            edge_y += [pos[a][1], pos[b][1], None]

    node_x = [pos[n][0] for n in H.nodes]
    node_y = [pos[n][1] for n in H.nodes]
    sizes = []
    colors = []
    hover = []
    for n in H.nodes:
        d = H.nodes[n]
        size = 12 + 36 * float(d["strength"]) / max_strength
        sizes.append(size * (1.4 if n in highlight else 1.0))
        colors.append(PALETTE[int(d["community"]) % len(PALETTE)])
        hover.append(f"{n}<br>số công thức: {int(d['recipes'])}<br>cộng đồng: {int(d['community'])}")

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=edge_x, y=edge_y, mode="lines",
                             line=dict(width=1, color="#DDD8CF"), hoverinfo="none"))
    if path_edges:
        fig.add_trace(go.Scatter(x=path_x, y=path_y, mode="lines",
                                 line=dict(width=4, color=ORANGE), hoverinfo="none"))
    fig.add_trace(go.Scatter(x=node_x, y=node_y, mode="markers+text",
                             text=list(H.nodes), textposition="top center",
                             hovertext=hover, hoverinfo="text",
                             marker=dict(size=sizes, color=colors,
                                         line=dict(width=1, color="white"))))
    fig.update_layout(showlegend=False, height=520, plot_bgcolor="white", paper_bgcolor="white", font=CHART_FONT,
                      xaxis=dict(visible=False), yaxis=dict(visible=False),
                      margin=dict(l=0, r=0, t=10, b=0))
    return fig


def plot_ego(center, top_k):
    """Vẽ nguyên liệu trung tâm và các láng giềng mạnh nhất."""
    return plot_subgraph(core.ego_nodes(G, center, top_k), highlight={center})


def community_name(cid):
    return core.COMMUNITY_NAMES_V5.get(int(cid), f"Cộng đồng {int(cid)}")


# Lưu ý hiển thị cho các cộng đồng khó diễn giải (khớp với báo cáo và slide).
COMMUNITY_NOTES = {
    8: "Nhóm này khó diễn giải nhất: có nhiều biến thể cách viết của nguyên liệu "
       "(ví dụ hành khô, giá đỗ, mỳ chính) nên bị tách khỏi các nhóm khác.",
    9: "Nhóm rất nhỏ, chưa đủ cơ sở để gắn một loại món.",
    10: "Nhóm rất nhỏ, chưa đủ cơ sở để gắn một loại món.",
}


def plot_community_map(top_pairs=15):
    """Mỗi nút là một cộng đồng; cạnh dày theo tổng NPMI giữa hai cộng đồng."""
    import math
    comm = nodes.set_index("Id")["community"].astype(int).to_dict()
    counts = nodes["community"].astype(int).value_counts().to_dict()
    ids = sorted(counts)
    pos = {c: (math.cos(2 * math.pi * i / len(ids)), math.sin(2 * math.pi * i / len(ids)))
           for i, c in enumerate(ids)}
    w = {}
    for a, b, d in G.edges(data=True):
        ca, cb = comm.get(a), comm.get(b)
        if ca is None or cb is None or ca == cb:
            continue
        k = tuple(sorted((ca, cb)))
        w[k] = w.get(k, 0.0) + float(d.get("weight", 1.0))
    strongest = sorted(w.items(), key=lambda kv: kv[1], reverse=True)[:top_pairs]
    wmax = strongest[0][1] if strongest else 1.0

    fig = go.Figure()
    for (ca, cb), val in strongest:
        fig.add_trace(go.Scatter(
            x=[pos[ca][0], pos[cb][0]], y=[pos[ca][1], pos[cb][1]], mode="lines",
            line=dict(width=1 + 7 * val / wmax, color="#E8DDD0"),
            hovertext=f"{ca} – {cb}: tổng NPMI {val:.1f}", hoverinfo="text"))
    fig.add_trace(go.Scatter(
        x=[pos[c][0] for c in ids], y=[pos[c][1] for c in ids],
        mode="markers+text", text=[str(c) for c in ids], textposition="middle center",
        textfont=dict(color="white", size=13),
        hovertext=[f"{community_name(c)}<br>{counts[c]} nguyên liệu" for c in ids], hoverinfo="text",
        marker=dict(size=[20 + 4 * math.sqrt(counts[c]) for c in ids],
                    color=[PALETTE[c % len(PALETTE)] for c in ids],
                    line=dict(width=2, color="white"))))
    fig.update_layout(showlegend=False, height=380, plot_bgcolor="white", paper_bgcolor="white",
                      font=CHART_FONT, xaxis=dict(visible=False), yaxis=dict(visible=False),
                      margin=dict(l=10, r=10, t=10, b=10))
    return fig


def plot_degree_betweenness():
    """Mỗi chấm là một nguyên liệu: trục ngang là bậc (thang log), trục dọc là betweenness."""
    df = core.degree_betweenness_table(nodes)
    df = df[df["degree"] > 0]
    fig = go.Figure()
    for c in sorted(df["community"].unique()):
        part = df[df["community"] == c]
        fig.add_trace(go.Scatter(
            x=part["degree"], y=part["betweenness"], mode="markers+text",
            name=f"{c}. {community_name(c)}",
            text=part["nhãn"], textposition="top center", textfont=dict(size=11),
            hovertext=[f"{i}<br>bậc: {int(d)}<br>betweenness: {b:.4f}<br>số công thức: {int(r)}"
                       for i, d, b, r in zip(part["Id"], part["degree"], part["betweenness"], part["recipes"])],
            hoverinfo="text",
            marker=dict(size=9, color=PALETTE[int(c) % len(PALETTE)], opacity=0.85,
                        line=dict(width=0.5, color="white"))))
    fig.update_layout(height=520, plot_bgcolor="white", paper_bgcolor="white", font=CHART_FONT,
                      xaxis=dict(title="Bậc (số nguyên liệu đi cùng, thang log)", type="log",
                                 tickvals=[1, 2, 5, 10, 20, 50, 100, 200, 300],
                                 ticktext=["1", "2", "5", "10", "20", "50", "100", "200", "300"],
                                 gridcolor="#ECEBE9"),
                      yaxis=dict(title="Betweenness", gridcolor="#ECEBE9"),
                      legend=dict(orientation="h", yanchor="top", y=-0.18, font=dict(size=11)),
                      margin=dict(l=0, r=10, t=10, b=0))
    return fig


names = sorted(nodes["Id"].tolist())
top_default = nodes.sort_values("strength", ascending=False)["Id"].iloc[0]

tab_overview, tab_lookup, tab_compare, tab_rank, tab_comm, tab_suggest = st.tabs(
    ["🏠 Tổng quan", "🔍 Tra cứu", "⚖️ So sánh", "🏆 Xếp hạng", "👥 Cộng đồng", "🍳 Gợi ý"]
)

# ---------------------------------------------------------------- Tổng quan
with tab_overview:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Nguyên liệu (mạng lõi)", G.number_of_nodes())
    c2.metric("Quan hệ", G.number_of_edges())
    c3.metric("Cộng đồng", int(nodes["community"].nunique()))
    c4.metric("Mật độ", f"{nx.density(G):.3f}")

    left, right = st.columns([3, 2])
    with left:
        st.subheader("👥 Các cộng đồng")
        st.dataframe(core.community_table(nodes), hide_index=True)
    with right:
        st.subheader("🗺️ Bản đồ cộng đồng")
        st.plotly_chart(plot_community_map())
        st.caption("Mỗi nút là một cộng đồng (kích thước theo số nguyên liệu). "
                   "Cạnh càng dày thì tổng NPMI giữa hai cộng đồng càng lớn; chỉ vẽ 15 cặp mạnh nhất.")

    full_stats = core.load_full_stats(os.path.join(os.path.dirname(os.path.dirname(nodes_path)), "full_network", "full_network_stats.json")) \
        if nodes_path else None
    if full_stats is None:
        full_stats = core.load_full_stats("cookpad_data/full_network/full_network_stats.json")
    with st.expander("🌐 Mạng đầy đủ: mọi nguyên liệu là một nút (bổ sung)"):
        if full_stats is None:
            st.caption("Chưa có file cookpad_data/full_network/full_network_stats.json "
                       "(tạo bằng analyze_full_network.py).")
        else:
            st.markdown(
                f"Dữ liệu sạch có **{full_stats['nodes']:,}** nguyên liệu khác nhau. Mạng lõi ở trên chỉ giữ nguyên liệu "
                "có từ 5 công thức trở lên (bỏ tên chung chung) để quan hệ đủ tin cậy. Mạng đầy đủ không lọc: "
                "cạnh nối hai nguyên liệu cùng xuất hiện trong ít nhất 1 công thức và có NPMI > 0. "
                "Mạng này chỉ dùng để mô tả quy mô; cộng đồng và xếp hạng tính trên mạng lõi.".replace(",", "."))
            st.dataframe(core.full_vs_core_table(full_stats), hide_index=True)
            st.caption(
                f"{full_stats['nodes_in_one_recipe']:,} nút ({full_stats['nodes_in_one_recipe_share']*100:.1f}%) chỉ có "
                f"trong 1 công thức; {full_stats['edges_cooc_1']:,} cạnh ({full_stats['edges_cooc_1_share']*100:.1f}%) chỉ có "
                "1 công thức chung. Vì vậy phần phân tích chính dùng mạng lõi.".replace(",", "."))

    st.info(
        "**Cách đọc:** nguyên liệu càng nhiều quan hệ mạnh thì càng ở trung tâm. "
        "Nguyên liệu có betweenness cao là cầu nối giữa các nhóm món. "
        "Cộng đồng là nhóm nguyên liệu hay xuất hiện cùng nhau."
    )

# ---------------------------------------------------------------- Tra cứu
with tab_lookup:
    name = st.selectbox("Chọn nguyên liệu", names, index=names.index(top_default))
    row = nodes.set_index("Id").loc[name]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Số công thức", int(row["recipes"]))
    c2.metric("Bậc", int(row["degree"]))
    c3.metric("Betweenness", f"{float(row['betweenness']):.4f}")
    c4.metric("Cộng đồng", int(row["community"]))
    st.caption(f"Thuộc nhóm: {community_name(row['community'])}")
    if int(row["is_staple"]) == 1:
        st.caption("Đây là gia vị nền, nên thường nối với hầu hết các món.")

    left, right = st.columns([1, 2])
    with left:
        st.markdown("**🥬 Nguyên liệu đi cùng mạnh nhất**")
        st.dataframe(core.neighbors(G, name, 15), hide_index=True)
    with right:
        top_k = st.slider("Số láng giềng hiển thị", 5, 40, 25)
        st.plotly_chart(plot_ego(name, top_k))

# ---------------------------------------------------------------- So sánh
with tab_compare:
    st.caption("Chọn hai nguyên liệu để xem chúng có đi cùng nhau không, nối với nhau qua nguyên liệu nào "
               "và có những nguyên liệu chung nào.")
    ca, cb = st.columns(2)
    default_a = "sả" if "sả" in names else names[0]
    default_b = "cà rốt" if "cà rốt" in names else names[1]
    item_a = ca.selectbox("Nguyên liệu A", names, index=names.index(default_a), key="cmp_a")
    item_b = cb.selectbox("Nguyên liệu B", names, index=names.index(default_b), key="cmp_b")

    if item_a == item_b:
        st.info("Hãy chọn hai nguyên liệu khác nhau.")
    else:
        hide_c = st.checkbox("Ẩn gia vị nền trong danh sách nguyên liệu chung", value=True, key="cmp_hide")
        res = core.compare_pair(G, item_a, item_b, top_common=10, hide_staples=hide_c)
        info = nodes.set_index("Id")

        m1, m2, m3, m4 = st.columns(4)
        if res["direct"]:
            m1.metric("NPMI trực tiếp", f"{res['direct'][0]:.3f}")
            m2.metric("Số công thức chung", res["direct"][1])
        else:
            m1.metric("NPMI trực tiếp", "không có cạnh")
            m2.metric("Số công thức chung", "—")
        m3.metric("Số bước ngắn nhất", res["hops"] if res["hops"] is not None else "không nối được")
        m4.metric("Nguyên liệu chung", len(set(G[item_a]) & set(G[item_b])))

        for it in (item_a, item_b):
            r = info.loc[it]
            st.caption(f"**{it}**: {int(r['recipes'])} công thức, bậc {int(r['degree'])}, "
                       f"thuộc nhóm {int(r['community'])}. {community_name(r['community'])}")
        if int(info.loc[item_a, "community"]) == int(info.loc[item_b, "community"]):
            st.caption("Hai nguyên liệu cùng một cộng đồng.")
        else:
            st.caption("Hai nguyên liệu thuộc hai cộng đồng khác nhau.")

        if res["path"]:
            st.markdown("**🧭 Đường đi mạnh nhất:** " + " → ".join(res["path"]))
            st.caption("Khoảng cách của mỗi cạnh là 1 / NPMI, nên đường ngắn nhất ưu tiên các cặp hay đi cùng nhau. "
                       "Nếu không có cạnh trực tiếp, hai nguyên liệu không đủ 3 công thức chung "
                       "hoặc NPMI không dương.")

        left, right = st.columns([2, 3])
        with left:
            st.markdown("**🤝 Nguyên liệu đi cùng cả hai**")
            if res["common"].empty:
                st.write("Không có nguyên liệu chung nào (theo bộ lọc hiện tại).")
            else:
                st.dataframe(res["common"], hide_index=True)
        with right:
            members = core.pair_members(G, item_a, item_b, res)
            st.plotly_chart(plot_subgraph(members, highlight={item_a, item_b}, path=res["path"]))
            st.caption("Đường cam là đường đi mạnh nhất. Vẽ hai nguyên liệu, các nút trên đường đi "
                       "và tối đa 6 nguyên liệu chung mạnh nhất.")

# ---------------------------------------------------------------- Xếp hạng
with tab_rank:
    measure = st.selectbox("Độ đo", list(core.MEASURES),
                           format_func=lambda k: core.MEASURES[k])
    n_top = st.slider("Số lượng", 5, 50, 20)
    hide = st.checkbox("Ẩn gia vị nền", value=False)

    if measure == "closeness":
        st.warning("Closeness không ổn định giữa các phiên bản mạng, chỉ dùng để tham khảo.")

    df_rank = core.top_by_measure(nodes, measure, n_top, hide)
    fig = go.Figure(go.Bar(x=df_rank["giá trị"], y=df_rank["nguyên liệu"],
                           orientation="h", marker_color=ORANGE))
    fig.update_layout(yaxis=dict(autorange="reversed"), font=CHART_FONT,
                      paper_bgcolor="white", plot_bgcolor="white",
                      height=max(350, 24 * len(df_rank)),
                      margin=dict(l=0, r=10, t=10, b=10))
    st.plotly_chart(fig)
    st.dataframe(df_rank, hide_index=True)

    st.subheader("📈 Bậc và betweenness")
    st.plotly_chart(plot_degree_betweenness())
    st.caption(
        "Mỗi chấm là một nguyên liệu, màu theo cộng đồng; ghi tên 12 nguyên liệu có betweenness cao nhất. "
        "Nguyên liệu có bậc tương đương nhưng nằm cao hơn là cầu nối nổi bật hơn mức bậc cho thấy. "
        "Bậc và betweenness có liên quan (hệ số Spearman khoảng 0,79) nhưng không trùng nhau."
    )

# ---------------------------------------------------------------- Cộng đồng
with tab_comm:
    sizes = nodes["community"].astype(int).value_counts()
    ids = sorted(sizes.index.tolist())
    if st.session_state.get("cid") not in ids:
        st.session_state["cid"] = ids[0]

    def pick(c):
        st.session_state["cid"] = c

    st.caption("Bấm “Xem nhóm” trên một thẻ để xem thành viên của cộng đồng đó.")
    per_row = 5
    for start in range(0, len(ids), per_row):
        cols = st.columns(per_row)
        for col, c in zip(cols, ids[start:start + per_row]):
            grp = nodes[nodes["community"].astype(int) == c].sort_values("strength", ascending=False)
            with col:
                with st.container(border=True):
                    color = PALETTE[c % len(PALETTE)]
                    st.markdown(
                        f'<div class="cname"><span class="cdot" style="background:{color}"></span>'
                        f'{c}. {community_name(c)}</div>'
                        f'<div class="cmeta">{int(sizes[c])} nguyên liệu</div>'
                        f'<div class="cmeta">{", ".join(grp["Id"].head(3))}</div>',
                        unsafe_allow_html=True,
                    )
                    st.button("Xem nhóm", key=f"pick_{c}", on_click=pick, args=(c,),
                              type="primary" if st.session_state["cid"] == c else "secondary",
                              use_container_width=True)

    cid = st.session_state["cid"]
    st.subheader(f"Cộng đồng {cid}: {community_name(cid)}")
    if cid in COMMUNITY_NOTES:
        st.warning(COMMUNITY_NOTES[cid])
    st.dataframe(core.community_members(nodes, cid), hide_index=True)
    st.caption(
        "Tên nhóm suy từ từ khóa nổi bật trong tên món của các công thức thuộc nhóm, không do thuật toán đặt. "
        "Tên theo phiên bản v5; nếu chạy lại phân tích và số thứ tự cộng đồng thay đổi, "
        "cần đặt lại tên trong sna_core.py."
    )

# ---------------------------------------------------------------- Gợi ý món
with tab_suggest:
    chosen = st.multiselect("🛒 Chọn nguyên liệu bạn đang có", names, default=[])
    if not chosen:
        st.info("Chọn một vài nguyên liệu để xem gợi ý nguyên liệu nên thêm và công thức gần nhất.")
    else:
        hide_s = st.checkbox("Bỏ gia vị nền khỏi gợi ý", value=True)
        col_add, col_rec = st.columns([2, 3])

        with col_add:
            st.subheader("🧄 Nguyên liệu nên thêm")
            sug = core.suggest(G, chosen, n=10, hide_staples=hide_s)
            if sug.empty:
                st.write("Không có gợi ý.")
            else:
                st.dataframe(sug, hide_index=True)
                st.caption(
                    "Điểm NPMI là tổng độ mạnh kết nối với các nguyên liệu đã chọn. "
                    "Điểm Adamic-Adar đo số láng giềng chung, nên dùng cùng điểm NPMI để đánh giá."
                )

        with col_rec:
            st.subheader("📖 Công thức gần nhất")
            if rec is None:
                st.info("Chưa có file công thức sạch nên không tìm được món. "
                        'Kiểm tra đường dẫn ở mục "Nguồn dữ liệu (nâng cao)" ở thanh bên.')
            else:
                matches = core.matching_recipes(rec, chosen, 10)
                if matches.empty:
                    st.write("Không có công thức nào khớp.")
                else:
                    st.dataframe(
                        matches,
                        hide_index=True,
                        column_config={
                            "link công thức": st.column_config.LinkColumn(
                                "link công thức", display_text="Mở công thức"
                            )
                        },
                    )
                    st.caption("Link dẫn tới công thức gốc trên Cookpad Việt Nam.")

st.markdown(
    '<div class="footer">Đồ án học tập môn Phân tích mạng xã hội. Dữ liệu từ Cookpad Việt Nam. '
    'Đây không phải ứng dụng chính thức của Cookpad.</div>',
    unsafe_allow_html=True,
)
