#!/usr/bin/env python3
"""Stage Apple Messages media and optionally import it into Apple Photos."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


DEFAULT_SOURCE = Path("~/Library/Messages/Attachments").expanduser()
DEFAULT_STAGING = Path("~/Pictures/Messages Media Import").expanduser()
DEFAULT_ALBUM = "Messages Media"

IMAGE_EXTENSIONS = {
    ".gif",
    ".heic",
    ".heif",
    ".jpeg",
    ".jpg",
    ".png",
    ".tif",
    ".tiff",
    ".webp",
}

VIDEO_EXTENSIONS = {
    ".3g2",
    ".3gp",
    ".avi",
    ".hevc",
    ".m4v",
    ".mov",
    ".mp4",
}

MEDIA_EXTENSIONS = IMAGE_EXTENSIONS | VIDEO_EXTENSIONS
MANIFEST_NAME = ".messages_media_manifest.json"
FAILED_IMPORTS_NAME = "failed_imports.txt"


@dataclass(frozen=True)
class StagedMedia:
    source: Path
    destination: Path
    sha256: str
    copied: bool


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Copy unique photos/videos from Apple Messages attachments into a "
            "staging folder, then optionally import them into an Apple Photos album."
        )
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_SOURCE,
        help=f"Messages attachments folder. Default: {DEFAULT_SOURCE}",
    )
    parser.add_argument(
        "--staging",
        type=Path,
        default=DEFAULT_STAGING,
        help=f"Folder where unique media will be copied. Default: {DEFAULT_STAGING}",
    )
    parser.add_argument(
        "--album",
        default=DEFAULT_ALBUM,
        help=f'Apple Photos album name. Default: "{DEFAULT_ALBUM}"',
    )
    parser.add_argument(
        "--import-to-photos",
        action="store_true",
        help="Import staged media into Apple Photos. Omit this for staging only.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=100,
        help="Number of files to send to Photos per AppleScript import batch.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Maximum number of matching source files to process. Useful for testing.",
    )
    parser.add_argument(
        "--extensions",
        nargs="+",
        help=(
            "Optional extension allow-list, such as .jpg .heic .mov. "
            "Defaults to common image and video extensions."
        ),
    )
    parser.add_argument(
        "--rescan-existing",
        action="store_true",
        help="Hash existing staged files to rebuild the manifest before scanning Messages.",
    )
    return parser.parse_args()


def normalized_extensions(values: Iterable[str] | None) -> set[str]:
    if not values:
        return MEDIA_EXTENSIONS
    return {
        value.lower() if value.startswith(".") else f".{value.lower()}"
        for value in values
    }


def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(staging: Path) -> dict[str, dict[str, str]]:
    manifest_path = staging / MANIFEST_NAME
    if not manifest_path.exists():
        return {}
    with manifest_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Manifest is not an object: {manifest_path}")
    return data


def save_manifest(staging: Path, manifest: dict[str, dict[str, str]]) -> None:
    manifest_path = staging / MANIFEST_NAME
    with manifest_path.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True)
        handle.write("\n")


def rebuild_manifest(staging: Path, extensions: set[str]) -> dict[str, dict[str, str]]:
    manifest: dict[str, dict[str, str]] = {}
    if not staging.exists():
        return manifest
    for path in staging.iterdir():
        if not path.is_file() or path.name.startswith("."):
            continue
        if path.suffix.lower() not in extensions:
            continue
        try:
            digest = hash_file(path)
        except OSError as exc:
            print(f"Skipping unreadable staged file {path}: {exc}", file=sys.stderr)
            continue
        manifest[digest] = {
            "destination": str(path),
            "source": "",
            "original_name": path.name,
        }
    return manifest


def iter_media_files(source: Path, extensions: set[str], limit: int | None) -> Iterable[Path]:
    walk_errors: list[OSError] = []

    def onerror(error: OSError) -> None:
        walk_errors.append(error)

    seen = 0
    for root, _, filenames in os.walk(source, onerror=onerror):
        for filename in filenames:
            path = Path(root) / filename
            if path.suffix.lower() not in extensions:
                continue
            seen += 1
            yield path
            if limit is not None and seen >= limit:
                return

    if walk_errors:
        messages = "\n".join(f"- {error.filename}: {error.strerror}" for error in walk_errors)
        raise PermissionError(
            "Could not fully scan Messages attachments.\n"
            f"{messages}\n"
            "Grant your terminal app Full Disk Access, then run this again."
        )


def safe_staged_name(path: Path, digest: str) -> str:
    stem = "".join(
        character if character.isalnum() or character in ("-", "_", ".") else "_"
        for character in path.stem
    ).strip("._")
    if not stem:
        stem = "message_media"
    return f"{stem}_{digest[:12]}{path.suffix.lower()}"


def stage_media(
    source: Path,
    staging: Path,
    extensions: set[str],
    limit: int | None,
    rescan_existing: bool,
) -> list[StagedMedia]:
    if not source.exists():
        raise FileNotFoundError(
            f"Messages attachments folder was not found: {source}\n"
            "If Messages in iCloud is enabled, make sure attachments are downloaded locally."
        )

    staging.mkdir(parents=True, exist_ok=True)
    manifest = (
        rebuild_manifest(staging, extensions)
        if rescan_existing
        else load_manifest(staging)
    )

    staged: list[StagedMedia] = []
    scanned = 0
    skipped_unreadable = 0

    for path in iter_media_files(source, extensions, limit):
        scanned += 1
        if not path.is_file():
            continue
        try:
            if path.stat().st_size == 0:
                continue
            digest = hash_file(path)
        except OSError as exc:
            skipped_unreadable += 1
            print(f"Skipping unreadable source file {path}: {exc}", file=sys.stderr)
            continue

        existing = manifest.get(digest)
        if existing and existing.get("destination"):
            staged.append(
                StagedMedia(
                    source=path,
                    destination=Path(existing["destination"]),
                    sha256=digest,
                    copied=False,
                )
            )
            continue

        destination = staging / safe_staged_name(path, digest)
        suffix_counter = 1
        while destination.exists():
            destination = staging / (
                f"{destination.stem}_{suffix_counter}{destination.suffix}"
            )
            suffix_counter += 1

        shutil.copy2(path, destination)
        manifest[digest] = {
            "destination": str(destination),
            "source": str(path),
            "original_name": path.name,
        }
        staged.append(
            StagedMedia(
                source=path,
                destination=destination,
                sha256=digest,
                copied=True,
            )
        )

    save_manifest(staging, manifest)

    copied = sum(1 for item in staged if item.copied)
    reused = len(staged) - copied
    print(f"Scanned matching files: {scanned}")
    print(f"Staged unique files: {len({item.sha256 for item in staged})}")
    print(f"Copied new files: {copied}")
    print(f"Already staged: {reused}")
    if skipped_unreadable:
        print(f"Skipped unreadable files: {skipped_unreadable}")

    return staged


def chunks(values: list[Path], size: int) -> Iterable[list[Path]]:
    for start in range(0, len(values), size):
        yield values[start : start + size]


def applescript_quote(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def import_batch_to_photos(paths: list[Path], album: str) -> list[str]:
    album_name = applescript_quote(album)
    aliases = ", ".join(
        f'(POSIX file "{applescript_quote(str(path))}")' for path in paths
    )
    script = f"""
