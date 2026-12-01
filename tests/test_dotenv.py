import pytest

from envguard.dotenv import DotenvError, parse


def test_basic_pairs_and_comments():
    env = parse("# comment\nA=1\n\nB = two \nexport C=3\n")
    assert env.as_dict() == {"A": "1", "B": "two", "C": "3"}
    assert [e.line for e in env.entries] == [2, 4, 5]


def test_inline_comment_only_after_whitespace():
    env = parse("URL=http://x/#frag\nPORT=80 # web\n")
    assert env.as_dict() == {"URL": "http://x/#frag", "PORT": "80"}


def test_single_quotes_are_literal():
    env = parse(r"A='hello # not a comment \n'" + "\n")
    assert env.as_dict()["A"] == r"hello # not a comment \n"


def test_double_quotes_process_escapes():
    env = parse(r'A="line1\nline2\t\"q\""' + "\n")
    assert env.as_dict()["A"] == 'line1\nline2\t"q"'


def test_multiline_double_quoted_value_tracks_lines():
    env = parse('KEY="-----BEGIN\nabc\n-----END"\nNEXT=1\n')
    assert env.as_dict()["KEY"] == "-----BEGIN\nabc\n-----END"
    assert env.line_of("NEXT") == 4


def test_empty_value():
    assert parse("EMPTY=\n").as_dict() == {"EMPTY": ""}


def test_crlf_and_bom():
    env = parse("\ufeffA=1\r\nB=2\r\n")
    assert env.as_dict() == {"A": "1", "B": "2"}


def test_duplicates_reported_and_last_wins():
    env = parse("A=1\nB=2\nA=3\n")
    assert env.as_dict()["A"] == "3"
    assert env.duplicates() == {"A": [1, 3]}
    assert env.names() == ["A", "B"]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("NOEQUALS\n", "expected KEY=value"),
        ("1BAD=x\n", "invalid key"),
        ('A="unterminated\n', "unterminated double-quoted"),
        ("A='oops\n", "unterminated single-quoted"),
        ('A="x" trailing\n', "unexpected text"),
    ],
)
def test_errors(text, message):
    with pytest.raises(DotenvError, match=message) as exc:
        parse(text, path=".env")
    assert exc.value.line == 1
    assert str(exc.value).startswith(".env:1")
