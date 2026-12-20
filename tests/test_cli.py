import contextlib
import io
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

from helpers import SAMPLE_KEEP

from keep2affine.cli import main


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


def count(label, text):
    return int(re.search(rf"^{label}:\s+(\d+)", text, re.M).group(1))


class CliTest(unittest.TestCase):
    def test_summary_accounts_for_every_json_file(self):
        with tempfile.TemporaryDirectory() as d:
            code, out, _ = run(SAMPLE_KEEP, "-o", Path(d, "out.zip"))
            self.assertTrue(Path(d, "out.zip").exists())
        self.assertEqual(code, 0)
        self.assertEqual(count("Notes found", out), 17)
        self.assertEqual(count("Converted", out), 14)
        self.assertIn("Skipped:            3 (trashed 1, archived 0, invalid 2)", out)
        self.assertEqual(count("Attachments copied", out), 3)
        self.assertIn("attachment not found: nothere.png", out)
        self.assertIn("invalid note: broken.json", out)

    def test_options_change_counts(self):
        _, out, _ = run(SAMPLE_KEEP, "--dry-run", "--include-trashed", "--skip-archived")
        self.assertEqual(count("Converted", out), 14)
        self.assertIn("(trashed 0, archived 1, invalid 2)", out)

    def test_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            code, out, _ = run(SAMPLE_KEEP, "-o", Path(d, "out.zip"), "--dry-run")
            self.assertFalse(Path(d, "out.zip").exists())
        self.assertEqual(code, 0)
        self.assertIn("Dry run", out)

    def test_labels_as_folders(self):
        with tempfile.TemporaryDirectory() as d:
            run(SAMPLE_KEEP, "-o", Path(d, "out.zip"), "--labels-as", "folders")
            names = zipfile.ZipFile(Path(d, "out.zip")).namelist()
        self.assertIn("Work/Work note.md", names)

    def test_verbose_lists_each_note(self):
        _, out, _ = run(SAMPLE_KEEP, "--dry-run", "--verbose")
        self.assertIn("checklist.json -> Groceries.md", out)

    def test_missing_input_dir_fails(self):
        code, _, err = run("/nonexistent/keep", "--dry-run")
        self.assertEqual(code, 1)
        self.assertIn("not a directory", err)

    def test_write_error_is_a_clean_message(self):
        with tempfile.TemporaryDirectory() as d:
            code, _, err = run(SAMPLE_KEEP, "-o", d)  # a folder, not a file
        self.assertEqual(code, 1)
        self.assertIn("error: could not write", err)

    def test_import_tag_added_to_every_note_by_default(self):
        with tempfile.TemporaryDirectory() as d:
            run(SAMPLE_KEEP, "-o", str(Path(d, "o.zip")))
            zf = zipfile.ZipFile(Path(d, "o.zip"))
            docs = [zf.read(n).decode() for n in zf.namelist() if n.endswith(".md")]
        pattern = r"#Imported-from-Google-Keep-\d{4}-\d{2}-\d{2}-\d{4}\b"
        self.assertTrue(docs and all(re.search(pattern, md) for md in docs))

    def test_no_import_tag_flag(self):
        with tempfile.TemporaryDirectory() as d:
            run(SAMPLE_KEEP, "-o", str(Path(d, "o.zip")), "--no-import-tag")
            zf = zipfile.ZipFile(Path(d, "o.zip"))
            docs = [zf.read(n).decode() for n in zf.namelist() if n.endswith(".md")]
        self.assertFalse(any("Imported-from-Google-Keep" in md for md in docs))

    def test_refuses_output_inside_input(self):
        code, _, err = run(SAMPLE_KEEP, "-o", SAMPLE_KEEP / "out.zip")
        self.assertEqual(code, 1)
        self.assertIn("inside the input folder", err)
        self.assertFalse((SAMPLE_KEEP / "out.zip").exists())


if __name__ == "__main__":
    unittest.main()
