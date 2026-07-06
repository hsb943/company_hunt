from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from company_hunt.embeddings import create_target_profile, find_role_fit_support, store_embedding
from company_hunt.models import CatalogRecord, CompanyRecord, JobRecord, ScrapedPageRecord
from company_hunt.storage import load_catalog, save_catalog


class EmbeddingTests(unittest.TestCase):
    def test_load_catalog_backfills_embedding_collections_for_legacy_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog_path.write_text(
                json.dumps(
                    {
                        "companies": [],
                        "scraped_pages": [],
                        "jobs": [],
                    }
                ),
                encoding="utf-8",
            )

            catalog = load_catalog(catalog_path)

            self.assertEqual(catalog.get("target_profiles", []), [])
            self.assertEqual(catalog.get("embeddings", []), [])

    def test_find_role_fit_support_uses_target_profile_embedding(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Inference Labs",
                "website_url": "https://inference.example",
                "careers_url": "https://inference.example/careers",
            }
            scraped_page: ScrapedPageRecord = {
                "id": "page-1",
                "company_id": "company-1",
                "url": "https://inference.example/about",
                "page_type": "about",
                "source": "seed",
                "fetched_at": "2026-07-05T00:00:00Z",
                "http_status": 200,
                "content_hash": "page-hash",
                "title": "About",
                "raw_html": None,
                "clean_text": "Inference platform for GPU serving.",
                "extraction_method": "none",
                "error": None,
            }
            job: JobRecord = {
                "id": "job-1",
                "company_id": "company-1",
                "title": "Inference Engineer",
                "url": "https://inference.example/jobs/1",
                "is_active": True,
                "last_seen_at": "2026-07-05T00:00:00Z",
                "extraction_method": "structured_data",
                "matched_role_fields": ["title"],
                "raw_description": None,
                "clean_description": "Build GPU inference systems with Kubernetes.",
                "source_page_url": "https://inference.example/careers",
            }
            catalog: CatalogRecord = {
                "companies": [company],
                "scraped_pages": [scraped_page],
                "jobs": [job],
                "target_profiles": [],
                "embeddings": [],
            }
            save_catalog(catalog_path, catalog)

            create_target_profile(
                catalog_path=catalog_path,
                profile_id="target-profile-1",
                target_roles=["Inference Engineer", "ML Platform Engineer"],
                skills=["Kubernetes", "vLLM"],
                preferred_company_categories=["AI infrastructure"],
                model_name="text-embedding-3-small",
                vector=[1.0, 0.0, 0.0],
                created_at="2026-07-05T00:00:00Z",
            )
            store_embedding(
                catalog_path=catalog_path,
                source_type="company",
                source_id="company-1",
                model_name="text-embedding-3-small",
                text="AI infrastructure for inference workloads.",
                vector=[0.93, 0.07, 0.0],
                created_at="2026-07-05T00:00:00Z",
            )
            store_embedding(
                catalog_path=catalog_path,
                source_type="scraped_page",
                source_id="page-1",
                model_name="text-embedding-3-small",
                text="GPU serving platform and inference stack.",
                vector=[0.8, 0.2, 0.0],
                created_at="2026-07-05T00:00:00Z",
            )
            store_embedding(
                catalog_path=catalog_path,
                source_type="job",
                source_id="job-1",
                model_name="text-embedding-3-small",
                text="Inference Engineer role for Kubernetes-based model serving.",
                vector=[0.98, 0.02, 0.0],
                created_at="2026-07-05T00:00:00Z",
            )

            matches = find_role_fit_support(
                catalog_path=catalog_path,
                target_profile_id="target-profile-1",
                model_name="text-embedding-3-small",
            )

            self.assertEqual(
                [match["source_type"] for match in matches],
                ["job", "company", "scraped_page"],
            )
            self.assertEqual(matches[0]["source_id"], "job-1")
            self.assertGreater(matches[0]["similarity"], matches[1]["similarity"])

    def test_store_embedding_dedupes_by_text_hash_and_model_name(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Inference Labs",
                "website_url": "https://inference.example",
                "careers_url": None,
            }
            catalog: CatalogRecord = {
                "companies": [company],
                "scraped_pages": [],
                "jobs": [],
                "target_profiles": [],
                "embeddings": [],
            }
            save_catalog(catalog_path, catalog)

            first = store_embedding(
                catalog_path=catalog_path,
                source_type="company",
                source_id="company-1",
                model_name="text-embedding-3-small",
                text="AI infrastructure for inference workloads.",
                vector=[1.0, 0.0, 0.0],
                created_at="2026-07-05T00:00:00Z",
            )
            second = store_embedding(
                catalog_path=catalog_path,
                source_type="company",
                source_id="company-1",
                model_name="text-embedding-3-small",
                text="  ai infrastructure for inference workloads. ",
                vector=[0.5, 0.5, 0.0],
                created_at="2026-07-06T00:00:00Z",
            )

            catalog = load_catalog(catalog_path)
            self.assertEqual(first["id"], second["id"])
            self.assertEqual(len(catalog.get("embeddings", [])), 1)

    def test_store_embedding_versions_by_model_name(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Inference Labs",
                "website_url": "https://inference.example",
                "careers_url": None,
            }
            catalog: CatalogRecord = {
                "companies": [company],
                "scraped_pages": [],
                "jobs": [],
                "target_profiles": [],
                "embeddings": [],
            }
            save_catalog(catalog_path, catalog)

            store_embedding(
                catalog_path=catalog_path,
                source_type="company",
                source_id="company-1",
                model_name="text-embedding-3-small",
                text="AI infrastructure for inference workloads.",
                vector=[1.0, 0.0, 0.0],
                created_at="2026-07-05T00:00:00Z",
            )
            store_embedding(
                catalog_path=catalog_path,
                source_type="company",
                source_id="company-1",
                model_name="text-embedding-3-large",
                text="AI infrastructure for inference workloads.",
                vector=[1.0, 0.0, 0.0],
                created_at="2026-07-05T00:00:00Z",
            )

            catalog = load_catalog(catalog_path)
            self.assertEqual(len(catalog.get("embeddings", [])), 2)
            self.assertEqual(
                sorted(embedding["model_name"] for embedding in catalog.get("embeddings", [])),
                ["text-embedding-3-large", "text-embedding-3-small"],
            )

    def test_pgvector_migration_enables_vector_and_embedding_storage(self) -> None:
        migration_path = Path(__file__).resolve().parent.parent / "migrations" / "0001_pgvector_embeddings.sql"
        migration_sql = migration_path.read_text(encoding="utf-8")

        self.assertIn("CREATE EXTENSION IF NOT EXISTS vector", migration_sql)
        self.assertIn("CREATE TABLE IF NOT EXISTS target_profiles", migration_sql)
        self.assertIn("CREATE TABLE IF NOT EXISTS embeddings", migration_sql)
        self.assertIn("embedding vector(1536)", migration_sql)
        self.assertIn("text_hash text NOT NULL", migration_sql)


if __name__ == "__main__":
    unittest.main()
