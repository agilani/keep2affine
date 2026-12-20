# keep2affine

Convert a Google Keep export (Google Takeout) into a zip of Markdown files and
images that a self-hosted AFFiNE workspace can import with its built-in
Markdown import. AFFiNE has no Google Keep importer; this fills the gap without
touching AFFiNE itself.

Python 3.10+, standard library only. The input folder is only read, never changed.

## 1. Export your notes from Google

1. Go to <https://takeout.google.com>, click **Deselect all**, tick **Keep**, and create the export.
2. Download and unzip it. You need the `Takeout/Keep/` folder: one `.json` per
   note plus image and audio files.

## 2. Run the tool

```sh
# from this folder, no install needed
PYTHONPATH=src python3 -m keep2affine ~/Downloads/Takeout/Keep -o keep.zip

# or install the command
uv tool install .        # or: pip install .
keep2affine ~/Downloads/Takeout/Keep -o keep.zip
```

Try it on the fake sample export first:

```sh
PYTHONPATH=src python3 -m keep2affine examples/Takeout/Keep --dry-run
```

### Options

| Option | Effect |
|---|---|
| `-o, --output FILE` | Zip to write (default `keep2affine.zip`). Must be outside the input folder. |
| `--labels-as tags` | Default. Labels become a `Tags: #label` line in each note. |
| `--labels-as folders` | Also put each note in a folder named after its first label. |
| `--include-trashed` | Export trashed notes too, into `Trash/`. Skipped by default. |
| `--skip-archived` | Leave out archived notes. By default they go into `Archive/`. |
| `--no-import-tag` | Don't add the `Imported from Google Keep - <time>` tag. By default every note gets it (shown as `#Imported-from-Google-Keep-2026-12-20-2207`, same time for the whole run), so one import is easy to find or undo. |
| `--dry-run` | Print the summary, write nothing. |
| `--verbose` | List every note and its path in the zip. |

The summary accounts for every `.json` file: converted + skipped (trashed,
archived, invalid) always equals notes found. Missing attachments and
unreadable files are listed as warnings.

### What a note looks like

```markdown
# Groceries

Created: 2024-03-02 · Edited: 2024-05-11 · Tags: #Home #Imported-from-Google-Keep-2026-12-20-2207 · Pinned: true

- [x] milk
- [ ] eggs

![](assets/photo.jpg)

Links:
- [Example](https://example.com)
```

- No title: the first line (max 60 characters) is used; an empty note becomes `Untitled <date>`.
- Each Keep line becomes its own paragraph so line breaks survive.
- Lines that Markdown would read as structure (`# `, `- `, `1. `, `>`) are escaped.
- Images are embedded; other attachments (audio) become links. All files go in `assets/`.
- The zip entry's date is the note's last-edited date.

## 3. Import into AFFiNE

1. In your workspace open **All docs**, then the import option (under the **New page** menu in some versions).
2. Choose **Markdown** (the zip/with-media variant) and upload a **small test zip first**.
3. Check headings, checkboxes, images and links.
4. If it looks right, import the full zip. For a very large export, run the tool
   once per label (or split the zip) and import in batches.
5. If AFFiNE doesn't pick up the `Tags:` line or folders, re-apply tags or collections in AFFiNE.

## Known limitations

- Checklist indentation, colors, reminders and collaborators are not in the
  export or not supported by AFFiNE, so they are not kept.
- Leading spaces on a line are dropped (they would turn into code blocks).
- With `--labels-as folders` a note with several labels goes into the folder of its first label.
- AFFiNE may show the title twice (document title from the file name, plus the `#` heading).

## Development

```sh
python3 -m unittest discover -s tests
```

`examples/Takeout/Keep/` is a fake export used by the tests. Never commit a real export.
