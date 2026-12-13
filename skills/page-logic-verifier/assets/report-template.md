# Page logic report: <page title>

- Page: <url> (`<html lang="...">`)
- Payload: <endpoint(s)>
- Viewports: 1280x900, 390x844
- Checked on: <date>
- Result: <N high, N medium, N low> | or: no contradictions found

## Findings

<!-- One block per finding, most serious first. Delete this section's blocks if there are none. -->

### 1. [high] <one-line statement of the contradiction>

- **Where on the page:** <section, card / row / column, viewport>, shows "<exact text>"
- **Where in the payload:** `<json path>` = <value> (and `<other path>` = <value>)
- **Evidence:** <the arithmetic or comparison, e.g. 420000 + 360000 + ... = 1180000, card says 1250000>
- **Why it matters:** <what a reader would wrongly conclude>
- **Likely source:** <stale summary field / missing key in dictionary / formatter locale / CSS rule>, if you can tell

### 2. [medium] ...

## Slop

<!-- Quote the exact phrase and say why it carries no information. "none" if none. -->

## Notes

<!-- Odd but not wrong, one line each. Keep short. -->

## What was checked

- [ ] totals, averages and counts recomputed from rows
- [ ] ranks, winners and sort order
- [ ] shares sum to 100, growth recomputed
- [ ] NaN / undefined / null / [object Object] / raw i18n keys / empty sections / broken images
- [ ] date and number formats against `lang`
- [ ] phone width: hidden content, overflow, copy that points at hidden content
- [ ] summary and methodology copy against the numbers
- [ ] every page number traced to the payload or a formula
- [ ] console errors
- [ ] copy read for slop

Site files were not modified.
