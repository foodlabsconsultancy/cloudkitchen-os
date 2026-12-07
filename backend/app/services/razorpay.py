"""Thin Razorpay client: Orders API and webhook signature check."""

import hashlib
import hmac

import httpx

from app.core.config import get_settings


class RazorpayNotConfigured(RuntimeError):
    pass


class RazorpayError(RuntimeError):
    pass


def create_order(amount_paise: int, receipt: str, notes: dict[str, str]) -> dict:
    s = get_settings()
    if not (s.razorpay_key_id and s.razorpay_key_secret):
        raise RazorpayNotConfigured("Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET")
    response = httpx.post(
        f"{s.razorpay_api_base}/orders",
        auth=(s.razorpay_key_id, s.razorpay_key_secret),
        json={"amount": amount_paise, "currency": "INR", "receipt": receipt[:40], "notes": notes},
        timeout=10,
    )
    if response.status_code >= 400:
        try:
            detail = response.json().get("error", {}).get("description", response.text)
        except ValueError:
            detail = response.text
        raise RazorpayError(f"Razorpay refused the order: {detail}")
    return response.json()


def verify_webhook(raw: bytes, signature: str | None) -> None:
    secret = get_settings().razorpay_webhook_secret
    if not secret:
        raise RazorpayNotConfigured("Set RAZORPAY_WEBHOOK_SECRET")
    if not signature:
        raise PermissionError("Missing signature")
    expected = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise PermissionError("Invalid signature")
