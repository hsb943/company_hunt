from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Mapping, TypeVar, cast

from company_hunt.models import (
    CatalogRecord,
    ContactConfidence,
    ContactKind,
    ContactRecord,
    ContactSourceType,
    ContactType,
    REVIEW_INTEREST_LEVELS,
    REVIEW_STATUSES,
    ReviewInterestLevel,
    ReviewRecord,
    ReviewStatus,
)

ALLOWED_CONTACT_SOURCE_TYPES = {"public", "official", "manual"}
ALLOWED_CONTACT_TYPES = {"person", "company_contact", "contact_form"}
ALLOWED_CONTACT_CONFIDENCE = {"low", "medium", "high"}
ALLOWED_REVIEW_STATUSES = set(REVIEW_STATUSES)
ALLOWED_REVIEW_INTEREST_LEVELS = set(REVIEW_INTEREST_LEVELS)
REQUIRED_CONTACT_FIELDS = ("id", "company_id", "kind", "name", "role_title", "source_url")
REQUIRED_REVIEW_FIELDS = ("company_id", "status")
CatalogRecordType = TypeVar("CatalogRecordType")


def create_empty_catalog() -> CatalogRecord:
    return {
        "companies": [],
        "scraped_pages": [],
        "jobs": [],
        "funding_events": [],
        "contacts": [],
        "company_scores": [],
        "reviews": [],
        "company_analysis": [],
        "target_profiles": [],
        "embeddings": [],
    }


def load_catalog(catalog_path: Path) -> CatalogRecord:
    if not catalog_path.exists():
        return create_empty_catalog()

    with catalog_path.open("r", encoding="utf-8") as file_handle:
        raw_catalog = json.load(file_handle)

    return {
        "companies": _catalog_list(raw_catalog, "companies"),
        "scraped_pages": _catalog_list(raw_catalog, "scraped_pages"),
        "jobs": _catalog_list(raw_catalog, "jobs"),
        "funding_events": _catalog_list(raw_catalog, "funding_events"),
        "contacts": _catalog_contacts(raw_catalog),
        "company_scores": _catalog_list(raw_catalog, "company_scores"),
        "reviews": _catalog_reviews(raw_catalog),
        "company_analysis": _catalog_list(raw_catalog, "company_analysis"),
        "target_profiles": _catalog_list(raw_catalog, "target_profiles"),
        "embeddings": _catalog_list(raw_catalog, "embeddings"),
    }


def save_catalog(catalog_path: Path, catalog: CatalogRecord) -> None:
    normalized_catalog: CatalogRecord = {
        **catalog,
        "contacts": _catalog_contacts(catalog),
        "reviews": _catalog_reviews(catalog),
    }
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    with catalog_path.open("w", encoding="utf-8") as file_handle:
        json.dump(normalized_catalog, file_handle, indent=2, sort_keys=True)
        file_handle.write("\n")


def _catalog_list(raw_catalog: Mapping[str, Any], field: str) -> list[Any]:
    value = raw_catalog.get(field, [])
    if not isinstance(value, list):
        return []
    return list(value)


def _catalog_contacts(raw_catalog: Mapping[str, Any]) -> list[ContactRecord]:
    return _normalized_catalog_records(raw_catalog, "contacts", _normalize_contact)


def _catalog_reviews(raw_catalog: Mapping[str, Any]) -> list[ReviewRecord]:
    return _normalized_catalog_records(raw_catalog, "reviews", _normalize_review)


def _normalized_catalog_records(
    raw_catalog: Mapping[str, Any],
    field: str,
    normalize_record: Callable[[dict[str, Any]], CatalogRecordType | None],
) -> list[CatalogRecordType]:
    normalized_records: list[CatalogRecordType] = []
    for raw_record in _catalog_list(raw_catalog, field):
        if not isinstance(raw_record, dict):
            continue
        normalized_record = normalize_record(raw_record)
        if normalized_record is not None:
            normalized_records.append(normalized_record)
    return normalized_records


