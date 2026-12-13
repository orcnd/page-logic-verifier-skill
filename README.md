# Page logic verifier

![demo](docs/demo.gif)

A Claude skill that reads a rendered web page and the API payload behind it, and reports everything
that cannot all be true at once: a total card that does not match the table, two rows ranked #1, legend
percentages that add up to 112%, `NaN%` in a cell, a raw i18n key like `pricing.cta_label` on a button, a
German-style date on an English page, or a summary that tells phone readers to compare a column that is
hidden at their width. It works as a careful second reader before a data page goes to users or QA. It
never edits the site: every finding comes with where it is on the page, where it is in the payload, and
the arithmetic that shows the two disagree.

## Install

1. As a plugin from this repo:
   ```
   /plugin marketplace add orcnd/page-logic-verifier-skill
   /plugin install page-logic-verifier@page-logic-verifier-skill
   ```
   This also installs a `page-logic-verifier` subagent (in `agents/`) that you can hand a URL to.
2. With the skills CLI:
   ```
   npx skills add orcnd/page-logic-verifier-skill
   ```
3. By hand: copy `skills/page-logic-verifier` to `~/.claude/skills/`.

Requirements: `python3`, `curl`, and the [agent-browser](https://github.com/vercel-labs/agent-browser) CLI
(`npm i -g agent-browser && agent-browser install`).

## Usage

- "Check http://localhost:3000/reports/q3 against /api/reports/q3 before it goes to finance. Anything
  that doesn't add up?"
- "UAT bounced the pricing comparison page again. Go over it like a picky reader and list every
  contradiction."
- "Most visitors read this benchmark page on phones. Does the page still hold up at mobile width?"
- "The site is in ./dist with data in ./dist/api/data.json. Serve it and sanity-check the numbers."

The result is `page-logic-report.md`: findings ordered by severity (high, medium, low), a separate slop
section for empty copy, short notes for things that are odd but not wrong, and the list of what was
checked, so "no findings" means something.

## How it works

1. Serves a folder on a free local port if needed, finds the endpoint the page fetches, and saves the
   payload with `curl`.
2. `scripts/capture.sh` opens the page with agent-browser at 1280px and 390px and saves the visible text,
   the accessibility snapshot, screenshots, `<html lang>`, broken images, overflow, console errors and
   the elements that disappear at phone width.
3. `scripts/extract_numbers.py` pulls every number with its label ("Contoso / Revenue") from the page
   text, matches each one to payload paths, computes column sums, and flags NaN/undefined/null,
   raw-key-looking strings, repeated ranks, percentage groups that do not sum to 100, dates that do not
   fit the lang, and totals that equal no column sum.
4. The model works through `references/checklist.md` (ten contradiction classes, each with the
   look-alikes that are not findings), confirms each candidate with page and payload evidence, and drops
   what it cannot prove.
5. It fills in `assets/report-template.md`, stops the server and browser session it started, and
   summarises.

## Tests

Three eval cases in `skills/page-logic-verifier/evals/`, each a small static site (`index.html` rendering
from `api/data.json`) served by the agent:

| Case | What it checks | With skill | Without skill |
|---|---|---|---|
| seeded-contradictions | six seeded problems (total vs rows, two #1s, NaN%, raw i18n key, wrong-locale date, legend at 112%) found with page and payload evidence | 5/5 | 3/5 |
| clean-page-no-false-positives | a consistent page: reports no real issues and shows the checks behind that | 5/5 | 4/5 |
| mobile-hidden-column | at 390px a column the summary points to is hidden | 5/5 | 4/5 |

Every case also asserts that a report file was written and that the site files are byte-for-byte
unchanged. Model: Claude Sonnet via `claude -p --model sonnet`, for runs and grading. Full numbers are in
`results/`.

Re-run with the Claude Code plugin eval runner (Claude Code 2.1.269 or later), from the repo root:

```
claude plugin eval skills/page-logic-verifier --allow-tools Write,Edit,Bash --scaffold
```

## Credits

Adapted from a private page-checking subagent; the browser layer now uses Vercel's agent-browser CLI and
plain `curl`, and the checks are bundled as scripts. MIT licence.

## Limitations

- Numbers inside canvas or SVG charts are not in the page text; the skill falls back to screenshots,
  which the model reads by eye.
- `extract_numbers.py` reads en-style and comma-decimal formats and common date shapes; unusual formats
  (Indian lakh grouping, non-Latin digits) are not parsed.
- Pages behind a login need an agent-browser session that is already signed in.
- It checks one page and its payloads at a time; it does not crawl a site.
