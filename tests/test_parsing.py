"""Standard-library unit tests for the dependency-free helpers in app.parsing.

These intentionally exercise *real* code and import nothing beyond the standard
library, so they run with no third-party packages installed:

    python3 -m unittest discover -s tests

The FastAPI/Pydantic-dependent suites (tests/test_api.py, tests/test_triage.py)
remain pytest-based and are run separately in CI once dependencies are installed.
"""
import json
import unittest

from app.parsing import extract_json, make_ticket_id, one_of


class ExtractJsonTests(unittest.TestCase):
    def test_none_for_empty(self):
        self.assertIsNone(extract_json(""))
        self.assertIsNone(extract_json(None))  # type: ignore[arg-type]

    def test_none_when_no_object(self):
        self.assertIsNone(extract_json("just some words, no json here"))

    def test_bare_object(self):
        raw = extract_json('{"category":"billing"}')
        self.assertEqual(json.loads(raw), {"category": "billing"})

    def test_object_surrounded_by_prose(self):
        raw = extract_json('Sure! {"priority":"low"} hope that helps')
        self.assertEqual(json.loads(raw), {"priority": "low"})

    def test_fenced_json_block(self):
        text = 'Here:\n```json\n{"category":"technical","priority":"urgent"}\n```'
        self.assertEqual(
            json.loads(extract_json(text)),
            {"category": "technical", "priority": "urgent"},
        )

    def test_fenced_block_without_language_tag(self):
        text = "```\n{\"sentiment\":\"negative\"}\n```"
        self.assertEqual(json.loads(extract_json(text)), {"sentiment": "negative"})

    def test_nested_object_is_balanced(self):
        raw = extract_json('prefix {"a":1,"meta":{"b":2}} suffix')
        self.assertEqual(json.loads(raw), {"a": 1, "meta": {"b": 2}})

    def test_brace_inside_string_value_does_not_truncate(self):
        # Regression: an unbalanced "}" inside a string used to terminate the
        # scan early and yield invalid JSON.
        text = '{"draft_reply":"use the } symbol","category":"other"}'
        raw = extract_json(text)
        self.assertEqual(
            json.loads(raw),
            {"draft_reply": "use the } symbol", "category": "other"},
        )

    def test_open_brace_inside_string_value(self):
        text = '{"draft_reply":"open { brace","category":"other"}'
        self.assertEqual(
            json.loads(extract_json(text)),
            {"draft_reply": "open { brace", "category": "other"},
        )

    def test_escaped_quote_inside_string(self):
        text = '{"draft_reply":"say \\"hi\\" politely","category":"feedback"}'
        self.assertEqual(
            json.loads(extract_json(text)),
            {"draft_reply": 'say "hi" politely', "category": "feedback"},
        )

    def test_unterminated_object_returns_none(self):
        self.assertIsNone(extract_json('{"category":"billing"'))


class OneOfTests(unittest.TestCase):
    ALLOWED = ("low", "medium", "high")

    def test_exact_match(self):
        self.assertEqual(one_of("high", self.ALLOWED, "medium"), "high")

    def test_case_and_whitespace_normalised(self):
        self.assertEqual(one_of("  HIGH  ", self.ALLOWED, "medium"), "high")

    def test_unknown_falls_back_to_default(self):
        self.assertEqual(one_of("urgent", self.ALLOWED, "medium"), "medium")

    def test_non_string_falls_back_to_default(self):
        self.assertEqual(one_of(None, self.ALLOWED, "medium"), "medium")
        self.assertEqual(one_of(42, self.ALLOWED, "medium"), "medium")


class MakeTicketIdTests(unittest.TestCase):
    def test_format_is_zero_padded_with_suffix(self):
        tid = make_ticket_id(0, "abc")
        prefix, _, suffix = tid.partition("-")
        self.assertEqual(len(prefix), 13)
        self.assertTrue(prefix.isdigit())
        self.assertEqual(suffix, "abc")

    def test_newer_timestamp_sorts_first_ascending(self):
        older = make_ticket_id(1_000, "aaa")
        newer = make_ticket_id(2_000, "aaa")
        # Newer timestamp -> smaller inverse id -> sorts first ascending,
        # which is exactly what a forward Tablestore range scan relies on.
        self.assertLess(newer, older)

    def test_distinct_timestamps_yield_distinct_ids(self):
        ids = {make_ticket_id(ts, "s") for ts in range(5)}
        self.assertEqual(len(ids), 5)


if __name__ == "__main__":
    unittest.main()
