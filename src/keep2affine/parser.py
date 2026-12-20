"""Read a Google Takeout ``Keep/`` folder into ``Note`` objects. Read-only."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

KNOWN_FIELDS = {
    "title", "textContent", "textContentHtml", "listContent", "labels",
    "isTrashed", "isArchived", "isPinned", "color", "attachments", "annotations",
    "createdTimestampUsec", "userEditedTimestampUsec", "sharees",
}


@dataclass
class Attachment:
    name: str  # filePath as written in the JSON
    mimetype: str
    path: Path | None  # resolved file on disk, None if missing

    @property
    def is_image(self) -> bool:
        return self.mimetype.startswith("image/")


@dataclass
class Annotation:
    title: str
    url: str


@dataclass
class Note:
    source: Path
    title: str
    text: str
    checklist: list[tuple[str, bool]]
    labels: list[str]
    trashed: bool
    archived: bool
    pinned: bool
    color: str
    attachments: list[Attachment]
    annotations: list[Annotation]
    created: datetime
    edited: datetime


@dataclass
class ParseResult:
    json_files: int = 0
    notes: list[Note] = field(default_factory=list)
    invalid: list[tuple[Path, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _usec(value: int) -> datetime:
    return EPOCH + timedelta(microseconds=value)


def _is_local_file(path: Path) -> bool:
    return path.is_file() and not path.is_symlink()


def _resolve_attachment(keep_dir: Path, name: str) -> Path | None:
    # Only plain file names inside the Keep folder: a crafted JSON must not
    # pull other files (../x, /abs/x, symlinks) into the export.
    if not name or Path(name).name != name or name in (".", ".."):
        return None
    path = keep_dir / name
    if _is_local_file(path):
        return path
    # Takeout sometimes writes "x.jpeg" in the JSON while the file is "x.jpg".
    stem = Path(name).stem
    matches = sorted(p for p in keep_dir.iterdir()
                     if p.stem == stem and p.suffix.lower() != ".json" and _is_local_file(p))
    return matches[0] if matches else None


def _str(data: dict, key: str) -> str:
    value = data.get(key)
    if value is None:  # missing or null: treat as empty
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{key} is not a string")
    return value


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _parse_note(path: Path, data: object, keep_dir: Path, warnings: list[str]) -> Note:
    if not isinstance(data, dict):
        raise ValueError("not a JSON object")
    edited = data.get("userEditedTimestampUsec")
    if not _is_int(edited) or not ({"title", "textContent", "listContent"} & data.keys()):
        raise ValueError("not a Keep note")
    created = data.get("createdTimestampUsec", edited)
    if not _is_int(created):
        raise ValueError("createdTimestampUsec is not an integer")

    def _list(key: str) -> list[dict]:
        value = data.get(key)
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError(f"{key} is not a list")
        items = [i for i in value if isinstance(i, dict)]
        if len(items) != len(value):
            warnings.append(f"{path.name}: ignored {len(value) - len(items)} malformed {key} item(s)")
        return items

    attachments = []
    for item in _list("attachments"):
        name = _str(item, "filePath")
        resolved = _resolve_attachment(keep_dir, name)
        if resolved is None:
            warnings.append(f"{path.name}: attachment not found: {name}")
        attachments.append(Attachment(name, _str(item, "mimetype"), resolved))

    return Note(
        source=path,
        title=_str(data, "title").strip(),
        text=_str(data, "textContent"),
        checklist=[(_str(i, "text"), bool(i.get("isChecked"))) for i in _list("listContent")],
        labels=[_str(i, "name") for i in _list("labels")],
        trashed=bool(data.get("isTrashed")),
        archived=bool(data.get("isArchived")),
        pinned=bool(data.get("isPinned")),
        color=_str(data, "color"),
        attachments=attachments,
        annotations=[Annotation(_str(i, "title"), _str(i, "url")) for i in _list("annotations")],
        created=_usec(created),
        edited=_usec(edited),
    )


def parse_keep_dir(keep_dir: Path) -> ParseResult:
    result = ParseResult()
    unknown: set[str] = set()
    for path in sorted(p for p in keep_dir.iterdir() if p.suffix.lower() == ".json"):
        result.json_files += 1
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            note = _parse_note(path, data, keep_dir, result.warnings)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError, OverflowError) as exc:
            result.invalid.append((path, str(exc)))
            continue
        unknown |= data.keys() - KNOWN_FIELDS
        result.notes.append(note)
    result.warnings.extend(f"unknown field ignored: {name}" for name in sorted(unknown))
    return result
