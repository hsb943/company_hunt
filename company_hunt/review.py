from __future__ import annotations

from pathlib import Path

from company_hunt.models import CompanyRecord, ReviewInterestLevel, ReviewRecord, ReviewStatus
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
    _ensure_company_exists(catalog["companies"], company_id)

    review = _build_review_record(
        company_id=company_id,
        status=status,
        interest_level=interest_level,
        notes=notes,
        next_action=next_action,
        next_action_date=next_action_date,
    )
    _upsert_review(catalog.setdefault("reviews", []), review)

    save_catalog(catalog_path, catalog)
    return review


def _ensure_company_exists(companies: list[CompanyRecord], company_id: str) -> None:
    if any(company.get("id") == company_id for company in companies):
        return
    raise ValueError(f"Unknown company id: {company_id}")


def _upsert_review(reviews: list[ReviewRecord], review: ReviewRecord) -> None:
    review_index = _find_review_index(reviews, review["company_id"])
    if review_index is None:
        reviews.append(review)
        return
    reviews[review_index] = review


def _find_review_index(reviews: list[ReviewRecord], company_id: str) -> int | None:
    for index, review in enumerate(reviews):
        if review["company_id"] == company_id:
            return index
    return None


def _build_review_record(
    company_id: str,
    status: ReviewStatus,
    interest_level: ReviewInterestLevel | None,
    notes: str | None,
    next_action: str | None,
    next_action_date: str | None,
) -> ReviewRecord:
    return {
        "company_id": company_id,
        "status": status,
        "interest_level": interest_level,
        "notes": notes,
        "next_action": next_action,
        "next_action_date": next_action_date,
        "primary_action": next_action,
    }
