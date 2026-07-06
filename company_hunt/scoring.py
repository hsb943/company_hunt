from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import TypedDict
from uuid import uuid4

from company_hunt.models import (
    CatalogRecord,
    CompanyRecord,
    CompanyScoreRecord,
    ContactKind,
    ContactRecord,
    FundingEventRecord,
    HANDLED_REVIEW_STATUSES,
    JobRecord,
    ReviewInterestLevel,
    ReviewRecord,
    ReviewStatus,
    ScoreBreakdown,
    TopCompanyRow,
)
from company_hunt.storage import load_catalog, save_catalog

EXACT_ROLE_KEYWORDS = (
    "ai platform engineer",
    "mlops engineer",
    "ml infrastructure engineer",
    "ml platform engineer",
    "inference engineer",
    "llm engineer",
)
ADJACENT_ROLE_KEYWORDS = (
    "platform engineer",
    "backend engineer",
    "distributed systems",
    "machine learning engineer",
    "site reliability engineer",
)
GENERAL_ENGINEERING_KEYWORDS = ("engineer", "developer")
GROWTH_KEYWORDS = ("account executive", "sales", "growth", "marketing", "customer success")
STRONG_INFRA_KEYWORDS = (
    "gpu",
    "inference",
    "kubernetes",
    "llm",
    "mlops",
    "platform",
    "serving",
    "vllm",
)
RARE_TECH_KEYWORDS = ("vllm", "ray serve", "qlora", "peft", "trl", "dcgm")
SPECIFIC_TECH_KEYWORDS = (
    "eks",
    "fastapi",
    "gpu",
    "grafana",
    "inference",
    "kubernetes",
    "mlops",
    "prometheus",
    "rag",
    "ray serve",
    "terraform",
)
GENERIC_TECH_KEYWORDS = ("aws", "docker", "python")
REMOTE_SIGNAL_KEYWORDS = ("distributed team", "global hiring", "remote", "remote-first")
OUTREACH_SCORES: dict[ContactKind, int] = {
    "founder": 5,
    "cto": 4,
    "engineering_leader": 4,
    "hiring_manager": 4,
    "recruiter": 3,
    "general": 2,
}
TECHNICAL_CONTACT_KEYWORDS = (
    "ai",
    "backend",
    "cto",
    "engineering",
    "inference",
    "infrastructure",
    "machine learning",
    "ml",
    "mlops",
    "platform",
)
STRONG_ROLE_FIT_THRESHOLD = 24
STRONG_HIRING_SIGNAL_THRESHOLD = 18


class ReviewDashboardFields(TypedDict):
    review_status: ReviewStatus
    interest_level: ReviewInterestLevel | None
    notes: str | None
    next_action: str | None
    next_action_date: str | None
    primary_action: str | None

def compute_company_scores(
    catalog_path: Path,
    now: str,
    scoring_version: str,
) -> list[CompanyScoreRecord]:
    catalog = load_catalog(catalog_path)
    score_records = [
        _build_score_record(
            catalog=catalog,
            company=company,
            now=now,
            scoring_version=scoring_version,
        )
        for company in catalog["companies"]
    ]
    catalog.setdefault("company_scores", []).extend(score_records)
    save_catalog(catalog_path, catalog)
    return score_records


def build_top_companies_dashboard_rows(
    catalog_path: Path,
    limit: int = 25,
    include_handled: bool = False,
) -> list[TopCompanyRow]:
    catalog = load_catalog(catalog_path)
    companies_by_id = {company["id"]: company for company in catalog["companies"]}
    reviews_by_company = {
        review["company_id"]: review for review in catalog.get("reviews", [])
    }
    ranked_scores = sorted(
        _latest_score_by_company(catalog).values(),
        key=lambda score: (-score["priority_score"], score["company_id"]),
    )
    visible_scores = [
        score
        for score in ranked_scores
        if _is_visible_dashboard_score(
            score,
            reviews_by_company=reviews_by_company,
            include_handled=include_handled,
        )
    ]

    rows: list[TopCompanyRow] = []
    for rank, score in enumerate(visible_scores[:limit], start=1):
        company = companies_by_id.get(score["company_id"])
        if company is None:
            continue
        rows.append(
            _build_top_company_row(
                rank,
                company,
                score,
                reviews_by_company.get(score["company_id"]),
            )
        )
    return rows


