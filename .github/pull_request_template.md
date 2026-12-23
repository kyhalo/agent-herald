<!--
The title must follow Conventional Commits, e.g. "fix(icons): sharpen the small icon". English and Chinese are both fine.
使用中文模板：在创建 PR 的网址末尾加上 ?expand=1&template=zh.md（网址中已有 ? 时，改为 &template=zh.md）
-->

## What and why

<!-- What does this change, and what problem does it solve? Link the issue if there is one. -->

## How it was verified

<!-- Tests added or updated, and anything checked by hand (Windows version, display scaling). -->

## Checklist

- [ ] `uv run pytest` passes
- [ ] For changes that affect notifications: `uv run pytest -m windows` was run locally and the actual popups were checked
- [ ] New behavior is covered by tests
- [ ] `README.md`, `README.en.md`, `skills/herald/SKILL.md` and `docs` are updated when commands or options change
- [ ] No tokens, private hosts or personal paths in code, tests, logs or screenshots
