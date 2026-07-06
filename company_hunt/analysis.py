from __future__ import annotations

import hashlib
import importlib
import json
import os
from pathlib import Path
from typing import Any, Literal, Protocol, TypedDict
from uuid import uuid4

from company_hunt.detail import _company_funding_events, _company_jobs, _company_scraped_pages, _find_company
from company_hunt.models import (
    AnalysisEvidenceReference,
    CatalogRecord,
    CompanyAnalysisRecord,
    CompanyRecord,
    FundingEventRecord,
    JobRecord,
    ScrapedPageRecord,
)
from company_hunt.storage import load_catalog, save_catalog


class CompanyAnalysisSnapshot(TypedDict):
    company: CompanyRecord
    funding_events: list[FundingEventRecord]
    scraped_pages: list[ScrapedPageRecord]
    jobs: list[JobRecord]


class _ResponsesAPI(Protocol):
    def create(self, **kwargs: object) -> Any:
        ...


class _OpenAIClient(Protocol):
    @property
    def responses(self) -> _ResponsesAPI:
        ...


class _AnalysisPayload(TypedDict):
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


def build_company_analysis_snapshot(catalog_path: Path, company_id: str) -> CompanyAnalysisSnapshot:
    catalog = load_catalog(catalog_path)
    return _build_company_analysis_snapshot(catalog, company_id)


def _build_company_analysis_snapshot(catalog: CatalogRecord, company_id: str) -> CompanyAnalysisSnapshot:
    company = _find_company(catalog, company_id)
    funding_events = _company_funding_events(catalog, company_id)
    scraped_pages = _company_scraped_pages(catalog, company_id)
    jobs = _company_jobs(catalog, company_id)
    return {
        "company": company,
        "funding_events": funding_events,
        "scraped_pages": scraped_pages,
        "jobs": jobs,
    }