def _build_score_record(
    catalog: CatalogRecord,
    company: CompanyRecord,
    now: str,
    scoring_version: str,
) -> CompanyScoreRecord:
    company_id = company["id"]
    active_jobs = _active_jobs_for_company(catalog, company_id)
    company_text = _company_search_text(catalog, company, active_jobs)
    latest_funding = _latest_funding_event(catalog, company_id)

    role_fit, hiring_signal, best_role, hiring_summary = _role_and_hiring_scores(active_jobs, company_text)
    funding_timing = _funding_timing_score(latest_funding, now)
    technical_stack, matched_keywords = _technical_stack_score(company_text)
    stage_fit = _stage_fit_score(
        latest_funding,
        role_fit=role_fit,
        hiring_signal=hiring_signal,
        company_text=company_text,
    )
    outreachability = _outreachability_score(catalog, company_id)

    breakdown: ScoreBreakdown = {
        "role_fit": role_fit,
        "hiring_signal": hiring_signal,
        "funding_timing": funding_timing,
        "technical_stack": technical_stack,
        "stage_fit": stage_fit,
        "outreachability": outreachability,
    }
    priority_score = (
        role_fit
        + hiring_signal
        + funding_timing
        + technical_stack
        + stage_fit
        + outreachability
    )

    return {
        "id": str(uuid4()),
        "company_id": company_id,
        "scoring_version": scoring_version,
        "computed_at": now,
        "priority_score": priority_score,
        "breakdown": breakdown,
        "best_role": best_role,
        "hiring_signal_summary": hiring_summary,
        "matched_keywords": matched_keywords,
        "funding_stage": None if latest_funding is None else latest_funding.get("stage"),
        "funding_date": _funding_event_date(latest_funding),
    }


def _role_and_hiring_scores(active_jobs: list[JobRecord], company_text: str) -> tuple[int, int, str | None, str]:
    job_search_texts = [
        (job, _lowered_job_text(job))
        for job in active_jobs
    ]

    for job, search_text in job_search_texts:
        if _contains_any(search_text, EXACT_ROLE_KEYWORDS):
            return 35, 25, job["title"], "exact target role"

    for job, search_text in job_search_texts:
        if _contains_any(search_text, ADJACENT_ROLE_KEYWORDS) and _contains_any(
            search_text,
            STRONG_INFRA_KEYWORDS,
        ):
            return 24, 18, job["title"], "adjacent infra role"

    for job in active_jobs:
        title = job["title"].lower()
        if _contains_any(title, GENERAL_ENGINEERING_KEYWORDS):
            return 12, 10, job["title"], "general engineering hiring"

    lowered_text = company_text.lower()
    if _contains_any(lowered_text, GROWTH_KEYWORDS):
        return 0, 3, None, "growth-only hiring"
    return 0, 0, None, "weak or no hiring evidence"


def _funding_timing_score(latest_funding: FundingEventRecord | None, now: str) -> int:
    funding_date = _funding_event_date(latest_funding)
    if funding_date is None:
        return 0

    days_since_funding = (_parse_date(now) - _parse_date(funding_date)).days
    if days_since_funding <= 30:
        return 15
    if days_since_funding <= 60:
        return 10
    if days_since_funding <= 90:
        return 6
    if days_since_funding <= 180:
        return 3
    return 0


def _technical_stack_score(company_text: str) -> tuple[int, list[str]]:
    lowered_text = company_text.lower()
    matched_keywords = _ranked_keywords(lowered_text)
    rare_matches = _keyword_match_count(lowered_text, RARE_TECH_KEYWORDS)
    specific_matches = _keyword_match_count(lowered_text, SPECIFIC_TECH_KEYWORDS)
    generic_matches = _keyword_match_count(lowered_text, GENERIC_TECH_KEYWORDS)
    score = min(10, (rare_matches * 4) + (specific_matches * 2) + generic_matches)
    return score, matched_keywords


def _stage_fit_score(
    latest_funding: FundingEventRecord | None,
    role_fit: int,
    hiring_signal: int,
    company_text: str,
) -> int:
    if latest_funding is None:
        return 6 if _has_strong_signal(role_fit, hiring_signal) else 4

    stage = (latest_funding.get("stage") or "").strip().lower()
    if stage == "series a":
        return 10
    if stage == "seed":
        return 9
    if stage == "series b":
        return 8
    if stage == "pre-seed":
        return 7 if _has_strong_signal(role_fit, hiring_signal) else 4
    if stage.startswith("series c"):
        if role_fit == 35 or _contains_any(company_text.lower(), REMOTE_SIGNAL_KEYWORDS):
            return 6
        return 3
    if stage in {"unknown", ""}:
        return 6 if _has_strong_signal(role_fit, hiring_signal) else 4
    if stage in {"public", "acquired"}:
        return 0
    return 4


def _build_top_company_row(
    rank: int,
    company: CompanyRecord,
    score: CompanyScoreRecord,
    review: ReviewRecord | None,
) -> TopCompanyRow:
    review_fields = _review_dashboard_fields(review)

    return {
        "rank": rank,
        "company_id": company["id"],
        "company_name": company["name"],
        "priority_score": score["priority_score"],
        "funding_stage": score["funding_stage"],
        "funding_date": score["funding_date"],
        "location": company.get("location"),
        "hiring_signal_summary": score["hiring_signal_summary"],
        "best_role": score["best_role"],
        "matched_keywords": list(score["matched_keywords"]),
        "review_status": review_fields["review_status"],
        "interest_level": review_fields["interest_level"],
        "notes": review_fields["notes"],
        "next_action": review_fields["next_action"],
        "next_action_date": review_fields["next_action_date"],
        "primary_action": review_fields["primary_action"],
    }


