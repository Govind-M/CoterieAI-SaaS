from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.modules.events.schemas import CreateEventRequest, UpdateEventRequest


def test_create_event_requires_end_after_start() -> None:
    with pytest.raises(ValidationError):
        CreateEventRequest(
            name="Sangeet",
            start_at=datetime(2026, 12, 20, 18, tzinfo=timezone.utc),
            end_at=datetime(2026, 12, 20, 17, tzinfo=timezone.utc),
        )


def test_update_event_rejects_empty_payload() -> None:
    with pytest.raises(ValidationError):
        UpdateEventRequest()


def test_update_event_allows_optional_description_to_be_cleared() -> None:
    payload = UpdateEventRequest(description=None)

    assert payload.model_dump(exclude_unset=True) == {"description": None}
