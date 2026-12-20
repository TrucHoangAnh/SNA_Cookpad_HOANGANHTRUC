#!/usr/bin/env python3
"""
build_graph.py - Dung mang dong xuat hien nguyen lieu tu recipe_ingredients.csv.

Chay:
    python build_graph.py                      (xem thong ke cac nguong, chua ghi gi)
    python build_graph.py --min-recipes 5 --min-cooc 3 --write

Dau vao : cookpad_data/clean/recipe_ingredients.csv (ket qua cua clean_ingredients.py)
Dau ra  : cookpad_data/graph/  (khi co --write)
    nodes.csv   Id, Label, recipes, is_staple     (nap thang vao Gephi)
    edges.csv   Source, Target, Weight(=NPMI), cooc, npmi, jaccard
    graph.graphml  (neu may co networkx)
    alias_candidates.csv  cac cap nguyen lieu nghi la cung mot thu (de ban duyet tay)

Trong so canh:
    cooc = so cong thuc chua ca hai nguyen lieu
    NPMI = log(p_xy / (p_x * p_y)) / -log(p_xy)   (tu -1 den 1; da giam anh huong cua nguyen lieu qua pho bien)
Chi giu canh co cooc >= --min-cooc va NPMI > --min-npmi.
"""
import argparse
import csv
import itertools
import math
import os
import unicodedata
from collections import Counter, defaultdict


def strip_diacritics(s):
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D")


def load(path, drop_staple, drop_generic):
    recipes = defaultdict(set)
    staple = {}
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            ing = row["ingredient"]
            st = row.get("is_staple") == "1"
            ge = row.get("is_generic") == "1"
            if (drop_staple and st) or (drop_generic and ge):
                continue
            recipes[row["recipe_id"]].add(ing)
            staple[ing] = st
    return recipes, staple


def build(recipes, min_recipes, min_cooc, min_npmi):
    n = len(recipes)
    freq = Counter(i for r in recipes.values() for i in r)
    keep = {i for i, c in freq.items() if c >= min_recipes}
    cooc = Counter()
    for r in recipes.values():
        items = sorted(i for i in r if i in keep)
        for a, b in itertools.combinations(items, 2):
            cooc[(a, b)] += 1
    edges = []
    for (a, b), c in cooc.items():
        if c < min_cooc:
            continue
        pxy, px, py = c / n, freq[a] / n, freq[b] / n
        npmi = math.log(pxy / (px * py)) / -math.log(pxy) if pxy < 1 else 0.0
        if npmi <= min_npmi:
            continue
        jac = c / (freq[a] + freq[b] - c)
        edges.append((a, b, c, npmi, jac))
    used = {x for e in edges for x in e[:2]}
    return freq, keep, edges, used


def components(nodes, edges):
    adj = defaultdict(set)
    for a, b, *_ in edges:
        adj[a].add(b)
        adj[b].add(a)
    seen, sizes = set(), []
    for s in nodes:
        if s in seen:
            continue
        stack, size = [s], 0
        seen.add(s)
        while stack:
            u = stack.pop()
            size += 1
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        sizes.append(size)
    return sorted(sizes, reverse=True)


