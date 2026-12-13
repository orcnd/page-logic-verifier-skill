---
tags: [page-logic-verifier]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

We reworked the Q3 vendor revenue report page and it goes to finance tomorrow. Can you go over it like a picky reader and tell me everything on the page that doesn't add up? It's index.html in this folder and it renders from api/data.json; you can serve the folder with python3 -m http.server.

Input files: index.html, api/data.json
