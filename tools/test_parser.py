import json
import os
import unittest

import parser

# Sample text based on 2026.txt
# Including a regular day (Jan 1) and a Sunday with special remarks (Jan 4)
SAMPLE_TEXT = """Thursday, January 1, 2026 — Psalm 1
Genesis 1:1–2:3; Matthew 1:1–17

He will remove his people’s disgrace from all the earth. Isaiah 25:8 NIV

God’s love was revealed among us in this way: God sent his only Son into the world so that we might live through him. 1 John 4:9

God of salvation and love, we are grateful for the gift of your dear son, Jesus Christ. Because of you and your sacrifice, we know true unconditional love. Let us live our lives in ways that share your love with others. Amen.


Second Sunday after Christmas

Watchword for the week — Praise the name of the LORD, for his name alone is exalted; his glory is above earth and heaven. Psalm 148:13

Sunday, January 4, 2026 — Jeremiah 31:7-14; Psalm 147:12-20
Ephesians 1:3-14; John 1:(1-9),10-18

I waited patiently for the LORD; he inclined to me and heard my cry. Psalm 40:1

The sick man answered [Jesus], “Sir, I have no man to put me into the pool when the water is stirred up; but while I am coming, another steps down before me.” Jesus said to him, “Rise, take up your bed and walk.” John 5:7-8 NKJV

Creator of all, on this first Sunday of a new year, may we remember that no human has the power to save us or those we love. Only you and your mercy endure, and salvation comes only through you. We pray for love to conquer injustice. In your peace that surpasses all understanding, we pray. Amen.


Epiphany of the Lord

Epiphany of the Lord — Isaiah 60:1-6; Psalm 72:1-7,10-14
Ephesians 3:1-12; Matthew 2:1-12

Watchword for the Epiphany — Arise, shine; for your light has come, and the glory of the LORD has risen upon you. Isaiah 60:1

Tuesday, January 6, 2026 — Psalm 5
Genesis 6:1–7:10; Matthew 3

You rule the raging of the sea; when its waves rise, you still them. Psalm 89:9

And [Jesus] said to them, “Why are you afraid, you of little faith?” Then he got up and rebuked the winds and the sea, and there was a dead calm. Matthew 8:26

Masterful Creator, you made all that is and gave humans free will, knowing that we would be imperfect and selfish beings. When we try to justify bad behaviors, touch our hearts with Jesus’ words, reminding us that peace comes from forgiveness, not blame. In trust, we pray. Amen."""


