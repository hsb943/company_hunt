from __future__ import annotations

from pathlib import Path

from company_hunt.models import CompanyDetail
from company_hunt.storage import load_catalog


def get_company_detail(catalog_path: Path, company_id: str) -> CompanyDetail:
    catalog = load_catalog(catalog_path)
    company = next(
        (candidate for candidate in catalog["companies"] if candidate["id"] == company_id),
        None,
    )
    if company is None:
        raise ValueError(f"Unknown company id: {company_id}")

    scraped_pages = sorted(
        (page for page in catalog["scraped_pages"] if page["company_id"] == company_id),
        key=lambda page: (page["fetched_at"], page["url"]),
    )
    jobs = sorted(
        (job for job in catalog["jobs"] if job["company_id"] == company_id),
        key=lambda job: (job["title"].lower(), job["url"] or ""),
    )
    return {
        "company": company,
        "scraped_pages": scraped_pages,
        "jobs": jobs,
    }
