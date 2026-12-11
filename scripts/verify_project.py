#!/usr/bin/env python3
"""Validate the Tahrir Alquds story repository without external dependencies."""
from __future__ import annotations

import hashlib
import re
import struct
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
EPISODE_DIR = ROOT / "episodes"
EXPECTED_RANGES = {
    "01-20.md": list(range(1, 21)),
    "21-40.md": list(range(21, 41)),
    "41-60.md": list(range(41, 61)),
    "61-80.md": list(range(61, 81)),
    "81-100.md": list(range(81, 101)),
    "101-120.md": list(range(101, 121)),
}
CHARACTER_IMAGES = [
    "yaman", "amal", "qays", "nura", "mazin", "sakhr", "rukn", "huda"
]
REQUIRED_FILES = [
    "README.md",
    "SCRIPT_AR.md",
    "CHARACTERS.md",
    "CONTINUITY.md",
    "CONTINUATION_GUIDE_AR.md",
    "research/SOURCES.md",
    "assets/characters/IMAGE_PROMPTS_AR.md",
    "media/clip-01.mp4",
    "media/clip-02.mp4",
    "media/SHA256SUMS.txt",
]

errors: list[str] = []

def fail(message: str) -> None:
    errors.append(message)

# Check the exact episode ranges and duplicate numbering.
all_episode_numbers: list[int] = []
for filename, expected in EXPECTED_RANGES.items():
    path = EPISODE_DIR / filename
    if not path.is_file():
        fail(f"Missing episode file: {path.relative_to(ROOT)}")
        continue
    text = path.read_text(encoding="utf-8")
    found = [int(n) for n in re.findall(r"^##\s+(\d+)\.", text, re.MULTILINE)]
    if found != expected:
        fail(f"{filename}: expected {expected[0]}–{expected[-1]}, found {found}")
    all_episode_numbers.extend(found)

if sorted(all_episode_numbers) != list(range(1, 121)):
    fail("Episode sequence is not exactly 1–120.")
if len(all_episode_numbers) != len(set(all_episode_numbers)):
    fail("Duplicate episode numbers found.")

# Check the user-requested exact line and the verified verse appear once in episode files.
episode_text = "\n".join(
    (EPISODE_DIR / name).read_text(encoding="utf-8")
    for name in EXPECTED_RANGES
    if (EPISODE_DIR / name).is_file()
)
if episode_text.count("أنا الدولة وأنا الحكم، وأنا السيد لا أحد غيري") != 1:
    fail("The exact Rukn line must appear once in the episode scripts.")
if episode_text.count("إِنَّمَا جَزَاءُ الَّذِينَ") != 1:
    fail("The verified Al-Ma'idah 5:33 text must appear once in the episode scripts.")

# Check required files and all eight character portraits, including PNG dimensions.
for relative in REQUIRED_FILES:
    if not (ROOT / relative).is_file():
        fail(f"Missing required file: {relative}")

for name in CHARACTER_IMAGES:
    image = ROOT / "assets" / "characters" / f"{name}.png"
    if not image.is_file():
        fail(f"Missing character portrait: {image.relative_to(ROOT)}")
        continue
    with image.open("rb") as handle:
        header = handle.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        fail(f"Invalid PNG file: {image.relative_to(ROOT)}")
        continue
    width, height = struct.unpack(">II", header[16:24])
    if (width, height) != (1776, 2368):
        fail(f"Unexpected portrait dimensions for {image.relative_to(ROOT)}: {width}x{height}")

# Check local Markdown links and embedded images. External URLs and fragments are skipped.
link_pattern = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
for markdown in ROOT.rglob("*.md"):
    text = markdown.read_text(encoding="utf-8")
    for raw_target in link_pattern.findall(text):
        target = raw_target.strip().split(maxsplit=1)[0].strip("<>")
        if not target or target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        target = unquote(target.split("#", 1)[0].split("?", 1)[0])
        if not target:
            continue
        resolved = (markdown.parent / target).resolve()
        try:
            resolved.relative_to(ROOT.resolve())
        except ValueError:
            fail(f"Link escapes repository in {markdown.relative_to(ROOT)}: {raw_target}")
            continue
        if not resolved.exists():
            fail(f"Broken local link in {markdown.relative_to(ROOT)}: {raw_target}")

# Verify the recorded media checksums.
manifest = ROOT / "media" / "SHA256SUMS.txt"
if manifest.is_file():
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        pieces = line.split(maxsplit=1)
        if len(pieces) != 2:
            fail(f"Malformed checksum line: {line}")
            continue
        expected_hash, relative_name = pieces
        relative_name = relative_name.lstrip("* ")
        path = (ROOT / relative_name).resolve()
        if not path.is_file():
            fail(f"Checksum target missing: {relative_name}")
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != expected_hash:
            fail(f"Checksum mismatch: {relative_name}")

if errors:
    print("VALIDATION FAILED")
    for error in errors:
        print(f"- {error}")
    sys.exit(1)

print("VALIDATION OK")
print("Episodes: 120, numbered exactly 1–120")
print("Character portraits: 8 PNG files, each 1776×2368")
print("Local Markdown links: valid")
print("Media checksums: valid")