def _active_jobs_for_company(catalog: CatalogRecord, company_id: str) -> list[JobRecord]:
    return [
        job
        for job in catalog["jobs"]
        if job["company_id"] == company_id and job["is_active"]
    ]


def _company_search_text(
    catalog: CatalogRecord,
    company: CompanyRecord,
    active_jobs: list[JobRecord],
) -> str:
    company_id = company["id"]
    page_texts = [
        page["clean_text"]
        for page in catalog["scraped_pages"]
        if page["company_id"] == company_id and page["clean_text"]
    ]
    parts = [
        company.get("description"),
        *page_texts,
        *(_job_text(job) for job in active_jobs),
    ]
    return " ".join(filter(None, parts))


def _outreachability_score(catalog: CatalogRecord, company_id: str) -> int:
    contact_scores = (
        _contact_outreachability_score(contact)
        for contact in catalog.get("contacts", [])
        if contact["company_id"] == company_id
    )
    return max(contact_scores, default=0)


def _latest_funding_event(catalog: CatalogRecord, company_id: str) -> FundingEventRecord | None:
    company_events = [
        event
        for event in catalog.get("funding_events", [])
        if event["company_id"] == company_id and _funding_event_date(event) is not None
    ]
    if not company_events:
        return None
    return max(company_events, key=lambda event: _funding_event_date(event) or "")


def _funding_event_date(event: FundingEventRecord | None) -> str | None:
    if event is None:
        return None
    return event.get("funded_at") or event.get("announced_at")


def _job_text(job: JobRecord) -> str:
    return " ".join(filter(None, [job["title"], job["clean_description"]]))


def _lowered_job_text(job: JobRecord) -> str:
    return _job_text(job).lower()


def _contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in text for keyword in keywords)


def _contact_outreachability_score(contact: ContactRecord) -> int:
    if not _contact_has_usable_path(contact):
        return 0

    if _is_high_value_technical_contact(contact):
        return 5

    return OUTREACH_SCORES[contact["kind"]]


def _contact_has_usable_path(contact: ContactRecord) -> bool:
    email = contact.get("email")
    profile_urls = contact.get("profile_urls", [])

    if email:
        return True
    if contact["contact_type"] == "person":
        return len(profile_urls) > 0
    return bool(contact["source_url"])


def _is_high_value_technical_contact(contact: ContactRecord) -> bool:
    if contact["kind"] in {"cto", "engineering_leader"}:
        return True

    if contact["kind"] not in {"founder", "hiring_manager"}:
        return False

    return _contains_any(contact["role_title"].lower(), TECHNICAL_CONTACT_KEYWORDS)


def _has_strong_signal(role_fit: int, hiring_signal: int) -> bool:
    return (
        role_fit >= STRONG_ROLE_FIT_THRESHOLD
        or hiring_signal >= STRONG_HIRING_SIGNAL_THRESHOLD
    )


def _ranked_keywords(text: str) -> list[str]:
    weights = {
        **{keyword: 3 for keyword in RARE_TECH_KEYWORDS},
        **{keyword: 2 for keyword in SPECIFIC_TECH_KEYWORDS},
        **{keyword: 1 for keyword in GENERIC_TECH_KEYWORDS},
    }
    matches = [keyword for keyword in weights if keyword in text]
    ranked_matches = sorted(
        matches,
        key=lambda keyword: (-weights[keyword], text.index(keyword), keyword),
    )
    return sorted(ranked_matches[:4])


def _keyword_match_count(text: str, keywords: tuple[str, ...]) -> int:
    return sum(1 for keyword in keywords if keyword in text)


def _parse_date(value: str) -> date:
    normalized = value[:10]
    return datetime.strptime(normalized, "%Y-%m-%d").date()


def _latest_score_by_company(catalog: CatalogRecord) -> dict[str, CompanyScoreRecord]:
    latest_scores: dict[str, CompanyScoreRecord] = {}
    for score in catalog.get("company_scores", []):
        current = latest_scores.get(score["company_id"])
        if current is None or score["computed_at"] > current["computed_at"]:
            latest_scores[score["company_id"]] = score
    return latest_scores


def _is_visible_dashboard_score(
    score: CompanyScoreRecord,
    reviews_by_company: dict[str, ReviewRecord],
    include_handled: bool,
) -> bool:
    if include_handled:
        return True
    review = reviews_by_company.get(score["company_id"])
    return review is None or review["status"] not in HANDLED_REVIEW_STATUSES


def _review_dashboard_fields(review: ReviewRecord | None) -> ReviewDashboardFields:
    if review is None:
        return {
            "review_status": "unreviewed",
            "interest_level": None,
            "notes": None,
            "next_action": None,
            "next_action_date": None,
            "primary_action": None,
        }

    next_action = review.get("next_action")
    return {
        "review_status": review["status"],
        "interest_level": review.get("interest_level"),
        "notes": review.get("notes"),
        "next_action": next_action,
        "next_action_date": review.get("next_action_date"),
        "primary_action": review.get("primary_action") or next_action,
    }
