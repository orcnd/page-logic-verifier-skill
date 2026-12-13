---
tags: [page-logic-verifier]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Before I send the Q3 vendor revenue page to the finance team, can you check that what it shows is consistent with the API data and with itself? The site is index.html plus api/data.json in this folder (python3 -m http.server works). Write up what you find.

Input files: index.html, api/data.json
