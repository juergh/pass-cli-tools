"""Note format: free text, followed by a '---' line and deb822-style (debian/control) fields.

    Free text
    ---
    Title: value
    Multi-line:
     line 1
     .
     line 3

A note without fields has no '---' line, a note without free text starts with '---'. Multi-line values start
on the line after the title, with every line indented by a space and empty lines written as ' .'.
"""

SEPARATOR = "---"


def check_field_title(title):
    """Raise ValueError if the title can't be parsed back unambiguously. Looser than deb822, but the title
    still always ends at the first ': ' (or a ':' at the end of the line)."""
    if not title:
        raise ValueError("Missing extra field title")
    if title.splitlines() != [title]:
        raise ValueError(f"Invalid extra field title (must not contain line breaks): {title!r}")
    if title[0].isspace():
        raise ValueError(f"Invalid extra field title (must not start with whitespace): {title!r}")
    if ": " in title or title.endswith(":"):
        raise ValueError(f"Invalid extra field title (must not contain ': ' or end with ':'): {title!r}")


def check_field_value(value):
    """Raise ValueError if the value can't be parsed back unambiguously. A line '.' would be written as ' .',
    which reads back as an empty line."""
    if "." in value.splitlines():
        raise ValueError(f"Invalid extra field value (must not contain a line that is exactly '.'): {value!r}")


def check_text(text):
    """Raise ValueError if the free text contains a separator line."""
    if SEPARATOR in text.splitlines():
        raise ValueError(f"Invalid note (must not contain a line that is exactly '{SEPARATOR}')")


def format_field(title, value):
    """Format a field. Multi-line values start on the next line, with every line indented by a space and empty
    lines written as ' .'."""
    lines = value.splitlines()
    if len(lines) <= 1:
        return f"{title}: {''.join(lines)}".rstrip(" ")
    return "\n".join([f"{title}:"] + [f" {line}" if line.strip() else " ." for line in lines])


def build_note(text, fields):
    """Return the free text with the fields appended after a separator line, or None if both are empty. Raise
    ValueError if the text or fields can't be parsed back unambiguously."""
    if text:
        check_text(text)
    seen = set()
    for title, value in fields:
        check_field_title(title)
        check_field_value(value)
        if title.lower() in seen:
            raise ValueError(f"Duplicate extra field title (titles are case-insensitive): {title}")
        seen.add(title.lower())

    if not fields:
        return text or None
    block = "\n".join(format_field(title, value) for title, value in fields)
    return f"{text}\n{SEPARATOR}\n{block}" if text else f"{SEPARATOR}\n{block}"


def parse_fields(lines, first=1):
    """Parse the lines of a fields block into a list of (title, value). 'first' is the note line number of the
    first line, used in the messages. Return the fields and a list of problems."""
    fields = []
    problems = []
    for num, line in enumerate(lines, first):
        if line.startswith(" "):
            if not fields:
                problems.append(f"Line {num}: continuation line before the first field: {line!r}")
            else:
                fields[-1][2].append("" if line == " ." else line[1:])
            continue

        title, sep, value = line.partition(": ")
        if not sep:
            if not line:
                problems.append(f"Line {num}: empty line in fields (empty lines in values are written as ' .')")
                continue
            if not line.endswith(":"):
                problems.append(f"Line {num}: not a field (expected 'TITLE: VALUE' or 'TITLE:'): {line!r}")
                continue
            title, value = line[:-1], ""
        fields.append((num, title, [value] if value else []))

    parsed = []
    seen = {}
    for num, title, values in fields:
        try:
            check_field_title(title)
        except ValueError as e:
            problems.append(f"Line {num}: {e}")
        if title.lower() in seen:
            problems.append(f"Line {num}: duplicate field title {title!r} (see line {seen[title.lower()]}, titles "
                            + "are case-insensitive)")
        seen.setdefault(title.lower(), num)
        parsed.append((title, "\n".join(values)))
    return parsed, problems


def check_note(note):
    """Return a list of problems with the format of a note. The fields must be in the format produced by
    build_note()."""
    if not note:
        return []

    lines = note.split("\n")
    seps = [i for i, line in enumerate(lines) if line == SEPARATOR]
    if len(seps) > 1:
        nums = ", ".join(str(i + 1) for i in seps)
        return [f"Note contains more than one '{SEPARATOR}' line (lines {nums})"]
    if not seps:
        try:
            check_text(note)
        except ValueError:
            return [f"Note contains a '{SEPARATOR}' line with a non-standard line break"]
        return []

    sep = seps[0]
    try:
        check_text("\n".join(lines[:sep]))
    except ValueError:
        return [f"Note contains a '{SEPARATOR}' line with a non-standard line break"]
    block = lines[sep + 1 :]
    if block in ([], [""]):
        return [f"Line {sep + 1}: '{SEPARATOR}' line without fields after it"]

    fields, problems = parse_fields(block, sep + 2)
    if problems:
        return problems

    expected = "\n".join(format_field(title, value) for title, value in fields).split("\n")
    for num, (want, got) in enumerate(zip(expected, block), sep + 2):
        if want != got:
            return [f"Line {num}: fields are not in the standard format (expected {want!r}, got {got!r})"]
    if len(expected) != len(block):
        num = sep + 2 + min(len(expected), len(block))
        return [f"Line {num}: fields are not in the standard format (expected {len(expected)} lines, got "
                + f"{len(block)})"]
    return []
