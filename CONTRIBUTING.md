# Contributing to TARS

Use this checklist whenever you change the framework. TARS is opinionated and the docs, schemas, skills, templates, and packaging metadata need to stay aligned.

## Keep the plugin generic

- Every per-user value (names, domains, time zone, schedules, budgets, provider
  choices) is a setting in `_system/settings.yaml` (see
  [docs/SETTINGS.md](docs/SETTINGS.md)) or a local workspace extension, never a
  constant in a skill, hook, template, or the helper.
- Examples, tests, and docs use fictional people (`Alex Example`, `Priya`),
  fictional providers (`acme`, `demo`), reserved domains (`example.com`), and
  fixture ids that start with `00000000-`. Named products never appear as a
  default source.
- Never paste content from a real workspace into the repository, an issue, or a
  pull request.
- Run `python3 tests/validate-no-private-data.py` before every commit. Keep
  your own extra terms in an untracked `.tars-private-denylist` (one term per
  line) at the repository root. The check also covers the messages and author
  addresses of commits not yet on `origin/main`, so list your work domain too.
- A pull request keeps its branch name and text for good, even after the branch
  is deleted. Before you publish, check both:
  `python3 tests/validate-no-private-data.py --branch NAME --pr-text FILE`.
  Use neutral branch names such as `release-4.3.0`, and sign in with your
  personal account: a work account shows its name on everything it opens.

## If you change a skill

- Update the relevant file in `skills/`
- Update or add the matching file in `commands/` if the skill is user-invocable
- Update routing or protocol references in `skills/core/SKILL.md` and affected skills
- If the change affects always-loaded harness files, keep the router card lean and move detailed workflow steps into `references/`
- Update [README.md](README.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) if the public surface changed
- Update [CHANGELOG.md](CHANGELOG.md)
- Run `python3 tests/validate-routing.py`
- Run `python3 tests/validate-docs.py`
- Run `python3 tests/validate-harness-budget.py`
- Keep the extension pre-flight block identical: edit
  `skills/core/references/preflight.md`, then run
  `python3 tests/validate-preflight.py --sync`
- Run `python3 tests/validate-skill-links.py`
- For a judgment-heavy skill (think, ideate, create, communicate, initiative),
  add or update its cases in `tests/evals/cases.json` and run
  `python3 tests/evals/run_evals.py --cases <ids>`. It calls the `claude` CLI
  against the plugin, the bare model, and a stripped variant, and a blind judge
  scores each against the rubric. A skill that stops beating the bare model is
  retired, not patched.

## If you change the board

- The page is `templates/board/index.html`: one file that loads nothing from elsewhere
  and carries no company's look. The helper side is `tools/board*.py`; what a run
  does is in `skills/board/`
- Look at it: `python3 tests/board/preview.py`, then open `.dev/board/demo.html` at phone
  and desktop width, light and dark
- Run `python3 tests/test_board_page.py` (needs Chrome) and
  `python3 mcp/tars-vault/tests/test_board.py`
- When the page looks different, make the pictures again with
  `python3 tests/board/screenshots.py` and look at each one
- Keep the light run light: `test_board_review.py` limits how much a run has to load

## If you change templates, schemas, or system files

- Keep `templates/`, `templates/system/schemas.yaml`, and the relevant skill instructions in sync (workspace system seeds live in `templates/system/`; the repository has no `_system/` folder)
- Living-note types list their fixed headings under `sections:` in `schemas.yaml`; the template's `##` headings must match exactly (`tests/validate-templates.py`). See `docs/KNOWLEDGE-MODEL.md` before adding a type or a write path: living notes are rewritten with `update_section`, never appended to.
- Update `_views/` if properties or tags used in bases changed
- Update [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) if folder structure or note types changed
- Run `python3 tests/validate-templates.py`
- Run `python3 tests/validate-frontmatter.py`

## If you change scripts or maintenance behavior

- Update the script under `scripts/`
- Update any skills that invoke or depend on that script
- Update [docs/BUILD.md](docs/BUILD.md) or `_system/schedule.md` when packaging or scheduled behavior changes
- Update [CHANGELOG.md](CHANGELOG.md)
- Run `python3 tests/validate-scripts.py`
- Run `python3 tests/validate-docs.py`
- Run `python3 tests/validate-framework-contracts.py` if helper tools, hooks, or routing contracts changed

## If you change integrations

- Use the core capability vocabulary and branch on `resolution` from `resolve_capability`; provider-specific behaviour belongs in a workspace extension (see [docs/EXTENSIONS.md](docs/EXTENSIONS.md))
- Provider names live only in `mcp/tars-vault/src/tars_vault/data/provider-catalog.yaml`; `validate-no-private-data.py` enforces this for skills, commands, hooks, templates, and helper code
- Update [docs/GETTING-STARTED.md](docs/GETTING-STARTED.md) if onboarding expectations changed
- Run `python3 tests/validate-docs.py`

## If you change release metadata or packaging

- Update `.claude-plugin/plugin.json`
- Update `.claude-plugin/marketplace.json` if the build flow no longer syncs what changed automatically
- Update [docs/BUILD.md](docs/BUILD.md)
- Update [CHANGELOG.md](CHANGELOG.md)
- Rebuild with `./build-plugin.sh`

## Local validation

Run these before publishing or merging significant framework changes:

```bash
python3 tests/validate-structure.py
python3 tests/validate-frontmatter.py
python3 tests/validate-references.py
python3 tests/validate-routing.py
python3 tests/validate-templates.py
python3 tests/validate-scripts.py
python3 tests/validate-docs.py
python3 tests/validate-harness-budget.py
python3 tests/validate-framework-contracts.py
python3 tests/validate-preflight.py
python3 tests/validate-no-private-data.py
python3 tests/test_extension_hooks.py
python3 tests/test_real_world_smoke.py
python3 tests/test_script_writes.py
python3 tests/validate-skill-links.py
python3 tests/validate-evals.py
```

`bash tests/run-all.sh --full` runs the validators; `bash scripts/regression-suite.sh`
runs everything CI runs. Before a release, also run the skill evaluations
(`python3 tests/evals/run_evals.py`).

If you touch packaging or release metadata, also run:

```bash
python3 scripts/validate-plugin.py
./build-plugin.sh
```
