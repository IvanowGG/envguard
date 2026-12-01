import pytest

from envguard.validators import validate


@pytest.mark.parametrize(
    ("type_name", "value", "opts"),
    [
        ("str", "anything", {}),
        ("str", "abc", {"min_length": 3, "max_length": 3}),
        ("int", "42", {}),
        ("int", "-7", {"min": -10}),
        ("float", "3.14", {}),
        ("float", "1e3", {"max": 1000}),
        ("bool", "TRUE", {}),
        ("bool", "off", {}),
        ("port", "8080", {}),
        ("url", "https://example.com/path", {}),
        ("url", "postgres://u:p@db:5432/app", {"schemes": ["postgres", "postgresql"]}),
        ("url", "sqlite:///tmp/app.db", {}),
        ("email", "dev@example.co.uk", {}),
        ("enum", "info", {"choices": ["debug", "info"]}),
        ("enum", "INFO", {"choices": ["debug", "info"], "case_sensitive": False}),
        ("regex", "sk_abc123", {"pattern": r"sk_[a-z0-9]+"}),
    ],
)
def test_valid_values(type_name, value, opts):
    assert validate(type_name, value, opts) is None


@pytest.mark.parametrize(
    ("type_name", "value", "opts", "fragment"),
    [
        ("str", "ab", {"min_length": 3}, "at least 3"),
        ("str", "abcd", {"max_length": 3}, "at most 3"),
        ("int", "4.2", {}, "expected an integer"),
        ("int", "5", {"max": 4}, "<= 4"),
        ("int", "1", {"min": 2}, ">= 2"),
        ("float", "abc", {}, "expected a number"),
        ("bool", "maybe", {}, "expected a boolean"),
        ("port", "0", {}, "between 1 and 65535"),
        ("port", "70000", {}, "between 1 and 65535"),
        ("port", "http", {}, "expected a port"),
        ("url", "example.com", {}, "expected a URL"),
        ("url", "https://", {}, "with a host"),
        ("url", "mysql://db/app", {"schemes": ["postgres"]}, "scheme must be one of"),
        ("email", "not-an-email", {}, "expected an email"),
        ("email", "a@b", {}, "expected an email"),
        ("enum", "INFO", {"choices": ["debug", "info"]}, "must be one of"),
        ("regex", "sk_ABC", {"pattern": r"sk_[a-z]+"}, "does not match"),
        ("regex", "xsk_abc", {"pattern": r"sk_[a-z]+"}, "does not match"),
        ("int", "12345", {"max_length": 4}, "at most 4"),
    ],
)
def test_invalid_values(type_name, value, opts, fragment):
    reason = validate(type_name, value, opts)
    assert reason is not None
    assert fragment in reason
