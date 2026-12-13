---
name: page-logic-verifier
description: Read-only check of a rendered web page against the API payload behind it, looking for things that cannot all be true at once - a total card that does not match the table, two items ranked #1, chart or legend percentages that do not add up, NaN/undefined/null on screen, raw i18n keys like `checkout.button_text`, dates in the wrong locale for `<html lang>`, columns hidden on mobile that the copy points to, stale summary text, filler copy. Use it whenever someone asks to verify, sanity-check, QA or proofread a dashboard, report, comparison, pricing, benchmark or any data-driven page ("does the page match the API", "check the numbers before we ship", "anything wrong on this page?", "why did UAT bounce this"), even if they only give a URL or a folder with index.html and a JSON file. It reports findings with page and payload evidence and never edits the site. Not for writing unit tests, fixing the bug, visual design critique or a full accessibility audit.
---

# Page logic verifier

You read a page the way a careful reader would, and look for statements that cannot all be true at
once. The page usually says the same thing twice (a card and a table, a table and a chart, a summary
sentence and a column), and the API payload says it a third time. Every place where two of those
disagree is a finding. You report; you do not fix.

## Why read-only

The value of this check is that it is an independent reader. If you edit the page, the payload or the
source while checking, the evidence in your report no longer describes what the user will ship, and the
person who owns the fix loses the chance to fix the cause rather than the symptom. So:

- Do not modify, move or reformat any site file (HTML, JS, CSS, JSON, templates, source).
- Put captures and scratch files in a temp dir (`mktemp -d`), not in the site folder.
- The only things you write in the user's tree are the report (`page-logic-report.md` unless they name
  one) and, if the report links screenshots, a `page-logic-evidence/` folder next to it.
- Trying a theory inside the browser is fine (`agent-browser eval` to unhide a column or read a computed
  style), because it changes nothing on disk.
