# Contributing to AI SRE

Start with the [README](README.md) to run the synthetic incident. The [product specification](spec.md) defines the pilot's behavior, boundaries, and milestones.

## Pick a change

- For a bug, [open a GitHub issue](https://github.com/AamirAlam/AI-SRE/issues) with the revision, local setup, steps to reproduce, and expected and observed behavior. Use a synthetic fixture or sanitized output.
- For documentation, test coverage, or a small fix, keep the change focused so it can be reviewed and reproduced.
- For behavior changes, discuss the proposal in an issue before implementation and identify the requirement or milestone it affects. Follow the repository workflow in [AGENTS.md](AGENTS.md) and read the [current Genesis handoff](.genesis/KICKOFF.md) when working on a planned task.

Keep credentials, customer data, and production telemetry out of issues, fixtures, logs, and commits. Use disposable local services for validation.

## Run the checks

Use the versions listed in the [quick start](README.md#quick-start). From the repository root, run the same offline checks as CI:

```sh
uv sync --locked
uv run ruff check .
uv run pytest -m 'not integration and not paid'
```

For changes that touch PostgreSQL, migrations, or the worker, run the integration suite as well. Create a local `.env` from `.env.example` if you haven't already.

```sh
docker compose up -d --wait postgres
uv run pytest -m integration
```

Integration tests create and remove isolated schemas on the disposable Compose database at `127.0.0.1:54329`. To use another disposable PostgreSQL database, set `TEST_DATABASE_URL` to a `postgresql+psycopg://` URL for a user with schema creation privileges. Paid provider tests require separate authorization. The scripted provider covers routine development.

## Open a pull request

1. Fork the repository if you need write access, then create a branch from `dev`.
2. Describe the problem, the change, and how a reviewer can reproduce it. Link the issue or specification requirement when applicable.
3. Include the checks you ran and their results. Add a focused regression test when changing behavior, and update the docs when setup or interfaces change.
4. Open the PR against `dev`. Planned Genesis tasks require review against the current revision and recorded evidence. Leave milestone sign-off and merge decisions to the designated humans.
