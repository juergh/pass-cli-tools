import re

import pytest

from pass_cli_tools.note import build_note, check_note, format_field


@pytest.mark.parametrize(
    "title, value, expected",
    [
        ("A", "b", "A: b"),
        ("A", "", "A:"),
        ("A", "b  ", "A: b"),
        ("A", "x=y: z", "A: x=y: z"),
        ("A", "l1\n\nl3", "A:\n l1\n .\n l3"),
        ("A", "l1\n  \nl3", "A:\n l1\n .\n l3"),
    ],
)
def test_format_field(title, value, expected):
    assert format_field(title, value) == expected


@pytest.mark.parametrize(
    "text, fields, expected",
    [
        (None, [], None),
        ("", [], None),
        ("hi", [], "hi"),
        ("hi\n\nthere", [("A", "b")], "hi\n\nthere\n---\nA: b"),
        (None, [("A", "b"), ("C", "d\ne")], "---\nA: b\nC:\n d\n e"),
    ],
)
def test_build_note(text, fields, expected):
    assert build_note(text, fields) == expected


@pytest.mark.parametrize(
    "text, fields, message",
    [
        ("a\n---\nb", [], "must not contain a line that is exactly '---'"),
        (None, [("", "b")], "Missing extra field title"),
        (None, [("A\n", "b")], "must not contain line breaks"),
        (None, [(" A", "b")], "must not start with whitespace"),
        (None, [("A: B", "b")], "must not contain ': '"),
        (None, [("A:", "b")], "end with ':'"),
        (None, [("A", "x\n.\ny")], "line that is exactly '.'"),
        (None, [("A", "b"), ("a", "c")], "Duplicate extra field title"),
    ],
)
def test_build_note_invalid(text, fields, message):
    with pytest.raises(ValueError, match=re.escape(message)):
        build_note(text, fields)


@pytest.mark.parametrize(
    "text, fields",
    [
        ("hi", []),
        ("Looks: like a field\n\n--- not a separator", []),
        ("hi", [("A", "b"), ("Url", "https://x"), ("Empty", ""), ("Multi", "l1\n\nl3\n")]),
        (None, [("A:B", "c"), ("Key", "a: b")]),
    ],
)
def test_check_note_valid(text, fields):
    assert check_note(build_note(text, fields)) == []


def test_check_note_empty():
    assert check_note(None) == []
    assert check_note("") == []


@pytest.mark.parametrize(
    "note, message",
    [
        ("a\n---\nA: b\n---\nC: d", "more than one '---' line (lines 2, 4)"),
        ("a\n---", "Line 2: '---' line without fields after it"),
        ("a\n---\n", "Line 2: '---' line without fields after it"),
        ("a\r---\rb", "non-standard line break"),
        ("a\r---\n---\nA: b", "non-standard line break"),
        ("---\n continued\nA: b", "Line 2: continuation line before the first field"),
        ("---\nA: b\n\nC: d", "Line 3: empty line in fields"),
        ("---\nA: b\n", "Line 3: empty line in fields"),
        ("---\nnot a field", "Line 2: not a field"),
        ("---\n\tA: b", "Line 2: Invalid extra field title (must not start with whitespace)"),
        ("---\nA:: b", "Line 2: Invalid extra field title (must not contain ': ' or end with ':')"),
        ("---\nA: b\na: c", "Line 3: duplicate field title 'a' (see line 2"),
        ("---\nA: b ", "Line 2: fields are not in the standard format (expected 'A: b', got 'A: b ')"),
        ("---\nA: ", "Line 2: fields are not in the standard format (expected 'A:', got 'A: ')"),
        ("---\nA:\n b", "Line 2: fields are not in the standard format (expected 'A: b', got 'A:')"),
        ("---\nA: b\n c", "Line 2: fields are not in the standard format (expected 'A:', got 'A: b')"),
        ("---\nA:\n b\n \n c", "Line 4: fields are not in the standard format (expected ' .', got ' ')"),
        ("---\nA:\n b\n .\n .", "Line 5: fields are not in the standard format (expected 3 lines, got 4)"),
    ],
)
def test_check_note_invalid(note, message):
    problems = check_note(note)
    assert problems, note
    assert any(message in problem for problem in problems), problems
