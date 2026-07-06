from __future__ import annotations

from typing import Literal, NotRequired, TypedDict


PageType = Literal["homepage", "about", "careers", "job_detail"]
ExtractionMethod = Literal["structured_data", "ats_link", "visible_link", "visible_text", "none"]
EmbeddingSourceType = Literal["target_profile", "company", "scraped_page", "job"]


class CompanyRecord(TypedDict):
    id: str
    name: str
    website_url: str
    careers_url: str | None


class ScrapedPageRecord(TypedDict):
    id: str
    company_id: str
    url: str
    page_type: PageType
    source: str
    fetched_at: str
    http_status: int | None
    content_hash: str | None
    title: str | None
    raw_html: str | None
    clean_text: str | None
    extraction_method: ExtractionMethod
    error: str | None


class JobRecord(TypedDict):
    id: str
    company_id: str
    title: str
    url: str | None
    is_active: bool
    last_seen_at: str
    extraction_method: ExtractionMethod
    matched_role_fields: list[str]
    raw_description: str | None
    clean_description: str | None
    source_page_url: str


class TargetProfileRecord(TypedDict):
    id: str
    target_roles: list[str]
    skills: list[str]
    preferred_company_categories: list[str]
    created_at: str


class EmbeddingRecord(TypedDict):
    id: str
    source_type: EmbeddingSourceType
    source_id: str
    model_name: str
    vector: list[float]
    text_hash: str
    created_at: str


class RoleFitSupportMatch(TypedDict):
    source_type: EmbeddingSourceType
    source_id: str
    model_name: str
    similarity: float
    text_hash: str


class CatalogRecord(TypedDict):
    companies: list[CompanyRecord]
    scraped_pages: list[ScrapedPageRecord]
    jobs: list[JobRecord]
    target_profiles: NotRequired[list[TargetProfileRecord]]
    embeddings: NotRequired[list[EmbeddingRecord]]


class FetchResponse(TypedDict, total=False):
    status: int
    html: str
    error: str


class ScrapeSummary(TypedDict):
    scraped_page_ids: list[str]
    extracted_job_ids: list[str]
    skipped_urls: list[str]


class CompanyDetail(TypedDict):
    company: CompanyRecord
    scraped_pages: list[ScrapedPageRecord]
    jobs: list[JobRecord]


class JobCandidate(TypedDict):
    title: str
    url: str | None
    extraction_method: ExtractionMethod
    raw_description: NotRequired[str | None]
    clean_description: NotRequired[str | None]
