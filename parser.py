#!/usr/bin/python3

import json
import sys
from datetime import date
from typing import List


def main():
    if len(sys.argv) != 2:
        usage()

    filename = sys.argv[1]
    try:
        int(filename.split(".")[0])
    except ValueError:
        print(f"invalid filename, must be a four digit year: {filename.split('.')}")
        sys.exit(1)

    try:
        with open(filename, "r") as file:
            content = file.read()
            parsed_content = parse(content)
            writeJson(parsed_content, filename.replace("txt", "json"))
    except FileNotFoundError:
        print(f"{filename} not found")
        usage()


def usage():
    print(f"usage: {sys.argv[0]} <input file>")
    sys.exit(1)


def parse(content: str) -> List[List[str]]:
    """parse parses the given content into groups per 'record'.

    The input text format is a little weird. Each day is separated by two
    blank lines. Within each day record there are four common types, each on a
    single line, separated by one blank line; with the exception being the date
    and verse list which is two lines. Each Sunday has an additional record
    type which is the "Weekly Watchword". Any remaining lines are special
    remarks about holy days.

    Args:
        A string read from a file.

    Returns:
        A list of lists where each sublist is all of the record types for a
        particular day.
    """

    # Assuming 'content' is the string read from your file
    # We split by triple newlines to isolate the stanzas
    stanzas_raw = content.strip().split("\n\n\n")

    parsed_stanzas = []
    for stanza in stanzas_raw:
        # Split the stanza into lines, then filter out empty strings
        # to handle any trailing/leading whitespace within the stanza
        lines = [line.strip() for line in stanza.split("\n") if line.strip()]

        # For some reason the text file has the verses broken into two lines so we merge them.
        verses = "; ".join(lines[-5:-3])
        # Remove the date string from the verses.
        verses = verses.split("—")[-1].strip()
        standard_lines = [verses] + lines[-3:]
        # Anything that remains are special remarks or the weekly watchword.
        remaining_lines = lines[:-5]
        special_remarks = [line.strip() for line in remaining_lines]

        lines = special_remarks + standard_lines

        if lines:
            parsed_stanzas.append(lines)

    return parsed_stanzas


def writeJson(content: List[List[str]], filename: str):
    """writeJson writes the provided content as a JSON object to filename.

    Args:
        content: The parsed content returned from parse().
        filename: A string path where the file should be written. If the file
                  already exists it will be overwritten.
    """

    year = int(filename.split(".")[0])
    day = date(year, 1, 1)
    out = {}
    for record in content:
        day_key = day.isoformat()
        out[day_key] = {
            "prayer": record.pop(),
            "doctrinal": record.pop(),
            "daily_watchword": record.pop(),
            "verses": [verse.strip() for verse in record.pop().split(";")],
        }
        if record:
            for item in record[:]:
                if item.startswith("Watchword for the week"):
                    out[day_key]["weekly_watchword"] = item
                    record.remove(item)

            out[day_key]["special_remarks"] = record
        day = day.fromordinal(day.toordinal() + 1)

    with open(filename, "w", encoding="utf-8") as out_file:
        json.dump(out, out_file, ensure_ascii=False)


if __name__ == "__main__":
    main()
