from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.guest_service_auth import verify_guest_service
from app.database import get_db
from app.models import Event


router = APIRouter(prefix="/internal/v1", include_in_schema=False)


class GuestEventValidationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_ids: list[UUID] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_unique_events(self):
        if len(self.event_ids) != len(set(self.event_ids)):
            raise ValueError("Duplicate event IDs are not allowed.")
        return self


ServiceAuthenticated = Annotated[None, Depends(verify_guest_service)]


@router.post("/weddings/{wedding_id}/guest-event-validation")
def validate_guest_events(
    wedding_id: UUID,
    data: GuestEventValidationRequest,
    _: ServiceAuthenticated,
    db: Session = Depends(get_db),
) -> dict:
    event_ids = set(data.event_ids)
    found_ids = set(
        db.scalars(
            select(Event.id).where(
                Event.wedding_id == wedding_id,
                Event.id.in_(event_ids),
                Event.deleted_at.is_(None),
            )
        ).all()
    )

    if found_ids != event_ids:
        raise ApiError(422, "INVALID_EVENT_REFERENCES", "Select active events from this wedding workspace.")

    return {
        "success": True,
        "message": "Guest event references validated.",
        "data": {
            "wedding_id": str(wedding_id),
            "validated_event_ids": sorted(str(event_id) for event_id in event_ids),
        },
    }


@router.post("/weddings/{wedding_id}/guest-invitation-events")
def guest_invitation_events(
    wedding_id: UUID,
    data: GuestEventValidationRequest,
    _: ServiceAuthenticated,
    db: Session = Depends(get_db),
) -> dict:
    events = db.execute(
        select(Event.id, Event.start_at).where(
            Event.wedding_id == wedding_id,
            Event.id.in_(set(data.event_ids)),
            Event.deleted_at.is_(None),
        )
    ).all()
    if len(events) != len(set(data.event_ids)):
        raise ApiError(422, "INVALID_EVENT_REFERENCES", "Select active events from this wedding workspace.")
    return {
        "success": True,
        "message": "Guest invitation events retrieved successfully.",
        "data": {
            "wedding_id": str(wedding_id),
            "events": [
                {"id": str(event_id), "start_at": start_at.isoformat() if start_at else None}
                for event_id, start_at in sorted(events, key=lambda item: str(item[0]))
            ],
        },
    }


@router.post("/weddings/{wedding_id}/guest-rsvp-events")
def guest_rsvp_events(
    wedding_id: UUID,
    data: GuestEventValidationRequest,
    _: ServiceAuthenticated,
    db: Session = Depends(get_db),
) -> dict:
    events = db.scalars(
        select(Event).where(
            Event.wedding_id == wedding_id,
            Event.id.in_(set(data.event_ids)),
            Event.deleted_at.is_(None),
        )
    ).all()
    if len(events) != len(set(data.event_ids)):
        raise ApiError(422, "INVALID_EVENT_REFERENCES", "Select active events from this wedding workspace.")
    return {
        "success": True,
        "message": "Guest RSVP events retrieved successfully.",
        "data": {
            "wedding_id": str(wedding_id),
            "events": [
                {
                    "id": str(event.id),
                    "name": event.name,
                    "start_at": event.start_at.isoformat() if event.start_at else None,
                    "end_at": event.end_at.isoformat() if event.end_at else None,
                    "venue_name": event.venue_name,
                    "formatted_address": event.formatted_address,
                }
                for event in sorted(events, key=lambda item: str(item.id))
            ],
        },
    }
