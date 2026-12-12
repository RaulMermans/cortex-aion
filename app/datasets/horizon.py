"""Deterministic Horizon Hospitality synthetic fixtures. No real customer records."""
from __future__ import annotations

import csv
import io
from datetime import date, timedelta

GUEST_SEGMENTS = ("leisure", "corporate", "loyalty")
COUNTRIES = ("ES", "FR", "DE", "PT", "IT", "GB", "US", "NL")
CITIES = (
    ("Horizon Madrid Centro", "Madrid", "city"),
    ("Horizon Barcelona Port", "Barcelona", "city"),
    ("Horizon Valencia Garden", "Valencia", "resort"),
    ("Horizon Seville Alcazar", "Seville", "heritage"),
    ("Horizon Bilbao River", "Bilbao", "city"),
    ("Horizon Palma Coast", "Palma", "resort"),
)
SERVICES = (
    ("spa", "Spa session", "wellness"),
    ("breakfast", "Breakfast", "fnb"),
    ("parking", "Parking", "facility"),
    ("late-checkout", "Late checkout", "room"),
    ("airport", "Airport transfer", "transport"),
    ("minibar", "Minibar", "fnb"),
    ("laundry", "Laundry", "facility"),
    ("lounge", "Club lounge", "fnb"),
)
STATUSES = ("confirmed", "checked_in", "checked_out", "cancelled")


def _csv(headers: list[str], rows: list[list[object]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue().encode("utf-8")


def guests_csv(count: int = 24) -> bytes:
    rows = []
    start = date(2024, 1, 3)
    for index in range(1, count + 1):
        rows.append(
            [
                f"G-{index:04d}",
                GUEST_SEGMENTS[index % len(GUEST_SEGMENTS)],
                COUNTRIES[index % len(COUNTRIES)],
                (start + timedelta(days=index * 3)).isoformat(),
            ]
        )
    return _csv(["guest_id", "guest_segment", "country", "registration_date"], rows)


def properties_csv() -> bytes:
    rows = []
    for index, (name, city, category) in enumerate(CITIES, start=1):
        rows.append([f"P-{index:03d}", name, city, category])
    return _csv(["property_id", "property_name", "city", "property_category"], rows)


def bookings_csv(count: int = 40) -> bytes:
    rows = []
    start = date(2025, 3, 1)
    for index in range(1, count + 1):
        guest = f"G-{((index - 1) % 24) + 1:04d}"
        prop = f"P-{((index - 1) % 6) + 1:03d}"
        booking_date = start + timedelta(days=index)
        check_in = booking_date + timedelta(days=7)
        nights = 1 + (index % 5)
        rows.append(
            [
                f"B-{index:04d}",
                guest,
                prop,
                booking_date.isoformat(),
                check_in.isoformat(),
                (check_in + timedelta(days=nights)).isoformat(),
                STATUSES[index % len(STATUSES)],
                f"{120 + index * 7}.50",
                "EUR",
            ]
        )
    return _csv(
        [
            "booking_id",
            "guest_id",
            "property_id",
            "booking_date",
            "check_in",
            "check_out",
            "booking_status",
            "net_revenue",
            "currency",
        ],
        rows,
    )


def services_csv() -> bytes:
    rows = [[sid, name, category] for sid, name, category in SERVICES]
    return _csv(["service_id", "service_name", "service_category"], rows)


def service_transactions_csv(count: int = 30) -> bytes:
    rows = []
    start = date(2025, 4, 1)
    for index in range(1, count + 1):
        booking = f"B-{((index - 1) % 40) + 1:04d}"
        service = SERVICES[(index - 1) % len(SERVICES)][0]
        rows.append(
            [
                f"T-{index:04d}",
                booking,
                service,
                (start + timedelta(days=index)).isoformat(),
                f"{18 + (index % 9) * 4}.00",
                "EUR",
            ]
        )
    return _csv(
        ["transaction_id", "booking_id", "service_id", "transaction_date", "amount", "currency"],
        rows,
    )


def quality_issues_csv() -> bytes:
    """Intentionally imperfect fixture for profiling and contract tests."""
    rows = [
        ["Q-0001", "G-0001", "confirmed", "80.00", "EUR"],
        ["Q-0002", "G-0002", "cancelled", "", "EUR"],
        ["Q-0003", "", "confirmed", "12.50", "EUR"],
        ["Q-0004", "G-0004", "unknown", "N/A", "USD"],
        ["Q-0005", "G-0005", "confirmed", "40.00", "EUR"],
        ["Q-0001", "G-0001", "confirmed", "80.00", "EUR"],  # duplicate
        ["Q-0007", "G-0007", "checked_out", "99.00", "EUR"],
        ["Q-0008", "G-0008", "confirmed", "-5.00", "EUR"],
        ["Q-0009", "G-0009", "", "15.00", "EUR"],
        ["Q-0010", "G-0010", "confirmed", "20.00", "EUR"],
        ["Q-0011", "G-0011", "confirmed", "20.00", "EUR"],
        ["Q-0012", "G-0002", "cancelled", "0.00", "EUR"],
    ]
    return _csv(["booking_id", "guest_id", "booking_status", "amount", "currency"], rows)


HORIZON_DATASETS = (
    {
        "seed_key": "horizon:guests",
        "name": "Guests",
        "slug": "guests",
        "filename": "guests.csv",
        "description": "Synthetic guest registration records for Horizon Hospitality.",
        "builder": guests_csv,
    },
    {
        "seed_key": "horizon:properties",
        "name": "Properties",
        "slug": "properties",
        "filename": "properties.csv",
        "description": "Synthetic hotel properties operated by the fictional Horizon group.",
        "builder": properties_csv,
    },
    {
        "seed_key": "horizon:bookings",
        "name": "Bookings",
        "slug": "bookings",
        "filename": "bookings.csv",
        "description": "Synthetic stay bookings linking guests to properties.",
        "builder": bookings_csv,
    },
    {
        "seed_key": "horizon:services",
        "name": "Services",
        "slug": "services",
        "filename": "services.csv",
        "description": "Synthetic ancillary services catalog.",
        "builder": services_csv,
    },
    {
        "seed_key": "horizon:service-transactions",
        "name": "Service transactions",
        "slug": "service-transactions",
        "filename": "service_transactions.csv",
        "description": "Synthetic service purchases attached to bookings.",
        "builder": service_transactions_csv,
    },
    {
        "seed_key": "horizon:quality-issues",
        "name": "Quality issues (test)",
        "slug": "quality-issues",
        "filename": "quality_issues.csv",
        "description": "Intentionally imperfect synthetic fixture for profiling and contract validation.",
        "builder": quality_issues_csv,
    },
)
