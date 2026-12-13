#!/usr/bin/env bash
# Capture what a reader sees on a page, at desktop and phone width, without touching the page.
# Usage: capture.sh <url> <out-dir> [session-name]
# Writes to <out-dir>:
#   desktop.txt / mobile.txt        visible text (agent-browser get text body; tables are tab-separated)
#   desktop.snapshot.txt            accessibility tree (labels, headings, links, alt text)
#   desktop.png / mobile.png        screenshots, for the report and for charts drawn in canvas/svg
#   meta.json                       <html lang>, title, console errors, broken images, empty headings
#   mobile-hidden.txt               elements with text that are visible at desktop width but hidden at phone width
#   desktop-vs-mobile.diff          text that differs between the two widths
set -u
URL="${1:?usage: capture.sh <url> <out-dir> [session]}"
OUT="${2:?usage: capture.sh <url> <out-dir> [session]}"
SESSION="${3:-plv-$$}"
mkdir -p "$OUT"
ab() { agent-browser --session "$SESSION" "$@"; }
# eval prints a JSON value; unwrap strings so the files are plain text
unjson() { python3 -c 'import json,sys
raw = sys.stdin.read()
try:
    v = json.loads(raw)
except ValueError:
    print(raw, end=""); sys.exit()
print(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))'; }

# A fresh daemon sometimes drops the first command; retry open once.
ab set viewport 1280 900 >/dev/null 2>&1 || true
ab open "$URL" >/dev/null 2>&1 || { sleep 1; ab open "$URL" >/dev/null; }
ab wait 800 >/dev/null 2>&1   # let client-side rendering finish

# Mark every element that has its own text and is visible now, so the phone pass can tell what disappeared.
MARK='(() => { let n = 0; for (const el of document.querySelectorAll("body *")) {
  const own = [...el.childNodes].some(c => c.nodeType === 3 && c.textContent.trim());
  const cs = getComputedStyle(el);
  if (own && cs.display !== "none" && cs.visibility !== "hidden" && el.getClientRects().length) { el.dataset.plvVisible = "1"; n++; } }
  return n; })()'
META='JSON.stringify({
  lang: document.documentElement.lang || null,
  title: document.title,
  images_broken: [...document.images].filter(i => !i.getAttribute("src") || (i.complete && i.naturalWidth === 0)).map(i => i.getAttribute("src") || "(empty src)"),
  headings_with_empty_section: [...document.querySelectorAll("h1,h2,h3,h4")].filter(h => { let s = h.nextElementSibling; return !s || (s.matches("h1,h2,h3,h4") ) || !s.innerText.trim(); }).map(h => h.innerText.trim()),
  overflow_x: document.documentElement.scrollWidth > window.innerWidth
})'

ab get text body > "$OUT/desktop.txt"
ab snapshot -c > "$OUT/desktop.snapshot.txt"
ab screenshot --full "$OUT/desktop.png" >/dev/null 2>&1 || ab screenshot "$OUT/desktop.png" >/dev/null
ab eval "$MARK" >/dev/null
ab eval "$META" | unjson > "$OUT/meta.desktop.json"
ab errors > "$OUT/console-errors.txt" 2>&1 || true

ab set viewport 390 844 >/dev/null
ab wait 500 >/dev/null 2>&1
ab get text body > "$OUT/mobile.txt"
ab screenshot --full "$OUT/mobile.png" >/dev/null 2>&1 || ab screenshot "$OUT/mobile.png" >/dev/null
ab eval "$META" | unjson > "$OUT/meta.mobile.json"
ab eval '[...document.querySelectorAll("[data-plv-visible]")].filter(el => { const cs = getComputedStyle(el); return cs.display === "none" || cs.visibility === "hidden" || !el.getClientRects().length; }).map(el => `${el.tagName.toLowerCase()}${el.className ? "." + String(el.className).split(" ").join(".") : ""}: ${el.innerText || el.textContent.trim()}`).join("\n")' | unjson > "$OUT/mobile-hidden.txt"

diff "$OUT/desktop.txt" "$OUT/mobile.txt" > "$OUT/desktop-vs-mobile.diff" || true
ab set viewport 1280 900 >/dev/null
ab close >/dev/null 2>&1 || true

echo "captured $URL -> $OUT (session $SESSION)"
echo "lang/meta (desktop): $(cat "$OUT/meta.desktop.json")"
echo "mobile overflow/meta: $(cat "$OUT/meta.mobile.json")"
echo "hidden at 390px: $(grep -c . "$OUT/mobile-hidden.txt" || true) elements (see mobile-hidden.txt)"
echo "console/page errors: $(grep -c . "$OUT/console-errors.txt" || true) lines (see console-errors.txt)"