def _normalize_contact(raw_contact: dict[str, Any]) -> ContactRecord | None:
    source_type = _optional_string(raw_contact, "source_type")
    if source_type not in ALLOWED_CONTACT_SOURCE_TYPES:
        return None
    validated_source_type = cast(ContactSourceType, source_type)

    contact_type = _optional_string(raw_contact, "contact_type")
    if contact_type not in ALLOWED_CONTACT_TYPES:
        return None
    validated_contact_type = cast(ContactType, contact_type)

    confidence = _optional_string(raw_contact, "confidence")
    if confidence not in ALLOWED_CONTACT_CONFIDENCE:
        return None
    validated_confidence = cast(ContactConfidence, confidence)

    profile_urls = _string_list(raw_contact.get("profile_urls", []))
    if profile_urls is None:
        return None

    if not _has_required_string_fields(raw_contact, REQUIRED_CONTACT_FIELDS):
        return None

    contact_id = _required_string(raw_contact, "id")
    company_id = _required_string(raw_contact, "company_id")
    kind = _required_string(raw_contact, "kind")
    name = _required_string(raw_contact, "name")
    role_title = _required_string(raw_contact, "role_title")
    source_url = _required_string(raw_contact, "source_url")
    if (
        contact_id is None
        or company_id is None
        or kind is None
        or name is None
        or role_title is None
        or source_url is None
    ):
        return None
    validated_kind = cast(ContactKind, kind)

    email = raw_contact.get("email")
    if email is not None and not isinstance(email, str):
        return None

    notes = raw_contact.get("notes")
    if notes is not None and not isinstance(notes, str):
        return None

    normalized_contact: ContactRecord = {
        "id": contact_id,
        "company_id": company_id,
        "kind": validated_kind,
        "name": name,
        "role_title": role_title,
        "contact_type": validated_contact_type,
        "source_type": validated_source_type,
        "source_url": source_url,
        "profile_urls": profile_urls,
        "email": email,
        "confidence": validated_confidence,
        "notes": notes,
    }
    return normalized_contact


def _normalize_review(raw_review: dict[str, Any]) -> ReviewRecord | None:
    if not _has_required_string_fields(raw_review, REQUIRED_REVIEW_FIELDS):
        return None

    company_id = _required_string(raw_review, "company_id")
    status = _required_string(raw_review, "status")
    if company_id is None or status not in ALLOWED_REVIEW_STATUSES:
        return None

    interest_level = _optional_string(raw_review, "interest_level")
    if interest_level not in ALLOWED_REVIEW_INTEREST_LEVELS and interest_level is not None:
        return None

    notes = _optional_string(raw_review, "notes")
    next_action = _optional_string(raw_review, "next_action")
    next_action_date = _optional_string(raw_review, "next_action_date")
    primary_action = _optional_string(raw_review, "primary_action")

    normalized_review: ReviewRecord = {
        "company_id": company_id,
        "status": cast(ReviewStatus, status),
        "interest_level": cast(ReviewInterestLevel | None, interest_level),
        "notes": notes,
        "next_action": next_action,
        "next_action_date": next_action_date,
        "primary_action": primary_action or next_action,
    }
    return normalized_review


def _has_required_string_fields(raw_record: Mapping[str, Any], fields: tuple[str, ...]) -> bool:
    return all(_required_string(raw_record, field) is not None for field in fields)


def _is_non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value)


def _is_string_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _optional_string(raw_record: Mapping[str, Any], field: str) -> str | None:
    value = raw_record.get(field)
    if value is None or isinstance(value, str):
        return value
    return None


def _required_string(raw_record: Mapping[str, Any], field: str) -> str | None:
    value = raw_record.get(field)
    if _is_non_empty_string(value):
        return value
    return None


def _string_list(value: Any) -> list[str] | None:
    if not _is_string_list(value):
        return None
    return list(value)
