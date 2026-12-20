"""Turn a ``Note`` into Markdown. Pure functions, no file I/O."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from pathlib import Path

from .parser import Attachment, Note

TITLE_MAX = 60
FILENAME_MAX = 110  # leaves room for " 999.md" under 120 chars

# Line starts that Markdown would read as structure: heading, quote, bullet,
# numbered item, thematic break, code fence, HTML block, link definition.
_BLOCK_START = re.compile(
    r"#{1,6}(?=\s|$)|>|[-*+](?=\s|$)|\d+(?=[.)](?:\s|$))|([-*_])(?:\s*\1){2,}\s*$"
    r"|`{3,}|~{3,}|<(?=[A-Za-z!/?])|\[[^\]]+\]:"
)
# Names Windows refuses as files, whatever the extension.
_WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                     *(f"LPT{i}" for i in range(1, 10))}


def _escape_line(line: str) -> str:
    line = line.strip()  # leading spaces would turn into code blocks
    match = _BLOCK_START.match(line)
    if not match:
        return line
    if match.group()[0].isdigit():  # "1. x" -> "1\. x"
        end = match.end()
        return line[:end] + "\\" + line[end:]
    return "\\" + line


def _date(note_dt) -> str:
    return note_dt.astimezone().strftime("%Y-%m-%d")


def note_title(note: Note) -> str:
    if note.title:
        return " ".join(note.title.split())
    candidates = note.text.splitlines() + [text for text, _ in note.checklist]
    for line in candidates:
        if line.strip():
            return line.strip()[:TITLE_MAX].rstrip()
    return f"Untitled {_date(note.created)}"


def sanitize_filename(name: str) -> str:
    name = unicodedata.normalize("NFC", name)
    # Keep combining marks too, or scripts like Hindi lose their vowel signs.
    kept = "".join(c for c in name
                   if c.isalnum() or c in " ._-" or unicodedata.category(c).startswith("M"))
    kept = " ".join(kept.split()).strip(" .")
    kept = kept[:FILENAME_MAX].rstrip(" .")
    if kept.split(".")[0].upper() in _WINDOWS_RESERVED:
        kept = "_" + kept
    return kept or "Untitled"


def asset_name(att: Attachment) -> str:
    """Safe name in assets/. Names changed by sanitizing get a hash of the
    original, so two different files never end up with the same name."""
    source = Path(att.path.name if att.path else att.name)
    name = sanitize_filename(source.stem).replace(" ", "_") + source.suffix
    if name != source.name:
        digest = hashlib.sha1(source.name.encode("utf-8")).hexdigest()[:8]
        name = f"{Path(name).stem}-{digest}{source.suffix}"
    return name


def _link_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")


def _link_target(url: str) -> str:
    # Percent-encode the characters that would end or break a Markdown link.
    return "".join(f"%{ord(c):02X}" if c in " ()<>" else c for c in url)


def _heading(title: str) -> str:
    # A trailing "#" run would be read as the heading's closing sequence.
    return "# " + re.sub(r"(#+)$", r"\\\1", title)


def _tag(label: str) -> str:
    # Tags cannot hold spaces; join words with single dashes ("A - B" -> "A-B").
    return "#" + re.sub(r"-{2,}", "-", "-".join(label.split()))


def convert(note: Note, asset_prefix: str = "assets/",
            extra_tags: tuple[str, ...] = ()) -> tuple[str, list[Attachment]]:
    """Return the note's Markdown and the attachments it links to."""
    meta = [f"Created: {_date(note.created)}", f"Edited: {_date(note.edited)}"]
    tags = [*note.labels, *extra_tags]
    if tags:
        meta.append("Tags: " + " ".join(_tag(label) for label in tags))
    if note.pinned:
        meta.append("Pinned: true")

    blocks = [_heading(note_title(note)), " · ".join(meta)]
    # One paragraph per line: Markdown would otherwise merge Keep's lines.
    blocks += [_escape_line(line) for line in note.text.splitlines() if line.strip()]
    # Empty items are dropped: "- [ ]" with no text is not a task item in Markdown.
    items = [(" ".join(text.split()), checked) for text, checked in note.checklist]
    items = [(text, checked) for text, checked in items if text]
    if items:
        blocks.append("\n".join(
            f"- [{'x' if checked else ' '}] {_escape_line(text)}" for text, checked in items
        ))

    used = []
    for att in note.attachments:
        if att.path is None:
            blocks.append(f"(missing attachment: {att.name})")
            continue
        used.append(att)
        target = asset_prefix + asset_name(att)
        blocks.append(f"![]({target})" if att.is_image else f"[{asset_name(att)}]({target})")

    links = []
    for a in note.annotations:
        url, title = a.url.strip(), " ".join(a.title.split())
        if url:
            links.append(f"- [{_link_text(title or url)}]({_link_target(url)})")
        elif title:  # nothing to link to: keep the title as text
            links.append(f"- {_link_text(title)}")
    if links:
        blocks.append("Links:\n" + "\n".join(links))

    return "\n\n".join(blocks) + "\n", used
