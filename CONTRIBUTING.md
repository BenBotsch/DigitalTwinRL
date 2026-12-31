# Contributing

`develop` is the working branch and `main` contains releases. Commits follow [Conventional Commits](https://www.conventionalcommits.org/).

1. Choose a feature with the status `ready` in the [backlog](docs/planning/backlog.md).
2. Set its status to `in_progress` in the feature file and in the backlog in the same commit.
3. Work according to [AGENTS.md](AGENTS.md) and the [definition of done](docs/planning/definition-of-done.md).
4. Run the checks.

```sh
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run python -m unittest discover -s tests
uv run python scripts/validate_planning.py
uv run python examples/battery_step.py
```

The checks need [uv](https://docs.astral.sh/uv/), which installs Python 3.12 and the locked tools. CI runs them on Ubuntu and Windows with the built package. The contract tests against ResearchKit are skipped until its packages are published, and the local test doubles have to pass them in any case.
