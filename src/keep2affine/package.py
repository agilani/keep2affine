"""Decide where each note goes and write the zip AFFiNE imports."""

from __future__ import annotations

import os
import tempfile
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .convert import asset_name, convert, note_title, sanitize_filename
from .parser import Note

# The zip format stores dates as DOS dates, which only cover these years.
ZIP_MIN_DATE = (1980, 1, 1, 0, 0, 0)
ZIP_MAX_DATE = (2107, 12, 31, 23, 59, 58)
# Folder names the export uses itself; label folders must not merge into them.
RESERVED_FOLDERS = {"archive", "trash", "assets"}


@dataclass
class Options:
    labels_as: str = "tags"  # "tags" or "folders"
    include_trashed: bool = False
    skip_archived: bool = False
    import_tag: str | None = None  # extra tag on every note; never used for folders


@dataclass
class Entry:
    zip_path: str
    markdown: str
    edited: datetime
    note: Note


@dataclass
class ExportPlan:
    entries: list[Entry] = field(default_factory=list)
    assets: dict[str, Path] = field(default_factory=dict)  # name in assets/ -> source file
    skipped_trashed: int = 0
    skipped_archived: int = 0
    warnings: list[str] = field(default_factory=list)


def _folder(note: Note, options: Options) -> str:
    if note.trashed:
        return "Trash"
    if note.archived:
        return "Archive"
    if options.labels_as == "folders" and note.labels:
        label = note.labels[0]
        name = sanitize_filename(label)
        if name == "Untitled" and label.strip().lower() != "untitled":
            return ""  # nothing usable left in the label name: keep the note at the root
        return f"{name} label" if name.lower() in RESERVED_FOLDERS else name
    return ""


def plan_export(notes: list[Note], options: Options) -> ExportPlan:
    plan = ExportPlan()
    taken: set[str] = set()  # lower-cased zip paths, so names stay unique on any file system
    for note in notes:
        if note.trashed and not options.include_trashed:
            plan.skipped_trashed += 1
            continue
        if note.archived and not note.trashed and options.skip_archived:
            plan.skipped_archived += 1
            continue

        folder = _folder(note, options)
        prefix = f"{folder}/" if folder else ""
        stem = sanitize_filename(note_title(note))
        zip_path, n = f"{prefix}{stem}.md", 1
        while zip_path.lower() in taken:
            n += 1
            zip_path = f"{prefix}{stem} {n}.md"
        taken.add(zip_path.lower())

        markdown, used = convert(note, asset_prefix=("../" if folder else "") + "assets/",
                                 extra_tags=(options.import_tag,) if options.import_tag else ())
        for att in used:
            name = asset_name(att)
            if plan.assets.setdefault(name, att.path) != att.path:
                plan.warnings.append(f"{note.source.name}: asset name clash, {att.path.name} "
                                     f"shown as {plan.assets[name].name}")
        plan.entries.append(Entry(zip_path, markdown, note.edited, note))
    return plan


def write_zip(plan: ExportPlan, out_path: Path) -> None:
    """Write atomically: a failed run never leaves a half-written zip behind."""
    fd, tmp = tempfile.mkstemp(dir=out_path.parent, prefix=".keep2affine-", suffix=".zip")
    os.close(fd)
    try:
        # mkstemp creates the file as 0600; give the zip the user's normal permissions.
        umask = os.umask(0)
        os.umask(umask)
        os.chmod(tmp, 0o666 & ~umask)
        # strict_timestamps=False clamps attachment dates the zip format cannot store.
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED,
                             strict_timestamps=False) as zf:
            for name, source in sorted(plan.assets.items()):
                zf.write(source, f"assets/{name}")
            for entry in plan.entries:
                stamp = entry.edited.astimezone().timetuple()[:6]
                stamp = min(max(stamp, ZIP_MIN_DATE), ZIP_MAX_DATE)
                info = zipfile.ZipInfo(entry.zip_path, date_time=stamp)
                info.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(info, entry.markdown.encode("utf-8"))
        os.replace(tmp, out_path)
    except BaseException:
        os.unlink(tmp)
        raise
