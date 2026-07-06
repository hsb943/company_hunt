from __future__ import annotations

from pathlib import Path

from company_hunt.models import (
    CatalogRecord,
    CompanyAnalysisRecord,
    CompanyDetail,
    CompanyRecord,
    FundingEventRecord,
    JobRecord,
    ScrapedPageRecord,
)
from company_hunt.storage import load_catalog


def get_company_detail(catalog_path: Path, company_id: str) -> CompanyDetail:
    catalog = load_catalog(catalog_path)
    company = _find_company(catalog, company_id)

    funding_events = _company_funding_events(catalog, company_id)
    scraped_pages = _company_scraped_pages(catalog, company_id)
    jobs = _company_jobs(catalog, company_id)
    latest_analysis = _latest_company_analysis(catalog, company_id)
    return {
        "company": company,
        "funding_events": funding_events,
        "scraped_pages": scraped_pages,
        "jobs": jobs,
        "latest_analysis": latest_analysis,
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
        key=lambda event: (event["announced_at"] or "", event["id"]),
    )


def _latest_company_analysis(catalog: CatalogRecord, company_id: str) -> CompanyAnalysisRecord | None:
    matching = [analysis for analysis in catalog.get("company_analysis", []) if analysis["company_id"] == company_id]
    if not matching:
        return None

    return max(matching, key=lambda analysis: (analysis["generated_at"], analysis["id"]))
