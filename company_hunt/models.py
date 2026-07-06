from __future__ import annotations

from typing import Literal, NotRequired, TypedDict


PageType = Literal["homepage", "about", "careers", "job_detail"]
ExtractionMethod = Literal["structured_data", "ats_link", "visible_link", "visible_text", "none"]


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


class CatalogRecord(TypedDict):
    companies: list[CompanyRecord]
    scraped_pages: list[ScrapedPageRecord]
    jobs: list[JobRecord]
    funding_events: NotRequired[list["FundingEventRecord"]]
    company_analysis: NotRequired[list["CompanyAnalysisRecord"]]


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
    funding_events: list["FundingEventRecord"]
    scraped_pages: list[ScrapedPageRecord]
    jobs: list[JobRecord]
    latest_analysis: "CompanyAnalysisRecord | None"


class JobCandidate(TypedDict):
    title: str
    url: str | None
    extraction_method: ExtractionMethod
    raw_description: NotRequired[str | None]
    clean_description: NotRequired[str | None]


class FundingEventRecord(TypedDict):
    id: str
    company_id: str
    source: str
    title: str
    stage: str | None
    announced_at: str | None
    url: str | None
    summary: str | None


class AnalysisEvidenceReference(TypedDict):
    record_type: Literal["company", "funding_event", "scraped_page", "job"]
    record_id: str
    url: str | None
    note: str


class CompanyAnalysisRecord(TypedDict):
    id: str
    company_id: str
    generated_at: str
    model_name: str
    prompt_version: str
    input_snapshot_hash: str
    summary: str
    category: str
    subcategory: str
    ai_infra_relevance: str
    role_fit_summary: str
    why_relevant: list[str]
    why_not_relevant: list[str]
    best_role_angle: str
    outreach_angle: str
    confidence: str
    evidence_references: list[AnalysisEvidenceReference]
