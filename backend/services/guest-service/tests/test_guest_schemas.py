import pytest
from pydantic import ValidationError

from app.modules.guests.schemas import CreateGuestRequest, ReplaceGuestEventsRequest, UpdateGuestRequest


def test_guest_creation_accepts_email_only() -> None:
    request = CreateGuestRequest(
        contact_name="Asha Sharma",
        email="ASHA@example.com",
        permitted_attendees=2,
    )
    assert request.email == "asha@example.com"


def test_guest_creation_requires_contact_method() -> None:
    with pytest.raises(ValidationError):
        CreateGuestRequest(contact_name="Asha Sharma", permitted_attendees=2)


def test_guest_events_cannot_repeat() -> None:
    event_id = "b60947dc-4e2d-4e90-8298-a86eeec5ae99"
    with pytest.raises(ValidationError):
        ReplaceGuestEventsRequest(invited_event_ids=[event_id, event_id])


def test_guest_update_requires_a_change() -> None:
    with pytest.raises(ValidationError):
        UpdateGuestRequest()
