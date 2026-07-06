from __future__ import annotations

import hashlib
from pathlib import Path
from typing import NotRequired, TypedDict
from urllib.parse import urlparse
from uuid import uuid4

from company_hunt.models import (
    CatalogRecord,
    CompanyRecord,
    FundingEventRecord,
    PageType,
    ScrapedPageRecord,
)
from company_hunt.storage import load_catalog, save_catalog

BLOCKED_SOURCE_DOMAINS = {
    "linkedin.com",
    "crunchbase.com",
    "dealroom.co",
    "dealroom.com",
}


class YCCompanyEntry(TypedDict):
    company_name: str
    website_url: str
    company_profile_url: str
    description: NotRequired[str]
    location: NotRequired[str]


class FundingFeedEntry(TypedDict):
    company_name: str
    website_url: NotRequired[str]
    article_url: str
    source: str
    title: str
    stage: NotRequired[str | None]
    announced_at: NotRequired[str | None]
    funded_at: NotRequired[str | None]
    summary: NotRequired[str | None]
    description: NotRequired[str]
    location: NotRequired[str]


def ingest_yc_companies(
    catalog_path: Path,
    entries: list[YCCompanyEntry],
    now: str,
) -> list[CompanyRecord]:
    catalog = load_catalog(catalog_path)
    upserted_companies: list[CompanyRecord] = []

    for entry in entries:
        if _is_blocked_url(entry["website_url"]):
            continue
        company = _upsert_company(
            catalog,
            company_name=entry["company_name"],
            website_url=entry["website_url"],
            description=entry.get("description"),
            location=entry.get("location"),
        )
        upserted_companies.append(company)
        _upsert_source_page(
            catalog,
            company_id=company["id"],
            url=entry["company_profile_url"],
            page_type="yc_profile",
            source="yc",
            title=entry["company_name"],
            clean_text=_join_text(entry.get("description"), entry.get("location")),
            fetched_at=now,
        )

    save_catalog(catalog_path, catalog)
    return upserted_companies


def ingest_funding_feed(
    catalog_path: Path,
    entries: list[FundingFeedEntry],
    now: str,
) -> list[FundingEventRecord]:
    catalog = load_catalog(catalog_path)
    created_events: list[FundingEventRecord] = []

    for entry in entries:
        website_url = entry.get("website_url")
        if website_url and _is_blocked_url(website_url):
            continue

        company = _upsert_company(
            catalog,
            company_name=entry["company_name"],
            website_url=website_url,
            description=entry.get("description"),
            location=entry.get("location"),
        )
        event = _append_funding_event(
            catalog,
            company_id=company["id"],
            source=entry["source"],
            title=entry["title"],
            stage=entry.get("stage"),
            announced_at=entry.get("announced_at"),
            funded_at=entry.get("funded_at"),
            url=entry["article_url"],
            summary=entry.get("summary"),
        )
        if event is None:
            continue
        created_events.append(event)
        _upsert_source_page(
            catalog,
            company_id=company["id"],
            url=entry["article_url"],
            page_type="funding_article",
            source=entry["source"],
            title=entry["title"],
            clean_text=_join_text(entry.get("summary"), entry.get("description")),
            fetched_at=now,
        )

    save_catalog(catalog_path, catalog)
    return created_events


def _upsert_company(
    catalog: CatalogRecord,
    company_name: str,
    website_url: str | None,
    description: str | None,
    location: str | None,
) -> CompanyRecord:
    existing = _find_company(catalog, company_name=company_name, website_url=website_url)
    normalized_website = _normalize_website_url(website_url)

    if existing is None:
        company: CompanyRecord = {
            "id": str(uuid4()),
            "name": company_name,
            "website_url": normalized_website or "",
            "careers_url": None,
        }
        _update_company_details(company, description=description, location=location)
        catalog["companies"].append(company)
        return company

    existing["name"] = company_name
    if normalized_website:
        existing["website_url"] = normalized_website
    _update_company_details(existing, description=description, location=location)
    return existing


