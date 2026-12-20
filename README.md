# keep2affine

Convert a Google Keep export (Google Takeout) into a zip of Markdown files and
images that a self-hosted AFFiNE workspace can import with its built-in
Markdown import. AFFiNE has no Google Keep importer; this fills the gap without
touching AFFiNE itself.

Python 3.10+, standard library only. The input folder is only read, never changed.

## 1. Install

You need Python 3.10 or newer (`python3 --version`). Then install the
`keep2affine` command straight from GitHub with one of:

```sh
uv tool install git+https://github.com/agilani/keep2affine     # uv
pipx install git+https://github.com/agilani/keep2affine         # pipx
pip install git+https://github.com/agilani/keep2affine          # plain pip
```

Check it works: `keep2affine --version`.

## 2. Export your notes from Google

1. Go to <https://takeout.google.com>, click **Deselect all**, tick **Keep**, and create the export.
2. Download the zip(s) when Google emails you. Large exports come as several
   zips (`takeout-...-001.zip`, `takeout-...-002.zip`): unzip them all into the
   **same** folder.
3. Unzip by double-clicking the file (Finder or Windows Explorer). On macOS the
   command-line `unzip` can fail on notes with accented or emoji titles; Finder
   does not.
4. You need the `Takeout/Keep/` folder: one `.json` per note plus image and audio files.

## 3. Run the tool

```sh
keep2affine ~/Downloads/Takeout/Keep -o keep.zip
```

On Windows: `keep2affine %USERPROFILE%\Downloads\Takeout\Keep -o keep.zip`.

It prints a summary. Converted plus skipped always equals notes found, so
nothing is lost silently:

```text
Notes found:        100
Converted:          100
Skipped:            0 (trashed 0, archived 0, invalid 0)
Attachments copied: 10
Warnings:           0
Wrote /Users/you/keep.zip
```

Warnings list missing attachments and files that are not Keep notes. Use
`--dry-run` to see the summary without writing anything.

### Options

| Option | Effect |
|---|---|
| `-o, --output FILE` | Zip to write (default `keep2affine.zip`). Must be outside the input folder. |
| `--labels-as tags` | Default. Labels become a `Tags: #label` line in each note. |
| `--labels-as folders` | Also put each note in a folder named after its first label. |
| `--include-trashed` | Export trashed notes too, into `Trash/`. Skipped by default. |
| `--skip-archived` | Leave out archived notes. By default they go into `Archive/`. |
| `--no-import-tag` | Don't add the `Imported from Google Keep` tag. By default every note gets it (shown as `#Imported-from-Google-Keep`), so imported notes are easy to find. |
| `--dry-run` | Print the summary, write nothing. |
| `--verbose` | List every note and its path in the zip. |

### What a note looks like

```markdown
# Groceries

Created: 2024-03-02 · Edited: 2024-05-11 · Tags: #Home #Imported-from-Google-Keep · Pinned: true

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

## 4. Import into AFFiNE

1. **Make a small test zip first.** Copy about 20 notes into a new folder: each
   note's `.json` file plus the image files it uses (mix in a checklist and a
   note with an image). Run the tool on that folder: `keep2affine test-notes -o test.zip`.
2. In your workspace open **All docs**, then the import option (under the **New page** menu in some versions).
3. Choose **Markdown** (the zip/with-media variant) and upload `test.zip`.
4. Check headings, checkboxes, images and links.
5. If it looks right, import the full zip. If AFFiNE struggles with a very large
   zip, run the tool on a few smaller folders of notes and import them one by one.
6. Every imported note has the tag `#Imported-from-Google-Keep`, so you can find
   them all in AFFiNE. If AFFiNE doesn't pick up the `Tags:` line or folders,
   re-apply tags or collections in AFFiNE.

## Troubleshooting

| Message | What to do |
|---|---|
| `error: ... is not a directory` | Point the tool at the `Takeout/Keep` folder itself, not the zip or `Takeout/`. |
| `error: the output zip must not be inside the input folder` | Write the zip somewhere else, e.g. `-o ~/keep.zip`. |
| `attachment not found` warning | The image is missing from the export; the note gets a `(missing attachment: ...)` line. Check all Takeout zips were unzipped into the same folder. |
| `invalid note` warning | That `.json` file is not a Keep note or is damaged; it is counted as skipped. |

## Known limitations

- Checklist indentation, colors, reminders and collaborators are not in the
  export or not supported by AFFiNE, so they are not kept.
- Leading spaces on a line are dropped (they would turn into code blocks).
- With `--labels-as folders` a note with several labels goes into the folder of its first label.
- AFFiNE may show the title twice (document title from the file name, plus the `#` heading).

## Development

```sh
git clone https://github.com/agilani/keep2affine && cd keep2affine
python3 -m unittest discover -s tests
PYTHONPATH=src python3 -m keep2affine examples/Takeout/Keep --dry-run   # run from source
```

`examples/Takeout/Keep/` is a fake export used by the tests. Never commit a real export.

## Disclaimer

This software is provided "as is", without warranty of any kind, express or
implied. To the fullest extent permitted by law, the author accepts no
responsibility or liability for any loss of data, damage, or other harm arising
from the use of, or inability to use, this tool, including but not limited to
lost, altered or incorrectly imported notes. You use it entirely at your own
risk. Keep your original Google Takeout export and back up your AFFiNE
workspace before importing. See [LICENSE](LICENSE) for the full terms.

keep2affine is an independent project. It is not affiliated with, endorsed by,
or supported by Google or the AFFiNE project. Google Keep and Google Takeout
are trademarks of Google LLC; AFFiNE is a trademark of its respective owner.

## AI disclosure

This tool was written with the help of Claude, an AI model made by Anthropic,
used through Claude Code. Claude wrote most of the code, tests and
documentation under the author's direction; the author set the requirements,
made the design decisions and tested the result on a real export. The code is
covered by an automated test suite, but like any software it may contain
errors. Please review it and report issues on GitHub.

## License

MIT. See [LICENSE](LICENSE).
