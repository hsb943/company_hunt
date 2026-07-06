from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from company_hunt.models import CatalogRecord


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
        "contacts": _catalog_list(raw_catalog, "contacts"),
        "company_scores": _catalog_list(raw_catalog, "company_scores"),
        "reviews": _catalog_list(raw_catalog, "reviews"),
        "company_analysis": _catalog_list(raw_catalog, "company_analysis"),
        "target_profiles": _catalog_list(raw_catalog, "target_profiles"),
        "embeddings": _catalog_list(raw_catalog, "embeddings"),
    }


def save_catalog(catalog_path: Path, catalog: CatalogRecord) -> None:
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    with catalog_path.open("w", encoding="utf-8") as file_handle:
        json.dump(catalog, file_handle, indent=2, sort_keys=True)
        file_handle.write("\n")


def _catalog_list(raw_catalog: dict[str, Any], field: str) -> list[Any]:
    value = raw_catalog.get(field, [])
    if not isinstance(value, list):
        return []
    return list(value)
