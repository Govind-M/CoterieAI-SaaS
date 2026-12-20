import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


InvitationRole = Literal["ADMIN", "MANAGER"]

InvitationStatus = Literal[
    "PENDING",
    "ACCEPTED",
    "DECLINED",
    "EXPIRED",
    "REVOKED",
]


class CreateInvitationRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    email: str = Field(min_length=3, max_length=255)
    intended_role: InvitationRole

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        email = value.strip().lower()

        pattern = (
            r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
            r"@"
            r"[A-Za-z0-9.-]+"
            r"\.[A-Za-z]{2,63}"
        )

        if not re.fullmatch(pattern, email):
            raise ValueError("Enter a valid email address.")

        return email


class InvitationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    wedding_id: UUID
    email: str
    intended_role: InvitationRole
    status: InvitationStatus
    expires_at: datetime
    accepted_at: datetime | None
    created_at: datetime


class InvitationDecisionResponse(BaseModel):
    invitation_id: UUID
    wedding_id: UUID
    status: Literal["ACCEPTED", "DECLINED"]
    membership_id: UUID | None