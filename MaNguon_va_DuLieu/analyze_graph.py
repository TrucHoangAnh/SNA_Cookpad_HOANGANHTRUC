#!/usr/bin/env python3
"""
analyze_graph.py - Tinh centrality, phat hien cong dong (Louvain) va thong ke toan mang.

Cai dat (1 lan):   pip install networkx
Chay:
    python analyze_graph.py --graph cookpad_data\\graph_v2 --out cookpad_data\\analysis_v2
So sanh do on dinh giua hai phien ban mang:
    python analyze_graph.py --graph cookpad_data\\graph_v2 --out cookpad_data\\analysis_v2 --compare cookpad_data\\graph_v2_cooc5

Dau vao : <graph>/nodes.csv, <graph>/edges.csv   (tu build_graph.py --write)
Dau ra  : <out>/
    centrality.csv        moi nguyen lieu: degree, strength, closeness, betweenness, eigenvector, pagerank, clustering, community
    communities.csv       moi cong dong: kich thuoc, cac nguyen lieu tieu bieu
    top_by_measure.csv    top N theo tung do do
    network_stats.json    thong ke toan mang (node, canh, mat do, duong kinh, modularity...)
    gephi_nodes.csv       bang node de nap vao Gephi (Id, Label + cac do do + community)
    stability.csv         (khi co --compare) muc do giong nhau cua hai phien ban

Trong so canh la NPMI (0..1, cang lon cang 'di voi nhau'). Khoang cach cho closeness/betweenness = 1 / trong so.
"""
import argparse
import csv
import json
import os
import statistics

import networkx as nx


