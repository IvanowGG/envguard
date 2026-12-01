import pytest

from envguard.secrets import detect, is_placeholder, mask, shannon_entropy

# Fake credentials assembled at runtime so this file itself never trips scanners.
AWS = "AKIA" + "ABCDEFGHIJKLMNOP"
GITHUB = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
STRIPE = "sk_live_" + "4eC39HqLyjWDarjtT1zdp7dc"


@pytest.mark.parametrize(
    ("key", "value", "fragment"),
    [
        ("AWS_ACCESS_KEY_ID", AWS, "AWS access key"),
        ("GH", GITHUB, "GitHub token"),
        ("STRIPE", STRIPE, "Stripe live key"),
        ("KEY", "-----BEGIN RSA PRIVATE KEY-----\nabc", "Private key"),
        ("DATABASE_URL", "postgres://admin:hunter2@db:5432/app", "embedded credentials"),
        ("RANDOM", "q8Zr4Lk2Vx9Pm3Ty7Wn1Bc6", "high-entropy"),
        ("DB_PASSWORD", "correcthorse", "credential-like name"),
    ],
)
def test_detects_secrets(key, value, fragment):
    finding = detect(key, value)
    assert finding is not None
    assert fragment in finding.reason


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("DB_PASSWORD", "changeme"),
        ("API_KEY", "<your-api-key>"),
        ("API_KEY", "${API_KEY}"),
        ("TOKEN", ""),
        ("LOG_LEVEL", "info"),
        ("DATABASE_URL", "postgres://db:5432/app"),
        ("DATABASE_URL", "postgres://db.internal:5432/orders_prod"),
        ("WEBHOOK", "https://hooks.example.com/services/build-status"),
        ("GREETING", "hello world this is a long sentence"),
        ("PATH_LIKE", "/usr/local/share/application"),
    ],
)
def test_ignores_non_secrets(key, value):
    assert detect(key, value) is None


def test_entropy_bounds():
    assert shannon_entropy("") == 0.0
    assert shannon_entropy("aaaa") == 0.0
    assert shannon_entropy("abcd") == pytest.approx(2.0)


def test_placeholder_and_mask():
    assert is_placeholder("CHANGE_ME")
    assert not is_placeholder("real-value")
    assert mask("abc") == "***"
    assert mask("supersecretvalue") == "supe************"
