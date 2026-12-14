"""A stand-in for the external E-mail Service. Nothing leaves this computer.

The real service would be called over SMTP. Here the e-mail is only accepted (or refused).
To play extension 6a by hand, start the API with the environment variable EMAIL_SERVICE_DOWN=1.
"""
import os


class ServiceUnavailable(Exception):
    """The E-mail Service does not answer."""


def send(recipient, subject, body):
    """Hands one e-mail to the service. Raises ServiceUnavailable if the service is down."""
    if os.environ.get("EMAIL_SERVICE_DOWN") == "1":
        raise ServiceUnavailable(f"could not send '{subject}' to {recipient}")