def hash_company_analysis_snapshot(snapshot: CompanyAnalysisSnapshot) -> str:
    serialized = json.dumps(snapshot, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def generate_company_analysis(
    catalog_path: Path,
    company_id: str,
    model_name: str,
    prompt_version: str,
    now: str,
    client: _OpenAIClient | None = None,
) -> CompanyAnalysisRecord:
    catalog = load_catalog(catalog_path)
    snapshot = _build_company_analysis_snapshot(catalog, company_id)
    snapshot_hash = hash_company_analysis_snapshot(snapshot)

    existing = _find_matching_analysis(catalog, company_id, model_name, prompt_version, snapshot_hash)
    if existing is not None:
        return existing

    analysis_payload = _request_company_analysis(
        client=client or _default_openai_client(),
        model_name=model_name,
        prompt_version=prompt_version,
        snapshot=snapshot,
    )
    record = _build_company_analysis_record(
        company_id=company_id,
        now=now,
        model_name=model_name,
        prompt_version=prompt_version,
        snapshot_hash=snapshot_hash,
        analysis_payload=analysis_payload,
    )
    catalog.setdefault("company_analysis", []).append(record)
    save_catalog(catalog_path, catalog)
    return record


def _build_company_analysis_record(
    company_id: str,
    now: str,
    model_name: str,
    prompt_version: str,
    snapshot_hash: str,
    analysis_payload: _AnalysisPayload,
) -> CompanyAnalysisRecord:
    return {
        "id": str(uuid4()),
        "company_id": company_id,
        "generated_at": now,
        "model_name": model_name,
        "prompt_version": prompt_version,
        "input_snapshot_hash": snapshot_hash,
        "summary": analysis_payload["summary"],
        "category": analysis_payload["category"],
        "subcategory": analysis_payload["subcategory"],
        "ai_infra_relevance": analysis_payload["ai_infra_relevance"],
        "role_fit_summary": analysis_payload["role_fit_summary"],
        "why_relevant": analysis_payload["why_relevant"],
        "why_not_relevant": analysis_payload["why_not_relevant"],
        "best_role_angle": analysis_payload["best_role_angle"],
        "outreach_angle": analysis_payload["outreach_angle"],
        "confidence": analysis_payload["confidence"],
        "evidence_references": analysis_payload["evidence_references"],
    }


def _find_matching_analysis(
    catalog: CatalogRecord,
    company_id: str,
    model_name: str,
    prompt_version: str,
    snapshot_hash: str,
) -> CompanyAnalysisRecord | None:
    for analysis in catalog.get("company_analysis", []):
        if (
            analysis["company_id"] == company_id
            and analysis["model_name"] == model_name
            and analysis["prompt_version"] == prompt_version
            and analysis["input_snapshot_hash"] == snapshot_hash
        ):
            return analysis
    return None


def _request_company_analysis(
    client: _OpenAIClient,
    model_name: str,
    prompt_version: str,
    snapshot: CompanyAnalysisSnapshot,
) -> _AnalysisPayload:
    response = client.responses.create(
        model=model_name,
        instructions=_analysis_instructions(prompt_version),
        input=json.dumps(snapshot, sort_keys=True),
    )
    output_text = response.output_text
    if not isinstance(output_text, str) or not output_text.strip():
        raise ValueError("OpenAI analysis response did not include output_text")
    payload = _parse_analysis_payload(output_text)

    return {
        "summary": _require_string(payload, "summary"),
        "category": _require_string(payload, "category"),
        "subcategory": _require_string(payload, "subcategory"),
        "ai_infra_relevance": _require_string(payload, "ai_infra_relevance"),
        "role_fit_summary": _require_string(payload, "role_fit_summary"),
        "why_relevant": _require_string_list(payload, "why_relevant"),
        "why_not_relevant": _require_string_list(payload, "why_not_relevant"),
        "best_role_angle": _require_string(payload, "best_role_angle"),
        "outreach_angle": _require_string(payload, "outreach_angle"),
        "confidence": _require_string(payload, "confidence"),
        "evidence_references": _require_evidence_references(payload, "evidence_references"),
    }


def _parse_analysis_payload(output_text: str) -> dict[str, Any]:
    payload = json.loads(output_text)
    if not isinstance(payload, dict):
        raise ValueError("OpenAI analysis response must be a JSON object")
    return payload


def _analysis_instructions(prompt_version: str) -> str:
    return (
        f"You are an analyst for startup job search research. Prompt version: {prompt_version}. "
        "Return JSON with keys summary, category, subcategory, ai_infra_relevance, role_fit_summary, "
        "why_relevant, why_not_relevant, best_role_angle, outreach_angle, confidence, evidence_references. "
        "Use only the provided evidence. Do not send outreach, infer private contact data, or mutate "
        "canonical company identity fields."
    )


def _default_openai_client() -> _OpenAIClient:
    try:
        openai_module = importlib.import_module("openai")
    except ImportError as exc:
        raise RuntimeError("OpenAI client is unavailable. Install the openai package to generate analysis.") from exc

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is required to generate company analysis.")
    openai_client = getattr(openai_module, "OpenAI", None)
    if openai_client is None:
        raise RuntimeError("OpenAI client is unavailable. Install the openai package to generate analysis.")
    return openai_client(api_key=api_key)


def _require_string(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str):
        raise ValueError(f"OpenAI analysis response field {key} must be a string")
    return value


def _require_string_list(payload: dict[str, Any], key: str) -> list[str]:
    value = payload.get(key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"OpenAI analysis response field {key} must be a list of strings")
    return value


def _require_evidence_references(payload: dict[str, Any], key: str) -> list[AnalysisEvidenceReference]:
    value = payload.get(key)
    if not isinstance(value, list):
        raise ValueError(f"OpenAI analysis response field {key} must be a list")

    references: list[AnalysisEvidenceReference] = []
    for item in value:
        if not isinstance(item, dict):
            raise ValueError("OpenAI analysis evidence reference must be an object")

        url = item.get("url")
        if url is not None and not isinstance(url, str):
            raise ValueError("OpenAI analysis evidence reference url must be a string or null")

        references.append(
            {
                "record_type": _require_record_type(item),
                "record_id": _require_string(item, "record_id"),
                "url": url,
                "note": _require_string(item, "note"),
            }
        )

    return references


def _require_record_type(payload: dict[str, Any]) -> Literal["company", "funding_event", "scraped_page", "job"]:
    record_type = payload.get("record_type")
    if record_type not in {"company", "funding_event", "scraped_page", "job"}:
        raise ValueError("OpenAI analysis evidence reference record_type is invalid")
    return record_type
