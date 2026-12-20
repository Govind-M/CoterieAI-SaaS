import re
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


email_pattern = re.compile(
    r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?"
    r"\.[A-Za-z]{2,63}"
)


class IdentityEmailReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: UUID
    user_id: UUID


class OrganiserInvitationReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: UUID
    invitation_id: UUID
    wedding_id: UUID


class GuestInvitationReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: UUID
    invitation_id: UUID
    wedding_id: UUID
    household_id: UUID


class CreateEmailJobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipient_email: str = Field(min_length=3, max_length=255)
    template_key: str
    template_data: (
        IdentityEmailReference | OrganiserInvitationReference | GuestInvitationReference
    )
    idempotency_key: str = Field(min_length=1, max_length=200)

    @field_validator("recipient_email")
    @classmethod
    def validate_recipient_email(cls, value: str) -> str:
        value = value.strip().lower()

        if not email_pattern.fullmatch(value):
            raise ValueError("Invalid recipient email.")

        return value

    @field_validator("template_key")
    @classmethod
    def validate_template_key(cls, value: str) -> str:
        allowed = {
            "EMAIL_VERIFICATION",
            "PASSWORD_RESET",
            "ORGANISER_INVITATION",
            "GUEST_INVITATION",
            "RSVP_CONFIRMATION",
        }

        if value not in allowed:
            raise ValueError("Unsupported email template.")

        return value

    @field_validator("idempotency_key")
    @classmethod
    def validate_idempotency_key(cls, value: str) -> str:
        if not re.fullmatch(r"[!-~]+", value):
            raise ValueError("Invalid idempotency key.")

        return value

    @model_validator(mode="after")
    def validate_template_data(self):
        identity_templates = {
            "EMAIL_VERIFICATION",
            "PASSWORD_RESET",
        }

        if (
            self.template_key in identity_templates
            and not isinstance(self.template_data, IdentityEmailReference)
        ):
            raise ValueError(
                "Identity email templates require identity template data."
            )

        if (
            self.template_key in {"GUEST_INVITATION", "RSVP_CONFIRMATION"}
            and not isinstance(self.template_data, GuestInvitationReference)
        ):
            raise ValueError("Guest invitation emails require invitation template data.")

        if (
            self.template_key == "ORGANISER_INVITATION"
            and not isinstance(
                self.template_data,
                OrganiserInvitationReference,
            )
        ):
            raise ValueError(
                "Organiser invitation emails require invitation template data."
            )

        return self


class EmailJobResponse(BaseModel):
    job_id: UUID
    status: str
