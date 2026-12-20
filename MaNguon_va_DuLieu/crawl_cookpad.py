#!/usr/bin/env python3
"""
crawl_cookpad.py - Crawl lon cong thuc Cookpad Viet Nam (chay tiep duoc neu bi ngat).

PHAI de chung thu muc voi crawl_test.py (file nay dung lai bo doc du lieu cua no).

Cac buoc (chay theo thu tu):
  1) Kiem tra nhanh (khong luu gi):   python crawl_cookpad.py --phase probe
  2) Tim URL cong thuc theo tu khoa:  python crawl_cookpad.py --phase discover --target 3000
  3) Tai tung cong thuc:              python crawl_cookpad.py --phase fetch    --target 3000
  Hoac chay 2)+3) lien tiep:          python crawl_cookpad.py --phase all      --target 3000

Dung bat cu luc nao bang Ctrl+C; chay lai cung lenh se TIEP TUC tu cho dang do.

File tao ra (trong thu muc --out, mac dinh cookpad_data):
  urls.txt            danh sach URL cong thuc da tim thay
  search_state.json   tu khoa nao da tim xong / dang o trang may
  recipes.jsonl       du lieu cong thuc (moi dong mot cong thuc)
  failed.txt          URL tai loi (khong thu lai)
"""
import argparse
import json
import math
import os
import random
import re
import sys
import unicodedata
from urllib.parse import quote, urljoin

from bs4 import BeautifulSoup

import crawl_test as ct

RECIPE_RX = re.compile(r"/vn/cong-thuc/(\d+)")

# Tu khoa tim kiem: nguyen lieu, loai mon, cach che bien. Co the them/bot tuy y.
KEYWORDS = """
thịt gà|thịt bò|thịt heo|thịt ba chỉ|sườn|sườn non|chân giò|thịt bằm|thịt kho|thịt luộc|thịt nướng
cá|cá kho|cá chiên|cá hấp|cá basa|cá thu|cá hồi|cá lóc|cá diêu hồng|cá trắm|cá ngừ|cá rô
tôm|tôm rang|tôm chiên|cua|ghẹ|mực|mực xào|nghêu|sò|ốc|hàu|lươn|ếch|vịt|ngan|chim cút|trứng
trứng chiên|trứng cuộn|trứng hấp|đậu hũ|đậu phụ|nấm|nấm rơm|nấm hương|rau muống|rau cải|cải thảo|bí đao|bí đỏ|mướp|su su|khoai tây|khoai lang|cà rốt|cà chua|cà tím|đậu bắp|bắp cải|giá đỗ|rau má|măng|dưa leo|khổ qua|mồng tơi|rau dền|bông cải
canh|canh chua|canh khổ qua|canh bí|canh rau|súp|cháo|cháo gà|cháo thịt|lẩu|lẩu thái|cơm|cơm chiên|cơm rang|cơm gà|cơm tấm|xôi|bún|bún bò|bún riêu|bún chả|bún thịt nướng|phở|phở bò|mì|mì xào|mì quảng|hủ tiếu|miến|miến gà|bánh canh|bánh mì|bánh xèo|bánh cuốn|bánh bao|bánh bột lọc|bánh flan|bánh bông lan|bánh quy|bánh kem
nem|chả giò|chả|giò|gỏi|salad|nộm|dưa chua|dưa muối|kim chi|xào|chiên|rang|kho|hấp|nướng|luộc|om|hầm|ninh|chưng|cuốn|trộn|ngâm
món chay|món ăn vặt|món nhậu|món ăn sáng|món ăn dặm|món ăn cho bé|món tráng miệng|chè|chè đậu|sinh tố|nước ép|trà|sữa chua|kem|thạch|rau câu|mứt|nước chấm|nước mắm|sốt|tương|muối ớt|pate
món huế|món miền tây|món bắc|món nam|món miền trung|món hàn|món nhật|món thái|món âu|món tàu|sushi|pizza|mì ý|hamburger|gà rán|gà nướng|gà kho|gà xào|gà luộc|bò xào|bò kho|bò nướng|bò hầm|heo quay|giò lụa|lòng|dạ dày|tim|gan|óc
""".replace("\n", "|").split("|")
KEYWORDS = [unicodedata.normalize("NFC", k.strip()) for k in KEYWORDS if k.strip()]
KEYWORDS = list(dict.fromkeys(KEYWORDS))


# ---------- tien ich ----------
def search_url(base, keyword, page, form="NFC"):
    kw = unicodedata.normalize(form, keyword)
    return f"{base}/vn/tim-kiem/{quote(kw)}?page={page}"


def extract_recipe_urls(html, page_url, base):
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for a in soup.find_all("a", href=True):
        m = RECIPE_RX.search(a["href"])
        if m:
            out.append(f"{base}/vn/cong-thuc/{m.group(1)}")
    return list(dict.fromkeys(out))


