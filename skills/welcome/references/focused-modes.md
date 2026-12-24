# Welcome: focused modes

Each mode changes one thing in an existing workspace and leaves identity,
memory, journal, integrations and scheduled jobs alone. None reruns first
setup or re-asks onboarding questions.

## `--continue-setup`

Also for "continue TARS setup", "finish setup", "add integrations", "add
people", "add initiatives". Read `_system/maturity.yaml` (`read_system_file`)
and offer one menu of what is still open:

```text
Deferred setup still available:
1. Set up your day board
2. Connect calendar, mail and tasks
3. Add key people
4. Add focus areas and initiatives
5. Configure briefings and maintenance
6. Add brand context
7. Enable Obsidian browsing
8. Mark setup complete for now
```

Run only the chosen module, then mark it done in `_system/maturity.yaml`
(`deferred_setup.modules`). Item 1 is
`skills/board/references/setup.md`; item 5 is `--setup-schedules`
(`references/schedules.md`); item 6 starts from
`templates/brand-guidelines.md`; item 7 is `--enable-obsidian`. People, focus
areas and initiatives go through the normal review gates (core → "Review gates
and autonomy tiers"); initiatives are background notes without status.

## `--enable-obsidian`

For a Claude-first user who wants Obsidian as an optional browser. Idempotent.

1. Read `_system/install.yaml`.
2. Confirm the Obsidian folder; default to `workspace_path`. It must be the
   same workspace folder.
3. Refresh the views:
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/refresh-obsidian-views.py --vault <workspace_path> --apply`
   (add `--keep-views` when the user passed it). The script finds views from
   an older plugin version by their `# generated-by: tars <version>` header,
   backs every existing `.base` up to `_views/.attic/<timestamp>/` before
   regenerating, only reports staleness with `--keep-views`, and is safe when
   `_views/` does not exist yet.
4. Update only `workspace_type: obsidian`, `obsidian_enabled: true`,
   `obsidian_vault_path: "<workspace_path>"`, `last_session_at: "<now>"`.

Confirm: "Obsidian browsing is enabled for this workspace. Existing memory,
journal, schedules, and integrations were left untouched." When views were
regenerated, add: " I refreshed N Obsidian view(s); your previous views are
backed up under `_views/.attic/`." When `--keep-views` left stale views, add
instead: " I left your existing Obsidian views in place. Run
`/welcome --enable-obsidian` without `--keep-views` to refresh them when you're
ready."

## `--disable-obsidian`

1. Read `_system/install.yaml`.
2. Update only `workspace_type: headless`, `obsidian_enabled: false`,
   `last_session_at: "<now>"`. Leave `_views/` and Obsidian metadata in place.

Confirm: "TARS is now Claude-first. Existing data remains in the same
workspace."

## `--relocate`

The workspace folder moved.

1. Read `_system/install.yaml` and compare the recorded `workspace_path` with
   the active workspace.
2. Ask for confirmation.
3. Update only `workspace_path`, the backward-compatible `vault_path`, and
   `last_session_at`.

Do not re-scaffold, do not ask onboarding questions, do not rewrite
`_system/config.md`.

## `--change-persona`

1. Read the current persona from `_system/install.yaml`.
2. Show the seven-persona menu from first-run setup with the current choice
   marked.
3. Update only persona-derived config fields.
4. Append one line to `_system/changelog/YYYY-MM-DD.md`.

Confirm: "Persona changed from X to Y. Existing identity, memory, schedule, and
integrations were left untouched." Never touch `tars-user-name`,
`tars-user-title`, `tars-user-company`, memory, journal, integrations or
scheduled jobs.
