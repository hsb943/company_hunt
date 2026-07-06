from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from company_hunt.detail import get_company_detail
from company_hunt.models import CatalogRecord
from company_hunt.scoring import build_top_companies_dashboard_rows
from company_hunt.storage import load_catalog, save_catalog


class ReviewWorkflowTests(unittest.TestCase):
    def test_build_top_companies_dashboard_rows_can_include_handled_companies(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog: CatalogRecord = {
                "companies": [
                    {
                        "id": "company-1",
                        "name": "Open Prospect",
                        "website_url": "https://open.example",
                        "careers_url": None,
                    },
                    {
                        "id": "company-2",
                        "name": "Handled Prospect",
                        "website_url": "https://handled.example",
                        "careers_url": None,
                    },
                ],
                "scraped_pages": [],
                "jobs": [],
                "funding_events": [],
                "contacts": [],
                "company_scores": [
                    {
                        "id": "score-1",
                        "company_id": "company-1",
                        "scoring_version": "issue-6-v1",
                        "computed_at": "2026-07-06T00:00:00Z",
                        "priority_score": 99,
                        "breakdown": {
                            "role_fit": 35,
                            "hiring_signal": 25,
                            "funding_timing": 15,
                            "technical_stack": 10,
                            "stage_fit": 10,
                            "outreachability": 4,
                        },
                        "best_role": "ML Platform Engineer",
                        "hiring_signal_summary": "exact target role",
                        "matched_keywords": ["kubernetes", "vllm"],
                        "funding_stage": "Series A",
                        "funding_date": "2026-07-01",
                    },
                    {
                        "id": "score-2",
                        "company_id": "company-2",
                        "scoring_version": "issue-6-v1",
                        "computed_at": "2026-07-06T00:00:00Z",
                        "priority_score": 98,
                        "breakdown": {
                            "role_fit": 24,
                            "hiring_signal": 18,
                            "funding_timing": 15,
                            "technical_stack": 10,
                            "stage_fit": 9,
                            "outreachability": 3,
                        },
                        "best_role": "Platform Engineer",
                        "hiring_signal_summary": "adjacent infra role",
                        "matched_keywords": ["inference", "vllm"],
                        "funding_stage": "Seed",
                        "funding_date": "2026-07-01",
                    },
                ],
                "reviews": [
                    {"company_id": "company-2", "status": "applied"},
                ],
                "company_analysis": [],
            }
            save_catalog(catalog_path, catalog)

            rows = build_top_companies_dashboard_rows(
                catalog_path=catalog_path,
                limit=25,
                include_handled=True,
            )

            self.assertEqual(
                [row["company_id"] for row in rows],
                ["company-1", "company-2"],
            )

    def test_upsert_company_review_persists_full_review_fields(self) -> None:
        from company_hunt.review import upsert_company_review

        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog: CatalogRecord = {
                "companies": [
                    {
                        "id": "company-1",
                        "name": "Signal Forge",
                        "website_url": "https://signalforge.example",
                        "careers_url": None,
                    }
                ],
                "scraped_pages": [],
                "jobs": [],
                "funding_events": [],
                "contacts": [],
                "company_scores": [],
                "reviews": [],
                "company_analysis": [],
            }
            save_catalog(catalog_path, catalog)

            review = upsert_company_review(
                catalog_path=catalog_path,
                company_id="company-1",
                status="shortlisted",
                interest_level="high",
                notes="Strong infra fit and relevant hiring signal.",
                next_action="Send a tailored intro email.",
                next_action_date="2026-07-08",
            )

            self.assertEqual(review["company_id"], "company-1")
            self.assertEqual(review["status"], "shortlisted")
            self.assertEqual(review.get("interest_level"), "high")
            self.assertEqual(review.get("notes"), "Strong infra fit and relevant hiring signal.")
            self.assertEqual(review.get("next_action"), "Send a tailored intro email.")
            self.assertEqual(review.get("next_action_date"), "2026-07-08")

            stored_catalog = load_catalog(catalog_path)
            stored_reviews = stored_catalog.get("reviews", [])
            self.assertEqual(len(stored_reviews), 1)
            self.assertEqual(stored_reviews[0].get("interest_level"), "high")

            detail = get_company_detail(catalog_path, "company-1")
            self.assertIsNotNone(detail["review"])
            assert detail["review"] is not None
            self.assertEqual(detail["review"].get("notes"), "Strong infra fit and relevant hiring signal.")

    def test_build_top_companies_dashboard_rows_excludes_handled_companies_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog: CatalogRecord = {
                "companies": [
                    {
                        "id": "company-1",
                        "name": "Fresh Prospect",
                        "website_url": "https://fresh.example",
                        "careers_url": None,
                    },
                    {
                        "id": "company-2",
                        "name": "Ignored Prospect",
                        "website_url": "https://ignored.example",
                        "careers_url": None,
                    },
                    {
                        "id": "company-3",
                        "name": "Applied Prospect",
                        "website_url": "https://applied.example",
                        "careers_url": None,
                    },
                    {
                        "id": "company-4",
                        "name": "Contacted Prospect",
                        "website_url": "https://contacted.example",
                        "careers_url": None,
                    },
                    {
                        "id": "company-5",
                        "name": "Follow Up Prospect",
                        "website_url": "https://followup.example",
                        "careers_url": None,
                    },
                    {
                        "id": "company-6",
                        "name": "Shortlisted Prospect",
                        "website_url": "https://shortlisted.example",
                        "careers_url": None,
                    },
                    {
                        "id": "company-7",
                        "name": "Rejected Prospect",
                        "website_url": "https://rejected.example",
                        "careers_url": None,
                    },
                ],
                "scraped_pages": [],
                "jobs": [],
                "funding_events": [],
                "contacts": [],
                "company_scores": [
                    {
                        "id": f"score-{index}",
                        "company_id": f"company-{index}",
                        "scoring_version": "issue-6-v1",
                        "computed_at": "2026-07-06T00:00:00Z",
                        "priority_score": 100 - index,
                        "breakdown": {
                            "role_fit": 35,
                            "hiring_signal": 25,
                            "funding_timing": 15,
                            "technical_stack": 10,
                            "stage_fit": 10,
                            "outreachability": 5,
                        },
                        "best_role": "ML Platform Engineer",
                        "hiring_signal_summary": "exact target role",
                        "matched_keywords": ["kubernetes", "vllm"],
                        "funding_stage": "Series A",
                        "funding_date": "2026-07-01",
                    }
                    for index in range(1, 8)
                ],
                "reviews": [
                    {"company_id": "company-2", "status": "ignored"},
                    {"company_id": "company-3", "status": "applied"},
                    {"company_id": "company-4", "status": "contacted"},
                    {
                        "company_id": "company-5",
                        "status": "follow-up",
                        "interest_level": "high",
                        "notes": "Waiting on recruiter reply.",
                        "next_action": "Check back in by email.",
                        "next_action_date": "2026-07-10",
                        "primary_action": "Check back in by email.",
                    },
                    {
                        "company_id": "company-6",
                        "status": "shortlisted",
                        "interest_level": "medium",
                        "notes": "Worth a tailored application.",
                        "next_action": "Draft application notes.",
                        "next_action_date": "2026-07-09",
                        "primary_action": "Draft application notes.",
                    },
                    {"company_id": "company-7", "status": "rejected"},
                ],
                "company_analysis": [],
            }
            save_catalog(catalog_path, catalog)

            rows = build_top_companies_dashboard_rows(catalog_path=catalog_path, limit=25)

            self.assertEqual(
                [row["company_id"] for row in rows],
                ["company-1", "company-5", "company-6"],
            )
            self.assertEqual(rows[1]["review_status"], "follow-up")
            self.assertEqual(rows[1]["interest_level"], "high")
            self.assertEqual(rows[1]["notes"], "Waiting on recruiter reply.")
            self.assertEqual(rows[1]["next_action"], "Check back in by email.")
            self.assertEqual(rows[1]["next_action_date"], "2026-07-10")
            self.assertEqual(rows[2]["review_status"], "shortlisted")

    def test_upsert_company_review_updates_existing_record_across_status_transitions(self) -> None:
        from company_hunt.review import upsert_company_review

        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog: CatalogRecord = {
                "companies": [
                    {
                        "id": "company-1",
                        "name": "Transition Co",
                        "website_url": "https://transition.example",
                        "careers_url": None,
                    }
                ],
                "scraped_pages": [],
                "jobs": [],
                "funding_events": [],
                "contacts": [],
                "company_scores": [],
                "reviews": [],
                "company_analysis": [],
            }
            save_catalog(catalog_path, catalog)

            transitions = [
                ("shortlisted", "high", "Worth pursuing.", "Tailor resume.", "2026-07-07"),
                ("applied", "high", "Application sent.", "Track recruiter response.", "2026-07-08"),
                ("contacted", "medium", "Reached out directly.", "Follow up on intro.", "2026-07-09"),
                ("follow-up", "medium", "Waiting on reply.", "Send a follow-up.", "2026-07-10"),
                ("ignored", "low", "Too weak a fit.", None, None),
                ("rejected", "low", "Closed role.", None, None),
            ]

            for status, interest_level, notes, next_action, next_action_date in transitions:
                review = upsert_company_review(
                    catalog_path=catalog_path,
                    company_id="company-1",
                    status=status,
                    interest_level=interest_level,
                    notes=notes,
                    next_action=next_action,
                    next_action_date=next_action_date,
                )

                self.assertEqual(review["status"], status)
                self.assertEqual(review.get("interest_level"), interest_level)
                self.assertEqual(review.get("notes"), notes)
                self.assertEqual(review.get("next_action"), next_action)
                self.assertEqual(review.get("next_action_date"), next_action_date)

                stored_catalog = load_catalog(catalog_path)
                stored_reviews = stored_catalog.get("reviews", [])
                self.assertEqual(len(stored_reviews), 1)
                self.assertEqual(stored_reviews[0]["status"], status)
                self.assertEqual(stored_reviews[0].get("notes"), notes)


if __name__ == "__main__":
    unittest.main()
