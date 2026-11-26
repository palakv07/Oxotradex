"""Notification service for Oxotradex.

Provides async helpers to send SMS via Twilio and email via SendGrid.
All credentials are read from :class:`src.config.Settings`.
If a required credential is missing the call becomes a no‑op and returns ``False``
so the rest of the pipeline can continue without raising during development.
"""

import asyncio
from typing import Optional

from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
from twilio.rest import Client as TwilioClient

from src.config import get_settings


class NotificationService:
    """Thin wrapper around Twilio and SendGrid.

    The service is deliberately lightweight – it does **not** implement retry
    logic or rate‑limiting because those concerns belong to a higher‑level
    orchestration layer (e.g., a background worker).  Each method returns a
    ``bool`` indicating success so callers can decide whether to log a warning
    or abort the trade flow.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        # Initialise clients lazily – they are only created when the first
        # message of that type is sent.  This avoids unnecessary network calls
        # during unit tests where the credentials are typically ``None``.
        self._twilio_client: Optional[TwilioClient] = None
        self._sendgrid_client: Optional[SendGridAPIClient] = None

    # ---------------------------------------------------------------------
    # Internal helpers
    # ---------------------------------------------------------------------
    def _init_twilio(self) -> Optional[TwilioClient]:
        if (
            self.settings.TWILIO_ACCOUNT_SID
            and self.settings.TWILIO_AUTH_TOKEN
        ):
            self._twilio_client = TwilioClient(
                self.settings.TWILIO_ACCOUNT_SID,
                self.settings.TWILIO_AUTH_TOKEN,
            )
        return self._twilio_client

    def _init_sendgrid(self) -> Optional[SendGridAPIClient]:
        if self.settings.SENDGRID_API_KEY:
            self._sendgrid_client = SendGridAPIClient(self.settings.SENDGRID_API_KEY)
        return self._sendgrid_client

    # ---------------------------------------------------------------------
    # Public async API
    # ---------------------------------------------------------------------
    async def send_sms(self, phone_number: str, message: str) -> bool:
        """Send an SMS using Twilio.

        Parameters
        ----------
        phone_number: str
            Destination in E.164 format (e.g., ``+15551234567``).
        message: str
            Text payload – Twilio limits to 1600 characters.

        Returns
        -------
        bool
            ``True`` on success, ``False`` if credentials are missing or an
            exception occurs.
        """
        if not (self.settings.TWILIO_ACCOUNT_SID and self.settings.TWILIO_AUTH_TOKEN):
            return False
        if self._twilio_client is None:
            self._init_twilio()
        if self._twilio_client is None:
            return False
        # Twilio's Python client is synchronous, so run it in a thread pool.
        def _send() -> bool:
            try:
                self._twilio_client.messages.create(
                    body=message,
                    from_=self.settings.TWILIO_FROM_NUMBER,
                    to=phone_number,
                )
                return True
            except Exception:  # pragma: no cover – exercised via mocks in tests
                return False
        return await asyncio.to_thread(_send)

    async def send_email(self, recipient: str, subject: str, content: str) -> bool:
        """Send an email via SendGrid.

        Parameters
        ----------
        recipient: str
            Destination email address.
        subject: str
            Email subject line.
        content: str
            Plain‑text body of the email.

        Returns
        -------
        bool
            ``True`` on success, ``False`` otherwise.
        """
        if not self.settings.SENDGRID_API_KEY:
            return False
        if self._sendgrid_client is None:
            self._init_sendgrid()
        if self._sendgrid_client is None:
            return False
        mail = Mail(
            from_email=self.settings.SENDGRID_FROM_EMAIL,
            to_emails=recipient,
            subject=subject,
            plain_text_content=content,
        )
        def _send() -> bool:
            try:
                self._sendgrid_client.send(mail)
                return True
            except Exception:  # pragma: no cover – exercised via mocks in tests
                return False
        return await asyncio.to_thread(_send)
