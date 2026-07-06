from __future__ import annotations

from pathlib import Path

from company_hunt.detail import _find_company
from company_hunt.models import ReviewInterestLevel, ReviewRecord, ReviewStatus
from company_hunt.storage import load_catalog, save_catalog


def upsert_company_review(
    catalog_path: Path,
    company_id: str,
    status: ReviewStatus,
    interest_level: ReviewInterestLevel | None = None,
    notes: str | None = None,
    next_action: str | None = None,
    next_action_date: str | None = None,
) -> ReviewRecord:
    catalog = load_catalog(catalog_path)
    _find_company(catalog, company_id)

    reviews = catalog.setdefault("reviews", [])
    existing_review = next(
        (review for review in reviews if review["company_id"] == company_id),
        None,
    )
    review: ReviewRecord = {
        "company_id": company_id,
        "status": status,
        "interest_level": interest_level,
        "notes": notes,
        "next_action": next_action,
        "next_action_date": next_action_date,
        "primary_action": next_action,
    }

    if existing_review is None:
        reviews.append(review)
    else:
        reviews[reviews.index(existing_review)] = review

    save_catalog(catalog_path, catalog)
    return review
