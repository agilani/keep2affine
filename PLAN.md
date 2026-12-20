# Plan: keep2affine - Google Keep to AFFiNE importer

## Goal

Build a command-line tool that converts a Google Takeout export of Google Keep into a zip of Markdown files plus assets. The zip can be imported into a self-hosted AFFiNE workspace through AFFiNE's existing Markdown import. AFFiNE has no native Google Keep importer, and its plugin system is still unstable, so this tool is the supported path.

The tool does not touch AFFiNE directly. It only produces files that AFFiNE's own importer accepts.

## Decisions (defaults, change if needed)

| Topic | Default |
|---|---|
| Language | Python 3.10+, standard library only |
| CLI name | `keep2affine` |
| Labels | Written as a `Tags:` line; optional `--labels-as folders` puts notes in a folder per label |
| Trashed notes | Skipped unless `--include-trashed` |
| Archived notes | Included, placed in an `Archive/` folder, unless `--skip-archived` |
| Pinned notes | Marked with `Pinned: true` in the metadata block |
| Dates | Original created/edited dates kept in a metadata block and in file mtime |
| Output | One zip containing `.md` files and an `assets/` folder |

## Input format (Google Takeout, Keep)

- Takeout produces `Takeout/Keep/` with one `.json` file per note, an `.html` copy of each note, attachment files (images, audio), and `Labels.txt`.
- Verify the real structure against the user's actual export before coding. Do not rely only on this list. Fields to expect in each JSON note:
  - `title`, `textContent`
  - `listContent`: list of `{text, isChecked}` for checklist notes
  - `labels`: list of `{name}`
  - `isTrashed`, `isArchived`, `isPinned`
  - `color`
  - `attachments`: list of `{filePath, mimetype}`
  - `annotations`: saved links with title and URL
  - `createdTimestampUsec`, `userEditedTimestampUsec`
- Known limitation: checklist indentation is not exported, so all checklist items are top-level.
- A note has either `textContent` or `listContent`, occasionally both. Handle both.

## Output format per note

```markdown
# <title or fallback>

Created: 2024-03-02 · Edited: 2024-05-11 · Tags: #label1 #label2 · Pinned: true

<body text, or checklist items as - [ ] / - [x]>

![](assets/<attachment file>)

Links:
- [Annotation title](https://example.com)
```

Rules:
- Missing title: use the first line of text (max 60 chars); if the note is empty, use `Untitled <created date>`.
- File names: sanitize to letters, digits, spaces, `.`, `_`, `-`. Add a numeric suffix on collisions. Keep names under 120 chars.
- Escape Markdown characters in body text only where they would change meaning (leading `#`, `-`, `1.`, `>`). Do not over-escape.
- Image attachments become `![](...)`. Other attachments become a normal link.
- Copy attachments into `assets/` and rewrite paths relative to each note.

## Steps

### 1. Project setup
- Create `keep2affine/` with `pyproject.toml`, `src/keep2affine/`, `tests/`, `README.md`.
- Entry point: `python -m keep2affine <takeout_keep_dir> -o out.zip`.
- Options: `--labels-as {tags,folders}`, `--include-trashed`, `--skip-archived`, `--dry-run`, `--verbose`.

### 2. Parser (`parser.py`)
- Walk the Keep directory, load each `.json`, return a typed `Note` dataclass.
- Skip files that are not valid Keep notes, and log them.
- Convert microsecond timestamps to timezone-aware datetimes.
- Collect warnings (missing attachment, unknown fields) instead of crashing.

### 3. Converter (`convert.py`)
- Pure function: `Note` to Markdown string plus the list of assets used.
- Implement the output rules above.
- Keep it free of file I/O so it is easy to test.

### 4. Packager (`package.py`)
- Decide the path of each note (root, label folder, or `Archive/`).
- Resolve file name collisions.
- Copy assets, set file mtime from the edited date, write the zip.

### 5. CLI and report (`cli.py`)
- Wire the options together.
- Print a summary: notes found, converted, skipped (trashed, archived, invalid), attachments copied, warnings.
- `--dry-run` prints the summary without writing the zip.

### 6. Tests (`tests/`)
Create small fixture notes covering:
- plain text note with title
- note without title
- checklist note (checked and unchecked items)
- note with labels
- note with image attachment and one with a missing attachment
- trashed, archived and pinned notes
- note with annotations (links)
- note with special characters and emoji in the title
- two notes with the same title

Test the converter, the file name sanitizer, the collision handling, and the CLI summary counts.

### 7. Real-data check
- Run against the user's real Takeout export (never commit it).
- Verify that the converted count plus skipped count equals the number of JSON files.
- Spot-check 10 notes by eye against the originals.

### 8. Import into AFFiNE
1. In the self-hosted AFFiNE workspace, go to All docs and open the import option (under the New page menu in some versions).
2. Choose Markdown and upload a **small test zip first** (about 20 notes, include checklists and images).
3. Check headings, checkboxes, images and links render correctly.
4. If the test is good, import the full zip. If the zip is large, split it into batches by label.
5. After the import, re-apply tags or collections in AFFiNE if folder or tag lines were not picked up.

### 9. Document and tidy
- README: how to export from Takeout, how to run the tool, the options, known limitations, how to import into AFFiNE.
- Add a `CHANGELOG.md` and a sample (fake) Takeout folder for the README.

## Acceptance criteria

- Running the tool on a Takeout export produces a zip that AFFiNE imports without errors.
- No note is silently lost: the summary accounts for every JSON file.
- Checklists keep their checked state.
- Images appear in the imported docs.
- The tool never modifies the input folder.
- All tests pass; the tool needs no third-party packages.

## Out of scope (for now)

- Writing directly to AFFiNE through its server API or Yjs documents (fragile across versions).
- Contributing a native "Google Keep" importer to the AFFiNE repository. This can be a follow-up that reuses `parser.py` and `convert.py`; the existing Notion and Obsidian importers in the AFFiNE repo are the pattern to follow.
- Restoring Keep colors, reminders, collaborators or checklist indentation (not available in the export, or not supported by AFFiNE).

## Notes for Claude

- Work in small steps: parser first, then converter with tests, then packaging and CLI.
- Ask before adding any dependency.
- Do not commit or print the contents of the user's real notes. Use only fake fixtures in tests and examples.
- If the real Takeout structure differs from the assumptions above, update this plan before continuing.