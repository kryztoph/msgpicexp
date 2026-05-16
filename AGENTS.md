# Repository Guidelines

## Project Structure & Module Organization

This repository is intentionally small:

- `messages_media_album.py` is the main CLI. It scans `~/Library/Messages/Attachments`, stages unique media, and can import into Apple Photos.
- `README.md` explains usage and permissions.
- `MESSAGES_MEDIA_ALBUM_PLAN.md` captures the original implementation plan.
- `.gitignore` excludes Python cache files and macOS metadata.

Keep new code in the root Python script unless the project grows enough to justify a package layout.

## Build, Test, and Development Commands

- `python3 messages_media_album.py --help` prints CLI options.
- `python3 messages_media_album.py --limit 25` runs a small scan against local Messages attachments.
- `python3 messages_media_album.py --import-to-photos` stages media and imports it into the `Messages Media` album.
- `python3 -m py_compile messages_media_album.py` checks syntax without touching Photos.

This project does not use a build system or external dependencies.

## Coding Style & Naming Conventions

Use Python 3.11+ conventions, 4-space indentation, and ASCII by default. Prefer standard library modules and clear, direct names such as `stage_media`, `hash_file`, and `DEFAULT_STAGING`. Keep CLI flags snake_case in code and kebab-case on the command line, for example `--rescan-existing`.

## Testing Guidelines

There is no formal test suite yet. For changes, verify with:

- `python3 -m py_compile messages_media_album.py`
- `python3 messages_media_album.py --source /private/tmp/... --staging /private/tmp/...`

Use temporary fixture directories under `/private/tmp` for repeatable local checks. When changing import behavior, confirm the script still handles permission failures cleanly.

## Commit & Pull Request Guidelines

No git history is present in this workspace, so there is no project-specific commit convention to follow. Use short, imperative commit messages such as `Add Photos import batching`. PRs should describe the behavior change, mention any macOS permission requirements, and include verification notes for staging and import flows.

## Security & Configuration Tips

The script reads user data from Messages and writes staged media to `~/Pictures/Messages Media Import`. Treat both as sensitive. Do not hardcode account-specific paths beyond the existing defaults, and avoid running import tests without confirming Photos access is expected.
