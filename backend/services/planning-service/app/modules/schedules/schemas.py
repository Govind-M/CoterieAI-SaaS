from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator


class ScheduleFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: Annotated[str | None, Field(min_length=1, max_length=200)] = None
    description: str | None = None
    start_at: AwareDatetime | None = None
    end_at: AwareDatetime | None = None
    display_order: Annotated[StrictInt | None, Field(ge=-2147483648, le=2147483647)] = None

    @field_validator("start_at", "end_at")
    @classmethod
    def convert_datetime_to_utc(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(timezone.utc) if value is not None else None


class CreateScheduleRequest(ScheduleFields):
    title: Annotated[str, Field(min_length=1, max_length=200)]
    start_at: AwareDatetime
    display_order: Annotated[StrictInt, Field(ge=-2147483648, le=2147483647)] = 0

    @model_validator(mode="after")
    def validate_period(self):
        if self.end_at is not None and self.end_at <= self.start_at:
            raise ValueError("Schedule end must be later than its start.")
        return self


class UpdateScheduleRequest(ScheduleFields):
    @model_validator(mode="after")
    def validate_patch(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")
        if any(getattr(self, field_name) is None for field_name in self.model_fields_set & {"title", "start_at", "display_order"}):
            raise ValueError("Title, start_at, and display_order cannot be null.")
        return self


class ScheduleReplacementItem(CreateScheduleRequest):
    id: UUID


class ReplaceScheduleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ScheduleReplacementItem]

    @model_validator(mode="after")
    def validate_unique_ids(self):
        if len({item.id for item in self.items}) != len(self.items):
            raise ValueError("Each schedule item may appear only once.")
        return self


class ScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    wedding_id: UUID
    event_id: UUID
    title: str
    description: str | None
    start_at: datetime
    end_at: datetime | None
    display_order: int
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
