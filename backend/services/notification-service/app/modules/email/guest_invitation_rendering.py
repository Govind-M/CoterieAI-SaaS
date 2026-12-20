from datetime import datetime
from html import escape
from typing import Any

from app.modules.delivery.provider import EmailMessage


def render_guest_invitation_email(material: dict[str, Any]) -> EmailMessage:
    contact_name = escape(material["contact_name"])
    wedding_title = escape(material["wedding_title"])
    action_url = escape(material["action_url"], quote=True)
    expiry = escape(datetime.fromisoformat(material["expires_at"].replace("Z", "+00:00")).strftime("%d %B %Y, %I:%M %p UTC"))
    subject = f"You are invited to {material['wedding_title']}"
    return EmailMessage(
        recipient_email=material["recipient_email"],
        subject=subject,
        text_body=f"Hello {material['contact_name']},\n\nYou have been invited to {material['wedding_title']}. View your invitation: {material['action_url']}\n\nThis link expires on {expiry}.",
        html_body=f"""<!doctype html><html><body style=\"margin:0;background:#f7f5f0;color:#252b24;font-family:Arial,sans-serif;\"><main style=\"max-width:600px;margin:auto;padding:40px 24px;\"><section style=\"background:#fff;border:1px solid #dedbd3;border-radius:14px;padding:36px;\"><p style=\"margin:0 0 12px;color:#8c7048;font-size:12px;letter-spacing:1.5px;\">COTERIEAI WEDDING</p><h1 style=\"font-family:Georgia,serif;font-weight:400;\">You are invited to {wedding_title}.</h1><p>Hello {contact_name},</p><p>Open your personal invitation to view the details and RSVP when it becomes available.</p><p style=\"margin:30px 0;\"><a href=\"{action_url}\" style=\"display:inline-block;background:#516653;color:#fff;padding:14px 22px;border-radius:6px;text-decoration:none;\">View invitation</a></p><p style=\"color:#696b66;font-size:14px;\">This link expires on {expiry}.</p></section></main></body></html>""",
    )