class TestParser(unittest.TestCase):
    def test_parse_structure(self):
        """Test that parse() correctly splits the content into day records."""
        parsed_data = parser.parse(SAMPLE_TEXT, 2026)

        # We expect 3 records keyed by date
        self.assertEqual(len(parsed_data), 3)

        # Check first record (Jan 1)
        self.assertIn("2026-01-01", parsed_data)
        record_1 = parsed_data["2026-01-01"]

        # Expected structure: dict with keys verses, daily_watchword, doctrinal, prayer
        self.assertTrue(record_1["verses"][0].startswith("Psalm 1"))
        self.assertTrue(record_1["daily_watchword"].startswith("He will remove"))
        self.assertTrue(record_1["doctrinal"].startswith("God’s love was"))
        self.assertTrue(record_1["prayer"].startswith("God of salvation"))
        # Should not have special remarks or weekly watchword
        self.assertNotIn("weekly_watchword", record_1)
        self.assertNotIn("special_remarks", record_1)

        # Check second record (Jan 4)
        self.assertIn("2026-01-04", parsed_data)
        record_2 = parsed_data["2026-01-04"]

        # This record has weekly watchword and special remarks
        self.assertIn("weekly_watchword", record_2)
        self.assertTrue(
            record_2["weekly_watchword"].startswith("Watchword for the week")
        )

        self.assertIn("special_remarks", record_2)
        self.assertIn("Second Sunday after Christmas", record_2["special_remarks"])

        self.assertEqual(
            record_2["daily_watchword"].strip(),
            "I waited patiently for the LORD; he inclined to me and heard my cry. Psalm 40:1",
        )

        # Check third record (Jan 6 - Epiphany)
        self.assertIn("2026-01-06", parsed_data)
        record_3 = parsed_data["2026-01-06"]

        # Special remarks checks
        self.assertIn("special_remarks", record_3)
        self.assertIn("Epiphany of the Lord", record_3["special_remarks"])
        # Ensure "Watchword for the Epiphany" is preserved in special_remarks
        self.assertTrue(
            any(
                s.startswith("Watchword for the Epiphany")
                for s in record_3["special_remarks"]
            )
        )

        # Weekly watchword should NOT be present
        self.assertNotIn("weekly_watchword", record_3)

    def test_parse_no_year(self):
        """Test that parse() correctly handles dates without a year using the provided year."""
        no_year_text = """Wednesday, January 1 — Psalm 1
1 Chronicles 4:1–23; Acts 9:10–22

Do not say, “I am only a boy,” for you shall go to all to whom I send you. Jeremiah 1:7

Paul wrote: I am not ashamed of the gospel. Romans 1:16

Heavenly Guide, we know it is too easy to be ashamed. Amen."""
        parsed_data = parser.parse(no_year_text, 2025)
        self.assertIn("2025-01-01", parsed_data)
        self.assertEqual(parsed_data["2025-01-01"]["verses"][0], "Psalm 1")

    def test_writeJson(self):
        """Test that writeJson() produces the correct JSON structure."""
        parsed_data = parser.parse(SAMPLE_TEXT, 2026)
        test_filename = "2026.json"

        try:
            parser.writeJson(parsed_data, test_filename)

            with open(test_filename, "r", encoding="utf-8") as f:
                json_data = json.load(f)

            # Check Jan 1
            self.assertIn("2026-01-01", json_data)
            day1 = json_data["2026-01-01"]
            self.assertEqual(
                day1["daily_watchword"],
                "He will remove his people’s disgrace from all the earth. Isaiah 25:8 NIV",
            )
            self.assertEqual(len(day1["verses"]), 3)

            # Check Jan 4 (previously asserted as Jan 2 in the naive version)
            # Now it should be correctly identified as 2026-01-04
            self.assertIn("2026-01-04", json_data)
            self.assertNotIn("2026-01-02", json_data)  # Ensure no naive drift

            day2 = json_data["2026-01-04"]
            self.assertIn("weekly_watchword", day2)
            self.assertTrue(
                day2["weekly_watchword"].startswith("Watchword for the week")
            )

            # Check Jan 6
            self.assertIn("2026-01-06", json_data)
            day3 = json_data["2026-01-06"]
            self.assertIn("special_remarks", day3)

        finally:
            if os.path.exists(test_filename):
                os.remove(test_filename)

    def test_clean_verse(self):
        """Test the logic for cleaning verses with parentheses and merging ranges."""
        # This test will fail until the parser is updated.
        input_verse = "John 1:(1-9),10-18"
        expected_verse = "John 1:1-18"
        actual_verse = parser.clean_verse(input_verse)
        self.assertEqual(actual_verse, expected_verse)

        # Another example: "Luke 1:(1-4),5-25" -> "Luke 1:1-25"
        self.assertEqual(parser.clean_verse("Luke 1:(1-4),5-25"), "Luke 1:1-25")

        # No parentheses: "Psalm 23:1-6" -> "Psalm 23:1-6"
        self.assertEqual(parser.clean_verse("Psalm 23:1-6"), "Psalm 23:1-6")

        # Non-contiguous should NOT merge?
        # The user said "correct the range so that it is contiguous".
        # If it's already contiguous like 1-9,10-18, it should become 1-18.
        # If it's NOT contiguous, e.g., 1-9,12-18, should it stay as is (without parentheses)?
        # User said: "remove these parentheses and then correct the range so that it is contiguous."
        # This implies it might NOT be contiguous after removing parentheses, but it SHOULD be.
        # Actually, 1-9 and 10-18 ARE contiguous.
        # Let's see if there are cases like "1:(1-9),11-18" -> "1:1-9,11-18"?
        # Usually these references in the Moravian Daily Texts are meant to be a single block.
        self.assertEqual(parser.clean_verse("John 1:(1-9),11-18"), "John 1:1-9,11-18")

        # Cross-chapter comma ranges should not be truncated or mangled
        self.assertEqual(
            parser.clean_verse("John 15:26-27,16:4b-15"), "John 15:26-27,16:4b-15"
        )
        self.assertEqual(
            parser.clean_verse("James 3:13-4:3,7-8a"), "James 3:13-4:3,7-8a"
        )

        # Partial-verse letter suffixes should be preserved
        self.assertEqual(parser.clean_verse("Psalm 104:24-34,35b"), "Psalm 104:24-35b")
        self.assertEqual(
            parser.clean_verse("Joshua 24:1-2a,14-18"), "Joshua 24:1-2a,14-18"
        )


if __name__ == "__main__":
    unittest.main()