set importItems to {{{aliases}}}
tell application "Photos"
    activate
    if not (exists album "{album_name}") then
        make new album named "{album_name}"
    end if
    set targetAlbum to album "{album_name}"
    try
        import importItems into targetAlbum skip check duplicates true
        return ""
    on error errMsg
        return errMsg
    end try
end tell
"""
    result = subprocess.run(
        ["osascript", "-e", script],
        check=False,
        capture_output=True,
        text=True,
    )
    failures: list[str] = []
    if result.returncode != 0:
        failures.extend(str(path) for path in paths)
        message = result.stderr.strip() or result.stdout.strip()
        print(f"Photos import batch failed: {message}", file=sys.stderr)
    elif result.stdout.strip():
        failures.extend(str(path) for path in paths)
        print(f"Photos import batch reported: {result.stdout.strip()}", file=sys.stderr)
    return failures


def import_to_photos(staging: Path, album: str, extensions: set[str], batch_size: int) -> None:
    if batch_size < 1:
        raise ValueError("--batch-size must be greater than 0")

    paths = sorted(
        path
        for path in staging.iterdir()
        if path.is_file()
        and not path.name.startswith(".")
        and path.suffix.lower() in extensions
    )
    if not paths:
        print("No staged media files found to import.")
        return

    print(f"Importing {len(paths)} staged files into Photos album: {album}")
    failures: list[str] = []
    for batch in chunks(paths, batch_size):
        failures.extend(import_batch_to_photos(batch, album))

    failed_path = staging / FAILED_IMPORTS_NAME
    if failures:
        with failed_path.open("w", encoding="utf-8") as handle:
            for failure in failures:
                handle.write(f"{failure}\n")
        print(f"Import completed with failures. See: {failed_path}")
    else:
        if failed_path.exists():
            failed_path.unlink()
        print("Import completed without reported failures.")


def main() -> int:
    args = parse_args()
    source = args.source.expanduser()
    staging = args.staging.expanduser()
    extensions = normalized_extensions(args.extensions)

    try:
        stage_media(
            source=source,
            staging=staging,
            extensions=extensions,
            limit=args.limit,
            rescan_existing=args.rescan_existing,
        )
        if args.import_to_photos:
            import_to_photos(
                staging=staging,
                album=args.album,
                extensions=extensions,
                batch_size=args.batch_size,
            )
        else:
            print("Photos import skipped. Re-run with --import-to-photos to import.")
            print(f"Staging folder: {staging}")
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
