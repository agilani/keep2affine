import dataclasses
import unittest
from pathlib import Path

from helpers import SAMPLE_KEEP

from keep2affine.convert import asset_name, convert, note_title, sanitize_filename
from keep2affine.parser import Attachment, parse_keep_dir

NOTES = {n.source.stem: n for n in parse_keep_dir(SAMPLE_KEEP).notes}


class ConvertTest(unittest.TestCase):
    def test_plain_note_full_output(self):
        md, assets = convert(NOTES["plain"])
        self.assertEqual(md, (
            "# Shopping ideas\n\n"
            "Created: 2024-03-02 · Edited: 2024-05-11\n\n"
            "Line one\n\n"
            "\\# not a heading\n\n"
            "\\- not a bullet\n\n"
            "1\\. not a number\n\n"
            "\\> not a quote\n\n"
            "keep *this* as is\n"
        ))
        self.assertEqual(assets, [])

    def test_title_falls_back_to_first_line_max_60(self):
        title = note_title(NOTES["untitled"])
        self.assertEqual(title, "This first line is long enough that it must be cut at sixty")
        self.assertLessEqual(len(title), 60)

    def test_empty_note_gets_untitled_date(self):
        self.assertEqual(note_title(NOTES["empty"]), "Untitled 2024-03-02")
        md, _ = convert(NOTES["empty"])
        self.assertTrue(md.startswith("# Untitled 2024-03-02\n"))

    def test_checklist_keeps_checked_state(self):
        md, _ = convert(NOTES["checklist"])
        self.assertIn("- [x] milk\n- [ ] eggs\n", md)

    def test_tags_and_pinned_in_metadata(self):
        self.assertIn("Created: 2024-03-02 · Edited: 2024-05-11 · Tags: #Work #Side-Project\n",
                      convert(NOTES["labels"])[0])
        self.assertIn("· Pinned: true\n", convert(NOTES["pinned"])[0])

    def test_image_attachment_embedded_and_returned(self):
        md, assets = convert(NOTES["image"])
        self.assertIn("![](assets/whiteboard.png)\n", md)
        self.assertEqual([a.path.name for a in assets], ["whiteboard.png"])

    def test_asset_prefix_for_notes_in_folders(self):
        md, _ = convert(NOTES["image"], asset_prefix="../assets/")
        self.assertIn("![](../assets/whiteboard.png)", md)

    def test_non_image_is_link_and_quirk_uses_real_file(self):
        md, assets = convert(NOTES["jpeg_quirk"])
        self.assertIn("![](assets/beach.jpg)\n", md)
        self.assertIn("[memo.3gp](assets/memo.3gp)\n", md)
        self.assertEqual(len(assets), 2)

    def test_missing_attachment_noted_not_returned(self):
        md, assets = convert(NOTES["missing"])
        self.assertIn("(missing attachment: nothere.png)", md)
        self.assertEqual(assets, [])

    def test_annotations_become_links(self):
        md, _ = convert(NOTES["links"])
        self.assertIn("Links:\n- [Example \\[site\\]](https://example.com)\n"
                      "- [https://example.org/a](https://example.org/a)\n", md)


class FileNameTest(unittest.TestCase):
    def test_sanitize_drops_disallowed_characters(self):
        self.assertEqual(sanitize_filename("Café ☕ / plans: 2025?"), "Café plans 2025")

    def test_sanitize_empty_and_dots(self):
        self.assertEqual(sanitize_filename("☕☕"), "Untitled")
        self.assertEqual(sanitize_filename("..hidden."), "hidden")

    def test_sanitize_caps_length(self):
        self.assertEqual(len(sanitize_filename("a" * 300)), 110)

    def test_asset_name_has_no_spaces(self):
        att = Attachment("my photo.jpg", "image/jpeg", Path("/x/my photo.jpg"))
        self.assertNotIn(" ", asset_name(att))
        self.assertTrue(asset_name(att).endswith(".jpg"))

    def test_asset_name_keeps_clean_names(self):
        att = Attachment("1a2b.jpg", "image/jpeg", Path("/x/1a2b.jpg"))
        self.assertEqual(asset_name(att), "1a2b.jpg")

    def test_asset_names_stay_distinct_after_sanitizing(self):
        names = {asset_name(Attachment(n, "image/png", Path("/x", n)))
                 for n in ["😀.png", "🎉.png", "a b.png", "a_b.png"]}
        self.assertEqual(len(names), 4)


class EscapeTest(unittest.TestCase):
    def body(self, text):
        note = dataclasses.replace(NOTES["plain"], text=text)
        return convert(note)[0].split("\n\n")[2:]

    def test_code_fences_and_html_blocks_escaped(self):
        self.assertEqual(self.body("```\nx\n~~~\n<div>\na < b"),
                         ["\\```", "x", "\\~~~", "\\<div>", "a < b\n"])


if __name__ == "__main__":
    unittest.main()