def alias_candidates(freq, min_count=5):
    names = [n for n, c in freq.items() if c >= min_count]
    by_key = defaultdict(list)
    for n in names:
        by_key[strip_diacritics(n)].append(n)
    out = []
    for k, group in by_key.items():
        if len(group) > 1:
            for a, b in itertools.combinations(group, 2):
                out.append((a, b, freq[a], freq[b], "giong khi bo dau"))
    tok = {n: n.split() for n in names}
    for a in names:
        ta = tok[a]
        for b in names:
            if a == b:
                continue
            tb = tok[b]
            if 0 < len(tb) - len(ta) <= 2 and (tb[:len(ta)] == ta or tb[-len(ta):] == ta):
                out.append((a, b, freq[a], freq[b], "B = A + them tu"))
    out.sort(key=lambda r: -min(r[2], r[3]))
    return out[:400]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=os.path.join("cookpad_data", "clean", "recipe_ingredients.csv"))
    ap.add_argument("--out", default=os.path.join("cookpad_data", "graph"))
    ap.add_argument("--min-recipes", type=int, default=5, help="nguyen lieu phai xuat hien trong it nhat N cong thuc")
    ap.add_argument("--min-cooc", type=int, default=3, help="canh phai co it nhat N cong thuc chua ca hai")
    ap.add_argument("--min-npmi", type=float, default=0.0)
    ap.add_argument("--drop-staples", action="store_true", help="bo gia vi nen (muoi, duong, dau an...)")
    ap.add_argument("--keep-generic", action="store_true", help="giu cac ten chung chung (gia vi, rau cu...)")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    recipes, staple = load(args.input, args.drop_staples, not args.keep_generic)
    freq_all = Counter(i for r in recipes.values() for i in r)
    print(f"Cong thuc: {len(recipes)} | nguyen lieu khac nhau (truoc loc): {len(freq_all)}")

    print("\n== THONG KE THEO NGUONG (min-cooc =", args.min_cooc, ", NPMI >", args.min_npmi, ") ==")
    print(f"{'min-recipes':>11} {'node co>=1 canh':>16} {'canh':>9} {'mat do':>8} {'TP lien thong lon nhat':>24}")
    for mr in (3, 5, 8, 10, 15, 20, 30):
        _, keep, edges, used = build(recipes, mr, args.min_cooc, args.min_npmi)
        n = len(used)
        dens = 2 * len(edges) / (n * (n - 1)) if n > 1 else 0
        comp = components(used, edges)
        print(f"{mr:>11} {n:>16} {len(edges):>9} {dens:>8.4f} {(comp[0] if comp else 0):>24}")

    freq, keep, edges, used = build(recipes, args.min_recipes, args.min_cooc, args.min_npmi)
    print(f"\nDang chon: min-recipes={args.min_recipes} -> {len(used)} node, {len(edges)} canh")
    print("\nTop 12 canh theo NPMI (cap nguyen lieu 'di voi nhau' bat thuong):")
    for a, b, c, npmi, jac in sorted(edges, key=lambda e: -e[3])[:12]:
        print(f"  {a} -- {b}   cooc={c}  npmi={npmi:.2f}")
    print("\nTop 12 canh theo so lan dong xuat hien tho:")
    for a, b, c, npmi, jac in sorted(edges, key=lambda e: -e[2])[:12]:
        print(f"  {a} -- {b}   cooc={c}  npmi={npmi:.2f}")

    if not args.write:
        print("\n(Chua ghi file. Them --write de xuat nodes.csv, edges.csv, graph.graphml.)")
        return

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "nodes.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Id", "Label", "recipes", "is_staple"])
        for n in sorted(used):
            w.writerow([n, n, freq[n], int(staple.get(n, False))])
    with open(os.path.join(args.out, "edges.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Source", "Target", "Weight", "cooc", "npmi", "jaccard"])
        for a, b, c, npmi, jac in edges:
            w.writerow([a, b, round(npmi, 4), c, round(npmi, 4), round(jac, 4)])
    with open(os.path.join(args.out, "alias_candidates.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["A", "B", "so_cong_thuc_A", "so_cong_thuc_B", "ly_do"])
        w.writerows(alias_candidates(freq_all))
    try:
        import networkx as nx
        G = nx.Graph()
        for n in used:
            G.add_node(n, recipes=freq[n], is_staple=int(staple.get(n, False)))
        for a, b, c, npmi, jac in edges:
            G.add_edge(a, b, weight=float(npmi), cooc=int(c), jaccard=float(jac))
        nx.write_graphml(G, os.path.join(args.out, "graph.graphml"))
        print("Da ghi graph.graphml")
    except ImportError:
        print("(Chua cai networkx nen bo qua graph.graphml: pip install networkx)")
    print(f"Da ghi file vao {args.out}")


if __name__ == "__main__":
    main()
