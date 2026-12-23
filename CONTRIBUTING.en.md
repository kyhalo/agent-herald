# Contributing

[简体中文](CONTRIBUTING.md) | English

## Development

You need Windows and [uv](https://docs.astral.sh/uv/); uv takes care of Python.

```powershell
uv run herald --help
uv run pytest               # unit tests: no notifications, no registry changes
uv run pytest -m windows    # real tests: show notifications and register temporary test identities
```

Windows may report success for operations that had no effect. For changes that affect notifications, run the real tests and look at the actual popups. The CI workflow runs the unit tests only.

## Branches

- `main`: the Python version.
- `rust`: the Rust version. The two branches are never merged into each other; commands, options and JSON output stay the same in both.

## Commits and pull requests

- Commit messages and pull request titles follow [Conventional Commits](https://www.conventionalcommits.org/): `type(optional scope): description`. Allowed types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`.
- The description may be in Chinese or English and has no trailing period. Keep the whole title within 72 characters.
- The pull request template is in English by default. For the Chinese one, append `?expand=1&template=zh.md` to the URL of the page where you create the pull request, or `&template=zh.md` if the URL already contains a `?`.
- Pull requests are squash-merged, so the title becomes the commit subject on `main`. A workflow checks the format.
- Keep one logical change per pull request and cover new behavior with tests.
- Update the Chinese and English documents (`*.md` and `*.en.md`) together. When commands or options change, also update `README.md`, `README.en.md`, `skills/herald/SKILL.md` and `docs`.
- Never include real tokens, private host names or personal paths, not even in tests or screenshots. Use `example.com` in examples.

## Reporting security issues

Please do not open a public issue for a vulnerability. Use GitHub's private vulnerability reporting on this repository instead.

## Releasing

Releases are cut by maintainers:

1. Run `uv version x.y.z` to update the version, then open a pull request titled `chore(release): x.y.z` and merge it.
2. Tag the merge commit and push the tag:

   ```powershell
   git tag -s vx.y.z -m "vx.y.z"
   git push origin vx.y.z
   ```

The release workflow runs the tests, checks that the tag matches the version, publishes to PyPI through trusted publishing (no token is stored in the repository), and creates a GitHub release with the packages and generated notes. Use a tag such as `v0.2.0rc1` for a pre-release.
