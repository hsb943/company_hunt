from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from company_hunt.models import CatalogRecord, ContactRecord

ALLOWED_CONTACT_SOURCE_TYPES = {"public", "official", "manual"}
ALLOWED_CONTACT_TYPES = {"person", "company_contact", "contact_form"}
ALLOWED_CONTACT_CONFIDENCE = {"low", "medium", "high"}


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
        "reviews": _catalog_list(raw_catalog, "reviews"),
        "company_analysis": _catalog_list(raw_catalog, "company_analysis"),
        "target_profiles": _catalog_list(raw_catalog, "target_profiles"),
        "embeddings": _catalog_list(raw_catalog, "embeddings"),
    }


def save_catalog(catalog_path: Path, catalog: CatalogRecord) -> None:
    normalized_catalog: CatalogRecord = {
        **catalog,
        "contacts": _catalog_contacts(catalog),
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
    contacts: list[ContactRecord] = []
    for raw_contact in _catalog_list(raw_catalog, "contacts"):
        if not isinstance(raw_contact, dict):
            continue
        normalized = _normalize_contact(raw_contact)
        if normalized is not None:
            contacts.append(normalized)
    return contacts


def _normalize_contact(raw_contact: dict[str, Any]) -> ContactRecord | None:
    source_type = raw_contact.get("source_type")
    if source_type not in ALLOWED_CONTACT_SOURCE_TYPES:
        return None

    contact_type = raw_contact.get("contact_type")
    if contact_type not in ALLOWED_CONTACT_TYPES:
        return None

    confidence = raw_contact.get("confidence")
    if confidence not in ALLOWED_CONTACT_CONFIDENCE:
        return None

    profile_urls = raw_contact.get("profile_urls", [])
    if not isinstance(profile_urls, list) or not all(isinstance(url, str) for url in profile_urls):
        return None

    email = raw_contact.get("email")
    if email is not None and not isinstance(email, str):
        return None

    notes = raw_contact.get("notes")
    if notes is not None and not isinstance(notes, str):
        return None

    required_fields = ("id", "company_id", "kind", "name", "role_title", "source_url")
    if not all(isinstance(raw_contact.get(field), str) and raw_contact.get(field) for field in required_fields):
        return None

    return {
        "id": raw_contact["id"],
        "company_id": raw_contact["company_id"],
        "kind": raw_contact["kind"],
        "name": raw_contact["name"],
        "role_title": raw_contact["role_title"],
        "contact_type": contact_type,
        "source_type": source_type,
        "source_url": raw_contact["source_url"],
        "profile_urls": list(profile_urls),
        "email": email,
        "confidence": confidence,
        "notes": notes,
    }
