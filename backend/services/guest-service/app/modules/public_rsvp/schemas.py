from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RsvpSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    response_status: Literal["ACCEPTED", "DECLINED"]
    attendee_count: int = Field(ge=0, le=1000)

    @model_validator(mode="after")
    def validate_shape(self):
        if self.response_status == "ACCEPTED" and self.attendee_count < 1:
            raise ValueError("Attending households need at least one attendee.")
        if self.response_status == "DECLINED" and self.attendee_count != 0:
            raise ValueError("Declined RSVPs must have zero attendees.")
        return self
