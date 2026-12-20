import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from helpers import SAMPLE_KEEP

from keep2affine.parser import parse_keep_dir


def by_title(result):
    return {n.title: n for n in result.notes}


class ParseSampleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = parse_keep_dir(SAMPLE_KEEP)
        cls.notes = by_title(cls.result)

    def test_counts_every_json_file(self):
        self.assertEqual(self.result.json_files, 17)
        self.assertEqual(len(self.result.notes), 15)
        self.assertEqual(sorted(p.name for p, _ in self.result.invalid), ["broken.json", "notanote.json"])

    def test_timestamps_are_timezone_aware(self):
        note = self.notes["Shopping ideas"]
        self.assertEqual(note.created, datetime(2024, 3, 2, 12, 0, 0, 123456, tzinfo=timezone.utc))
        self.assertEqual(note.edited, datetime(2024, 5, 11, 12, tzinfo=timezone.utc))

    def test_checklist_keeps_checked_state(self):
        self.assertEqual(self.notes["Groceries"].checklist, [("milk", True), ("eggs", False)])

    def test_labels_flags_and_annotations(self):
        self.assertEqual(self.notes["Work note"].labels, ["Work", "Side Project"])
        self.assertTrue(self.notes["Old junk"].trashed)
        self.assertTrue(self.notes["Done project"].archived)
        self.assertTrue(self.notes["Important"].pinned)
        links = self.notes["Reading list"].annotations
        self.assertEqual([(a.title, a.url) for a in links],
                         [("Example [site]", "https://example.com"), ("", "https://example.org/a")])

    def test_attachment_resolved_to_file(self):
        att = self.notes["Whiteboard"].attachments[0]
        self.assertEqual(att.path, SAMPLE_KEEP / "whiteboard.png")
        self.assertEqual(att.mimetype, "image/png")

    def test_jpeg_extension_quirk_falls_back_to_same_stem(self):
        att = self.notes["Holiday"].attachments[0]
        self.assertEqual(att.path, SAMPLE_KEEP / "beach.jpg")

    def test_missing_attachment_is_warning_not_crash(self):
        att = self.notes["Lost photo"].attachments[0]
        self.assertIsNone(att.path)
        self.assertTrue(any("nothere.png" in w for w in self.result.warnings))

    def test_known_html_fields_do_not_warn(self):
        self.assertFalse(any("textContentHtml" in w for w in self.result.warnings))


class ParseEdgeCasesTest(unittest.TestCase):
    def write(self, d, name, data):
        Path(d, name).write_text(json.dumps(data), encoding="utf-8")

    def test_unknown_field_warned_once(self):
        with tempfile.TemporaryDirectory() as d:
            for i in range(2):
                self.write(d, f"n{i}.json", {"title": "t", "textContent": "x",
                                             "userEditedTimestampUsec": 1, "newField": 1})
            result = parse_keep_dir(Path(d))
        self.assertEqual(len(result.notes), 2)
        self.assertEqual(sum("newField" in w for w in result.warnings), 1)

    def test_missing_created_falls_back_to_edited(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "n.json", {"title": "t", "userEditedTimestampUsec": 1_000_000})
            note = parse_keep_dir(Path(d)).notes[0]
        self.assertEqual(note.created, note.edited)

    def test_attachment_outside_keep_dir_is_not_resolved(self):
        with tempfile.TemporaryDirectory() as root:
            keep = Path(root, "Keep")
            keep.mkdir()
            Path(root, "secret.txt").write_text("s")
            Path(keep, "link.txt").symlink_to(Path(root, "secret.txt"))
            names = ["../secret.txt", str(Path(root, "secret.txt")), "link.txt", "../secret.jpeg"]
            self.write(keep, "n.json", {"title": "t", "userEditedTimestampUsec": 1,
                                        "attachments": [{"filePath": n, "mimetype": "text/plain"}
                                                        for n in names]})
            note = parse_keep_dir(keep).notes[0]
        self.assertEqual([a.path for a in note.attachments], [None] * 4)

    def test_out_of_range_timestamp_is_invalid_not_crash(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "n.json", {"title": "t", "userEditedTimestampUsec": 10**18})
            result = parse_keep_dir(Path(d))
        self.assertEqual(len(result.invalid), 1)

    def test_null_fields_and_junk_list_items_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "n.json", {"title": "t", "userEditedTimestampUsec": 1, "labels": None,
                                     "color": None, "textContent": None,
                                     "annotations": [{"title": "a", "url": "u"}, "junk"]})
            result = parse_keep_dir(Path(d))
        note = result.notes[0]
        self.assertEqual((note.labels, note.color, note.text), ([], "", ""))
        self.assertEqual(len(note.annotations), 1)
        self.assertTrue(any("annotations" in w for w in result.warnings))

    def test_uppercase_json_extension_counted(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "n.JSON", {"title": "t", "userEditedTimestampUsec": 1})
            result = parse_keep_dir(Path(d))
        self.assertEqual((result.json_files, len(result.notes)), (1, 1))

    def test_boolean_timestamp_is_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "n.json", {"title": "t", "userEditedTimestampUsec": True})
            result = parse_keep_dir(Path(d))
        self.assertEqual(len(result.invalid), 1)

    def test_wrong_typed_field_is_invalid_not_crash(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "n.json", {"title": "t", "userEditedTimestampUsec": 1, "labels": "oops"})
            result = parse_keep_dir(Path(d))
        self.assertEqual(len(result.notes), 0)
        self.assertEqual(len(result.invalid), 1)


if __name__ == "__main__":
    unittest.main()
