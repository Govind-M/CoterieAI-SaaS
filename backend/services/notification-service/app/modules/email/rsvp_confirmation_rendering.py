from datetime import datetime
from html import escape
from typing import Any

from app.modules.delivery.provider import EmailMessage


def render_rsvp_confirmation_email(material: dict[str, Any]) -> EmailMessage:
    status = "Attending" if material["response_status"] == "ACCEPTED" else "Not attending"
    count = material["attendee_count"]
    responded_at = datetime.fromisoformat(material["responded_at"].replace("Z", "+00:00")).strftime("%d %B %Y, %I:%M %p UTC")
    title = escape(material["wedding_title"])
    name = escape(material["contact_name"])
    return EmailMessage(
        recipient_email=material["recipient_email"],
        subject=f"Your RSVP for {material['wedding_title']}",
        text_body=f"Hello {material['contact_name']},\n\nYour RSVP for {material['wedding_title']} is recorded as: {status}. Attendees: {count}.\n\nResponded on {responded_at}.",
        html_body=f"""<!doctype html><html><body style=\"margin:0;background:#f7f5f0;color:#252b24;font-family:Arial,sans-serif;\"><main style=\"max-width:600px;margin:auto;padding:40px 24px;\"><section style=\"background:#fff;border:1px solid #dedbd3;border-radius:14px;padding:36px;\"><p style=\"margin:0 0 12px;color:#8c7048;font-size:12px;letter-spacing:1.5px;\">COTERIEAI WEDDING</p><h1 style=\"font-family:Georgia,serif;font-weight:400;\">RSVP received</h1><p>Hello {name},</p><p>Your RSVP for <strong>{title}</strong> is recorded as <strong>{escape(status)}</strong>.</p><p>Attendees: <strong>{count}</strong></p><p style=\"color:#696b66;font-size:14px;\">Responded on {escape(responded_at)}.</p></section></main></body></html>""",
    )
