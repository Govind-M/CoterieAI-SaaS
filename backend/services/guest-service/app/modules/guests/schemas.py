from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


RsvpStatus = Literal["PENDING", "ACCEPTED", "DECLINED"]


class GuestFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, populate_by_name=True)

    contact_name: str | None = Field(default=None, min_length=1, max_length=150)
    email: str | None = Field(default=None, max_length=255)
    phone_number: str | None = Field(default=None, max_length=40)
    permitted_attendee_count: int | None = Field(
        default=None,
        alias="permitted_attendees",
        ge=1,
        le=1000,
    )
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not value or "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("Enter a valid email address.")
        return value.lower()

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, value: str | None) -> str | None:
        if value == "":
            raise ValueError("Phone number cannot be blank.")
        return value


class CreateGuestRequest(GuestFields):
    contact_name: str = Field(min_length=1, max_length=150)
    permitted_attendee_count: int = Field(alias="permitted_attendees", ge=1, le=1000)
    invited_event_ids: list[UUID] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def validate_contact_and_events(self):
        if not self.email and not self.phone_number:
            raise ValueError("Provide an email address or phone number.")
        if len(set(self.invited_event_ids)) != len(self.invited_event_ids):
            raise ValueError("Each invited event can be selected only once.")
        return self


class UpdateGuestRequest(GuestFields):
    @model_validator(mode="after")
    def require_a_change(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        return self


class ReplaceGuestEventsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invited_event_ids: list[UUID] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def validate_events(self):
        if len(set(self.invited_event_ids)) != len(self.invited_event_ids):
            raise ValueError("Each invited event can be selected only once.")
        return self
