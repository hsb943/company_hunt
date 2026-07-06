from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from company_hunt.models import CatalogRecord
from company_hunt.scoring import compute_company_scores, build_top_companies_dashboard_rows
from company_hunt.storage import load_catalog, save_catalog


class ScoringTests(unittest.TestCase):
    def test_compute_company_scores_stores_full_breakdown_for_strong_match(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog: CatalogRecord = {
                "companies": [
                    {
                        "id": "company-1",
                        "name": "Inference Labs",
                        "website_url": "https://inference.example",
                        "careers_url": "https://inference.example/careers",
                        "location": "San Francisco, CA",
                    }
                ],
                "scraped_pages": [
                    {
                        "id": "page-1",
                        "company_id": "company-1",
                        "url": "https://inference.example",
                        "page_type": "homepage",
                        "source": "seed",
                        "fetched_at": "2026-07-05T00:00:00Z",
                        "http_status": 200,
                        "content_hash": "abc123",
                        "title": "Inference Labs",
                        "raw_html": "<html></html>",
                        "clean_text": "We build vLLM and Ray Serve infrastructure on Kubernetes with GPUs.",
                        "extraction_method": "none",
                        "error": None,
                    }
                ],
                "jobs": [
                    {
                        "id": "job-1",
                        "company_id": "company-1",
                        "title": "ML Infrastructure Engineer",
                        "url": "https://inference.example/jobs/ml-infra",
                        "is_active": True,
                        "last_seen_at": "2026-07-05T00:00:00Z",
                        "extraction_method": "structured_data",
                        "matched_role_fields": ["title", "clean_description"],
                        "raw_description": "Build vLLM and Ray Serve inference systems on Kubernetes.",
                        "clean_description": "Build vLLM and Ray Serve inference systems on Kubernetes.",
                        "source_page_url": "https://inference.example/careers",
                    }
                ],
                "funding_events": [
                    {
                        "id": "funding-1",
                        "company_id": "company-1",
                        "stage": "Series A",
                        "announced_at": "2026-06-20",
                    }
                ],
                "contacts": [
                    {
                        "id": "contact-1",
                        "company_id": "company-1",
                        "kind": "founder",
                        "name": "Ada Founder",
                        "role_title": "Founder",
                        "contact_type": "person",
                        "source_type": "manual",
                        "source_url": "https://inference.example/team/ada",
                        "profile_urls": ["https://www.linkedin.com/in/ada-founder"],
                        "email": None,
                        "confidence": "high",
                        "notes": None,
                    }
                ],
                "company_scores": [],
                "reviews": [],
            }
            save_catalog(catalog_path, catalog)

            scores = compute_company_scores(
                catalog_path=catalog_path,
                now="2026-07-05T00:00:00Z",
                scoring_version="issue-5-v1",
            )

            self.assertEqual(len(scores), 1)
            self.assertEqual(scores[0]["company_id"], "company-1")
            self.assertEqual(scores[0]["priority_score"], 100)
            self.assertEqual(
                scores[0]["breakdown"],
                {
                    "role_fit": 35,
                    "hiring_signal": 25,
                    "funding_timing": 15,
                    "technical_stack": 10,
                    "stage_fit": 10,
                    "outreachability": 5,
                },
            )
            self.assertEqual(scores[0]["best_role"], "ML Infrastructure Engineer")
            self.assertEqual(
                scores[0]["matched_keywords"],
                ["gpu", "kubernetes", "ray serve", "vllm"],
            )

            stored_catalog = load_catalog(catalog_path)
            stored_scores = stored_catalog.get("company_scores", [])
            self.assertEqual(len(stored_scores), 1)
            self.assertEqual(
                stored_scores[0]["scoring_version"],
                "issue-5-v1",
            )

    def test_build_top_companies_dashboard_rows_uses_latest_scores_and_review_fields(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog: CatalogRecord = {
                "companies": [
                    {
                        "id": "company-1",
                        "name": "Old Score Co",
                        "website_url": "https://old-score.example",
                        "careers_url": None,
                        "location": "Remote",
                        "description": "Platform team for inference workloads.",
                    },
                    {
                        "id": "company-2",
                        "name": "Top Rank AI",
                        "website_url": "https://top-rank.example",
                        "careers_url": "https://top-rank.example/careers",
                        "location": "New York, NY",
                        "description": "We run vLLM inference on EKS.",
                    },
                ],
                "scraped_pages": [],
                "jobs": [],
                "funding_events": [
                    {
                        "id": "funding-1",
                        "company_id": "company-1",
                        "stage": "Seed",
                        "announced_at": "2026-05-01",
                    },
                    {
                        "id": "funding-2",
                        "company_id": "company-2",
                        "stage": "Series A",
                        "announced_at": "2026-06-25",
                    },
                ],
                "contacts": [],
                "company_scores": [
                    {
                        "id": "score-1",
                        "company_id": "company-1",
                        "scoring_version": "issue-5-v0",
                        "computed_at": "2026-07-01T00:00:00Z",
                        "priority_score": 88,
                        "breakdown": {
                            "role_fit": 35,
                            "hiring_signal": 20,
                            "funding_timing": 10,
                            "technical_stack": 10,
                            "stage_fit": 9,
                            "outreachability": 4,
                        },
                        "best_role": "ML Platform Engineer",
                        "hiring_signal_summary": "exact target role",
                        "matched_keywords": ["eks", "inference", "vllm"],
                        "funding_stage": "Seed",
                        "funding_date": "2026-05-01",
                    },
                    {
                        "id": "score-2",
                        "company_id": "company-1",
                        "scoring_version": "issue-5-v1",
                        "computed_at": "2026-07-05T00:00:00Z",
                        "priority_score": 42,
                        "breakdown": {
                            "role_fit": 12,
                            "hiring_signal": 10,
                            "funding_timing": 6,
                            "technical_stack": 6,
                            "stage_fit": 4,
                            "outreachability": 4,
                        },
                        "best_role": "Backend Engineer",
                        "hiring_signal_summary": "general engineering hiring",
                        "matched_keywords": ["kubernetes", "python"],
                        "funding_stage": "Seed",
                        "funding_date": "2026-05-01",
                    },
                    {
                        "id": "score-3",
                        "company_id": "company-2",
                        "scoring_version": "issue-5-v1",
                        "computed_at": "2026-07-05T00:00:00Z",
                        "priority_score": 77,
                        "breakdown": {
                            "role_fit": 24,
                            "hiring_signal": 18,
                            "funding_timing": 15,
                            "technical_stack": 10,
                            "stage_fit": 10,
                            "outreachability": 0,
                        },
                        "best_role": "Platform Engineer",
                        "hiring_signal_summary": "adjacent infra role",
                        "matched_keywords": ["eks", "inference", "vllm"],
                        "funding_stage": "Series A",
                        "funding_date": "2026-06-25",
                    },
                ],
                "reviews": [
                    {
                        "company_id": "company-2",
                        "status": "shortlisted",
                        "primary_action": "Reach out to CTO",
                    }
                ],
            }
            save_catalog(catalog_path, catalog)

            rows = build_top_companies_dashboard_rows(catalog_path=catalog_path, limit=25)

            self.assertEqual([row["company_id"] for row in rows], ["company-2", "company-1"])
            self.assertEqual(rows[0]["rank"], 1)
            self.assertEqual(rows[0]["company_name"], "Top Rank AI")
            self.assertEqual(rows[0]["priority_score"], 77)
            self.assertEqual(rows[0]["funding_stage"], "Series A")
            self.assertEqual(rows[0]["funding_date"], "2026-06-25")
            self.assertEqual(rows[0]["location"], "New York, NY")
            self.assertEqual(rows[0]["hiring_signal_summary"], "adjacent infra role")
            self.assertEqual(rows[0]["best_role"], "Platform Engineer")
            self.assertEqual(rows[0]["matched_keywords"], ["eks", "inference", "vllm"])
            self.assertEqual(rows[0]["review_status"], "shortlisted")
            self.assertEqual(rows[0]["primary_action"], "Reach out to CTO")
            self.assertEqual(rows[1]["priority_score"], 42)
            self.assertEqual(rows[1]["review_status"], "unreviewed")
            self.assertIsNone(rows[1]["primary_action"])

    def test_compute_company_scores_is_append_only_across_versions(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog: CatalogRecord = {
                "companies": [
                    {
                        "id": "company-1",
                        "name": "Versioned AI",
                        "website_url": "https://versioned.example",
                        "careers_url": None,
                    }
                ],
                "scraped_pages": [],
                "jobs": [],
                "funding_events": [],
                "contacts": [],
                "company_scores": [],
                "reviews": [],
            }
            save_catalog(catalog_path, catalog)

            compute_company_scores(
                catalog_path=catalog_path,
                now="2026-07-05T00:00:00Z",
                scoring_version="issue-5-v1",
            )
            compute_company_scores(
                catalog_path=catalog_path,
                now="2026-07-06T00:00:00Z",
                scoring_version="issue-5-v2",
            )

            stored_catalog = load_catalog(catalog_path)
            stored_scores = stored_catalog.get("company_scores", [])
            self.assertEqual(len(stored_scores), 2)
            self.assertEqual(
                [score["scoring_version"] for score in stored_scores],
                ["issue-5-v1", "issue-5-v2"],
            )
            self.assertEqual(
                [score["computed_at"] for score in stored_scores],
                ["2026-07-05T00:00:00Z", "2026-07-06T00:00:00Z"],
            )

    def test_compute_company_scores_applies_bucket_rules(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog: CatalogRecord = {
                "companies": [
                    {
                        "id": "company-1",
                        "name": "Exact Preseed",
                        "website_url": "https://exact.example",
                        "careers_url": None,
                    },
                    {
                        "id": "company-2",
                        "name": "Adjacent Unknown",
                        "website_url": "https://adjacent.example",
                        "careers_url": None,
                    },
                    {
                        "id": "company-3",
                        "name": "General Series B",
                        "website_url": "https://general.example",
                        "careers_url": None,
                    },
                    {
                        "id": "company-4",
                        "name": "Growth Series C",
                        "website_url": "https://growth.example",
                        "careers_url": None,
                        "description": "Remote-first team hiring sales and marketing leaders globally.",
                    },
                    {
                        "id": "company-5",
                        "name": "Weak Public",
                        "website_url": "https://weak.example",
                        "careers_url": None,
                    },
                ],
                "scraped_pages": [
                    {
                        "id": "page-1",
                        "company_id": "company-4",
                        "url": "https://growth.example",
                        "page_type": "homepage",
                        "source": "seed",
                        "fetched_at": "2026-07-05T00:00:00Z",
                        "http_status": 200,
                        "content_hash": "page-1",
                        "title": "Growth Series C",
                        "raw_html": "<html></html>",
                        "clean_text": "Remote-first team with distributed hiring and global roles.",
                        "extraction_method": "none",
                        "error": None,
                    }
                ],
                "jobs": [
                    {
                        "id": "job-1",
                        "company_id": "company-1",
                        "title": "AI Platform Engineer",
                        "url": "https://exact.example/jobs/ai-platform",
                        "is_active": True,
                        "last_seen_at": "2026-07-05T00:00:00Z",
                        "extraction_method": "structured_data",
                        "matched_role_fields": ["title"],
                        "raw_description": "Build vLLM, Ray Serve, Kubernetes, and EKS systems.",
                        "clean_description": "Build vLLM, Ray Serve, Kubernetes, and EKS systems.",
                        "source_page_url": "https://exact.example/careers",
                    },
                    {
                        "id": "job-2",
                        "company_id": "company-2",
                        "title": "Platform Engineer",
                        "url": "https://adjacent.example/jobs/platform",
                        "is_active": True,
                        "last_seen_at": "2026-07-05T00:00:00Z",
                        "extraction_method": "structured_data",
                        "matched_role_fields": ["title"],
                        "raw_description": "Own GPU inference services on Kubernetes for our ML platform.",
                        "clean_description": "Own GPU inference services on Kubernetes for our ML platform.",
                        "source_page_url": "https://adjacent.example/careers",
                    },
                    {
                        "id": "job-3",
                        "company_id": "company-3",
                        "title": "Software Engineer",
                        "url": "https://general.example/jobs/software",
                        "is_active": True,
                        "last_seen_at": "2026-07-05T00:00:00Z",
                        "extraction_method": "structured_data",
                        "matched_role_fields": ["title"],
                        "raw_description": "Work across backend Python services.",
                        "clean_description": "Work across backend Python services.",
                        "source_page_url": "https://general.example/careers",
                    },
                ],
                "funding_events": [
                    {
                        "id": "funding-1",
                        "company_id": "company-1",
                        "stage": "Pre-seed",
                        "announced_at": "2026-06-20",
                    },
                    {
                        "id": "funding-2",
                        "company_id": "company-2",
                        "stage": "Unknown",
                        "announced_at": "2026-05-25",
                    },
                    {
                        "id": "funding-3",
                        "company_id": "company-3",
                        "stage": "Series B",
                        "announced_at": "2026-04-15",
                    },
                    {
                        "id": "funding-4",
                        "company_id": "company-4",
                        "stage": "Series C",
                        "announced_at": "2026-02-15",
                    },
                    {
                        "id": "funding-5",
                        "company_id": "company-5",
                        "stage": "Public",
                        "announced_at": "2025-12-01",
                    },
                ],
                "contacts": [],
                "company_scores": [],
                "reviews": [],
            }
            save_catalog(catalog_path, catalog)

            scores = compute_company_scores(
                catalog_path=catalog_path,
                now="2026-07-05T00:00:00Z",
                scoring_version="issue-5-v1",
            )
            scores_by_company = {score["company_id"]: score for score in scores}

            self.assertEqual(
                scores_by_company["company-1"]["breakdown"],
                {
                    "role_fit": 35,
                    "hiring_signal": 25,
                    "funding_timing": 15,
                    "technical_stack": 10,
                    "stage_fit": 7,
                    "outreachability": 0,
                },
            )
            self.assertEqual(
                scores_by_company["company-2"]["breakdown"],
                {
                    "role_fit": 24,
                    "hiring_signal": 18,
                    "funding_timing": 10,
                    "technical_stack": 6,
                    "stage_fit": 6,
                    "outreachability": 0,
                },
            )
            self.assertEqual(
                scores_by_company["company-3"]["breakdown"],
                {
                    "role_fit": 12,
                    "hiring_signal": 10,
                    "funding_timing": 6,
                    "technical_stack": 1,
                    "stage_fit": 8,
                    "outreachability": 0,
                },
            )
            self.assertEqual(
                scores_by_company["company-4"]["breakdown"],
                {
                    "role_fit": 0,
                    "hiring_signal": 3,
                    "funding_timing": 3,
                    "technical_stack": 0,
                    "stage_fit": 6,
                    "outreachability": 0,
                },
            )
            self.assertEqual(
                scores_by_company["company-5"]["breakdown"],
                {
                    "role_fit": 0,
                    "hiring_signal": 0,
                    "funding_timing": 0,
                    "technical_stack": 0,
                    "stage_fit": 0,
                    "outreachability": 0,
                },
            )


if __name__ == "__main__":
    unittest.main()
