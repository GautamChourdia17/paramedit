# Contributing to ParamEdit

Thanks for helping improve **ParamEdit** by Param Web Solutions.

## Development setup

```bash
git clone https://github.com/paramgautamai-sys/paramedit.git
cd paramedit
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e '.[dev,all]'
# System: brew install ffmpeg  (or apt/choco equivalent)
pytest
```

## Adding a new editing module

1. Create `paramedit/modules/yourmodule.py` subclassing `EditModule`.
2. Register it in `paramedit/modules/__init__.py` `MODULE_LOADERS`.
3. Add CLI group commands in `paramedit.cli`.
4. Expose MCP tools if appropriate in `paramedit.mcp_server`.
5. Add `references/yourmodule.md` and link it from `SKILL.md`.
6. Add tests under `tests/` that assert **output file contents**, not only exit codes.
7. Document optional dependencies in `pyproject.toml` extras.

## Code style

- Python 3.10+
- Prefer lazy imports for heavy optional dependencies
- Never use `shell=True`
- Keep default edits non-destructive

## Pull requests

- Keep PRs focused
- Include tests for new capabilities
- Update CHANGELOG.md
- Do not commit secrets or large binary fixtures (generate in tests)
- Follow the [Code of Conduct](CODE_OF_CONDUCT.md)

## License

By contributing, you agree your contributions are licensed under the MIT License.
