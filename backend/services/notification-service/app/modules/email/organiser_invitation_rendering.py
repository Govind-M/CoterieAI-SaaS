from datetime import datetime
from html import escape
from typing import Any

from app.modules.delivery.provider import EmailMessage


def display_role(role: str) -> str:
    role_names = {
        "ADMIN": "Administrator",
        "MANAGER": "Planner",
    }
    return role_names.get(role, role.title())


def display_expiry(expires_at: str) -> str:
    value = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
    return value.strftime("%d %B %Y, %I:%M %p UTC")


def render_organiser_invitation_email(
    material: dict[str, Any],
) -> EmailMessage:
    recipient_email = material["recipient_email"]
    wedding_title = material["wedding_title"]
    intended_role = display_role(material["intended_role"])
    action_url = material["action_url"]
    expires_at = display_expiry(material["expires_at"])

    safe_wedding_title = escape(wedding_title)
    safe_role = escape(intended_role)
    safe_action_url = escape(action_url, quote=True)
    safe_expiry = escape(expires_at)

    subject = f"You have been invited to {wedding_title}"

    text_body = (
        f"You have been invited to join {wedding_title} as a {intended_role}.\n\n"
        f"Accept your invitation: {action_url}\n\n"
        f"This invitation expires on {expires_at}.\n\n"
        "If you were not expecting this invitation, you can ignore this email."
    )

    html_body = f"""
<!doctype html>
<html lang="en">
  <body style="margin:0;background:#f7f5f0;color:#252b24;font-family:Arial,sans-serif;">
    <main style="max-width:600px;margin:0 auto;padding:40px 24px;">
      <section style="background:#ffffff;border:1px solid #dedbd3;border-radius:14px;padding:36px;">
        <p style="margin:0 0 12px;color:#8c7048;font-size:12px;letter-spacing:1.5px;">
          COTERIEAI WEDDING WORKSPACE
        </p>
        <h1 style="margin:0 0 18px;font-family:Georgia,serif;font-size:32px;font-weight:400;">
          You are invited.
        </h1>
        <p style="line-height:1.6;">
          You have been invited to join
          <strong>{safe_wedding_title}</strong>
          as a <strong>{safe_role}</strong>.
        </p>
        <p style="line-height:1.6;">
          Accept the invitation to collaborate inside the shared wedding workspace.
        </p>
        <p style="margin:30px 0;">
          <a
            href="{safe_action_url}"
            style="display:inline-block;background:#516653;color:#ffffff;padding:14px 22px;border-radius:6px;text-decoration:none;"
          >
            Accept invitation
          </a>
        </p>
        <p style="color:#696b66;font-size:14px;line-height:1.5;">
          This invitation expires on {safe_expiry}.
        </p>
        <p style="color:#696b66;font-size:14px;line-height:1.5;">
          If you were not expecting this invitation, you can safely ignore this email.
        </p>
      </section>
    </main>
  </body>
</html>
""".strip()

    return EmailMessage(
        recipient_email=recipient_email,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
    )