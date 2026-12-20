#!/usr/bin/env python3
"""
clean_ingredients.py - Lam sach & chuan hoa nguyen lieu tu recipes.jsonl (ket qua crawl).

Chay:
    python clean_ingredients.py
    (mac dinh doc cookpad_data/recipes.jsonl, ghi vao cookpad_data/clean/)

Hoac chi dinh:
    python clean_ingredients.py --input cookpad_data/recipes.jsonl --out cookpad_data/clean

Cac buoc (moi buoc duoc dem so luong de ve bieu do pheu trong bao cao):
    1. Bo tieu de muc ("Nguyen lieu lam sot:", "Uop ga:")
    2. Chuan hoa van ban (Unicode NFC, chu thuong, bo noi dung trong ngoac, bo ky tu Nhat/Trung)
    3. Tach so luong - don vi - ten nguyen lieu
    4. Tach dong chua nhieu nguyen lieu ("hanh la, toi bam")
    5. Bo tu mo ta che bien ("bam nho", "tuy y", "nguyen con")
    6. Gop bien the (alias) - doc them file aliases.csv neu co (cot: bien_the,chuan)
    7. Loai nguyen lieu trung trong cung mot cong thuc
    8. Loai cong thuc con qua it nguyen lieu (< --min-ingredients)

Dau ra (thu muc --out):
    recipe_ingredients.csv  moi dong = (cong thuc, nguyen lieu da chuan hoa) -> dung dung do thi
    ingredient_counts.csv   nguyen lieu nao xuat hien trong bao nhieu cong thuc (de duyet alias)
    unknown_units.csv       tu dung ngay sau so luong ma chua nhan ra la don vi (de bo sung)
    cleaning_log.json       so lieu truoc/sau tung buoc
"""
import argparse
import csv
import json
import os
import re
import unicodedata
from collections import Counter

# ---------------- tu dien ----------------
UNITS = {
    # khoi luong / the tich
    "g": "g", "gr": "g", "gam": "g", "gram": "g", "kg": "kg", "kí": "kg", "ký": "kg",
    "kilogram": "kg", "ml": "ml", "l": "l", "lít": "l", "lit": "l",
    # thia / muong
    "mcf": "muỗng cà phê", "tsp": "muỗng cà phê", "muỗng cà phê": "muỗng cà phê",
    "thìa cà phê": "muỗng cà phê", "muỗng café": "muỗng cà phê", "thìa café": "muỗng cà phê",
    "mc": "muỗng canh", "tbsp": "muỗng canh", "muỗng canh": "muỗng canh", "thìa canh": "muỗng canh",
    "muỗng": "muỗng", "thìa": "muỗng", "cup": "cup",
    # dung cu do
    "chén": "chén", "bát": "bát", "tô": "tô", "lon": "lon", "hũ": "hũ", "hộp": "hộp",
    "gói": "gói", "chai": "chai", "lọ": "lọ", "túi": "túi", "bịch": "bịch", "nắp": "nắp",
    # dem
    "quả": "quả", "trái": "quả", "củ": "củ", "con": "con", "miếng": "miếng", "cái": "cái",
    "chiếc": "cái", "nhánh": "nhánh", "cây": "cây", "múi": "múi", "tép": "tép", "lát": "lát",
    "khúc": "khúc", "tờ": "tờ", "phần": "phần", "nắm": "nắm", "nhúm": "nhúm", "bó": "bó",
    "vắt": "vắt", "bông": "bông", "đoạn": "đoạn", "thanh": "thanh", "viên": "viên",
    "cọng": "cọng", "sợi": "sợi", "ổ": "ổ",
    # bo sung tu thong ke unknown_units (don vi that su, truoc day bi dinh vao ten nguyen lieu)
    "ít": "ít", "chút": "chút", "xíu": "xíu", "mớ": "mớ", "lạng": "lạng", "bìa": "bìa",
    "mẩu": "mẩu", "khoanh": "khoanh", "hủ": "hũ", "ống": "ống", "cốc": "cốc", "lọn": "lọn",
    "xấp": "xấp", "giọt": "giọt", "khứa": "khứa", "rổ": "rổ",
    "lb": "lb", "lbs": "lb", "tcf": "muỗng cà phê", "cf": "muỗng cà phê",
    "cafe": "muỗng cà phê", "cà phê": "muỗng cà phê", "caphe": "muỗng cà phê",
    "lá": None,  # 'lá' luon la mot phan cua ten (lá chúc, lá chanh)
}
UNITS = {k: v for k, v in UNITS.items() if v}
# 'củ'/'bông' la don vi, nhung cung la phan cua ten: củ cải, củ dền, bông cải ...
UNIT_GUARD = {"củ": {"cải", "dền", "năng", "sen", "mài", "đậu"}, "bông": {"cải"}}

