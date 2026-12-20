# Changelog

## Unreleased

- Every note gets an `Imported from Google Keep` tag; `--no-import-tag` turns it off.
- Tags with " - " in them now use a single dash.
- Licensed under MIT (replaces the GPL-3.0 file from the GitHub initial commit).

## 0.1.0 - 2026-12-20

- First release: convert a Google Keep Takeout export into a Markdown zip for AFFiNE.
- Text, checklists (with checked state), labels, pinned flag, images, other attachments and saved links.
- Options: `--labels-as {tags,folders}`, `--include-trashed`, `--skip-archived`, `--dry-run`, `--verbose`.
- Summary accounts for every note file; the input folder is never modified.