def load_graph(folder):
    G = nx.Graph()
    with open(os.path.join(folder, "nodes.csv"), encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            G.add_node(r["Id"], recipes=int(r["recipes"]), is_staple=int(r.get("is_staple") or 0))
    with open(os.path.join(folder, "edges.csv"), encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            w = float(r["Weight"])
            if w <= 0:
                continue
            G.add_edge(r["Source"], r["Target"], weight=w, distance=1.0 / w, cooc=int(r["cooc"]))
    return G


def compute(G, seed=42):
    n = G.number_of_nodes()
    deg = dict(G.degree())
    strength = dict(G.degree(weight="weight"))
    clo = nx.closeness_centrality(G, distance="distance")
    bet = nx.betweenness_centrality(G, weight="distance", normalized=True)
    try:
        eig = nx.eigenvector_centrality(G, weight="weight", max_iter=2000, tol=1e-08)
    except (nx.PowerIterationFailedConvergence, nx.NetworkXException):
        eig = nx.eigenvector_centrality_numpy(G, weight="weight")
    pr = nx.pagerank(G, weight="weight")
    clu = nx.clustering(G, weight="weight")
    comms = nx.community.louvain_communities(G, weight="weight", seed=seed)
    comms = sorted(comms, key=len, reverse=True)
    cid = {node: i + 1 for i, c in enumerate(comms) for node in c}
    Q = nx.community.modularity(G, comms, weight="weight")
    return {"degree": deg, "strength": strength, "closeness": clo, "betweenness": bet,
            "eigenvector": eig, "pagerank": pr, "clustering": clu}, cid, comms, Q


def network_stats(G, Q, comms):
    comp = sorted(nx.connected_components(G), key=len, reverse=True)
    giant = G.subgraph(comp[0]).copy()
    degs = [d for _, d in G.degree()]
    st = {
        "nodes": G.number_of_nodes(), "edges": G.number_of_edges(),
        "density": round(nx.density(G), 5),
        "connected_components": len(comp), "giant_component_nodes": giant.number_of_nodes(),
        "avg_degree": round(sum(degs) / len(degs), 2), "max_degree": max(degs),
        "median_degree": statistics.median(degs),
        "avg_clustering": round(nx.average_clustering(G), 4),
        "transitivity": round(nx.transitivity(G), 4),
        "diameter_giant_hops": nx.diameter(giant),
        "avg_path_length_giant_hops": round(nx.average_shortest_path_length(giant), 3),
        "degree_assortativity": round(nx.degree_assortativity_coefficient(G), 4),
        "louvain_communities": len(comms), "louvain_modularity": round(Q, 4),
        "largest_community_sizes": [len(c) for c in comms[:8]],
    }
    return st


def spearman(a, b):
    keys = sorted(set(a) & set(b))
    def ranks(d):
        order = sorted(keys, key=lambda k: d[k])
        r, i = {}, 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and d[order[j + 1]] == d[order[i]]:
                j += 1
            for k in order[i:j + 1]:
                r[k] = (i + j) / 2 + 1
            i = j + 1
        return r
    ra, rb = ranks(a), ranks(b)
    n = len(keys)
    if n < 3:
        return float("nan")
    ma, mb = sum(ra.values()) / n, sum(rb.values()) / n
    num = sum((ra[k] - ma) * (rb[k] - mb) for k in keys)
    den = (sum((ra[k] - ma) ** 2 for k in keys) * sum((rb[k] - mb) ** 2 for k in keys)) ** 0.5
    return num / den if den else float("nan")


def topk(d, k):
    return [x for x, _ in sorted(d.items(), key=lambda kv: -kv[1])[:k]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graph", required=True, help="thu muc co nodes.csv, edges.csv")
    ap.add_argument("--out", required=True)
    ap.add_argument("--compare", help="thu muc do thi thu hai de so sanh do on dinh")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    G = load_graph(args.graph)
    print(f"Da nap do thi: {G.number_of_nodes()} node, {G.number_of_edges()} canh")
    print("Dang tinh centrality va cong dong (vai chuc giay)...")
    M, cid, comms, Q = compute(G, args.seed)
    st = network_stats(G, Q, comms)
    with open(os.path.join(args.out, "network_stats.json"), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)

    cols = ["degree", "strength", "closeness", "betweenness", "eigenvector", "pagerank", "clustering"]
    with open(os.path.join(args.out, "centrality.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ingredient", "recipes", "is_staple"] + cols + ["community"])
        for n in sorted(G.nodes, key=lambda x: -M["strength"][x]):
            w.writerow([n, G.nodes[n]["recipes"], G.nodes[n]["is_staple"]] +
                       [round(M[c][n], 6) for c in cols] + [cid[n]])
    with open(os.path.join(args.out, "gephi_nodes.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Id", "Label", "recipes", "is_staple"] + cols + ["community"])
        for n in G.nodes:
            w.writerow([n, n, G.nodes[n]["recipes"], G.nodes[n]["is_staple"]] +
                       [round(M[c][n], 6) for c in cols] + [cid[n]])
    with open(os.path.join(args.out, "top_by_measure.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["measure", "rank", "ingredient", "value"])
        for c in cols:
            for i, (n, v) in enumerate(sorted(M[c].items(), key=lambda kv: -kv[1])[:args.top], 1):
                w.writerow([c, i, n, round(v, 6)])
    with open(os.path.join(args.out, "communities.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["community", "size", "tong_so_cong_thuc_cac_node", "top_nguyen_lieu_theo_strength", "top_nguyen_lieu_theo_so_cong_thuc"])
        for i, c in enumerate(comms, 1):
            by_s = sorted(c, key=lambda n: -M["strength"][n])[:12]
            by_r = sorted(c, key=lambda n: -G.nodes[n]["recipes"])[:8]
            w.writerow([i, len(c), sum(G.nodes[n]["recipes"] for n in c), " | ".join(by_s), " | ".join(by_r)])

    print("\n===== THONG KE TOAN MANG =====")
    for k, v in st.items():
        print(f"  {k:30s} {v}")
    print("\n===== TOP 10 THEO TUNG DO DO =====")
    for c in ("degree", "strength", "closeness", "betweenness", "eigenvector", "pagerank"):
        print(f"  {c:12s}: " + ", ".join(topk(M[c], 10)))
    print("\n===== CONG DONG (Louvain), 8 cong dong lon nhat =====")
    for i, c in enumerate(comms[:8], 1):
        by_s = sorted(c, key=lambda n: -M["strength"][n])[:10]
        print(f"  #{i} ({len(c)} node): " + ", ".join(by_s))

    if args.compare:
        H = load_graph(args.compare)
        M2, cid2, comms2, Q2 = compute(H, args.seed)
        common = set(G.nodes) & set(H.nodes)
        print(f"\n===== DO ON DINH so voi {args.compare} =====")
        print(f"  Node chung: {len(common)} / {G.number_of_nodes()} va {H.number_of_nodes()}; modularity {Q:.3f} vs {Q2:.3f}")
        with open(os.path.join(args.out, "stability.csv"), "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["measure", "spearman_tren_node_chung", f"giao_top{args.top}", f"jaccard_top{args.top}"])
            for c in cols:
                a = {k: v for k, v in M[c].items() if k in common}
                b = {k: v for k, v in M2[c].items() if k in common}
                ta, tb = set(topk(a, args.top)), set(topk(b, args.top))
                rho = spearman(a, b)
                inter = len(ta & tb)
                jac = inter / len(ta | tb)
                w.writerow([c, round(rho, 4), inter, round(jac, 3)])
                print(f"  {c:12s} Spearman={rho:.3f}  top{args.top} giao={inter}/{args.top}  Jaccard={jac:.2f}")
    print(f"\nDa ghi ket qua vao {args.out}")


if __name__ == "__main__":
    main()
