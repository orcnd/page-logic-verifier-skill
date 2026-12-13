#!/usr/bin/env python3
"""Pull every number + label out of a rendered page's text and its JSON payload, then line them up.

Input:
  --page FILE      visible page text, e.g. `agent-browser get text body > page.txt`
                   (tables come out tab-separated; this script uses the header row as labels)
  --payload FILE   the API response the page renders from (JSON). Repeatable.
  --lang CODE      the page's <html lang>, used to read 1.234,5 vs 1,234.5 and to judge date formats
  --json           print machine-readable JSON instead of markdown

Output (markdown by default), all of it candidates for a human/agent to judge, not verdicts:
  1. mechanical flags: NaN/undefined/null/[object Object]/Infinity, strings that look like raw i18n keys,
     repeated ranks, percentage groups that do not sum to ~100, dates and whether their format fits --lang
  2. payload column sums (for every array of objects, the sum/min/max of each numeric field)
  3. page numbers with their label and whether the same value exists in the payload
  4. payload numbers that never appear on the page

Read-only: it only reads the files you pass.
"""
import argparse
import json
import re
import sys
from pathlib import Path

RAW_TOKENS = re.compile(r"(?<![A-Za-z])(NaN|undefined|null|Infinity|\[object Object\])(?![A-Za-z])")
# namespace.key or namespace.sub.key_with_underscores, all lowercase-ish, no spaces, not a domain/file
I18N_KEY = re.compile(r"(?<![\w/.@-])([a-z][a-z0-9_]*(?:\.[a-z0-9_]+){1,4})(?![\w/-])")
NOT_KEYS = re.compile(r"\.(com|net|org|io|dev|html?|js|json|css|png|jpe?g|svg|pdf|md|txt|py)$")
DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), "ISO yyyy-mm-dd"),
    (re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b"), "dd.mm.yyyy (de/tr/ru style)"),
    (re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"), "mm/dd/yyyy or dd/mm/yyyy"),
    (re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}, \d{4}\b"), "Mon d, yyyy (en-US style)"),
    (re.compile(r"\b\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}\b"), "d Mon yyyy (en-GB style)"),
]
DATE_FIT = {  # which formats are normal for a lang prefix
    "en-us": {"Mon d, yyyy (en-US style)", "mm/dd/yyyy or dd/mm/yyyy", "ISO yyyy-mm-dd"},
    "en": {"Mon d, yyyy (en-US style)", "d Mon yyyy (en-GB style)", "mm/dd/yyyy or dd/mm/yyyy", "ISO yyyy-mm-dd"},
    "de": {"dd.mm.yyyy (de/tr/ru style)", "ISO yyyy-mm-dd"},
    "tr": {"dd.mm.yyyy (de/tr/ru style)", "ISO yyyy-mm-dd"},
    "ru": {"dd.mm.yyyy (de/tr/ru style)", "ISO yyyy-mm-dd"},
    "fr": {"mm/dd/yyyy or dd/mm/yyyy", "ISO yyyy-mm-dd"},
}
DECIMAL_COMMA_LANGS = ("de", "tr", "fr", "es", "it", "pt", "nl", "ru", "pl")
NUM = re.compile(r"(?<![\w.])([-+−]?)([$€£¥₺#]?)(\d{1,3}(?:[,. ]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)(\s?(?:%|ms|s|k|K|M|B|x|×|pts?))?")


def parse_number(text, decimal_comma):
    t = text.replace(" ", "")
    if decimal_comma:
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", "")
    try:
        return float(t)
    except ValueError:
        return None


def strip_dates(line):
    out = line
    for rx, _ in DATE_PATTERNS:
        out = rx.sub(" ", out)
    return out


def page_numbers(lines, decimal_comma):
    """Yield (line_no, label, raw, value, unit). Tables (tab-separated) use header + first cell as label."""
    header = None
    prev_text = ""
    out = []
    block, in_table = 0, None
    for i, line in enumerate(lines, 1):
        s = line.rstrip("\n")
        if not s.strip():
            continue
        cells = s.split("\t") if "\t" in s else None
        if bool(cells) != in_table:
            block += 1
            in_table = bool(cells)
        if cells and header is None and not any(NUM.search(strip_dates(c)) for c in cells[1:]):
            header = cells
            continue
        if not cells:
            header = None
        segments = list(enumerate(cells)) if cells else [(None, s)]
        for col, seg in segments:
            for m in NUM.finditer(strip_dates(seg)):
                sign, prefix, body, unit = m.group(1), m.group(2), m.group(3), (m.group(4) or "").strip()
                val = parse_number(body, decimal_comma)
                if val is None:
                    continue
                if sign in ("-", "−"):
                    val = -val
                if col is not None:
                    colname = header[col] if header and col < len(header) else f"col{col + 1}"
                    rowkey = next((c.strip() for c in cells if re.search(r"[A-Za-z]{2,}", c)), cells[0].strip())
                    label = f"{rowkey} / {colname.strip()}"
                else:
                    before = seg[: m.start()].strip(" :|-")
                    label = before[-60:] if re.search(r"[A-Za-z]", before) else prev_text[-60:]
                out.append({"line": i, "label": label, "raw": m.group(0).strip(), "value": val,
                            "unit": unit or ("%" if "%" in m.group(0) else ""), "rank": prefix == "#",
                            "group": f"{block}:{col}"})
        if not NUM.search(strip_dates(s)) or re.search(r"[A-Za-z]{3,}", s):
            prev_text = s.strip()
    return out


def walk(obj, path="$"):
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        yield path, float(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, f"{path}[{i}]")


def array_stats(obj, path="$"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from array_stats(v, f"{path}.{k}")
    elif isinstance(obj, list):
        if obj and all(isinstance(x, dict) for x in obj):
            keys = sorted({k for x in obj for k in x})
            for k in keys:
                vals = [x.get(k) for x in obj]
                nums = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
                missing = sum(1 for v in vals if v is None)
                if nums:
                    dup = sorted({v for v in nums if nums.count(v) > 1})
                    yield {"field": f"{path}[*].{k}", "n": len(nums), "missing": missing, "sum": round(sum(nums), 4),
                           "min": min(nums), "max": max(nums), "duplicates": dup}
        for i, v in enumerate(obj):
            yield from array_stats(v, f"{path}[{i}]")


def decimals(raw):
    m = re.search(r"[.,](\d{1,2})(?!\d)", raw)
    return len(m.group(1)) if m and not re.search(r"\d[,.]\d{3}(?!\d)", raw[m.start() - 1:]) else 0


def close(shown, payload_value, places=2):
    """True when payload_value would display as `shown` at the shown precision."""
    return abs(shown - payload_value) <= 0.5 * 10 ** (-places) + 1e-9


def candidates(v, unit=""):
    """Same quantity shown at a different scale, only when the unit says so: 0.356 -> 35.6%, 1250000 -> 1.25M."""
    scale = {"%": [100], "k": [1e-3], "K": [1e-3], "M": [1e-6], "B": [1e-9]}.get(unit, [])
    return {v, *(v * f for f in scale)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--page", required=True)
    ap.add_argument("--payload", action="append", default=[])
    ap.add_argument("--lang", default="en")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    lang = a.lang.lower()
    decimal_comma = lang.split("-")[0] in DECIMAL_COMMA_LANGS
    lines = Path(a.page).read_text(encoding="utf-8", errors="replace").splitlines()
    payloads = {p: json.loads(Path(p).read_text(encoding="utf-8")) for p in a.payload}

    flags = []
    for i, line in enumerate(lines, 1):
        for m in RAW_TOKENS.finditer(line):
            flags.append({"kind": "raw-value", "line": i, "text": line.strip()[:120], "match": m.group(1)})
        for m in I18N_KEY.finditer(line):
            key = m.group(1)
            if NOT_KEYS.search(key) or re.fullmatch(r"[\d.]+", key):
                continue
            if "_" in key or key.count(".") >= 1 and line.strip() == key:
                flags.append({"kind": "raw-i18n-key?", "line": i, "text": line.strip()[:120], "match": key})
        for rx, fmt in DATE_PATTERNS:
            for m in rx.finditer(line):
                fits = DATE_FIT.get(lang, DATE_FIT.get(lang.split("-")[0], set()))
                flags.append({"kind": "date", "line": i, "match": m.group(0), "format": fmt,
                              "fits_lang": (fmt in fits) if fits else "unknown"})

    nums = page_numbers(lines, decimal_comma)

    ranks = [n for n in nums if n["rank"]]
    seen = {}
    for r in ranks:
        seen.setdefault(r["value"], []).append(r["label"])
    for v, labels in seen.items():
        if len(labels) > 1:
            flags.append({"kind": "repeated-rank", "match": f"#{int(v)}", "labels": labels})

    # runs of percentages on consecutive lines/rows (legends, share tables)
    def close_run():
        total = round(sum(x["value"] for x in run), 2)
        if len(run) >= 3 and 50 <= total <= 200:  # outside that range they are rates, not shares of one whole
            flags.append({"kind": "percent-group", "lines": f"{run[0]['line']}-{run[-1]['line']}",
                          "values": [x["raw"] for x in run], "sum": total,
                          "note": "sums to ~100" if abs(total - 100) <= 1.0 else "does NOT sum to 100: a problem if these are shares of one whole (legend, pie, split), fine if they are independent rates"})
    groups = {}
    for n in nums:
        if n["unit"] == "%":
            groups.setdefault(n["group"], []).append(n)
    for run in groups.values():
        close_run()

    pay_vals = []
    for name, data in payloads.items():
        for path, v in walk(data):
            pay_vals.append((name, path, v))
    stats = [dict(s, payload=name) for name, data in payloads.items() for s in array_stats(data)]

    for n in nums:
        places = decimals(n["raw"])
        hits = [f"{Path(nm).name}:{p}" for nm, p, v in pay_vals if any(close(n["value"], c, places) for c in candidates(v, n["unit"]))]
        sums = [f"sum({s['field']})" for s in stats if close(n["value"], s["sum"], places)]
        n["in_payload"] = hits[:4] + sums
    for n in nums:
        if re.search(r"total|sum|overall|combined|all ", n["label"], re.I):
            near = [x for x in stats if x["sum"] and 0.5 <= n["value"] / x["sum"] <= 2]
            if near and not any(close(n["value"], x["sum"], decimals(n["raw"])) for x in near):
                flags.append({"kind": "total-mismatch?", "line": n["line"], "label": n["label"], "shown": n["raw"],
                              "column_sums": {x["field"]: x["sum"] for x in near}})
    unseen = [(nm, p, v) for nm, p, v in pay_vals
              if not any(any(close(n["value"], c, decimals(n["raw"])) for c in candidates(v, n["unit"])) for n in nums)]

    if a.json:
        print(json.dumps({"lang": lang, "flags": flags, "payload_stats": stats, "page_numbers": nums,
                          "payload_not_on_page": [{"payload": nm, "path": p, "value": v} for nm, p, v in unseen]},
                         indent=2, ensure_ascii=False))
        return

    print(f"# Numbers: page vs payload (lang={lang}, decimal {'comma' if decimal_comma else 'point'})\n")
    print("## 1. Mechanical flags\n")
    if not flags:
        print("none\n")
    for f in flags:
        print("- " + ", ".join(f"{k}={v}" for k, v in f.items()))
    print("\n## 2. Payload column stats (compare totals, averages, ranks against these)\n")
    print("| payload | field | n | missing | sum | min | max | duplicate values |\n|---|---|---|---|---|---|---|---|")
    for s in stats:
        print(f"| {Path(s['payload']).name} | {s['field']} | {s['n']} | {s['missing']} | {s['sum']} | {s['min']} | {s['max']} | {s['duplicates'] or ''} |")
    print("\n## 3. Page numbers\n")
    print("| line | label | shown | value | found in payload |\n|---|---|---|---|---|")
    for n in nums:
        found = "; ".join(n["in_payload"]) or "**not found** (derived? wrong?)"
        print(f"| {n['line']} | {n['label']} | {n['raw']} | {n['value']:.12g} | {found} |")
    print("\n## 4. Payload numbers not shown on the page\n")
    if not unseen:
        print("none")
    for nm, p, v in unseen:
        print(f"- {Path(nm).name}:{p} = {v:.12g}")


if __name__ == "__main__":
    sys.exit(main())
