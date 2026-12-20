"""Command line: ``keep2affine <Takeout/Keep dir> -o out.zip``."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from . import __version__
from .package import Options, plan_export, write_zip
from .parser import parse_keep_dir


def _args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="keep2affine",
        description="Convert a Google Keep Takeout export into a Markdown zip for AFFiNE.",
    )
    p.add_argument("keep_dir", type=Path, help="the Takeout/Keep folder")
    p.add_argument("-o", "--output", type=Path, default=Path("keep2affine.zip"),
                   help="zip file to write (default: keep2affine.zip)")
    p.add_argument("--labels-as", choices=["tags", "folders"], default="tags",
                   help="labels as a Tags: line (default) or also a folder per first label")
    p.add_argument("--include-trashed", action="store_true", help="also export trashed notes")
    p.add_argument("--skip-archived", action="store_true", help="leave out archived notes")
    p.add_argument("--no-import-tag", action="store_true",
                   help="do not add the 'Imported from Google Keep - <time>' tag")
    p.add_argument("--dry-run", action="store_true", help="print the summary, write nothing")
    p.add_argument("--verbose", action="store_true", help="list every note and its zip path")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _args(argv)
    keep_dir = args.keep_dir.resolve()
    out = args.output.resolve()
    if not keep_dir.is_dir():
        print(f"error: {args.keep_dir} is not a directory", file=sys.stderr)
        return 1
    if out.is_relative_to(keep_dir):
        print("error: the output zip must not be inside the input folder", file=sys.stderr)
        return 1
    if not args.dry_run and not out.parent.is_dir():
        print(f"error: folder {out.parent} does not exist", file=sys.stderr)
        return 1

    parsed = parse_keep_dir(keep_dir)
    # One timestamp per run, so every note from this import shares the same tag.
    import_tag = None if args.no_import_tag else (
        f"Imported from Google Keep - {datetime.now():%Y-%m-%d-%H%M}")
    options = Options(args.labels_as, args.include_trashed, args.skip_archived, import_tag)
    plan = plan_export(parsed.notes, options)

    if args.verbose:
        for entry in plan.entries:
            print(f"{entry.note.source.name} -> {entry.zip_path}")

    warnings = parsed.warnings + plan.warnings
    warnings += [f"invalid note: {path.name} ({reason})" for path, reason in parsed.invalid]
    skipped = plan.skipped_trashed + plan.skipped_archived + len(parsed.invalid)
    print(f"Notes found:        {parsed.json_files}")
    print(f"Converted:          {len(plan.entries)}")
    print(f"Skipped:            {skipped} (trashed {plan.skipped_trashed}, "
          f"archived {plan.skipped_archived}, invalid {len(parsed.invalid)})")
    print(f"Attachments copied: {len(plan.assets)}")
    print(f"Warnings:           {len(warnings)}")
    for warning in warnings:
        print(f"  - {warning}")

    if args.dry_run:
        print("Dry run: no zip written.")
    else:
        try:
            write_zip(plan, out)
        except OSError as exc:
            print(f"error: could not write {out}: {exc.strerror or exc}", file=sys.stderr)
            return 1
        print(f"Wrote {out}")
    return 0
