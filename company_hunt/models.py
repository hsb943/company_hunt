from __future__ import annotations

from typing import Literal, NotRequired, TypedDict

PageType = Literal["homepage", "about", "careers", "job_detail", "yc_profile", "funding_article"]
ExtractionMethod = Literal["structured_data", "ats_link", "visible_link", "visible_text", "none"]
EmbeddingSourceType = Literal["target_profile", "company", "scraped_page", "job"]
ContactKind = Literal["founder", "cto", "engineering_leader", "hiring_manager", "recruiter", "general"]
ContactType = Literal["person", "company_contact", "contact_form"]
ContactSourceType = Literal["public", "official", "manual"]
ContactConfidence = Literal["low", "medium", "high"]
REVIEW_INTEREST_LEVELS = ("low", "medium", "high")
ReviewInterestLevel = Literal["low", "medium", "high"]
REVIEW_STATUSES = (
    "unreviewed",
    "shortlisted",
    "applied",
    "contacted",
    "follow-up",
    "rejected",
    "ignored",
)
ReviewStatus = Literal[
    "unreviewed",
    "shortlisted",
    "applied",
    "contacted",
    "follow-up",
    "rejected",
    "ignored",
]
HANDLED_REVIEW_STATUSES = frozenset({"applied", "contacted", "ignored", "rejected"})


class CompanyRecord(TypedDict):
    id: str
    name: str
    website_url: str
    careers_url: str | None
    location: NotRequired[str | None]
    description: NotRequired[str | None]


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


class FundingEventRecord(TypedDict):
    id: str
    company_id: str
    source: NotRequired[str]
    title: NotRequired[str]
    stage: NotRequired[str | None]
    announced_at: NotRequired[str | None]
    funded_at: NotRequired[str | None]
    url: NotRequired[str | None]
    summary: NotRequired[str | None]


class ContactRecord(TypedDict):
    id: str
    company_id: str
    kind: ContactKind
    name: str
    role_title: str
    contact_type: ContactType
    source_type: ContactSourceType
    source_url: str
    confidence: ContactConfidence
    profile_urls: list[str]
    email: str | None
    notes: str | None
    url: NotRequired[str]


class ScoreBreakdown(TypedDict):
    role_fit: int
    hiring_signal: int
    funding_timing: int
    technical_stack: int
    stage_fit: int
    outreachability: int


class CompanyScoreRecord(TypedDict):
    id: str
    company_id: str
    scoring_version: str
    computed_at: str
    priority_score: int
    breakdown: ScoreBreakdown
    best_role: str | None
    hiring_signal_summary: str
    matched_keywords: list[str]
    funding_stage: str | None
    funding_date: str | None


class ReviewRecord(TypedDict):
    company_id: str
    status: ReviewStatus
    interest_level: NotRequired[ReviewInterestLevel | None]
    notes: NotRequired[str | None]
    next_action: NotRequired[str | None]
    next_action_date: NotRequired[str | None]
    primary_action: NotRequired[str | None]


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


class CatalogRecord(TypedDict):
    companies: list[CompanyRecord]
    scraped_pages: list[ScrapedPageRecord]
    jobs: list[JobRecord]
    funding_events: NotRequired[list[FundingEventRecord]]
    contacts: NotRequired[list[ContactRecord]]
    company_scores: NotRequired[list[CompanyScoreRecord]]
    reviews: NotRequired[list[ReviewRecord]]
    company_analysis: NotRequired[list[CompanyAnalysisRecord]]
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
    funding_events: list[FundingEventRecord]
    scraped_pages: list[ScrapedPageRecord]
    jobs: list[JobRecord]
    contacts: list[ContactRecord]
    review: ReviewRecord | None
    latest_analysis: CompanyAnalysisRecord | None


class JobCandidate(TypedDict):
    title: str
    url: str | None
    extraction_method: ExtractionMethod
    raw_description: NotRequired[str | None]
    clean_description: NotRequired[str | None]


class TopCompanyRow(TypedDict):
    rank: int
    company_id: str
    company_name: str
    priority_score: int
    funding_stage: str | None
    funding_date: str | None
    location: str | None
    hiring_signal_summary: str
    best_role: str | None
    matched_keywords: list[str]
    review_status: ReviewStatus
    interest_level: ReviewInterestLevel | None
    notes: str | None
    next_action: str | None
    next_action_date: str | None
    primary_action: str | None
