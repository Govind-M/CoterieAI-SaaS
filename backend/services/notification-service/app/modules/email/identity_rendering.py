from html import escape

from app.modules.delivery.provider import EmailMessage


def render_verification_email(material: dict) -> EmailMessage:
    full_name = escape(material["full_name"])
    action_url = escape(material["action_url"], quote=True)

    subject = "Verify your CorterieAI email"

    text_body = (
        f"Hello {material['full_name']},\n\n"
        "Please verify your email address by opening this link:\n\n"
        f"{material['action_url']}\n\n"
        "If you did not create this account, you can ignore this email."
    )

    html_body = f"""
<!DOCTYPE html>
<html>
<body>
  <p>Hello {full_name},</p>
  <p>Please verify your email address to continue using CorterieAI.</p>
  <p><a href="{action_url}">Verify Email Address</a></p>
  <p>If you did not create this account, you can ignore this email.</p>
</body>
</html>
""".strip()

    return EmailMessage(
        recipient_email=material["recipient_email"],
        subject=subject,
        text_body=text_body,
        html_body=html_body,
    )