LEADING_WORDS = ["một ít", "một chút", "một xíu", "một", "ít", "chút", "xíu", "vài", "nguyên", "khoảng", "tầm"]
LEADING_MODIFIERS = {"nhỏ", "vừa", "lớn", "to", "cỡ"}
PHRASES = [
    "làm sạch sẵn", "sẵn", "nguyên con", "theo khẩu vị", "nêm nếm", "nêm cuối", "tùy ý", "tùy thích", "tùy",
    "trang trí", "để nguyên", "gia giảm", "không xương", "còn da", "lọc xương",
    "chặt miếng", "cắt khúc", "cắt miếng", "thái lát", "thái miếng", "thái nhỏ", "băm nhỏ",
    "xắt nhỏ", "đập dập", "xay nhuyễn", "làm sạch", "rửa sạch", "sơ chế", "ướp",
]
PREP_TRAILING = {"băm", "bằm", "nhỏ", "thái", "xắt", "cắt", "đập", "dập", "giã", "xay",
                 "nhuyễn", "sơ", "to", "vừa", "lớn", "rửa", "sạch", "lát", "khúc", "miếng",
                 "cỡ", "chặt"}

# alias khoi dau (co the them bang file aliases.csv)
ALIASES = {
    "thịt lợn": "thịt heo", "hành xanh": "hành lá", "hành hoa": "hành lá",
    "mì chính": "bột ngọt", "ngò rí": "ngò", "rau ngò": "ngò", "xì dầu": "nước tương",
    "nước lọc": "nước", "nước sạch": "nước", "muối hột": "muối", "muối hạt": "muối",
    "muối tinh": "muối", "hạt tiêu": "tiêu", "tiêu xay": "tiêu",
}
# gia vi nen -> chi gan co (is_staple), KHONG xoa, de sau nay so sanh do thi co/khong co
STAPLES = {"muối", "đường", "nước", "dầu ăn", "bột ngọt", "hạt nêm", "tiêu"}
# ten qua chung chung, khong phai nguyen lieu cu the -> chi gan co is_generic
GENERIC = {"rau củ", "rau", "gia vị", "thịt", "hải sản", "rau sống", "nước chấm", "sốt", "topping"}

QTY_RX = re.compile(
    r"^\s*(?P<q>\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?(?:\s*[-–—~]\s*\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?)?)\s*")


# ---------------- ham xu ly ----------------
def recipe_id(url):
    m = re.search(r"/(\d+)\s*$", url or "")
    return m.group(1) if m else url


def strip_cjk(s):
    return "".join(ch for ch in s if not (
        "぀" <= ch <= "ヿ" or "一" <= ch <= "鿿" or "＀" <= ch <= "￯"
        or "가" <= ch <= "힯"))


def normalize_text(s):
    s = unicodedata.normalize("NFC", s).lower()
    s = s.replace("tuỳ", "tùy").replace(" ", " ")
    s = strip_cjk(s)
    prev = None
    while prev != s:                       # bo noi dung trong ngoac (long nhau)
        prev = s
        s = re.sub(r"\([^()]*\)", " ", s)
        s = re.sub(r"\[[^\[\]]*\]", " ", s)
    s = s.split("(")[0].replace(")", " ")  # ngoac mo khong dong
    s = re.sub(r"\s+", " ", s).strip(" .,;:-–")
    return s


def parse_qty(q):
    try:
        nums = []
        for part in re.split(r"[-–—~]", q):
            part = part.strip().replace(",", ".")
            if "/" in part:
                a, b = part.split("/")
                nums.append(float(a) / float(b))
            else:
                nums.append(float(part))
        return sum(nums) / len(nums)
    except (ValueError, ZeroDivisionError):
        return None


def clean_name(name):
    for p in PHRASES:
        name = re.sub(rf"\b{re.escape(p)}\b", " ", name)
    toks = name.split()
    while toks and toks[0] in LEADING_MODIFIERS:
        toks = toks[1:]
    while len(toks) > 1 and toks[-1] in PREP_TRAILING:
        if toks[0] == "thịt" and toks[-1] in {"băm", "bằm", "xay"}:
            break
        toks = toks[:-1]
    out = []
    for t in toks:                          # 'lá lá chúc' -> 'lá chúc'
        if not out or out[-1] != t:
            out.append(t)
    name = " ".join(out).strip(" .,;:-–+")
    return ALIASES.get(name, name)


