---
tags: [page-logic-verifier]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Most visitors read our managed Postgres comparison on their phones. Can you check the page for anything that doesn't hold up against the data before we publish it? It's index.html and api/data.json in this folder; serve it with python3 -m http.server.

Input files: index.html, api/data.json
