import ipaddress
from datetime import datetime
from urllib.parse import urlsplit
from uuid import UUID

import httpx

from app.core.errors import ApiError
from app.core.settings import Settings, get_settings


def validation_endpoint(settings: Settings, wedding_id: UUID) -> str:
    try:
        parsed = urlsplit(settings.planning_service_url)
        is_local = parsed.hostname == "localhost"
        if not is_local:
            try:
                is_local = ipaddress.ip_address(parsed.hostname or "").is_loopback
            except ValueError:
                pass

        local_http_allowed = (
            settings.environment == "development"
            and settings.allow_insecure_local_planning_event_validation_calls
            and is_local
            and parsed.scheme == "http"
        )

        if (
            not parsed.netloc
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or parsed.path not in ("", "/")
            or (parsed.scheme != "https" and not local_http_allowed)
        ):
            raise ValueError()

        return f"{settings.planning_service_url.rstrip('/')}/internal/v1/weddings/{wedding_id}/guest-event-validation"
    except (AttributeError, TypeError, ValueError):
        raise ApiError(503, "EVENT_VALIDATION_UNAVAILABLE", "Event validation is not configured safely.") from None


def validate_guest_events(wedding_id: UUID, event_ids: list[UUID]) -> None:
    if not event_ids:
        return

    settings = get_settings()
    if settings.planning_event_validation_token is None:
        raise ApiError(503, "EVENT_VALIDATION_UNAVAILABLE", "Event validation is not configured.")

    token = settings.planning_event_validation_token.get_secret_value()
    if not 43 <= len(token) <= 512:
        raise ApiError(503, "EVENT_VALIDATION_UNAVAILABLE", "Event validation is not configured.")

    try:
        with httpx.Client(
            timeout=settings.planning_event_validation_timeout_seconds,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            response = client.post(
                validation_endpoint(settings, wedding_id),
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                json={"event_ids": [str(event_id) for event_id in event_ids]},
            )

        if response.status_code == 422:
            raise ApiError(422, "INVALID_EVENT_REFERENCES", "Select active events from this wedding workspace.")
        if response.status_code != 200:
            raise ValueError()

        data = response.json()["data"]
        if data != {
            "wedding_id": str(wedding_id),
            "validated_event_ids": sorted(str(event_id) for event_id in event_ids),
        }:
            raise ValueError()
    except ApiError:
        raise
    except Exception:
        raise ApiError(503, "EVENT_VALIDATION_UNAVAILABLE", "Event validation is unavailable.") from None


def invitation_event_starts(wedding_id: UUID, event_ids: list[UUID]) -> list[datetime]:
    if not event_ids:
        return []
    settings = get_settings()
    if settings.planning_event_validation_token is None:
        raise ApiError(503, "EVENT_VALIDATION_UNAVAILABLE", "Event validation is not configured.")
    token = settings.planning_event_validation_token.get_secret_value()
    try:
        with httpx.Client(timeout=settings.planning_event_validation_timeout_seconds, follow_redirects=False, trust_env=False) as client:
            response = client.post(
                f"{settings.planning_service_url.rstrip('/')}/internal/v1/weddings/{wedding_id}/guest-invitation-events",
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                json={"event_ids": [str(event_id) for event_id in event_ids]},
            )
        if response.status_code == 422:
            raise ApiError(422, "INVALID_EVENT_REFERENCES", "Select active events from this wedding workspace.")
        data = response.json()["data"]
        if response.status_code != 200 or data["wedding_id"] != str(wedding_id):
            raise ValueError()
        returned_ids = [event["id"] for event in data["events"]]
        if returned_ids != sorted(str(event_id) for event_id in event_ids):
            raise ValueError()
        return [datetime.fromisoformat(event["start_at"].replace("Z", "+00:00")) for event in data["events"] if event["start_at"]]
    except ApiError:
        raise
    except Exception:
        raise ApiError(503, "EVENT_VALIDATION_UNAVAILABLE", "Event validation is unavailable.") from None


def rsvp_event_details(wedding_id: UUID, event_ids: list[UUID]) -> list[dict]:
    if not event_ids:
        return []
    settings = get_settings()
    if settings.planning_event_validation_token is None:
        raise ApiError(503, "EVENT_CONTEXT_UNAVAILABLE", "Event context is not configured.")
    token = settings.planning_event_validation_token.get_secret_value()
    try:
        with httpx.Client(timeout=settings.planning_event_validation_timeout_seconds, follow_redirects=False, trust_env=False) as client:
            response = client.post(
                f"{settings.planning_service_url.rstrip('/')}/internal/v1/weddings/{wedding_id}/guest-rsvp-events",
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                json={"event_ids": [str(event_id) for event_id in event_ids]},
            )
        if response.status_code == 422:
            raise ApiError(422, "INVITATION_CHANGED", "The invitation events changed. Please try again.")
        data = response.json()["data"]
        events = data["events"]
        if response.status_code != 200 or data["wedding_id"] != str(wedding_id):
            raise ValueError()
        expected = sorted(str(event_id) for event_id in event_ids)
        if [event["id"] for event in events] != expected:
            raise ValueError()
        return events
    except ApiError:
        raise
    except Exception:
        raise ApiError(503, "EVENT_CONTEXT_UNAVAILABLE", "Invitation event details are unavailable.") from None


def rsvp_event_details(wedding_id: UUID, event_ids: list[UUID]) -> list[dict]:
    if not event_ids:
        return []
    settings = get_settings()
    if settings.planning_event_validation_token is None:
        raise ApiError(503, "EVENT_CONTEXT_UNAVAILABLE", "Event context is not configured.")
    token = settings.planning_event_validation_token.get_secret_value()
    try:
        with httpx.Client(timeout=settings.planning_event_validation_timeout_seconds, follow_redirects=False, trust_env=False) as client:
            response = client.post(
                f"{settings.planning_service_url.rstrip('/')}/internal/v1/weddings/{wedding_id}/guest-rsvp-events",
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                json={"event_ids": [str(event_id) for event_id in event_ids]},
            )
        if response.status_code == 422:
            raise ApiError(422, "INVITATION_CHANGED", "The invitation events changed. Please try again.")
        data = response.json()["data"]
        events = data["events"]
        if response.status_code != 200 or data["wedding_id"] != str(wedding_id):
            raise ValueError()
        expected = sorted(str(event_id) for event_id in event_ids)
        if [event["id"] for event in events] != expected:
            raise ValueError()
        return events
    except ApiError:
        raise
    except Exception:
        raise ApiError(503, "EVENT_CONTEXT_UNAVAILABLE", "Invitation event details are unavailable.") from None
