"""Config helpers (demo guardrails, env precedence hooks)."""

from src import config


def test_demo_password_matches():
    assert config.demo_password_matches("secret", "secret")
    assert not config.demo_password_matches("wrong", "secret")
    assert not config.demo_password_matches("longer_pw", "short")
