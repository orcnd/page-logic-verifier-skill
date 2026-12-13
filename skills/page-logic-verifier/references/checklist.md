# Contradiction classes

Each class: what it looks like, how to check it, the evidence a finding needs, and the look-alikes that
are not findings. Examples use made-up orders, pricing and latency pages.

## 1. Totals and aggregates

Looks like: a "Total orders 9,840" card above a table whose rows add up to 9,312. Also
averages, counts ("4 vendors" with 5 rows), "best" or "lowest" values in a card.

Check: recompute from the rows the page shows (and from the payload array). `extract_numbers.py`
prints column sums and flags `total-mismatch?` when a "total" label equals no column sum.

Evidence: the card text, the row values and their sum, the payload field the card reads
(`$.summary.total_orders = 9840`) next to `sum($.regions[*].orders) = 9312`. Say which one the
page should trust, if you can tell (a stored summary that went stale is the usual cause).

Not a finding: a total that covers more than the visible rows when the page says so ("top 10 of 52").

## 2. Ranks and winners

Looks like: two rows both "#1" with different scores; rank 3 shown above rank 2; a "Top vendor" card
naming a different entity than the #1 row or the tallest bar; a rank that does not follow the stated
sort value.

Check: ranks strictly increase in display order; the sort value is monotonic; every "winner" statement
points at the same entity. `extract_numbers.py` flags `repeated-rank`.

Evidence: both rows with their sort values, the payload `rank` fields. Real ties are fine only when the
values are equal and the page shows ties the same way everywhere (for example "1, 1, 3").

## 3. Shares and percentages

Looks like: a legend or pie with 45%, 30%, 20%, 12% (sum 107%); a "share" above 100%; a growth figure
that does not follow from the two periods; percent of a total that does not match value / total.

Check: parts of one whole sum to 100 within rounding (about 1 point for whole-number percents). Recompute
growth = (current - previous) / previous. `extract_numbers.py` flags `percent-group` with the sum.

Evidence: each percentage, the sum, and what the shares would be from the underlying values
(4190 / 9312 = 45.0%).

Not a finding: independent rates (growth, uptime, accuracy, conversion) in a column; they are not parts
of one whole and never need to sum to 100.

## 4. Rendering faults

Looks like: `NaN%`, `undefined`, `null`, `Infinity`, `[object Object]`, `$NaN`, a blank cell where every
other row has a value, a heading with nothing under it, a broken image.

Check: `extract_numbers.py` flags `raw-value`; `meta.*.json` lists broken images and headings with an
empty section. Trace the cause in the payload: a missing field (`last_year` absent on one row), a
null, a string where a number was expected, a division by zero.

Evidence: the cell (row / column) and the payload object that lacks the field.

## 5. Raw i18n keys and untranslated copy

Looks like: a button reading `signup.button_text`, a heading `report.total_title`, `{{count}} items`,
`%s results`, English left on a `lang="tr"` page.

Check: strings with dots or underscores and no spaces where prose should be; `extract_numbers.py` flags
`raw-i18n-key?`. If the payload carries the key (`"button_key": "signup.button_text"`), say so: the
dictionary is missing that key, or the payload names a key that does not exist.

Not a finding: real identifiers the page is meant to show (a package name `react.dom`, a file name, a
domain).

## 6. Locale formats

Looks like: `<html lang="en">` with "Published 07.11.2026" (German/Turkish day.month order); `1.234,5`
on an English page or `1,234.5` on a German one; two date formats on one page; a date in the future, or
before the thing existed.

Check: `meta.desktop.json` has the lang; `extract_numbers.py` lists each date with its format and
`fits_lang`. Compare with the payload value (`"published_at": "2026-11-07"`). For pages with several
locales, fetch each and compare.

Evidence: the shown string, the lang attribute, the payload ISO value, and why a reader of that locale
misreads it (07.11 reads as July 11 to an en-US reader).

## 7. Visibility per viewport and state

Looks like: a summary that says "see the error-rate column" while that column is `display: none`
below 640px; a legend for a series the chart hides on mobile; a "see the note below" with the note
collapsed or removed; horizontal overflow that cuts off the last column.

Check: `capture.sh` writes `mobile-hidden.txt` (visible at 1280px, hidden at 390px) and
`desktop-vs-mobile.diff`; `meta.mobile.json` has `overflow_x`. Then read the copy at phone width and ask
whether every claim can still be checked by the reader.

Evidence: the viewport size, the sentence that points at the hidden content, the hidden elements (with
their values), and the payload values those elements would show.

Not a finding: secondary columns hidden on mobile that no copy refers to (that is a layout choice;
mention it under Notes at most).

## 8. Copy versus numbers

Looks like: "Plan B is the cheapest" while another row is lower; "four vendors" with five rows;
methodology text describing a formula the numbers do not follow; a "Q3" title with Q4 dates; "updated
today" with a date from last month.

Check: read every sentence that contains a number, a name or a superlative and verify it against the
rows and the payload.

## 9. Page versus payload

Looks like: a table value that differs from the payload field it renders; an entity under two names
(payload "Acme Ltd", page "Acme Inc."); a row in the payload that is missing on the page with no
filter explaining it; numbers rounded inconsistently (45.0% in the legend, 46% in the table).

Check: `extract_numbers.py` section 3 marks page numbers with no payload match ("derived? wrong?").
Recompute the derived ones; only the ones that still do not match are findings.

## 10. Slop in copy (low severity)

Looks like: a sentence you could delete without losing information; "industry-leading" or "the most
accurate" with no number behind it; three adjectives in a row; every section opening with the same
template; a hero line that repeats the heading; hedges piled on hedges.

Report the exact phrase and why it is empty. Only copy the team wrote is in scope; leave product names,
quotes and data alone. A plain factual sentence ("Orders per region for the last 30 days, from the warehouse
export.") is fine.