- If you see the fix, describe it in the report ("likely source: `conversion` divides by a missing
  `visits` field"), do not apply it.

## Tools

- `agent-browser` (Vercel's browser CLI) for the rendered page. Always pass your own
  `--session <name>` so you do not take over another agent's browser.
- `curl -s` for the API payload.
- Two bundled scripts in this skill's `scripts/` folder (use their absolute path):
  - `capture.sh <url> <out-dir> [session]`: desktop and 390px phone text, accessibility snapshot,
    screenshots, `<html lang>`, broken images, horizontal overflow, console errors, and a list of
    elements that are visible at desktop width but hidden on the phone.
  - `extract_numbers.py --page <out-dir>/desktop.txt --payload payload.json --lang <lang>`: every number
    on the page with its label (table rows get "row / column"), matched against payload paths, plus
    payload column sums and mechanical flags (NaN/undefined/null, raw-key-looking strings, repeated
    ranks, percentage groups that do not sum to 100, dates whose format does not fit the lang, totals
    that do not equal any column sum).

The script output is a list of candidates, not verdicts. Each one still needs you to look at it.

## Steps

### 1. Get the page and the payload

If the user gave a folder rather than a URL, serve it read-only on a free port:

```bash
WORK=$(mktemp -d)
PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
python3 -m http.server "$PORT" --bind 127.0.0.1 --directory <site-folder> >/dev/null 2>&1 &
echo $! > "$WORK/server.pid"
curl -s --retry 5 --retry-connrefused --retry-delay 0 "http://127.0.0.1:$PORT/" -o /dev/null  # wait until it answers
```

Find the endpoint the page renders from: look for `fetch(`/`axios`/`XMLHttpRequest` in the page source
(`curl -s <url> | grep -nE "fetch|api/"`) or a service file, or run
`agent-browser --session <s> network requests` after opening the page. Save each payload into `$WORK`
with `curl -s`. If the site has other locales (`?lang=`, `/tr/`, a language switcher), fetch those too.

### 2. Capture and extract

```bash
bash <skill>/scripts/capture.sh "http://127.0.0.1:$PORT/" "$WORK/cap" "plv-$PORT"
python3 <skill>/scripts/extract_numbers.py --page "$WORK/cap/desktop.txt" \
    --payload "$WORK/data.json" --lang "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["lang"] or "en")' "$WORK/cap/meta.desktop.json")"
```

Read `desktop.txt`, `mobile-hidden.txt`, `desktop-vs-mobile.diff`, `meta.*.json` and
`console-errors.txt`. Look at a screenshot when the page draws charts in canvas or SVG, because their
numbers are not in the text.

### 3. Cross-check everything said twice

Work through `references/checklist.md`. The classes, in the order they usually matter:

1. **Totals and aggregates**: each total, average, count or "top" card recomputed from the rows.
2. **Ranks and winners**: ranks strictly increasing and following the sort value; the "leader" card,
   the #1 row and the tallest bar are the same entity; ties shown consistently.
3. **Shares and percentages**: parts of one whole sum to 100 (allow rounding of about 1 point);
   nothing above 100% that should not be; growth recomputes from the two periods.
4. **Rendering faults**: `NaN`, `undefined`, `null`, `Infinity`, `[object Object]`, raw i18n keys
   (`namespace.key_name`), empty sections under a heading, broken images.
5. **Locale**: dates, decimals and thousands separators fit `<html lang>`; one format per page; no
   untranslated strings in a non-English locale.
6. **Visibility per viewport**: anything the copy points to ("see the error-rate column") must be visible at
   every width the page supports; check `mobile-hidden.txt`.
7. **Copy vs numbers**: summary sentences, headings and methodology text agree with the data (the
   named fastest is the fastest, "four vendors" means four rows, dates not in the future).
8. **Page vs payload**: every number on the page traces back to a payload field or a stated formula.
9. **Slop in copy** (last, lowest severity): sentences that carry no information, unsupported
   superlatives, a hero line that repeats the heading. Quote the phrase. Ignore product names and data.

### 4. Confirm before you report

For each candidate, write down the evidence before calling it a finding: the exact text on the page and
where (section, row, column, viewport), the payload path and value, and the arithmetic that shows they
disagree. If you cannot produce that, it is not a finding.

Hold the false-positive line just as firmly. A clean page is a normal result, and a report that invents
issues costs the reader as much as one that misses them. In particular these are *not* findings:

- rates in a column that do not sum to 100 (growth, uptime, accuracy);
- payload fields the page does not show (that is a choice, unless the copy refers to them);
- derived values that match when you recompute them, even though they are not literally in the payload;
- rounding differences within the shown precision (35.59 shown as 35.6%);
- design preferences ("the button could be bigger").

If something is odd but not wrong, put it under "Notes" in one line, not under findings.

### 5. Write the report and clean up

Fill in `assets/report-template.md` and save it as `page-logic-report.md` (or the name the user gave).
Most serious first. Severity:

- **high**: a reader takes away a wrong fact or decision (total off, two #1s, wrong winner, shares
  summing to 112%, a value the payload contradicts).
- **medium**: the page shows something broken or unverifiable (NaN, raw i18n key, wrong-locale date,
  copy pointing at a column hidden at this width).
- **low**: copy and polish (slop, inconsistent naming that does not change meaning).

Always list what you checked, so "no findings" means something. Then stop what you started:
`kill $(cat "$WORK/server.pid")` and `agent-browser --session <s> close`. Finish with a short summary
in chat: the count per severity and the report path.

## Notes on agent-browser

- `get text body` returns only what is rendered and visible; tables come out tab-separated.
- `set viewport 390 844` before `open` or followed by a short `wait` for responsive layouts.
- The first command against a fresh session sometimes fails with "Resource temporarily unavailable";
  retry it once.
- `eval '<js>'` prints a JSON value; use it for computed style or attributes you cannot see in the text.
