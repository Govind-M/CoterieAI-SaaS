from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator


class EventFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: Annotated[str | None, Field(min_length=1, max_length=150)] = None
    description: str | None = None
    start_at: AwareDatetime | None = None
    end_at: AwareDatetime | None = None
    venue_name: Annotated[str | None, Field(max_length=200)] = None
    formatted_address: str | None = None
    city: Annotated[str | None, Field(max_length=100)] = None
    state: Annotated[str | None, Field(max_length=100)] = None
    postal_code: Annotated[str | None, Field(max_length=20)] = None
    country_code: Annotated[str | None, Field(pattern=r"^[A-Z]{2}$")] = None
    latitude: Annotated[float | None, Field(ge=-90, le=90, allow_inf_nan=False)] = None
    longitude: Annotated[float | None, Field(ge=-180, le=180, allow_inf_nan=False)] = None
    google_place_id: Annotated[str | None, Field(max_length=255)] = None
    dress_code: Annotated[str | None, Field(max_length=150)] = None
    display_order: Annotated[StrictInt | None, Field(ge=-2147483648, le=2147483647)] = None

    @field_validator("start_at", "end_at")
    @classmethod
    def convert_datetime_to_utc(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(timezone.utc) if value is not None else None


class CreateEventRequest(EventFields):
    name: Annotated[str, Field(min_length=1, max_length=150)]
    display_order: Annotated[StrictInt, Field(ge=-2147483648, le=2147483647)] = 0

    @model_validator(mode="after")
    def validate_event_period(self):
        if self.end_at is not None and (self.start_at is None or self.end_at <= self.start_at):
            raise ValueError("Event end requires a start and must be later.")
        return self


class UpdateEventRequest(EventFields):
    @model_validator(mode="after")
    def validate_patch(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")
        if any(
            getattr(self, field_name) is None
            for field_name in self.model_fields_set & {"name", "display_order"}
        ):
            raise ValueError("Name and display_order cannot be null.")
        return self


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    wedding_id: UUID
    name: str
    description: str | None
    start_at: datetime | None
    end_at: datetime | None
    venue_name: str | None
    formatted_address: str | None
    city: str | None
    state: str | None
    postal_code: str | None
    country_code: str | None
    latitude: float | None
    longitude: float | None
    google_place_id: str | None
    dress_code: str | None
    display_order: int
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
