"""Provider-independent shortlink service.

ShrinkMe adapter follows https://shrinkme.io/developers (checked 24 Dec 2026):
GET https://shrinkme.io/api?api=TOKEN&url=LONG_URL
-> {"status":"success","shortenedUrl":"https://shrinkme.click/AbC1"}
Errors also return HTTP 200, so `status` must be checked.
"""
import logging
from urllib.parse import urlsplit

import httpx

# httpx logs full request URLs at INFO, which would put the API token in the logs.
logging.getLogger("httpx").setLevel(logging.WARNING)


class ShortlinkError(Exception):
    """Message is safe to store and show to an admin (never contains the token)."""


class ShortlinkProvider:
    name = "none"
    allowed_hosts: frozenset = frozenset()

    def __init__(self, api_key="", transport=None):
        self._key = api_key
        self._transport = transport

    def get_configuration(self):
        return {"provider": self.name, "api_key_set": bool(self._key)}

    def get_provider_status(self):
        return "ready" if self._key else "missing API key"

    def validate_response(self, data):
        if not isinstance(data, dict) or data.get("status") != "success":
            msg = data.get("message") if isinstance(data, dict) else None
            raise ShortlinkError(f"Provider refused: {str(msg or 'unknown error')[:80]}")
        url = str(data.get("shortenedUrl", ""))
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.hostname not in self.allowed_hosts or len(url) > 300:
            raise ShortlinkError(f"Provider returned an unexpected URL ({str(parts.hostname)[:60]})")
        return url

    def create_shortlink(self, destination_url):
        raise NotImplementedError


class ShrinkMe(ShortlinkProvider):
    name = "shrinkme"
    allowed_hosts = frozenset({"shrinkme.click", "shrinkme.io", "shrinki.cc"})
    endpoint = "https://shrinkme.io/api"

    def create_shortlink(self, destination_url):
        if not self._key:
            raise ShortlinkError("Missing API key")
        try:
            with httpx.Client(timeout=6, transport=self._transport) as client:
                r = client.get(self.endpoint, params={"api": self._key, "url": destination_url})
                r.raise_for_status()
                data = r.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ShortlinkError(f"Provider unreachable ({type(exc).__name__})") from None
        return self.validate_response(data)


PROVIDERS = {"shrinkme": ShrinkMe}
