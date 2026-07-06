from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from company_hunt.models import CatalogRecord, CompanyRecord
from company_hunt.detail import get_company_detail
from company_hunt.storage import save_catalog


class CompanyAnalysisTests(unittest.TestCase):
    def test_build_company_analysis_snapshot_hashes_stored_evidence(self) -> None:
        from company_hunt.analysis import build_company_analysis_snapshot, hash_company_analysis_snapshot

        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {
                "companies": [company],
                "funding_events": [
                    {
                        "id": "funding-1",
                        "company_id": "company-1",
                        "source": "seed_csv",
                        "title": "Example AI raises Seed",
                        "stage": "Seed",
                        "announced_at": "2026-07-01",
                        "url": "https://news.example.ai/seed",
                        "summary": "Raised seed funding for inference infrastructure.",
                    }
                ],
                "scraped_pages": [
                    {
                        "id": "page-1",
                        "company_id": "company-1",
                        "url": "https://example.ai",
                        "page_type": "homepage",
                        "source": "seed",
                        "fetched_at": "2026-07-05T00:00:00Z",
                        "http_status": 200,
                        "content_hash": "hash-1",
                        "title": "Example AI",
                        "raw_html": "<html></html>",
                        "clean_text": "Inference infrastructure for enterprise AI teams.",
                        "extraction_method": "none",
                        "error": None,
                    }
                ],
                "jobs": [
                    {
                        "id": "job-1",
                        "company_id": "company-1",
                        "title": "ML Infrastructure Engineer",
                        "url": "https://example.ai/jobs/ml-infra",
                        "is_active": True,
                        "last_seen_at": "2026-07-05T00:00:00Z",
                        "extraction_method": "visible_link",
                        "matched_role_fields": ["title", "clean_description"],
                        "raw_description": None,
                        "clean_description": "Build model serving and GPU systems.",
                        "source_page_url": "https://example.ai/careers",
                    }
                ],
                "company_analysis": [],
            }
            save_catalog(catalog_path, catalog)

            snapshot = build_company_analysis_snapshot(catalog_path, "company-1")
            first_hash = hash_company_analysis_snapshot(snapshot)
            self.assertEqual(snapshot["company"]["name"], "Example AI")
            self.assertEqual(len(snapshot["funding_events"]), 1)
            self.assertEqual(len(snapshot["scraped_pages"]), 1)
            self.assertEqual(len(snapshot["jobs"]), 1)

            catalog["jobs"][0]["clean_description"] = "Build model serving, GPU systems, and EKS tooling."
            save_catalog(catalog_path, catalog)

            changed_snapshot = build_company_analysis_snapshot(catalog_path, "company-1")
            second_hash = hash_company_analysis_snapshot(changed_snapshot)
            self.assertNotEqual(first_hash, second_hash)

    def test_generate_company_analysis_is_append_only_across_prompt_versions(self) -> None:
        from company_hunt.analysis import generate_company_analysis

        class StubResponsesClient:
            def __init__(self) -> None:
                self.calls: list[dict[str, object]] = []

            def create(self, **kwargs: object) -> object:
                self.calls.append(kwargs)
                return type(
                    "Response",
                    (),
                    {
                        "output_text": """
                        {
                          "summary": "AI infra startup.",
                          "category": "AI Infrastructure",
                          "subcategory": "Inference Platform",
                          "ai_infra_relevance": "High",
                          "role_fit_summary": "Strong backend and platform fit.",
                          "why_relevant": ["Operates inference systems."],
                          "why_not_relevant": ["Small team risk."],
                          "best_role_angle": "Platform reliability for model serving.",
                          "outreach_angle": "Reference recent hiring momentum.",
                          "confidence": "medium",
                          "evidence_references": [
                            {
                              "record_type": "job",
                              "record_id": "job-1",
                              "url": "https://example.ai/jobs/ml-infra",
                              "note": "Relevant job posting."
                            }
                          ]
                        }
                        """
                    },
                )()

        class StubClient:
            def __init__(self) -> None:
                self.responses = StubResponsesClient()

        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {
                "companies": [company],
                "funding_events": [],
                "scraped_pages": [
                    {
                        "id": "page-1",
                        "company_id": "company-1",
                        "url": "https://example.ai",
                        "page_type": "homepage",
                        "source": "seed",
                        "fetched_at": "2026-07-05T00:00:00Z",
                        "http_status": 200,
                        "content_hash": "hash-1",
                        "title": "Example AI",
                        "raw_html": "<html></html>",
                        "clean_text": "Inference infrastructure for enterprise AI teams.",
                        "extraction_method": "none",
                        "error": None,
                    }
                ],
                "jobs": [
                    {
                        "id": "job-1",
                        "company_id": "company-1",
                        "title": "ML Infrastructure Engineer",
                        "url": "https://example.ai/jobs/ml-infra",
                        "is_active": True,
                        "last_seen_at": "2026-07-05T00:00:00Z",
                        "extraction_method": "visible_link",
                        "matched_role_fields": ["title"],
                        "raw_description": None,
                        "clean_description": "Build model serving and GPU systems.",
                        "source_page_url": "https://example.ai/careers",
                    }
                ],
                "company_analysis": [],
            }
            save_catalog(catalog_path, catalog)
            client = StubClient()

            first = generate_company_analysis(
                catalog_path=catalog_path,
                company_id="company-1",
                model_name="gpt-5.5",
                prompt_version="analysis_v1",
                now="2026-07-05T00:00:00Z",
                client=client,
            )
            second = generate_company_analysis(
                catalog_path=catalog_path,
                company_id="company-1",
                model_name="gpt-5.5",
                prompt_version="analysis_v1",
                now="2026-07-05T00:05:00Z",
                client=client,
            )
            third = generate_company_analysis(
                catalog_path=catalog_path,
                company_id="company-1",
                model_name="gpt-5.5",
                prompt_version="analysis_v2",
                now="2026-07-05T00:10:00Z",
                client=client,
            )

            self.assertEqual(first["id"], second["id"])
            self.assertNotEqual(first["id"], third["id"])
            self.assertEqual(len(client.responses.calls), 2)

    def test_get_company_detail_returns_latest_company_analysis(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {
                "companies": [company],
                "funding_events": [
                    {
                        "id": "funding-1",
                        "company_id": "company-1",
                        "source": "seed_csv",
                        "title": "Example AI raises Seed",
                        "stage": "Seed",
                        "announced_at": "2026-07-01",
                        "url": "https://news.example.ai/seed",
                        "summary": "Raised seed funding for inference infrastructure.",
                    }
                ],
                "scraped_pages": [],
                "jobs": [],
                "company_analysis": [
                    {
                        "id": "analysis-1",
                        "company_id": "company-1",
                        "generated_at": "2026-07-05T00:00:00Z",
                        "model_name": "gpt-5.5",
                        "prompt_version": "analysis_v1",
                        "input_snapshot_hash": "hash-1",
                        "summary": "Older summary.",
                        "category": "AI Infrastructure",
                        "subcategory": "Inference Platform",
                        "ai_infra_relevance": "medium",
                        "role_fit_summary": "Earlier fit.",
                        "why_relevant": ["Old signal"],
                        "why_not_relevant": ["Old risk"],
                        "best_role_angle": "Old angle",
                        "outreach_angle": "Old outreach",
                        "confidence": "low",
                        "evidence_references": [],
                    },
                    {
                        "id": "analysis-2",
                        "company_id": "company-1",
                        "generated_at": "2026-07-06T00:00:00Z",
                        "model_name": "gpt-5.5",
                        "prompt_version": "analysis_v2",
                        "input_snapshot_hash": "hash-2",
                        "summary": "Latest summary.",
                        "category": "AI Infrastructure",
                        "subcategory": "Model Serving",
                        "ai_infra_relevance": "high",
                        "role_fit_summary": "Strong infra fit.",
                        "why_relevant": ["Inference platform focus"],
                        "why_not_relevant": ["Small team"],
                        "best_role_angle": "Own serving reliability",
                        "outreach_angle": "Tie outreach to fresh seed funding",
                        "confidence": "medium",
                        "evidence_references": [
                            {
                                "record_type": "funding_event",
                                "record_id": "funding-1",
                                "url": "https://news.example.ai/seed",
                                "note": "Recent seed announcement.",
                            }
                        ],
                    },
                ],
            }
            save_catalog(catalog_path, catalog)

            detail = get_company_detail(catalog_path, "company-1")

            self.assertEqual(detail["funding_events"][0]["id"], "funding-1")
            self.assertIsNotNone(detail["latest_analysis"])
            assert detail["latest_analysis"] is not None
            self.assertEqual(detail["latest_analysis"]["id"], "analysis-2")
            self.assertEqual(detail["latest_analysis"]["summary"], "Latest summary.")
            self.assertEqual(detail["latest_analysis"]["best_role_angle"], "Own serving reliability")
            self.assertEqual(detail["latest_analysis"]["evidence_references"][0]["record_id"], "funding-1")

    def test_get_company_detail_exposes_empty_analysis_fields(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": None,
            }
            catalog: CatalogRecord = {
                "companies": [company],
                "funding_events": [],
                "scraped_pages": [],
                "jobs": [],
                "company_analysis": [],
            }
            save_catalog(catalog_path, catalog)

            detail = get_company_detail(catalog_path, "company-1")

            self.assertEqual(detail["funding_events"], [])
            self.assertIsNone(detail["latest_analysis"])


if __name__ == "__main__":
    unittest.main()
