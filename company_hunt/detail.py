from __future__ import annotations

from pathlib import Path

from company_hunt.models import (
    CatalogRecord,
    CompanyAnalysisRecord,
    CompanyDetail,
    CompanyRecord,
    ContactRecord,
    FundingEventRecord,
    JobRecord,
    ReviewRecord,
    ScrapedPageRecord,
)
from company_hunt.storage import load_catalog

CONTACT_SORT_RANK = {
    "cto": 0,
    "engineering_leader": 1,
    "hiring_manager": 2,
    "founder": 3,
    "recruiter": 4,
    "general": 5,
}


def get_company_detail(catalog_path: Path, company_id: str) -> CompanyDetail:
    catalog = load_catalog(catalog_path)
    company = _find_company(catalog, company_id)
    return {
        "company": company,
        "funding_events": _company_funding_events(catalog, company_id),
        "scraped_pages": _company_scraped_pages(catalog, company_id),
        "jobs": _company_jobs(catalog, company_id),
        "contacts": _company_contacts(catalog, company_id),
        "review": _company_review(catalog, company_id),
        "latest_analysis": _latest_company_analysis(catalog, company_id),
    }


def _find_company(catalog: CatalogRecord, company_id: str) -> CompanyRecord:
    company = next((candidate for candidate in catalog["companies"] if candidate["id"] == company_id), None)
    if company is None:
        raise ValueError(f"Unknown company id: {company_id}")
    return company


def _company_scraped_pages(catalog: CatalogRecord, company_id: str) -> list[ScrapedPageRecord]:
    return sorted(
        (page for page in catalog["scraped_pages"] if page["company_id"] == company_id),
        key=lambda page: (page["fetched_at"], page["url"]),
    )


def _company_jobs(catalog: CatalogRecord, company_id: str) -> list[JobRecord]:
    return sorted(
        (job for job in catalog["jobs"] if job["company_id"] == company_id),
        key=lambda job: (job["title"].lower(), job["url"] or ""),
    )


def _company_funding_events(catalog: CatalogRecord, company_id: str) -> list[FundingEventRecord]:
    return sorted(
        (event for event in catalog.get("funding_events", []) if event["company_id"] == company_id),
        key=lambda event: ((event.get("funded_at") or event.get("announced_at") or ""), event["id"]),
    )


def _company_contacts(catalog: CatalogRecord, company_id: str) -> list[ContactRecord]:
    return sorted(
        (contact for contact in catalog.get("contacts", []) if contact["company_id"] == company_id),
        key=lambda contact: (
            CONTACT_SORT_RANK.get(contact["kind"], 99),
            contact["name"].lower(),
            contact["id"],
        ),
    )


def _company_review(catalog: CatalogRecord, company_id: str) -> ReviewRecord | None:
    return next(
        (review for review in catalog.get("reviews", []) if review["company_id"] == company_id),
        None,
    )


def _latest_company_analysis(catalog: CatalogRecord, company_id: str) -> CompanyAnalysisRecord | None:
    return max(
        (analysis for analysis in catalog.get("company_analysis", []) if analysis["company_id"] == company_id),
        key=lambda analysis: (analysis["generated_at"], analysis["id"]),
        default=None,
    )
