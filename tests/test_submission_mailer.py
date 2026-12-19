"""FR20 mailer: SMTP is always mocked, so no real email is ever sent."""
import logging
import smtplib
from unittest.mock import MagicMock

import pytest

from quizapp.models import mailer

FAKE_ENV = {
    "MAIL_SERVER": "smtp.test.local",
    "MAIL_PORT": "587",
    "MAIL_USERNAME": "mailer",
    "MAIL_PASSWORD": "fake-password",
    "MAIL_FROM": "quiz@test.local",
}


@pytest.fixture
def fake_mail_env(monkeypatch):
    for key, value in FAKE_ENV.items():
        monkeypatch.setenv(key, value)


@pytest.fixture
def no_mail_env(monkeypatch):
    for key in FAKE_ENV:
        monkeypatch.delenv(key, raising=False)


def _send():
    return mailer.send_submission_confirmation(
        "sara@test.local", "Sara", "Demo Quiz", 7.5, 10, "2026-12-19 10:00 UTC"
    )


def test_email_is_sent_with_quiz_score_and_time(fake_mail_env, monkeypatch):
    smtp_class = MagicMock()
    monkeypatch.setattr(mailer.smtplib, "SMTP", smtp_class)
    assert _send() is True
    smtp = smtp_class.return_value.__enter__.return_value
    smtp.starttls.assert_called_once()
    smtp.login.assert_called_once_with("mailer", "fake-password")
    message = smtp.send_message.call_args.args[0]
    body = message.get_content()
    assert message["To"] == "sara@test.local" and message["From"] == "quiz@test.local"
    assert "Demo Quiz" in message["Subject"]
    assert "7.5 / 10" in body and "2026-12-19 10:00 UTC" in body


def test_port_465_uses_ssl_without_starttls(fake_mail_env, monkeypatch):
    monkeypatch.setenv("MAIL_PORT", "465")
    ssl_class = MagicMock()
    monkeypatch.setattr(mailer.smtplib, "SMTP_SSL", ssl_class)
    assert _send() is True
    ssl_class.return_value.__enter__.return_value.starttls.assert_not_called()


def test_missing_settings_logs_instead_of_sending(no_mail_env, monkeypatch, caplog):
    smtp_class = MagicMock()
    monkeypatch.setattr(mailer.smtplib, "SMTP", smtp_class)
    caplog.set_level(logging.INFO)
    assert _send() is False
    smtp_class.assert_not_called()
    assert "Demo Quiz" in caplog.text and "fake-password" not in caplog.text


def test_invalid_port_counts_as_missing_settings(fake_mail_env, monkeypatch):
    monkeypatch.setenv("MAIL_PORT", "not-a-number")
    assert _send() is False


def test_smtp_failure_is_logged_and_never_raised(fake_mail_env, monkeypatch, caplog):
    monkeypatch.setattr(mailer.smtplib, "SMTP", MagicMock(side_effect=smtplib.SMTPException("down")))
    caplog.set_level(logging.ERROR)
    assert _send() is False
    assert "Could not send confirmation" in caplog.text


def test_network_error_is_logged_and_never_raised(fake_mail_env, monkeypatch):
    monkeypatch.setattr(mailer.smtplib, "SMTP", MagicMock(side_effect=OSError("unreachable")))
    assert _send() is False


def test_student_without_email_is_skipped(fake_mail_env, caplog):
    caplog.set_level(logging.WARNING)
    assert mailer.send_submission_confirmation(None, "Sara", "Demo", 1, 2, "now") is False
    assert "no email address" in caplog.text
