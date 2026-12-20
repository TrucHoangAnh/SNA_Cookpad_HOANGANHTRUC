# -*- coding: utf-8 -*-
"""
Mang day du (bo sung): moi nguyen lieu khac nhau trong du lieu sach la mot nut, khong loc theo so cong thuc.
Canh: hai nguyen lieu cung xuat hien trong it nhat --min-cooc cong thuc (mac dinh 1) va NPMI > 0.
Mang nay chi dung de MO TA quy mo; phan cong dong, xep hang, on dinh van dung mang loi (652 nut).
Dau ra (thu muc --outdir): full_network_stats.json, degree_distribution.csv, gephi_nodes_full.csv,
gephi_edges_full.csv, degree_ccdf.png
"""
import argparse, collections, itertools, json, math, os
import numpy as np, pandas as pd, networkx as nx
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="cookpad_data/clean_v5/recipe_ingredients.csv")
    ap.add_argument("--core-stats", default="cookpad_data/analysis_v5/network_stats.json")
    ap.add_argument("--core-nodes", default="cookpad_data/analysis_v5/centrality.csv")
    ap.add_argument("--outdir", default="cookpad_data/full_network")
    ap.add_argument("--min-cooc", type=int, default=1)
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)

    d = pd.read_csv(a.input, encoding="utf-8-sig", dtype=str)[["recipe_id", "ingredient"]].drop_duplicates()
    rec = d.groupby("recipe_id")["ingredient"].agg(lambda s: sorted(set(s)))
    n_rec = len(rec)
    freq = d.groupby("ingredient")["recipe_id"].nunique()
    cooc = collections.Counter()
    for items in rec:
        for x, y in itertools.combinations(items, 2):
            cooc[(x, y)] += 1

    G = nx.Graph()
    G.add_nodes_from(freq.index)
    pairs_total = len(cooc)
    for (x, y), k in cooc.items():
        if k < a.min_cooc:
            continue
        pxy = k / n_rec
        npmi = math.log(pxy / ((freq[x] / n_rec) * (freq[y] / n_rec))) / (-math.log(pxy))
        if npmi > 0:
            G.add_edge(x, y, weight=npmi, cooc=k)

    n, m = G.number_of_nodes(), G.number_of_edges()
    comps = sorted(nx.connected_components(G), key=len, reverse=True)
    giant = G.subgraph(comps[0]).copy()
    deg = np.array([v for _, v in G.degree()])
    cooc_edges = np.array([d_["cooc"] for _, _, d_ in G.edges(data=True)])

    # duong di tren thanh phan lien thong lon nhat (chinh xac, BFS khong trong so)
    nodes_g = list(giant.nodes)
    A = nx.to_scipy_sparse_array(giant, nodelist=nodes_g, weight=None, format="csr")
    tot, cnt, diam = 0.0, 0, 0
    for s in range(0, len(nodes_g), 500):
        D = shortest_path(A, method="D", unweighted=True, indices=np.arange(s, min(s + 500, len(nodes_g))))
        D = D[np.isfinite(D)]
        tot += D.sum(); cnt += D.size; diam = max(diam, int(D.max()))
    avg_path = tot / (cnt - len(nodes_g))

    once = freq[freq == 1].index
    both_once = sum(1 for u, v in G.edges if freq[u] == 1 and freq[v] == 1)
    top = sorted(G.degree, key=lambda t: -t[1])[:10]

    core = json.load(open(a.core_stats, encoding="utf-8"))
    core_nodes = pd.read_csv(a.core_nodes, encoding="utf-8-sig")["ingredient"].tolist()
    core_in_full = G.subgraph(core_nodes)

    stats = {
        "recipes": n_rec,
        "nodes": n, "edges": m,
        "pairs_cooccurring": pairs_total,
        "pairs_dropped_npmi_nonpositive": pairs_total - m if a.min_cooc == 1 else None,
        "density": round(2 * m / (n * (n - 1)), 5),
        "connected_components": len(comps),
        "giant_component_nodes": len(comps[0]),
        "isolated_nodes": int(sum(1 for c in comps if len(c) == 1)),
        "avg_degree": round(float(deg.mean()), 2),
        "median_degree": float(np.median(deg)),
        "max_degree": int(deg.max()),
        "avg_clustering": round(nx.average_clustering(G), 4),
        "transitivity": round(nx.transitivity(G), 4),
        "degree_assortativity": round(nx.degree_assortativity_coefficient(G), 3),
        "diameter_giant_hops": diam,
        "avg_path_length_giant_hops": round(avg_path, 3),
        "nodes_in_one_recipe": int(len(once)),
        "nodes_in_one_recipe_share": round(len(once) / n, 4),
        "nodes_in_5plus_recipes": int((freq >= 5).sum()),
        "edges_cooc_1": int((cooc_edges == 1).sum()),
        "edges_cooc_1_share": round(float((cooc_edges == 1).mean()), 4),
        "edges_cooc_lt3_share": round(float((cooc_edges < 3).mean()), 4),
        "edges_cooc_ge3": int((cooc_edges >= 3).sum()),
        "edges_between_two_single_recipe_nodes": int(both_once),
        "top_degree": [[u, int(k)] for u, k in top],
        "core_nodes_in_full_network": len(core_nodes),
        "core_edges_in_full_network": core_in_full.number_of_edges(),
        "core": {k: core[k] for k in ("nodes", "edges", "density", "connected_components", "avg_degree",
                                      "median_degree", "max_degree", "avg_clustering", "diameter_giant_hops",
                                      "avg_path_length_giant_hops", "degree_assortativity")},
        "rule": f"nut: moi nguyen lieu khac nhau; canh: dong xuat hien >= {a.min_cooc} cong thuc va NPMI > 0",
    }
    json.dump(stats, open(os.path.join(a.outdir, "full_network_stats.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    # phan bo bac (mang day du va mang loi), dang CCDF: ti le nut co bac >= k
    core_deg = pd.read_csv(a.core_nodes, encoding="utf-8-sig")["degree"].to_numpy()
    ks = sorted(set(deg.tolist()) | set(core_deg.tolist()))
    ccdf = pd.DataFrame({"degree": ks,
                         "full_share_deg_ge_k": [round(float((deg >= k).mean()), 6) for k in ks],
                         "core_share_deg_ge_k": [round(float((core_deg >= k).mean()), 6) for k in ks]})
    ccdf.to_csv(os.path.join(a.outdir, "degree_distribution.csv"), index=False)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7, 4.2), dpi=150)
        ax.loglog(ccdf["degree"], ccdf["full_share_deg_ge_k"].replace(0, np.nan), ".", ms=4, color="#2072B7",
                  label=f"Mạng đầy đủ ({n:,} nút)".replace(",", "."))
        ax.loglog(ccdf["degree"], ccdf["core_share_deg_ge_k"].replace(0, np.nan), ".", ms=4, color="#E81F26",
                  label=f"Mạng lõi ({len(core_deg)} nút)")
        ax.set_xlabel("Bậc k (thang log)"); ax.set_ylabel("Tỉ lệ nút có bậc ≥ k (thang log)")
        ax.grid(True, which="both", color="#E3E8EE", lw=0.6); ax.legend(frameon=False)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        fig.tight_layout(); fig.savefig(os.path.join(a.outdir, "degree_ccdf.png")); plt.close(fig)
    except Exception as e:  # khong co matplotlib: bo qua hinh
        print("Khong ve duoc hinh:", e)

    # Gephi
    pd.DataFrame({"Id": list(G.nodes), "Label": list(G.nodes), "recipes": [int(freq[v]) for v in G.nodes],
                  "degree": [G.degree(v) for v in G.nodes]}).to_csv(
        os.path.join(a.outdir, "gephi_nodes_full.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame([{"Source": u, "Target": v, "Weight": round(dd["weight"], 5), "cooc": dd["cooc"], "Type": "Undirected"}
                  for u, v, dd in G.edges(data=True)]).to_csv(
        os.path.join(a.outdir, "gephi_edges_full.csv"), index=False, encoding="utf-8-sig")
    print(json.dumps(stats, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