def parse_line(raw, aliases_extra):
    """Tra ve (is_header, [ (qty_value, unit, name), ... ], unit_token_chua_biet)."""
    original = unicodedata.normalize("NFC", raw).strip()
    s = normalize_text(original)
    if not s:
        return False, [], None
    if original.rstrip().endswith(":") or s.endswith(":") or (
            s.startswith("nguyên liệu") and not re.search(r"\d", s)):
        return True, [], None
    s = s.rstrip(":")
    # "gia vị: muối" -> "muối" (nhan nhom dung truoc dau hai cham, ngan <= 4 tu)
    if ":" in s:
        head, tail = s.split(":", 1)
        if tail.strip() and len(head.split()) <= 4 and not re.search(r"\d", head):
            s = tail.strip()

    qty = None
    m = QTY_RX.match(s)
    had_leading = False
    if not m:                                  # "Nguyên 1 củ gừng", "một ít tiêu"
        for w in LEADING_WORDS:
            if s.startswith(w + " "):
                s = s[len(w) + 1:]
                had_leading = True
                break
        m = QTY_RX.match(s)
    if m:
        qty = parse_qty(m.group("q"))
        s = s[m.end():]
    toks = s.split()
    if toks and toks[0] == "nguyên" and m:
        toks = toks[1:]

    unit = None
    unknown = None
    guarded = False
    if m or had_leading:
        for n in (3, 2, 1):
            cand = " ".join(toks[:n]).rstrip(".,;")   # 'tsp.' / 'cf.' -> 'tsp' / 'cf'
            if len(toks) >= n and cand in UNITS:
                nxt = toks[n] if len(toks) > n else ""
                if nxt in UNIT_GUARD.get(cand, set()):
                    guarded = True             # 'củ cải', 'bông cải': khong phai don vi
                    break
                unit = UNITS[cand]
                toks = toks[n:]
                break
        # "1 muỗng cf hạt nêm", "2 thìa cafe tiêu": 'cf'/'cafe' la phan sau cua don vi 'muỗng cà phê'
        if unit == "muỗng" and toks and toks[0].rstrip(".,;") in {"cf", "cafe", "caphe", "cphe", "tcf"}:
            unit = "muỗng cà phê"
            toks = toks[1:]
        if unit is None and m and toks and not guarded:
            unknown = toks[0]
    rest = " ".join(toks)

    parts = [p for p in re.split(r"\s*[,;+]\s*|\s+và\s+|\s+với\s+", rest) if p.strip()]
    items = []
    for i, p in enumerate(parts):
        if i > 0 and re.search(r"\d", p):      # manh sau dau phay co chu so = ghi chu, khong phai nguyen lieu
            continue
        p = re.split(r"\s+hoặc\s+", p)[0]      # "A hoặc B": giu A (A va B khong dung cung luc)
        name = clean_name(p)
        name = aliases_extra.get(name, name)
        if len(name) < 2 or not re.search(r"[a-zà-ỹ]", name) or len(name) > 40:
            continue
        items.append((qty if i == 0 else None, unit if i == 0 else None, name))
    return False, items, unknown


