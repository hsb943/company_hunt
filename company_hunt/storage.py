from __future__ import annotations

import json
from pathlib import Path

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
    }


def load_catalog(catalog_path: Path) -> CatalogRecord:
    if not catalog_path.exists():
        return create_empty_catalog()

    with catalog_path.open("r", encoding="utf-8") as file_handle:
        raw_catalog = json.load(file_handle)

    return {
        "companies": list(raw_catalog.get("companies", [])),
        "scraped_pages": list(raw_catalog.get("scraped_pages", [])),
        "jobs": list(raw_catalog.get("jobs", [])),
        "funding_events": list(raw_catalog.get("funding_events", [])),
        "contacts": list(raw_catalog.get("contacts", [])),
        "company_scores": list(raw_catalog.get("company_scores", [])),
        "reviews": list(raw_catalog.get("reviews", [])),
        "company_analysis": list(raw_catalog.get("company_analysis", [])),
    }


def save_catalog(catalog_path: Path, catalog: CatalogRecord) -> None:
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    with catalog_path.open("w", encoding="utf-8") as file_handle:
        json.dump(catalog, file_handle, indent=2, sort_keys=True)
        file_handle.write("\n")
