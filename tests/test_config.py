"""Config helpers (demo guardrails, env precedence hooks)."""

from src import config


def test_demo_password_matches():
    assert config.demo_password_matches("secret", "secret")
    assert not config.demo_password_matches("wrong", "secret")
    assert not config.demo_password_matches("longer_pw", "short")


def test_project_repo_url_default(monkeypatch):
    monkeypatch.delenv("PROJECT_REPO_URL", raising=False)
    url = config.project_repo_url()
    assert url and "github.com" in url


def test_project_repo_url_override(monkeypatch):
    monkeypatch.setenv("PROJECT_REPO_URL", "https://example.com/myrepo")
    assert config.project_repo_url() == "https://example.com/myrepo"


def test_project_repo_url_hidden(monkeypatch):
    monkeypatch.setenv("PROJECT_REPO_URL", "")
    assert config.project_repo_url() is None


def test_app_footer_text(monkeypatch):
    monkeypatch.delenv("APP_FOOTER_TEXT", raising=False)
    assert config.app_footer_text() is None
    monkeypatch.setenv("APP_FOOTER_TEXT", "  Vahdettin Karataş  ")
    assert config.app_footer_text() == "Vahdettin Karataş"
