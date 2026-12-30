"""Safe, deterministic demo-provider catalog for the Financial Hub.

This module is intentionally isolated from wallet ledger services.  It makes no
network calls and never creates a payment, recharge, transfer, or wallet entry.
Live/sandbox provider adapters can later implement the same small interface.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Any


@dataclass(frozen=True)
class DemoService:
    code: str
    label: str
    category: str
    icon: str
    description: str
    fields: tuple[tuple[str, str, str], ...]


SERVICES: tuple[DemoService, ...] = (
    DemoService("transfer", "Send Money", "Money", "bi-send", "Demo transfer between approved demo accounts.", (("recipient", "Demo recipient ID", "demo-recipient"), ("amount", "Amount (INR)", "100"), ("note", "Remark (optional)", "Lunch split"))),
    DemoService("qr", "Scan & Pay", "Money", "bi-qr-code-scan", "Validate a DEMO QR code and simulate payment.", (("qr_code", "Demo QR code", "DEMO-QR-BILLENTRA"), ("amount", "Amount (INR)", "100"))),
    DemoService("mobile", "Mobile Recharge", "Recharge", "bi-phone", "Sample plans only; no telecom recharge is sent.", (("mobile", "Mobile number", "9000000000"), ("plan", "Sample plan", "Unlimited 1.5GB/day - INR 299"))),
    DemoService("dth", "DTH Recharge", "Recharge", "bi-tv", "Sample DTH recharge workflow.", (("subscriber_id", "Subscriber ID", "DEMO-DTH-1001"), ("plan", "Sample pack", "Family Pack - INR 399"))),
    DemoService("electricity", "Electricity Bill", "Bills", "bi-lightning-charge", "Sample bill fetch and payment workflow.", (("consumer_id", "Consumer number", "DEMO-POWER-1001"), ("amount", "Amount (INR)", "450"))),
    DemoService("water", "Water Bill", "Bills", "bi-droplet", "Sample water bill workflow.", (("consumer_id", "Consumer number", "DEMO-WATER-1001"), ("amount", "Amount (INR)", "180"))),
    DemoService("gas", "Gas Bill", "Bills", "bi-fire", "Sample gas bill workflow.", (("consumer_id", "Consumer number", "DEMO-GAS-1001"), ("amount", "Amount (INR)", "650"))),
    DemoService("broadband", "Broadband", "Bills", "bi-router", "Sample broadband bill workflow.", (("account_id", "Account ID", "DEMO-NET-1001"), ("amount", "Amount (INR)", "799"))),
    DemoService("fastag", "FASTag", "Bills", "bi-car-front", "Sample FASTag recharge workflow.", (("vehicle_id", "Vehicle number", "DEMO-CAR-1001"), ("amount", "Amount (INR)", "300"))),
    DemoService("flight", "Flights", "Travel", "bi-airplane", "Sample flight availability and booking request.", (("from", "From city", "Delhi"), ("to", "To city", "Mumbai"), ("date", "Travel date", "2026-12-15"))),
    DemoService("train", "Trains", "Travel", "bi-train-front", "Sample train availability and booking request.", (("from", "From station", "NDLS"), ("to", "To station", "BCT"), ("date", "Travel date", "2026-12-15"))),
    DemoService("bus", "Buses", "Travel", "bi-bus-front", "Sample bus inventory and booking request.", (("from", "From city", "Indore"), ("to", "To city", "Bhopal"), ("date", "Travel date", "2026-12-15"))),
)


def catalog() -> list[dict[str, Any]]:
    return [service.__dict__ for service in SERVICES]


def execute_demo(*, user_id: int, service_code: str, payload: dict[str, Any], idempotency_key: str) -> dict[str, Any]:
    service = next((item for item in SERVICES if item.code == service_code), None)
    if service is None:
        raise ValueError("Unsupported demo service.")
    if not idempotency_key or len(idempotency_key) > 128:
        raise ValueError("A valid demo request key is required.")
    for field, label, _ in service.fields:
        if field != "note" and not str(payload.get(field) or "").strip():
            raise ValueError(f"{label} is required.")
    if service.code == "transfer" and not str(payload.get("recipient") or "").strip().lower().startswith("demo-"):
        raise ValueError("Demo transfers are limited to approved demo recipient IDs.")
    if service.code == "qr" and not str(payload.get("qr_code") or "").strip().upper().startswith("DEMO-QR-"):
        raise ValueError("Enter a valid DEMO-QR code.")
    amount = str(payload.get("amount") or "").strip()
    if amount:
        try:
            if float(amount) <= 0 or float(amount) > 100000:
                raise ValueError
        except ValueError:
            raise ValueError("Enter an amount between INR 0.01 and INR 100,000.")
    digest = sha256(f"demo:{user_id}:{service_code}:{idempotency_key}".encode()).hexdigest()[:12].upper()
    return {
        "ok": True,
        "status": "successful_demo",
        "reference": f"DEMO-{service_code.upper()}-{digest}",
        "provider": "Billentra Demo Provider",
        "message": f"Demo complete for {service.label}. No money was moved and no external provider was contacted.",
    }
