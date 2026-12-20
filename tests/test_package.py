import dataclasses
import hashlib
import os
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path

from helpers import SAMPLE_KEEP

from keep2affine.package import Options, plan_export, write_zip
from keep2affine.parser import parse_keep_dir


def notes():
    return parse_keep_dir(SAMPLE_KEEP).notes


def paths(plan):
    return {e.zip_path for e in plan.entries}


def snapshot(folder: Path):
    return {p: (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
            for p in sorted(folder.rglob("*"))}


class PlanTest(unittest.TestCase):
    def test_default_layout(self):
        plan = plan_export(notes(), Options())
        self.assertEqual(len(plan.entries), 14)
        self.assertEqual(plan.skipped_trashed, 1)
        self.assertEqual(plan.skipped_archived, 0)
        self.assertIn("Archive/Done project.md", paths(plan))
        self.assertIn("Café plans 2025.md", paths(plan))
        self.assertNotIn("Old junk.md", paths(plan))

    def test_same_title_gets_numeric_suffix(self):
        self.assertLessEqual({"Meeting.md", "Meeting 2.md"}, paths(plan_export(notes(), Options())))

    def test_collisions_ignore_case(self):
        a, b = [n for n in notes() if n.source.stem in ("plain", "labels")]
        plan = plan_export([dataclasses.replace(a, title="Note"),
                            dataclasses.replace(b, title="NOTE")], Options())
        self.assertEqual(paths(plan), {"Note.md", "NOTE 2.md"})

    def test_include_trashed_and_skip_archived(self):
        plan = plan_export(notes(), Options(include_trashed=True, skip_archived=True))
        self.assertIn("Trash/Old junk.md", paths(plan))
        self.assertNotIn("Archive/Done project.md", paths(plan))
        self.assertEqual((plan.skipped_trashed, plan.skipped_archived), (0, 1))

    def test_labels_as_folders_rewrites_asset_paths(self):
        image = next(n for n in notes() if n.title == "Whiteboard")
        plan = plan_export([dataclasses.replace(image, labels=["Pics: 2024"])],
                           Options(labels_as="folders"))
        entry = plan.entries[0]
        self.assertEqual(entry.zip_path, "Pics 2024/Whiteboard.md")
        self.assertIn("![](../assets/whiteboard.png)", entry.markdown)

    def test_assets_collected_once(self):
        plan = plan_export(notes(), Options())
        self.assertEqual(sorted(plan.assets), ["beach.jpg", "memo.3gp", "whiteboard.png"])


    def test_label_folders_avoid_special_and_empty_names(self):
        by_stem = {n.source.stem: n for n in notes()}
        a, b = by_stem["plain"], by_stem["labels"]
        plan = plan_export([dataclasses.replace(a, labels=["archive"]),
                            dataclasses.replace(b, labels=["☕"])], Options(labels_as="folders"))
        self.assertEqual(paths(plan), {"archive label/Shopping ideas.md", "Work note.md"})


    def test_import_tag_does_not_pick_label_folder(self):
        note = next(n for n in notes() if n.source.stem == "plain")
        plan = plan_export([note], Options(labels_as="folders", import_tag="Imported"))
        self.assertEqual(paths(plan), {"Shopping ideas.md"})
        self.assertIn("Tags: #Imported", plan.entries[0].markdown)


class WriteZipTest(unittest.TestCase):
    def test_old_attachment_dates_and_file_mode(self):
        with tempfile.TemporaryDirectory() as d:
            keep = Path(d, "Keep")
            keep.mkdir()
            Path(keep, "old.png").write_bytes(b"x")
            os.utime(Path(keep, "old.png"), (0, 0))
            Path(keep, "n.json").write_text(
                '{"title": "t", "userEditedTimestampUsec": 1, '
                '"attachments": [{"filePath": "old.png", "mimetype": "image/png"}]}')
            out = Path(d, "out.zip")
            write_zip(plan_export(parse_keep_dir(keep).notes, Options()), out)
            umask = os.umask(0)
            os.umask(umask)
            self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o666 & ~umask)
            self.assertIn("assets/old.png", zipfile.ZipFile(out).namelist())

    def test_zip_contents_and_mtime(self):
        plan = plan_export(notes(), Options())
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, "out.zip")
            write_zip(plan, out)
            with zipfile.ZipFile(out) as zf:
                names = set(zf.namelist())
                info = zf.getinfo("Groceries.md")
                body = zf.read("Groceries.md").decode("utf-8")
        self.assertLessEqual({"assets/whiteboard.png", "assets/beach.jpg", "Meeting 2.md"}, names)
        self.assertEqual(len([n for n in names if n.endswith(".md")]), 14)
        self.assertIn("- [x] milk", body)
        entry = next(e for e in plan.entries if e.zip_path == "Groceries.md")
        self.assertEqual(info.date_time, entry.edited.astimezone().timetuple()[:6])

    def test_dates_beyond_zip_range_are_clamped(self):
        note = next(n for n in notes() if n.title == "Groceries")
        future = note.edited.replace(year=2200)
        plan = plan_export([dataclasses.replace(note, edited=future)], Options())
        with tempfile.TemporaryDirectory() as d:
            write_zip(plan, Path(d, "out.zip"))
            self.assertEqual(zipfile.ZipFile(Path(d, "out.zip")).getinfo("Groceries.md").date_time[0], 2107)

    def test_input_folder_untouched(self):
        before = snapshot(SAMPLE_KEEP)
        with tempfile.TemporaryDirectory() as d:
            write_zip(plan_export(notes(), Options(include_trashed=True)), Path(d, "out.zip"))
        self.assertEqual(snapshot(SAMPLE_KEEP), before)


if __name__ == "__main__":
    unittest.main()