def read_lines(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [l.strip() for l in f if l.strip()]


def append_line(path, line):
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def read_urls(path):
    """urls.txt: moi dong 'url' hoac 'url<TAB>tu_khoa'. Tra ve list (url, tu_khoa)."""
    out = []
    for line in read_lines(path):
        parts = line.split("\t")
        out.append((parts[0], parts[1] if len(parts) > 1 else "(cu)"))
    return out


def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            pass
    return default


def save_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def recipe_id(url):
    m = RECIPE_RX.search(url)
    return m.group(1) if m else url


# ---------- giai doan 0: probe ----------
def phase_probe(base, delay, rp):
    print("== KIEM TRA NHANH (khong luu du lieu) ==")
    kw = "thịt gà"
    for form in ("NFC", "NFD"):
        for page in (1, 2):
            url = search_url(base, kw, page, form)
            ok = rp.can_fetch(ct.USER_AGENT, url)
            print(f"\n[{form}, trang {page}] {url}")
            print(f"  robots.txt cho phep: {ok}")
            if not ok:
                continue
            r = ct.get(url, delay)
            ct.polite_sleep(delay)
            if r is None:
                print("  -> khong ket noi duoc")
                continue
            links = extract_recipe_urls(r.text, url, base) if r.status_code == 200 else []
            print(f"  -> HTTP {r.status_code}, tim thay {len(links)} link cong thuc")
            for l in links[:3]:
                print("     ", l)
    print("\nMa trang thai:", dict(ct.status_counter))
    print("Neu moi dong 'tim thay' la 0: trang tai bang JavaScript hoac bi chan -> gui ket qua nay cho Claude.")


# ---------- giai doan 1: discover ----------
def phase_discover(base, delay, rp, out, target, max_pages, keywords, per_keyword=0):
    urls_path = os.path.join(out, "urls.txt")
    state_path = os.path.join(out, "search_state.json")
    urls = [u for u, _ in read_urls(urls_path)]
    seen = {recipe_id(u) for u in urls}
    state = load_json(state_path, {})
    want = int(target * 1.25)  # du phong ~25% trang loi/trung
    order = list(keywords)
    random.Random(7).shuffle(order)  # xao tron: khong de nhom thit chiem het "ngan sach" URL
    # Di qua TAT CA tu khoa, moi tu khoa lay toi da `cap` URL moi (khong dung som khi tong da du)
    cap = per_keyword or max(15, math.ceil(want / max(1, len(order))))
    print(f"[discover] da co {len(urls)} URL; di qua {len(order)} tu khoa, toi da {cap} URL moi / tu khoa")

    for kw in order:
        st = state.get(kw, {"page": 0, "done": False})
        if st["done"]:
            continue
        empty_streak = 0
        new_kw = 0
        page = st["page"] + 1
        while page <= max_pages and new_kw < cap:
            url = search_url(base, kw, page)
            if not rp.can_fetch(ct.USER_AGENT, url):
                print(f"[discover] robots.txt khong cho phep tim kiem: {url}")
                print("Dung lai de ton trong robots.txt.")
                save_json(state_path, state)
                return
            r = ct.get(url, delay)
            ct.polite_sleep(delay)
            if r is None or r.status_code != 200:
                code = r.status_code if r is not None else "loi mang"
                print(f"[discover] '{kw}' trang {page}: {code} -> bo qua tu khoa nay")
                if r is not None and r.status_code in (403, 429):
                    print("Co dau hieu bi chan. Hay doi 30-60 phut roi chay lai (se tiep tuc).")
                    save_json(state_path, state)
                    return
                break
            links = extract_recipe_urls(r.text, url, base)
            new = [l for l in links if recipe_id(l) not in seen]
            for l in new:
                seen.add(recipe_id(l))
                urls.append(l)
                append_line(urls_path, f"{l}\t{kw}")
            new_kw += len(new)
            state[kw] = {"page": page, "done": False}
            save_json(state_path, state)
            print(f"[discover] '{kw}' trang {page}: {len(links)} link, moi {len(new)} | tong {len(urls)}")
            if not links:
                break
            empty_streak = empty_streak + 1 if not new else 0
            if empty_streak >= 2:
                break
            page += 1
        state[kw] = {"page": state.get(kw, st)["page"], "done": True}
        save_json(state_path, state)
    n_done = sum(1 for k in order if state.get(k, {}).get("done"))
    print(f"[discover] xong: {len(urls)} URL trong {urls_path}; da dung {n_done}/{len(order)} tu khoa")


# ---------- giai doan 2: fetch ----------
def phase_fetch(base, delay, rp, out, target):
    tagged = read_urls(os.path.join(out, "urls.txt"))
    kw_of = {recipe_id(u): kw for u, kw in tagged}
    urls = [u for u, _ in tagged]
    rec_path = os.path.join(out, "recipes.jsonl")
    fail_path = os.path.join(out, "failed.txt")
    done = set()
    for line in read_lines(rec_path):
        try:
            done.add(recipe_id(json.loads(line)["url"]))
        except (json.JSONDecodeError, KeyError):
            pass
    failed = {recipe_id(u) for u in read_lines(fail_path)}
    todo = [u for u in urls if recipe_id(u) not in done and recipe_id(u) not in failed]
    # lay luan phien giua cac tu khoa de du lieu can bang (khong bi lech ve nhom thit)
    groups = {}
    for u in todo:
        groups.setdefault(kw_of.get(recipe_id(u), "(cu)"), []).append(u)
    rnd = random.Random(42)
    for g in groups.values():
        rnd.shuffle(g)
    # moi nhom (ke ca nhom "(cu)" gom URL cu chua gan tu khoa) chi duoc chiem toi da `quota`
    quota = math.ceil(1.5 * target / max(1, len(groups)))
    taken = {k: 0 for k in groups}
    todo = []
    progress = True
    while progress:
        progress = False
        for k, g in groups.items():
            if g and taken[k] < quota:
                todo.append(g.pop())
                taken[k] += 1
                progress = True
    print(f"[fetch] {len(groups)} nhom tu khoa, moi nhom toi da {quota} cong thuc")
    if len(done) + len(todo) < target:
        print(f"[fetch] CANH BAO: chi du URL de dat {len(done) + len(todo)} < {target} cong thuc "
              f"(chay lai --phase discover voi --target lon hon, hoac chap nhan it hon).")
    print(f"[fetch] da co {len(done)} cong thuc, con {len(todo)} URL chua tai, muc tieu {target}")

    blocked = 0
    n_new = 0
    for u in todo:
        if len(done) >= target:
            break
        if not rp.can_fetch(ct.USER_AGENT, u):
            continue
        r = ct.get(u, delay)
        ct.polite_sleep(delay)
        if r is None or r.status_code != 200:
            code = r.status_code if r is not None else None
            if code in (403, 429):
                blocked += 1
                if blocked >= 5:
                    print("[fetch] Bi chan lien tuc. Doi 30-60 phut roi chay lai (se tiep tuc).")
                    break
            else:
                append_line(fail_path, u)
            continue
        blocked = 0
        rec = ct.parse_recipe(r.text, u)
        rec["search_keyword"] = kw_of.get(recipe_id(u), "")
        if not rec.get("ingredients"):
            append_line(fail_path, u)
            continue
        append_line(rec_path, json.dumps(rec, ensure_ascii=False))
        done.add(recipe_id(u))
        n_new += 1
        if n_new % 25 == 0:
            print(f"[fetch] {len(done)}/{target} cong thuc")
    summarize(rec_path)


def summarize(rec_path):
    n = lines = 0
    for line in read_lines(rec_path):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        n += 1
        lines += len(rec.get("ingredients", []))
    print("\n================ TONG KET ================")
    print(f"So cong thuc            : {n}")
    print(f"So dong nguyen lieu tho : {lines}")
    print(f"File                    : {rec_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["probe", "discover", "fetch", "all"], required=True)
    ap.add_argument("--target", type=int, default=3000, help="so cong thuc muon co")
    ap.add_argument("--delay", type=float, default=2.0)
    ap.add_argument("--max-pages", type=int, default=30, help="so trang toi da moi tu khoa")
    ap.add_argument("--out", default="cookpad_data")
    ap.add_argument("--base", default="https://cookpad.com")
    ap.add_argument("--max-keywords", type=int, default=0, help="chi dung N tu khoa dau (de thu)")
    ap.add_argument("--per-keyword", type=int, default=0,
                    help="so URL moi toi da cho moi tu khoa (0 = tu tinh de chia deu)")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    domain = args.base.split("://", 1)[1]
    rp, _ = ct.load_robots(domain) if args.base.startswith("https") else (None, None)
    if rp is None:  # ban thu nghiem http
        import urllib.robotparser as rbp
        rp = rbp.RobotFileParser()
        rp.parse([])

    kws = KEYWORDS[: args.max_keywords] if args.max_keywords else KEYWORDS
    try:
        if args.phase == "probe":
            phase_probe(args.base, args.delay, rp)
        if args.phase in ("discover", "all"):
            phase_discover(args.base, args.delay, rp, args.out, args.target, args.max_pages, kws,
                           args.per_keyword)
        if args.phase in ("fetch", "all"):
            phase_fetch(args.base, args.delay, rp, args.out, args.target)
    except KeyboardInterrupt:
        print("\nDa dung theo yeu cau. Chay lai cung lenh de tiep tuc.")
        sys.exit(0)


if __name__ == "__main__":
    main()
