from __future__ import annotations

import hashlib
import math
from pathlib import Path
from uuid import uuid4

from company_hunt.models import (
    CatalogRecord,
    EmbeddingRecord,
    EmbeddingSourceType,
    RoleFitSupportMatch,
    TargetProfileRecord,
)
from company_hunt.storage import load_catalog, save_catalog


def create_target_profile(
    catalog_path: Path,
    profile_id: str,
    target_roles: list[str],
    skills: list[str],
    preferred_company_categories: list[str],
    model_name: str,
    vector: list[float],
    created_at: str,
) -> TargetProfileRecord:
    catalog = load_catalog(catalog_path)
    profile = _find_target_profile(catalog, profile_id)
    profile_data = _target_profile_record(
        profile_id=profile_id,
        target_roles=target_roles,
        skills=skills,
        preferred_company_categories=preferred_company_categories,
        created_at=created_at,
    )

    if profile is None:
        _target_profiles(catalog).append(profile_data)
        profile = profile_data
    else:
        profile.update(profile_data)

    profile_text = _target_profile_text(profile)
    _store_embedding_in_catalog(
        catalog=catalog,
        source_type="target_profile",
        source_id=profile_id,
        model_name=model_name,
        text=profile_text,
        vector=vector,
        created_at=created_at,
    )
    save_catalog(catalog_path, catalog)
    return profile


def store_embedding(
    catalog_path: Path,
    source_type: EmbeddingSourceType,
    source_id: str,
    model_name: str,
    text: str,
    vector: list[float],
    created_at: str,
) -> EmbeddingRecord:
    catalog = load_catalog(catalog_path)
    _validate_source_exists(catalog, source_type, source_id)
    embedding = _store_embedding_in_catalog(
        catalog=catalog,
        source_type=source_type,
        source_id=source_id,
        model_name=model_name,
        text=text,
        vector=vector,
        created_at=created_at,
    )
    save_catalog(catalog_path, catalog)
    return embedding


def find_role_fit_support(
    catalog_path: Path,
    target_profile_id: str,
    model_name: str,
    limit: int = 5,
) -> list[RoleFitSupportMatch]:
    catalog = load_catalog(catalog_path)
    target_embedding = _latest_embedding(
        catalog=catalog,
        source_type="target_profile",
        source_id=target_profile_id,
        model_name=model_name,
    )
    if target_embedding is None:
        raise ValueError(f"Missing target profile embedding for {target_profile_id} and model {model_name}")

    latest_candidates = _latest_embeddings_by_source(catalog, model_name)
    matches: list[RoleFitSupportMatch] = []
    for embedding in latest_candidates:
        if embedding["source_type"] == "target_profile":
            continue
        similarity = _cosine_similarity(target_embedding["vector"], embedding["vector"])
        matches.append(
            {
                "source_type": embedding["source_type"],
                "source_id": embedding["source_id"],
                "model_name": embedding["model_name"],
                "similarity": similarity,
                "text_hash": embedding["text_hash"],
            }
        )

    matches.sort(key=lambda match: (-float(match["similarity"]), str(match["source_id"])))
    return matches[:limit]


def _store_embedding_in_catalog(
    catalog: CatalogRecord,
    source_type: EmbeddingSourceType,
    source_id: str,
    model_name: str,
    text: str,
    vector: list[float],
    created_at: str,
) -> EmbeddingRecord:
    text_hash = _text_hash(text)
    existing_embedding = _find_embedding(catalog, source_type, source_id, model_name, text_hash)
    if existing_embedding is not None:
        return existing_embedding

    embedding: EmbeddingRecord = {
        "id": str(uuid4()),
        "source_type": source_type,
        "source_id": source_id,
        "model_name": model_name,
        "vector": list(vector),
        "text_hash": text_hash,
        "created_at": created_at,
    }
    _embeddings(catalog).append(embedding)
    return embedding


def _find_target_profile(catalog: CatalogRecord, profile_id: str) -> TargetProfileRecord | None:
    for profile in _target_profiles(catalog):
        if profile["id"] == profile_id:
            return profile
    return None


def _validate_source_exists(catalog: CatalogRecord, source_type: EmbeddingSourceType, source_id: str) -> None:
    if source_id in _source_ids(catalog, source_type):
        return
    raise ValueError(f"Unknown {source_type} id: {source_id}")


def _find_embedding(
    catalog: CatalogRecord,
    source_type: EmbeddingSourceType,
    source_id: str,
    model_name: str,
    text_hash: str,
) -> EmbeddingRecord | None:
    for embedding in _embeddings(catalog):
        if _matches_embedding_source(embedding, source_type, source_id, model_name) and embedding["text_hash"] == text_hash:
            return embedding
    return None


def _latest_embedding(
    catalog: CatalogRecord,
    source_type: EmbeddingSourceType,
    source_id: str,
    model_name: str,
) -> EmbeddingRecord | None:
    matching = (
        embedding
        for embedding in _embeddings(catalog)
        if _matches_embedding_source(embedding, source_type, source_id, model_name)
    )
    return max(matching, key=lambda embedding: embedding["created_at"], default=None)


def _latest_embeddings_by_source(catalog: CatalogRecord, model_name: str) -> list[EmbeddingRecord]:
    latest_by_source: dict[tuple[str, str], EmbeddingRecord] = {}
    for embedding in _embeddings(catalog):
        if embedding["model_name"] != model_name:
            continue
        key = (embedding["source_type"], embedding["source_id"])
        existing = latest_by_source.get(key)
        if existing is None or embedding["created_at"] > existing["created_at"]:
            latest_by_source[key] = embedding
    return list(latest_by_source.values())


def _target_profiles(catalog: CatalogRecord) -> list[TargetProfileRecord]:
    return catalog.setdefault("target_profiles", [])


def _embeddings(catalog: CatalogRecord) -> list[EmbeddingRecord]:
    return catalog.setdefault("embeddings", [])


def _source_ids(catalog: CatalogRecord, source_type: EmbeddingSourceType) -> set[str]:
    if source_type == "target_profile":
        return {profile["id"] for profile in _target_profiles(catalog)}
    if source_type == "company":
        return {company["id"] for company in catalog["companies"]}
    if source_type == "scraped_page":
        return {page["id"] for page in catalog["scraped_pages"]}
    return {job["id"] for job in catalog["jobs"]}


def _target_profile_record(
    profile_id: str,
    target_roles: list[str],
    skills: list[str],
    preferred_company_categories: list[str],
    created_at: str,
) -> TargetProfileRecord:
    return {
        "id": profile_id,
        "target_roles": list(target_roles),
        "skills": list(skills),
        "preferred_company_categories": list(preferred_company_categories),
        "created_at": created_at,
    }


def _matches_embedding_source(
    embedding: EmbeddingRecord,
    source_type: EmbeddingSourceType,
    source_id: str,
    model_name: str,
) -> bool:
    return (
        embedding["source_type"] == source_type
        and embedding["source_id"] == source_id
        and embedding["model_name"] == model_name
    )


def _target_profile_text(profile: TargetProfileRecord) -> str:
    parts = [
        "Target roles: " + ", ".join(profile["target_roles"]),
        "Skills: " + ", ".join(profile["skills"]),
        "Preferred company categories: " + ", ".join(profile["preferred_company_categories"]),
    ]
    return "\n".join(parts)


def _text_hash(text: str) -> str:
    normalized = " ".join(text.split()).strip().lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        raise ValueError("Embedding vectors must have the same dimensions")

    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0

    numerator = sum(left_value * right_value for left_value, right_value in zip(left, right))
    return numerator / (left_norm * right_norm)
