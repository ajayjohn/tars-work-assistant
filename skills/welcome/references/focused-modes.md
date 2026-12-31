# Welcome: focused modes

Each mode changes one thing in an existing workspace and leaves identity,
memory, journal, integrations and scheduled jobs alone. None reruns first
setup or re-asks onboarding questions.

## `--connect`

Also for "connect my <tool> to TARS", "TARS can't see my <tool>", "add a
connection". Takes one tool from where it is to Working, or to a named reason.

1. `setup_status`: find the tool's row in the `tools` step. When it is `working`
   and the owner did not say it is wrong, tell them when it was last read and stop.
2. `missing` or `needs_you`: `references/connections.md`, "Find what is there",
   then "Prove each one". No connector for it: `references/build-connection.md`.
3. `broken`: "When a read fails" in the same file, starting with its `evidence`.
4. For chats, ask which ones TARS may read before the first read.
5. End with one line: what TARS can see now, and "say 'refresh my board'" when
   there is a board.

"Let TARS read the <name> chat" and "stop reading it": read `messages.scope`, show
the list as it will be, and write it on a yes. A chat an extension lists stays in
until its `scope` drops it too; say so.

"Stop using <tool> with TARS": ask once, then
`uninstall_extension(extension_id, approved=true)`, which archives the folder. For
a ready-made connection there is nothing to remove here: mark it not used
(`skip`) and say where Claude's own connector is turned off.

## `--continue-setup`

Also for "continue TARS setup", "finish setup", "add people", "add initiatives",
"set up my people", "set up my focus areas", "tell TARS what it can't see".

Call `setup_status`. A phrase that names a step goes straight to it. Otherwise
show what is done in one line and the open steps as a short menu, recommended
one (`next`) first, each with what it gives. Add these only when asked for "more":
brand context (starts from `templates/brand-guidelines.md`) and Obsidian browsing
(`--enable-obsidian`).

- Run only the chosen step, then call `setup_status` again. Never mark a step
  done yourself: it is done when its evidence is there.
- "Not now": `skip`, with what they lose. "Stop asking": `dismiss`. A step that
  was dismissed is not offered again; `reset` brings it back when they ask.
- Notes for people, focus areas and initiatives go through the normal review
  gates (core → "Review gates and autonomy tiers"); initiatives are background
  notes without status.

## `--enable-obsidian`

For a user who wants Obsidian as an optional browser. Idempotent. First setup
never asks about it: if they don't know what Obsidian is, leave it disabled.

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
