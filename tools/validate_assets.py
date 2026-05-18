#!/usr/bin/env python3
"""Validate board and piece PNG assets used by the chess UI."""

from __future__ import annotations

import struct
import sys
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BOARDS_DIR = ROOT / "res" / "boards"
PIECES_DIR = ROOT / "res" / "pieces"
EXPECTED_PIECES = {
    "wp.png",
    "wn.png",
    "wb.png",
    "wr.png",
    "wq.png",
    "wk.png",
    "bp.png",
    "bn.png",
    "bb.png",
    "br.png",
    "bq.png",
    "bk.png",
}
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def read_png_size(path: Path) -> tuple[int, int]:
    with path.open("rb") as file:
        signature = file.read(8)
        if signature != PNG_SIGNATURE:
            raise ValueError("not a PNG file")

        chunk_length = file.read(4)
        chunk_type = file.read(4)
        if len(chunk_length) != 4 or chunk_type != b"IHDR":
            raise ValueError("missing IHDR chunk")

        header = file.read(8)
        if len(header) != 8:
            raise ValueError("truncated IHDR chunk")
        return struct.unpack(">II", header)


def collect_pngs(directory: Path) -> tuple[dict[Path, tuple[int, int]], list[str]]:
    sizes: dict[Path, tuple[int, int]] = {}
    errors: list[str] = []

    for path in sorted(directory.rglob("*.png")):
        try:
            sizes[path] = read_png_size(path)
        except ValueError as exc:
            errors.append(f"{path.relative_to(ROOT)}: {exc}")

    return sizes, errors


def validate_boards() -> tuple[list[str], list[str]]:
    sizes, errors = collect_pngs(BOARDS_DIR)
    warnings: list[str] = []

    for path, (width, height) in sizes.items():
        if width != height:
            warnings.append(f"{path.relative_to(ROOT)} is not square: {width}x{height}")
        if width % 8 != 0 or height % 8 != 0:
            warnings.append(f"{path.relative_to(ROOT)} is not divisible by 8: {width}x{height}")

    if (BOARDS_DIR / "newpaper.png").exists() and not (BOARDS_DIR / "newspaper.png").exists():
        warnings.append("res/boards/newpaper.png looks like a typo for newspaper.png")

    print(f"Boards: {len(sizes)} PNG files")
    for (width, height), count in sorted(Counter(sizes.values()).items()):
        print(f"  {width}x{height}: {count}")

    return errors, warnings


def validate_piece_sets() -> tuple[list[str], list[str]]:
    sizes, errors = collect_pngs(PIECES_DIR)
    warnings: list[str] = []
    style_dirs = sorted(path for path in PIECES_DIR.iterdir() if path.is_dir())

    complete = 0
    incomplete: list[str] = []
    nonstandard: list[str] = []

    for style_dir in style_dirs:
        names = {path.name for path in style_dir.glob("*.png")}
        missing = EXPECTED_PIECES - names
        extra = names - EXPECTED_PIECES

        if not missing:
            complete += 1
        else:
            incomplete.append(f"{style_dir.name}: missing {', '.join(sorted(missing))}")
        if extra:
            nonstandard.append(f"{style_dir.name}: extra/nonstandard {', '.join(sorted(extra))}")

        expected_sizes = {
            sizes[path]
            for path in style_dir.glob("*.png")
            if path.name in EXPECTED_PIECES and path in sizes
        }
        if len(expected_sizes) > 1:
            formatted = ", ".join(f"{width}x{height}" for width, height in sorted(expected_sizes))
            warnings.append(f"res/pieces/{style_dir.name} has mixed expected-piece sizes: {formatted}")

    print(f"Piece styles: {len(style_dirs)} directories, {complete} complete")
    for (width, height), count in sorted(Counter(sizes.values()).items()):
        print(f"  {width}x{height}: {count}")

    warnings.extend(incomplete)
    warnings.extend(nonstandard)
    return errors, warnings


def main() -> int:
    if not BOARDS_DIR.is_dir():
        print(f"Missing {BOARDS_DIR.relative_to(ROOT)}", file=sys.stderr)
        return 1
    if not PIECES_DIR.is_dir():
        print(f"Missing {PIECES_DIR.relative_to(ROOT)}", file=sys.stderr)
        return 1

    board_errors, board_warnings = validate_boards()
    piece_errors, piece_warnings = validate_piece_sets()

    errors = board_errors + piece_errors
    warnings = board_warnings + piece_warnings

    if warnings:
        print("\nWarnings:")
        for warning in warnings:
            print(f"  - {warning}")

    if errors:
        print("\nErrors:")
        for error in errors:
            print(f"  - {error}")
        return 1

    print("\nAsset validation completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

