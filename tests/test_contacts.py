from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from company_hunt.detail import get_company_detail
from company_hunt.models import CatalogRecord
from company_hunt.scoring import build_top_companies_dashboard_rows, compute_company_scores
from company_hunt.storage import load_catalog, save_catalog


class ContactTests(unittest.TestCase):
    def test_get_company_detail_returns_contacts_with_source_links(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog: CatalogRecord = {
                "companies": [
                    {
                        "id": "company-1",
                        "name": "Signal AI",
                        "website_url": "https://signal.example",
                        "careers_url": None,
                    }
                ],
                "funding_events": [],
                "scraped_pages": [],
                "jobs": [],
                "contacts": [
                    {
                        "id": "contact-1",
                        "company_id": "company-1",
                        "kind": "cto",
                        "name": "Taylor Tech",
                        "role_title": "Chief Technology Officer",
                        "contact_type": "person",
                        "source_type": "manual",
                        "source_url": "https://signal.example/team",
                        "profile_urls": ["https://www.linkedin.com/in/taylor-tech"],
                        "email": "taylor@signal.example",
                        "confidence": "high",
                        "notes": "Met at infra meetup.",
                    },
                    {
                        "id": "contact-2",
                        "company_id": "company-1",
                        "kind": "general",
                        "name": "Signal Careers",
                        "role_title": "Careers Contact",
                        "contact_type": "contact_form",
                        "source_type": "official",
                        "source_url": "https://signal.example/contact",
                        "profile_urls": [],
                        "email": None,
                        "confidence": "medium",
                        "notes": None,
                    },
                ],
                "company_analysis": [],
            }
            save_catalog(catalog_path, catalog)

            detail = get_company_detail(catalog_path, "company-1")

            self.assertEqual([contact["id"] for contact in detail["contacts"]], ["contact-1", "contact-2"])
            self.assertEqual(detail["contacts"][0]["source_url"], "https://signal.example/team")
            self.assertEqual(detail["contacts"][0]["profile_urls"], ["https://www.linkedin.com/in/taylor-tech"])
            self.assertEqual(detail["contacts"][0]["email"], "taylor@signal.example")
            self.assertEqual(detail["contacts"][0]["confidence"], "high")
            self.assertEqual(detail["contacts"][0]["notes"], "Met at infra meetup.")
            self.assertEqual(detail["contacts"][1]["source_url"], "https://signal.example/contact")

    def test_load_catalog_filters_contacts_to_allowed_source_types(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog_path.write_text(
                json.dumps(
                    {
                        "companies": [],
                        "scraped_pages": [],
                        "jobs": [],
                        "contacts": [
                            {
                                "id": "contact-1",
                                "company_id": "company-1",
                                "kind": "cto",
                                "name": "Public Contact",
                                "role_title": "Chief Technology Officer",
                                "contact_type": "person",
                                "source_type": "public",
                                "source_url": "https://signal.example/team",
                                "profile_urls": ["https://github.com/public-contact"],
                                "email": None,
                                "confidence": "medium",
                                "notes": None,
                            },
                            {
                                "id": "contact-2",
                                "company_id": "company-1",
                                "kind": "founder",
                                "name": "Private Contact",
                                "role_title": "Founder",
                                "contact_type": "person",
                                "source_type": "private",
                                "source_url": "https://private.example/profile",
                                "profile_urls": [],
                                "email": "private@example.com",
                                "confidence": "low",
                                "notes": "Should not persist.",
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )

            catalog = load_catalog(catalog_path)

            self.assertEqual([contact["id"] for contact in catalog.get("contacts", [])], ["contact-1"])

    def test_compute_company_scores_uses_contacts_as_outreachability_tie_breaker(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog: CatalogRecord = {
                "companies": [
                    {
                        "id": "company-1",
                        "name": "No Contact Co",
                        "website_url": "https://none.example",
                        "careers_url": None,
                        "description": "Inference tooling for AI teams.",
                    },
                    {
                        "id": "company-2",
                        "name": "General Contact Co",
                        "website_url": "https://general.example",
                        "careers_url": None,
                        "description": "Inference tooling for AI teams.",
                    },
                    {
                        "id": "company-3",
                        "name": "CTO Contact Co",
                        "website_url": "https://cto.example",
                        "careers_url": None,
                        "description": "Inference tooling for AI teams.",
                    },
                ],
                "scraped_pages": [],
                "jobs": [],
                "funding_events": [],
                "contacts": [
                    {
                        "id": "contact-1",
                        "company_id": "company-2",
                        "kind": "general",
                        "name": "General Inbox",
                        "role_title": "Company Contact",
                        "contact_type": "contact_form",
                        "source_type": "official",
                        "source_url": "https://general.example/contact",
                        "profile_urls": [],
                        "email": None,
                        "confidence": "high",
                        "notes": None,
                    },
                    {
                        "id": "contact-2",
                        "company_id": "company-3",
                        "kind": "cto",
                        "name": "Morgan Systems",
                        "role_title": "Chief Technology Officer",
                        "contact_type": "person",
                        "source_type": "manual",
                        "source_url": "https://cto.example/team",
                        "profile_urls": ["https://www.linkedin.com/in/morgan-systems"],
                        "email": "morgan@cto.example",
                        "confidence": "high",
                        "notes": "Manual conference lead.",
                    },
                ],
                "company_scores": [],
                "reviews": [],
            }
            save_catalog(catalog_path, catalog)

            scores = compute_company_scores(
                catalog_path=catalog_path,
                now="2026-07-06T00:00:00Z",
                scoring_version="issue-9-v1",
            )
            scores_by_company = {score["company_id"]: score for score in scores}
            rows = build_top_companies_dashboard_rows(catalog_path)

            self.assertEqual(scores_by_company["company-1"]["breakdown"]["outreachability"], 0)
            self.assertEqual(scores_by_company["company-2"]["breakdown"]["outreachability"], 2)
            self.assertEqual(scores_by_company["company-3"]["breakdown"]["outreachability"], 5)
            self.assertEqual([row["company_id"] for row in rows], ["company-3", "company-2", "company-1"])

    def test_compute_company_scores_requires_usable_path_for_person_contact_bonus(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog: CatalogRecord = {
                "companies": [
                    {
                        "id": "company-1",
                        "name": "Team Page Only",
                        "website_url": "https://team-page.example",
                        "careers_url": None,
                    },
                    {
                        "id": "company-2",
                        "name": "Reachable Eng Lead",
                        "website_url": "https://reachable.example",
                        "careers_url": None,
                    },
                ],
                "scraped_pages": [],
                "jobs": [],
                "funding_events": [],
                "contacts": [
                    {
                        "id": "contact-1",
                        "company_id": "company-1",
                        "kind": "cto",
                        "name": "Casey CTO",
                        "role_title": "Chief Technology Officer",
                        "contact_type": "person",
                        "source_type": "official",
                        "source_url": "https://team-page.example/team",
                        "profile_urls": [],
                        "email": None,
                        "confidence": "high",
                        "notes": None,
                    },
                    {
                        "id": "contact-2",
                        "company_id": "company-2",
                        "kind": "engineering_leader",
                        "name": "Robin Platform",
                        "role_title": "Head of Platform Engineering",
                        "contact_type": "person",
                        "source_type": "manual",
                        "source_url": "https://reachable.example/team",
                        "profile_urls": ["https://www.linkedin.com/in/robin-platform"],
                        "email": None,
                        "confidence": "high",
                        "notes": None,
                    },
                ],
                "company_scores": [],
                "reviews": [],
            }
            save_catalog(catalog_path, catalog)

            scores = compute_company_scores(
                catalog_path=catalog_path,
                now="2026-07-06T00:00:00Z",
                scoring_version="issue-9-v1",
            )
            scores_by_company = {score["company_id"]: score for score in scores}

            self.assertEqual(scores_by_company["company-1"]["breakdown"]["outreachability"], 0)
            self.assertEqual(scores_by_company["company-2"]["breakdown"]["outreachability"], 5)


if __name__ == "__main__":
    unittest.main()
