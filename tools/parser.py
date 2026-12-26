#!/usr/bin/env python3

import json
import os
import re
import sys
from datetime import UTC, datetime
from typing import Any


def main():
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

    year = int(basename.split(".")[0])

    try:
        content = read_file_content(filename)
        parsed_content = parse(content, year)

        print(json.dumps(parsed_content, ensure_ascii=False, indent=2))
    except FileNotFoundError:
        print(f"{filename} not found")
        usage()


def usage():
    print(f"usage: {sys.argv[0]} <input file>")
    sys.exit(1)


def read_file_content(filename: str) -> str:
    """Reads file content trying multiple encodings to handle BOMs and legacy Mac/Windows encodings."""
    for enc in ["utf-8-sig", "cp1252", "mac_roman"]:
        try:
            with open(filename, "r", encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Could not decode {filename}")


def clean_verse(verse: str) -> str:
    """Removes parentheses from verses and merges contiguous ranges."""
    # 1. Remove parentheses
    verse = verse.replace("(", "").replace(")", "")

    # 2. Standardize dashes (en-dash to hyphen)
    verse = verse.replace("–", "-")

    if ":" not in verse or "," not in verse:
        return verse

    # Split into book/chapter and verses
    # Use the first colon as the separator between Chapter and Verses
    # This handles "John 1:1-9,10-18"
    parts = verse.split(":", 1)
    prefix = parts[0]
    verses_part = parts[1]

    # Split ranges by comma
    ranges_raw = [r.strip() for r in verses_part.split(",")]

    parsed_ranges = []
    for r in ranges_raw:
        # Match verse numbers, optionally with a letter suffix (e.g., 9a, 9b)
        match = re.match(r"(\d+)[a-z]?(?:-(\d+)[a-z]?)?", r)
        if match:
            start = int(match.group(1))
            end = int(match.group(2)) if match.group(2) else start
            parsed_ranges.append({"start": start, "end": end, "orig": r})
        else:
            return verse

    if not parsed_ranges:
        return verse

    # Merge contiguous ranges
    merged = []
    curr = parsed_ranges[0]

    for i in range(1, len(parsed_ranges)):
        nxt = parsed_ranges[i]
        if nxt["start"] <= curr["end"] + 1:
            curr["end"] = max(curr["end"], nxt["end"])
        else:
            if curr["start"] == curr["end"]:
                merged.append(str(curr["start"]))
            else:
                merged.append(f"{curr['start']}-{curr['end']}")
            curr = nxt

    if curr["start"] == curr["end"]:
        merged.append(str(curr["start"]))
    else:
        merged.append(f"{curr['start']}-{curr['end']}")

    return f"{prefix}:{','.join(merged)}"


def fix_jammed_verses(text: str) -> str:
    """Fixes jammed book names, e.g., 'Psalm 29Acts 19:1-7' -> 'Psalm 29; Acts 19:1-7'."""
    # Look for a digit followed directly by an uppercase letter
    return re.sub(r"(\d)([A-Z][a-z]+)", r"\1; \2", text)


def is_bible_reference(text: str) -> bool:
    """Heuristic to check if a line looks like it ends with a Bible reference."""
    # Ends with a digit (and optional letter like 9a), or standard translations
    return bool(re.search(r"(\d+[a-z]?|NIV|NKJV|NASB|GNT|ESV)\s*$", text))


def parse(content: str, year: int) -> dict[str, Any]:
    # Remove form feeds
    content = content.replace("\f", "")
    lines = [line.strip() for line in content.split("\n")]

    # Filter out empty lines and footnotes
    lines = [l for l in lines if l and not (l.startswith(("*", "†", "©")))]

    date_pattern = re.compile(r"^[A-Z][a-z]+, [A-Z][a-z]+ \d{1,2}(?:, \d{4})?")

    # Group lines by identifying when a day ends (via 'Amen.')
    days = []
    current_day_lines = []

    for line in lines:
        current_day_lines.append(line)
        # Check if line ends with Amen or Amen. (language)
        if re.search(r"(?:Amen[.!]*|Hallelujah[.!]*)[*†]?\s*(?:\([^)]+\))?\s*$", line):
            days.append(current_day_lines)
            current_day_lines = []

    if current_day_lines:
        days.append(current_day_lines)

    parsed_data = {}

    for day_lines in days:
        if not day_lines:
            continue

        # Find the date line index
        date_line_index = -1
        for i, line in enumerate(day_lines):
            if date_pattern.match(line):
                date_line_index = i
                break

        if date_line_index == -1:
            continue

        date_line = day_lines[date_line_index]

        # Parse date and verses
        # Handle different dashes: em-dash, en-dash, hyphen, and cp1252 0x97
        parts = re.split(r"\s*[—–\-\x97]\s*", date_line, maxsplit=1)
        date_str = parts[0].strip()

        try:
            date_str_clean = re.sub(r"[*†]+$", "", date_str).strip()
            try:
                date_obj = datetime.strptime(
                    date_str_clean, "%A, %B %d, %Y"
                ).astimezone(UTC)
            except ValueError:
                date_obj = datetime.strptime(
                    f"{date_str_clean}, {year}", "%A, %B %d, %Y"
                ).astimezone(UTC)
            day_key = date_obj.strftime("%Y-%m-%d")
        except ValueError:
            # Skip invalid dates
            continue

        verses_part1 = parts[1].strip() if len(parts) > 1 else ""
        verses_part2 = (
            day_lines[date_line_index + 1]
            if date_line_index + 1 < len(day_lines)
            else ""
        )

        # In some files, book names are jammed: Psalm 29Acts 19:1-7
        verses_combined = fix_jammed_verses(f"{verses_part1}; {verses_part2}")
        verses_list = [
            clean_verse(v.strip()) for v in verses_combined.split(";") if v.strip()
        ]

        # Rest lines
        rest_lines = day_lines[date_line_index + 2 :]

        # Rejoin split lines based on endings
        joined_rest = []
        current_comp = []
        for l in rest_lines:
            current_comp.append(l)
            if is_bible_reference(l) or re.search(
                r"(?:Amen[.!]*|Hallelujah[.!]*)[*†]?\s*(?:\([^)]+\))?\s*$", l
            ):
                joined_rest.append(" ".join(current_comp))
                current_comp = []

        if current_comp:
            if joined_rest:
                joined_rest[-1] += " " + " ".join(current_comp)
            else:
                joined_rest.append(" ".join(current_comp))

        daily_watchword = ""
        doctrinal = ""
        prayer = ""

        if len(joined_rest) >= 3:
            daily_watchword = joined_rest[-3]
            doctrinal = joined_rest[-2]
            prayer = joined_rest[-1]
        elif len(joined_rest) == 2:
            daily_watchword = joined_rest[0]
            doctrinal = joined_rest[1]
        elif len(joined_rest) == 1:
            daily_watchword = joined_rest[0]

        # Normalize prayer ending "...mahalo. Amen. (Spanish, French)" -> "...mahalo. (Spanish, French) Amen."
        prayer = re.sub(
            r"((?:Amen[.!]*|Hallelujah[.!]*)[*†]?)\s*(\([^)]+\))\s*$", r"\2 \1", prayer
        )

        # Special remarks
        special_remarks = []
        weekly_watchword = None
        for i in range(date_line_index):
            remark = day_lines[i]
            if remark.startswith("Watchword for the week"):
                weekly_watchword = remark
            else:
                special_remarks.append(remark)

        # Any extra lines before the last 3 in joined_rest are also special remarks
        if len(joined_rest) > 3:
            special_remarks.extend(joined_rest[:-3])

        record = {
            "verses": verses_list,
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


if __name__ == "__main__":
    main()