def load_aliases(path):
    extra = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            for row in csv.reader(f):
                if len(row) >= 2 and row[0].strip() and not row[0].startswith("#"):
                    extra[normalize_text(row[0])] = normalize_text(row[1])
    return extra


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=os.path.join("cookpad_data", "recipes.jsonl"))
    ap.add_argument("--out", default=os.path.join("cookpad_data", "clean"))
    ap.add_argument("--aliases", default="aliases.csv")
    ap.add_argument("--min-ingredients", type=int, default=3)
    ap.add_argument("--exclude-keywords", default="",
                    help='loai cong thuc theo tu khoa tim kiem, vd: "mì ý,pizza,hamburger"')
    ap.add_argument("--exclude-name-words", default="",
                    help='loai cong thuc co ten chua cum tu, vd: "spaghetti,pizza,sushi"')
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    aliases_extra = load_aliases(args.aliases)
    ex_kw = {normalize_text(x) for x in args.exclude_keywords.split(",") if x.strip()}
    ex_nm = [normalize_text(x) for x in args.exclude_name_words.split(",") if x.strip()]

    recipes = []
    with open(args.input, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    recipes.append(json.loads(line))
                except json.JSONDecodeError:
                    pass

    log = {"B0_cong_thuc_tho": len(recipes),
           "B0_dong_nguyen_lieu_tho": sum(len(r.get("ingredients", [])) for r in recipes)}

    # bang thong ke tu khoa -> de ban quyet dinh tu khoa nao khong phu hop
    kw_count, kw_examples = Counter(), {}
    for r in recipes:
        k = (r.get("search_keyword") or "(khong ro)")
        kw_count[k] += 1
        kw_examples.setdefault(k, [])
        if len(kw_examples[k]) < 3:
            kw_examples[k].append(r.get("name") or "")
    with open(os.path.join(args.out, "keyword_counts.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["tu_khoa", "so_cong_thuc", "vi_du_ten_mon"])
        for k, c in kw_count.most_common():
            w.writerow([k, c, " | ".join(kw_examples[k])])

    # loai cong thuc khong phu hop (theo tu khoa hoac theo ten mon)
    kept, n_ex_kw, n_ex_nm = [], 0, 0
    for r in recipes:
        kw = normalize_text(r.get("search_keyword") or "")
        nm = normalize_text(r.get("name") or "")
        if kw and kw in ex_kw:
            n_ex_kw += 1
            continue
        if any(w and w in nm for w in ex_nm):
            n_ex_nm += 1
            continue
        kept.append(r)
    recipes = kept
    log["B0b_cong_thuc_loai_theo_tu_khoa"] = n_ex_kw
    log["B0c_cong_thuc_loai_theo_ten_mon"] = n_ex_nm
    n_header = n_empty = n_split_extra = n_dup = 0
    unknown_units = Counter()
    rows, kept_recipes = [], 0
    dropped_recipes = 0
    seen_ids = set()
    n_dup_recipe = 0  # cong thuc bi trung URL (cung recipe_id), chi giu ban dau tien

    for r in recipes:
        rid = recipe_id(r.get("url"))
        if rid in seen_ids:
            n_dup_recipe += 1
            continue
        seen_ids.add(rid)
        seen_in_recipe = {}
        for raw in r.get("ingredients", []):
            is_header, items, unk = parse_line(raw, aliases_extra)
            if is_header:
                n_header += 1
                continue
            if unk:
                unknown_units[unk] += 1
            if not items:
                n_empty += 1
                continue
            n_split_extra += len(items) - 1
            for qty, unit, name in items:
                if name in seen_in_recipe:
                    n_dup += 1
                    continue
                seen_in_recipe[name] = True
                rows.append({
                    "recipe_id": rid, "recipe_name": r.get("name"), "ingredient": name,
                    "qty": "" if qty is None else round(qty, 3), "unit": unit or "",
                    "is_staple": int(name in STAPLES), "is_generic": int(name in GENERIC), "raw": raw,
                    "author": r.get("author") or "", "date_published": r.get("date_published") or "",
                    "search_keyword": r.get("search_keyword") or "",
                })
    # dem so nguyen lieu moi cong thuc va loc cong thuc qua it nguyen lieu
    per_recipe = Counter(x["recipe_id"] for x in rows)
    keep = {rid for rid, c in per_recipe.items() if c >= args.min_ingredients}
    dropped_recipes = len(per_recipe) - len(keep)
    n_no_rows = len(seen_ids) - len(per_recipe)  # cong thuc khong con dong nguyen lieu nao
    n_rows_before = len(rows)
    rows = [x for x in rows if x["recipe_id"] in keep]
    n_rows_dropped = n_rows_before - len(rows)  # dong cua cac cong thuc bi loai o buoc 8

    log.update({
        "B1_dong_tieu_de_muc_da_bo": n_header,
        "B2_dong_khong_tach_duoc_ten": n_empty,
        "B3_nguyen_lieu_them_do_tach_dong_gop": n_split_extra,
        "B4_nguyen_lieu_trung_trong_cung_cong_thuc_da_bo": n_dup,
        "B0d_cong_thuc_trung_url": n_dup_recipe,
        "B0e_cong_thuc_khong_co_dong_nguyen_lieu": n_no_rows,
        "B5_cong_thuc_bi_loai_vi_qua_it_nguyen_lieu": dropped_recipes,
        "B5b_dong_thuoc_cong_thuc_bi_loai": n_rows_dropped,
        "KET_QUA_cong_thuc": len(keep),
        "KET_QUA_dong_nguyen_lieu_sach": len(rows),
        "KET_QUA_nguyen_lieu_khac_nhau": len({x["ingredient"] for x in rows}),
    })

    cols = ["recipe_id", "recipe_name", "ingredient", "qty", "unit", "is_staple", "is_generic",
            "raw", "author", "date_published", "search_keyword"]
    with open(os.path.join(args.out, "recipe_ingredients.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    recipes_per_ing = Counter()
    for rid_ing in {(x["recipe_id"], x["ingredient"]) for x in rows}:
        recipes_per_ing[rid_ing[1]] += 1
    with open(os.path.join(args.out, "ingredient_counts.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ingredient", "so_cong_thuc", "is_staple"])
        for ing, c in recipes_per_ing.most_common():
            w.writerow([ing, c, int(ing in STAPLES)])
    with open(os.path.join(args.out, "unknown_units.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["token_sau_so_luong", "so_lan"])
        for tok, c in unknown_units.most_common(60):
            w.writerow([tok, c])
    with open(os.path.join(args.out, "cleaning_log.json"), "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)

    print("============ PHEU LAM SACH ============")
    for k, v in log.items():
        print(f"{k:55s} {v}")
    print(f"\nFile: {os.path.join(args.out, 'recipe_ingredients.csv')}")


if __name__ == "__main__":
    main()
