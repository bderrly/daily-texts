#!/usr/bin/env python3

import json
import os
import re
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from tools import daily_texts


def main() -> None:
    if len(sys.argv) != 2:
        usage()

    filename = sys.argv[1]

    # Require filename to be YYYY.txt
    basename = os.path.basename(filename)
    if not re.match(r"^\d{4}\.txt$", basename):
        print(
            f"invalid filename, must be a four digit year (e.g. 2024.txt): {basename}"
        )
        sys.exit(1)

    path = Path(filename)
    if not path.is_file():
        print(f"{filename} not found")
        usage()

    parsed_content = parse_file(path)
    print(json.dumps(parsed_content, ensure_ascii=False, indent=2))


def usage() -> None:
    print(f"usage: {sys.argv[0]} <input file>")
    sys.exit(1)


def read_file_content(filename: str) -> str:
    """Reads file content using daily_texts' encoding fallback."""
    return daily_texts.read_source(Path(filename))


def clean_verse(verse: str) -> str:
    """Removes parentheses from verses and merges contiguous single-chapter ranges."""
    # 1. Remove parentheses
    verse = verse.replace("(", "").replace(")", "")

    # 2. Standardize dashes (en-dash to hyphen)
    verse = verse.replace("–", "-")

    if ":" not in verse or "," not in verse:
        return verse

    # Split into book/chapter and verses using the first colon
    prefix, verses_part = verse.split(":", 1)

    # Do not merge cross-chapter references such as "John 15:26-27,16:4b-15"
    # or "James 3:13-4:3,7-8a"
    if ":" in verses_part:
        return verse

    ranges_raw = [r.strip() for r in verses_part.split(",")]

    parsed_ranges: list[dict[str, Any]] = []
    for r in ranges_raw:
        # Match verse numbers, optionally with a letter suffix (e.g., 9a, 9b)
        match = re.fullmatch(r"(\d+)([a-z]?)(?:-(\d+)([a-z]?))?", r)
        if not match:
            return verse
        start = int(match.group(1))
        start_suffix = match.group(2)
        if match.group(3) is not None:
            end = int(match.group(3))
            end_suffix = match.group(4)
        else:
            end = start
            end_suffix = start_suffix
        parsed_ranges.append(
            {
                "start": start,
                "start_suffix": start_suffix,
                "end": end,
                "end_suffix": end_suffix,
            }
        )

    if not parsed_ranges:
        return verse

    def format_range(rng: dict[str, Any]) -> str:
        if rng["start"] == rng["end"] and rng["start_suffix"] == rng["end_suffix"]:
            return f"{rng['start']}{rng['start_suffix']}"
        return f"{rng['start']}{rng['start_suffix']}-{rng['end']}{rng['end_suffix']}"

    # Merge contiguous ranges
    merged: list[str] = []
    curr = parsed_ranges[0]

    for nxt in parsed_ranges[1:]:
        if nxt["start"] <= curr["end"] + 1:
            if nxt["end"] > curr["end"]:
                curr["end"] = nxt["end"]
                curr["end_suffix"] = nxt["end_suffix"]
            elif nxt["end"] == curr["end"] and not nxt["end_suffix"]:
                curr["end_suffix"] = ""
        else:
            merged.append(format_range(curr))
            curr = nxt

    merged.append(format_range(curr))

    return f"{prefix}:{','.join(merged)}"


def format_parse_result(result: daily_texts.ParseResult) -> dict[str, Any]:
    """Converts a daily_texts.ParseResult into the YYYY-MM-DD JSON structure."""
    parsed_data: dict[str, Any] = {}
    jan_1 = date(result.year, 1, 1)

    for yday, items in result.days.items():
        day_key = (jan_1 + timedelta(days=yday - 1)).isoformat()

        verses: list[str] = []
        daily_watchword = ""
        doctrinal = ""
        prayer = ""
        weekly_watchword: str | None = None
        special_remarks: list[str] = []

        for item in items:
            kind = item[0]
            if kind == "dateVerse":
                verses.extend(clean_verse(ref) for ref in item[2:])
            elif kind == "watchD":
                daily_watchword = item[1]
            elif kind == "docT":
                doctrinal = item[1]
            elif kind == "prayer":
                # Normalize prayer ending "...mahalo. Amen. (Spanish, French)"
                # -> "...mahalo. (Spanish, French) Amen."
                prayer = re.sub(
                    r"((?:Amen[.!]*|Hallelujah[.!]*)[*†]?)\s*(\([^)]+\))\s*$",
                    r"\2 \1",
                    item[1],
                )
            elif kind == "watchO":
                label, text = item[1], item[2]
                formatted = f"{label} — {text}"
                if label.lower() in (
                    "watchword for the week",
                    "watchword of the week",
                ):
                    weekly_watchword = formatted
                else:
                    special_remarks.append(formatted)
            elif kind == "specialVerse":
                name, refs = item[1], item[2:]
                cleaned_refs = [clean_verse(ref) for ref in refs]
                special_remarks.append(f"{name} — {'; '.join(cleaned_refs)}")
            elif kind == "info":
                text = item[1]
                if not daily_texts.FOOTNOTE_RE.match(text):
                    special_remarks.append(text)

        record: dict[str, Any] = {
            "verses": verses,
            "daily_watchword": daily_watchword,
            "doctrinal": doctrinal,
            "prayer": prayer,
        }
        if weekly_watchword:
            record["weekly_watchword"] = weekly_watchword
        if special_remarks:
            record["special_remarks"] = special_remarks

        parsed_data[day_key] = record

    return parsed_data


def parse_file(path: Path | str) -> dict[str, Any]:
    """Parses a Daily Texts source file using tools/daily_texts.py."""
    return format_parse_result(daily_texts.parse_file(Path(path)))


def parse(content: str, year: int) -> dict[str, Any]:
    """Parses raw Daily Texts content using tools/daily_texts.py."""
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_path = Path(tmpdir) / f"{year}.txt"
        temp_path.write_text(content, encoding="utf-8")
        return parse_file(temp_path)


if __name__ == "__main__":
    main()
