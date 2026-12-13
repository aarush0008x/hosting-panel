"""Payment provider abstraction and cryptographic webhook signature verification."""

from abc import ABC, abstractmethod
import hashlib
import hmac
import time


class PaymentProvider(ABC):
    name: str

    @abstractmethod
    def is_configured(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def verify_webhook_signature(self, payload_bytes: bytes, signature_header: str | None) -> bool:
        raise NotImplementedError


class StripeWebhookProvider(PaymentProvider):
    name = "stripe"

    def __init__(self, secret_key: str, webhook_secret: str) -> None:
        self.secret_key = secret_key
        self.webhook_secret = webhook_secret

    def is_configured(self) -> bool:
        return bool(self.secret_key.strip() and self.webhook_secret.strip())

    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        signature_header: str | None,
        *,
        tolerance_seconds: int = 300,
    ) -> bool:
        """Verify Stripe-Signature header (`t=<ts>,v1=<hex_hmac_sha256>`)."""
        if not self.webhook_secret or not signature_header:
            return False

        parts: dict[str, list[str]] = {}
        for item in signature_header.split(","):
            if "=" not in item:
                continue
            k, v = item.split("=", 1)
            parts.setdefault(k.strip(), []).append(v.strip())

        timestamps = parts.get("t", [])
        signatures = parts.get("v1", [])
        if not timestamps or not signatures:
            return False

        try:
            ts = int(timestamps[0])
        except ValueError:
            return False

        if abs(int(time.time()) - ts) > tolerance_seconds:
            return False

        signed_payload = f"{ts}.".encode("utf-8") + payload_bytes
        expected = hmac.new(
            self.webhook_secret.encode("utf-8"),
            signed_payload,
            hashlib.sha256,
        ).hexdigest()
        return any(hmac.compare_digest(expected, sig) for sig in signatures)
