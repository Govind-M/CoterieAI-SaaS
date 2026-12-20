from datetime import date, datetime
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


DateStatus = Literal["CONFIRMED", "APPROXIMATE", "UNDECIDED"]
Role = Literal["ADMIN", "MANAGER"]
PermissionLevel = Literal["NO_ACCESS", "VIEW", "MANAGE"]

MODULES = (
    "wedding_details",
    "events",
    "tasks",
    "guests",
    "vendors",
    "expenses",
    "gallery",
    "website",
    "activity",
)


class LocationInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=150)
    address: str | None = Field(default=None, max_length=1000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Latitude and longitude must be provided together.")

        return self


class CreateWeddingRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    bride_name: str = Field(min_length=1, max_length=150)
    groom_name: str = Field(min_length=1, max_length=150)
    date_status: DateStatus
    wedding_date: date | None = None
    approximate_start_date: date | None = None
    approximate_end_date: date | None = None
    primary_location: LocationInput
    welcome_message: str | None = Field(default=None, max_length=4000)
    description: str | None = Field(default=None, max_length=8000)

    @field_validator("bride_name", "groom_name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be empty.")

        return value

    @model_validator(mode="after")
    def validate_date_shape(self):
        validate_date_fields(
            self.date_status,
            self.wedding_date,
            self.approximate_start_date,
            self.approximate_end_date,
        )
        return self


class UpdateWeddingRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    bride_name: str | None = Field(default=None, min_length=1, max_length=150)
    groom_name: str | None = Field(default=None, min_length=1, max_length=150)
    date_status: DateStatus | None = None
    wedding_date: date | None = None
    approximate_start_date: date | None = None
    approximate_end_date: date | None = None
    primary_location: LocationInput | None = None
    welcome_message: str | None = Field(default=None, max_length=4000)
    description: str | None = Field(default=None, max_length=8000)

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")

        required_values = {
            "bride_name": self.bride_name,
            "groom_name": self.groom_name,
            "date_status": self.date_status,
            "primary_location": self.primary_location,
        }

        for field_name in self.model_fields_set:
            if field_name in required_values and required_values[field_name] is None:
                raise ValueError(f"{field_name} cannot be null.")

        return self


class UpdateSettingsRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    timezone: str | None = Field(default=None, max_length=100)
    currency_code: str | None = Field(default=None, min_length=3, max_length=3)
    date_format: Literal["DD_MMM_YYYY", "DD_MM_YYYY"] | None = None
    time_format: Literal["12H", "24H"] | None = None
    rsvp_submissions_open: bool | None = None
    default_language: str | None = Field(default=None, min_length=2, max_length=10)
    gallery_visibility: Literal["PRIVATE", "LINK_ONLY", "PUBLIC"] | None = None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return value

        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError:
            raise ValueError("Use a valid IANA timezone.") from None

        return value

    @field_validator("currency_code")
    @classmethod
    def validate_currency(cls, value: str | None) -> str | None:
        if value is None:
            return value

        if not value.isupper() or not value.isalpha():
            raise ValueError("Currency code must contain three uppercase letters.")

        return value

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one setting to update.")

        for field_name in self.model_fields_set:
            if getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")

        return self


class ChangeMemberRoleRequest(BaseModel):
    role: Role


class ReplacePermissionsRequest(BaseModel):
    permissions: dict[str, PermissionLevel]

    @model_validator(mode="after")
    def validate_permissions(self):
        if set(self.permissions) != set(MODULES):
            raise ValueError(
                "Permissions must contain every supported workspace module."
            )

        return self


class WeddingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    bride_name: str
    groom_name: str
    date_status: str
    wedding_date: date | None
    approximate_start_date: date | None
    approximate_end_date: date | None
    primary_location: dict | None
    welcome_message: str | None
    description: str | None
    cover_image_key: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class MembershipResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    wedding_id: UUID
    user_id: UUID
    role: Role
    is_active: bool
    joined_at: datetime


class SettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    timezone: str
    currency_code: str
    date_format: str
    time_format: str
    rsvp_submissions_open: bool
    default_language: str
    gallery_visibility: str


class PermissionsResponse(BaseModel):
    membership_id: UUID
    role: Role
    stored_permissions: dict[str, PermissionLevel]
    effective_permissions: dict[str, PermissionLevel]


def validate_date_fields(
    date_status: str,
    wedding_date: date | None,
    approximate_start_date: date | None,
    approximate_end_date: date | None,
) -> None:
    if date_status == "CONFIRMED":
        if (
            wedding_date is None
            or approximate_start_date is not None
            or approximate_end_date is not None
        ):
            raise ValueError(
                "A confirmed wedding needs one wedding date only."
            )

    if date_status == "APPROXIMATE":
        if (
            wedding_date is not None
            or approximate_start_date is None
            or approximate_end_date is None
        ):
            raise ValueError(
                "An approximate wedding needs a start and end date."
            )

        if approximate_start_date > approximate_end_date:
            raise ValueError(
                "Approximate start date cannot be after end date."
            )

    if date_status == "UNDECIDED":
        if any(
            (
                wedding_date,
                approximate_start_date,
                approximate_end_date,
            )
        ):
            raise ValueError(
                "An undecided wedding cannot contain date fields."
            )