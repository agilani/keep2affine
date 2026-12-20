"""Turn a ``Note`` into Markdown. Pure functions, no file I/O."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from .parser import Attachment, Note

TITLE_MAX = 60
FILENAME_MAX = 110  # leaves room for " 999.md" under 120 chars

# Line starts that Markdown would read as structure: heading, quote, bullet,
# numbered item, thematic break, code fence, HTML block.
_BLOCK_START = re.compile(
    r"#{1,6}(?=\s|$)|>|[-*+](?=\s|$)|\d+(?=[.)](?:\s|$))|[-*_]{3,}\s*$|`{3,}|~{3,}|<(?=[A-Za-z!/?])"
)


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
        return note.title
    candidates = note.text.splitlines() + [text for text, _ in note.checklist]
    for line in candidates:
        if line.strip():
            return line.strip()[:TITLE_MAX].rstrip()
    return f"Untitled {_date(note.created)}"


def sanitize_filename(name: str) -> str:
    kept = "".join(c for c in name if c.isalnum() or c in " ._-")
    kept = " ".join(kept.split()).strip(" .")
    kept = kept[:FILENAME_MAX].rstrip(" .")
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
    return f"<{url}>" if any(c in url for c in " ()<>") else url


def convert(note: Note, asset_prefix: str = "assets/") -> tuple[str, list[Attachment]]:
    """Return the note's Markdown and the attachments it links to."""
    meta = [f"Created: {_date(note.created)}", f"Edited: {_date(note.edited)}"]
    if note.labels:
        meta.append("Tags: " + " ".join("#" + "-".join(label.split()) for label in note.labels))
    if note.pinned:
        meta.append("Pinned: true")

    blocks = [f"# {note_title(note)}", " · ".join(meta)]
    # One paragraph per line: Markdown would otherwise merge Keep's lines.
    blocks += [_escape_line(line) for line in note.text.splitlines() if line.strip()]
    if note.checklist:
        blocks.append("\n".join(
            f"- [{'x' if checked else ' '}] {_escape_line(' '.join(text.split()))}"
            for text, checked in note.checklist
        ))

    used = []
    for att in note.attachments:
        if att.path is None:
            blocks.append(f"(missing attachment: {att.name})")
            continue
        used.append(att)
        target = asset_prefix + asset_name(att)
        blocks.append(f"![]({target})" if att.is_image else f"[{asset_name(att)}]({target})")

    if note.annotations:
        blocks.append("Links:\n" + "\n".join(
            f"- [{_link_text(a.title or a.url)}]({_link_target(a.url)})" for a in note.annotations
        ))

    return "\n\n".join(blocks) + "\n", used
