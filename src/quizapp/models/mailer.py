"""Submission confirmation email (FR20), sent with Python's smtplib.

Settings come from the environment: MAIL_SERVER, MAIL_PORT, MAIL_USERNAME,
MAIL_PASSWORD, MAIL_FROM. If they are missing, or sending fails, the email is
logged instead and nothing is raised: a saved submission must never be lost
because of a mail problem.
"""
from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage

logger = logging.getLogger(__name__)

SMTP_TIMEOUT_SECONDS = 10
SMTPS_PORT = 465


def _read_settings() -> dict[str, object] | None:
    server = os.environ.get("MAIL_SERVER", "").strip()
    sender = os.environ.get("MAIL_FROM", "").strip()
    if not server or not sender:
        return None
    try:
        port = int(os.environ.get("MAIL_PORT", "587").strip() or "587")
    except ValueError:
        return None
    return {
        "server": server,
        "port": port,
        "username": os.environ.get("MAIL_USERNAME", "").strip(),
        "password": os.environ.get("MAIL_PASSWORD", ""),
        "sender": sender,
    }


def build_confirmation(
    to_email: str,
    sender: str,
    student_name: str,
    quiz_title: str,
    score: float,
    max_score: float,
    submitted_at: str,
) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = f"Submission received: {quiz_title}"
    message["From"] = sender
    message["To"] = to_email
    message.set_content(
        f"Hello {student_name},\n\n"
        f"Your submission for \"{quiz_title}\" was received.\n"
        f"Score: {score:g} / {max_score:g}\n"
        f"Submitted at: {submitted_at}\n"
    )
    return message


def send_submission_confirmation(
    to_email: str | None,
    student_name: str,
    quiz_title: str,
    score: float,
    max_score: float,
    submitted_at: str,
) -> bool:
    """Send the confirmation. Returns True if it was handed to the SMTP server."""
    if not to_email:
        logger.warning("Confirmation for quiz %r not sent: the student has no email address.", quiz_title)
        return False

    settings = _read_settings()
    sender = str(settings["sender"]) if settings else "noreply@quizapp.local"
    message = build_confirmation(to_email, sender, student_name, quiz_title, score, max_score, submitted_at)

    if settings is None:
        logger.warning(
            "Mail is not configured; confirmation logged instead. To=%s Subject=%s Body=%s",
            to_email,
            message["Subject"],
            message.get_content().strip(),
        )
        return False

    try:
        port = int(settings["port"])  # type: ignore[call-overload]
        smtp_class = smtplib.SMTP_SSL if port == SMTPS_PORT else smtplib.SMTP
        with smtp_class(str(settings["server"]), port, timeout=SMTP_TIMEOUT_SECONDS) as smtp:
            if smtp_class is smtplib.SMTP:
                smtp.starttls()
            if settings["username"]:
                smtp.login(str(settings["username"]), str(settings["password"]))
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        logger.error(
            "Could not send confirmation to %s (%s: %s). Body logged: %s",
            to_email,
            type(exc).__name__,
            exc,
            message.get_content().strip(),
        )
        return False
    return True