def _find_company(
    catalog: CatalogRecord,
    company_name: str,
    website_url: str | None,
) -> CompanyRecord | None:
    candidate_domain = _domain_from_url(website_url)
    if candidate_domain:
        for company in catalog["companies"]:
            if _domain_from_url(company["website_url"]) == candidate_domain:
                return company

    normalized_name = _normalize_name(company_name)
    for company in catalog["companies"]:
        if _normalize_name(company["name"]) == normalized_name:
            return company
    return None


def _append_funding_event(
    catalog: CatalogRecord,
    company_id: str,
    source: str,
    title: str,
    stage: str | None,
    announced_at: str | None,
    funded_at: str | None,
    url: str,
    summary: str | None,
) -> FundingEventRecord | None:
    existing_events = catalog.setdefault("funding_events", [])
    for event in existing_events:
        if (
            event["company_id"] == company_id
            and event.get("url") == url
            and event.get("stage") == stage
            and event.get("announced_at") == announced_at
            and event.get("funded_at") == funded_at
        ):
            return None

    event: FundingEventRecord = {
        "id": str(uuid4()),
        "company_id": company_id,
        "source": source,
        "title": title,
        "stage": stage,
        "announced_at": announced_at,
        "funded_at": funded_at,
        "url": url,
        "summary": summary,
    }
    existing_events.append(event)
    return event


def _upsert_source_page(
    catalog: CatalogRecord,
    company_id: str,
    url: str,
    page_type: PageType,
    source: str,
    title: str,
    clean_text: str | None,
    fetched_at: str,
) -> None:
    for page in catalog["scraped_pages"]:
        if _is_matching_source_page(page, company_id=company_id, url=url, page_type=page_type):
            _update_source_page(
                page,
                title=title,
                clean_text=clean_text,
                fetched_at=fetched_at,
                source=source,
            )
            return

    page: ScrapedPageRecord = {
        "id": str(uuid4()),
        "company_id": company_id,
        "url": url,
        "page_type": page_type,
        "source": source,
        "fetched_at": fetched_at,
        "http_status": 200,
        "content_hash": _content_hash(clean_text),
        "title": title,
        "raw_html": None,
        "clean_text": clean_text,
        "extraction_method": "none",
        "error": None,
    }
    catalog["scraped_pages"].append(page)


def _update_company_details(
    company: CompanyRecord,
    description: str | None,
    location: str | None,
) -> None:
    if description:
        company["description"] = description
    if location:
        company["location"] = location


def _is_matching_source_page(
    page: ScrapedPageRecord,
    company_id: str,
    url: str,
    page_type: PageType,
) -> bool:
    return (
        page["company_id"] == company_id
        and page["url"] == url
        and page["page_type"] == page_type
    )


def _update_source_page(
    page: ScrapedPageRecord,
    title: str,
    clean_text: str | None,
    fetched_at: str,
    source: str,
) -> None:
    page["title"] = title
    page["clean_text"] = clean_text
    page["content_hash"] = _content_hash(clean_text)
    page["fetched_at"] = fetched_at
    page["source"] = source


def _normalize_website_url(url: str | None) -> str | None:
    domain = _domain_from_url(url)
    if domain is None:
        return None
    return f"https://{domain}"


def _domain_from_url(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url)
    domain = parsed.netloc.lower().strip()
    if not domain:
        return None
    if domain.startswith("www."):
        domain = domain[4:]
    return domain or None


def _normalize_name(value: str) -> str:
    return "".join(character.lower() for character in value if character.isalnum())


def _is_blocked_url(url: str) -> bool:
    domain = _domain_from_url(url)
    return domain in BLOCKED_SOURCE_DOMAINS


def _join_text(*parts: str | None) -> str | None:
    content = " ".join(part.strip() for part in parts if part and part.strip())
    return content or None


def _content_hash(text: str | None) -> str | None:
    if text is None:
        return None
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
