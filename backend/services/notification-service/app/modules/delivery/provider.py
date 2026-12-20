from dataclasses import dataclass
from enum import StrEnum

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError


class DeliveryOutcome(StrEnum):
    ACCEPTED = "ACCEPTED"
    RETRYABLE = "RETRYABLE"
    PERMANENT = "PERMANENT"
    AMBIGUOUS = "AMBIGUOUS"


@dataclass(frozen=True)
class DeliveryResult:
    outcome: DeliveryOutcome
    provider_message_id: str | None = None
    error_code: str | None = None


@dataclass(frozen=True)
class EmailMessage:
    recipient_email: str
    subject: str
    text_body: str
    html_body: str


class SesProvider:
    name = "SES"

    def __init__(self, settings):
        self.settings = settings
        self.client = None

        if (
            settings.ses_enabled
            and settings.aws_region
            and settings.ses_sender_email
        ):
            self.client = boto3.client(
                "ses",
                region_name=settings.aws_region,
                config=Config(
                    connect_timeout=settings.ses_connect_timeout_seconds,
                    read_timeout=settings.ses_read_timeout_seconds,
                    retries={
                        "mode": "standard",
                        "total_max_attempts": 1,
                    },
                ),
            )

    @property
    def ready(self) -> bool:
        return self.client is not None

    def send(self, message: EmailMessage) -> DeliveryResult:
        if not self.ready:
            return DeliveryResult(
                outcome=DeliveryOutcome.PERMANENT,
                error_code="PROVIDER_NOT_CONFIGURED",
            )

        try:
            payload = {
                "Source": self.settings.ses_sender_email,
                "Destination": {
                    "ToAddresses": [message.recipient_email],
                },
                "Message": {
                    "Subject": {
                        "Data": message.subject,
                        "Charset": "UTF-8",
                    },
                    "Body": {
                        "Text": {
                            "Data": message.text_body,
                            "Charset": "UTF-8",
                        },
                        "Html": {
                            "Data": message.html_body,
                            "Charset": "UTF-8",
                        },
                    },
                },
            }

            if self.settings.ses_configuration_set:
                payload["ConfigurationSetName"] = self.settings.ses_configuration_set

            response = self.client.send_email(**payload)

            return DeliveryResult(
                outcome=DeliveryOutcome.ACCEPTED,
                provider_message_id=response["MessageId"],
            )

        except ClientError as error:
            code = error.response.get("Error", {}).get("Code", "")

            if code in {
                "Throttling",
                "ThrottlingException",
                "TooManyRequestsException",
            }:
                return DeliveryResult(
                    outcome=DeliveryOutcome.RETRYABLE,
                    error_code="PROVIDER_THROTTLED",
                )

            if code in {
                "InvalidEmailAddress",
                "InvalidRecipient",
                "MessageRejected",
                "MailFromDomainNotVerifiedException",
                "AccessDenied",
                "AccessDeniedException",
            }:
                return DeliveryResult(
                    outcome=DeliveryOutcome.PERMANENT,
                    error_code="PROVIDER_REJECTED",
                )

            return DeliveryResult(
                outcome=DeliveryOutcome.AMBIGUOUS,
                error_code="PROVIDER_UNAVAILABLE",
            )

        except BotoCoreError:
            return DeliveryResult(
                outcome=DeliveryOutcome.AMBIGUOUS,
                error_code="PROVIDER_UNAVAILABLE",
            )