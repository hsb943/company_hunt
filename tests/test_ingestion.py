from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from company_hunt.models import CatalogRecord, CompanyRecord, FetchResponse
from company_hunt.scoring import build_top_companies_dashboard_rows, compute_company_scores
from company_hunt.scraper import scrape_company_evidence
from company_hunt.storage import load_catalog, save_catalog


class IngestionTests(unittest.TestCase):
    def test_ingest_yc_companies_updates_canonical_company_and_flows_into_ranking(self) -> None:
        from company_hunt.ingestion import ingest_yc_companies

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
                "funding_events": [],
                "contacts": [],
                "company_scores": [],
                "reviews": [],
            }
            save_catalog(catalog_path, catalog)

            upserted_companies = ingest_yc_companies(
                catalog_path=catalog_path,
                entries=[
                    {
                        "company_name": "Inference Labs AI",
                        "website_url": "https://www.inference.example",
                        "company_profile_url": "https://www.ycombinator.com/companies/inference-labs",
                        "description": "Build vLLM and Ray Serve infrastructure for GPU inference.",
                        "location": "San Francisco, CA",
                    }
                ],
                now="2026-07-06T00:00:00Z",
            )

            self.assertEqual(len(upserted_companies), 1)
            self.assertEqual(upserted_companies[0]["id"], "company-1")

            stored_catalog = load_catalog(catalog_path)
            self.assertEqual(len(stored_catalog["companies"]), 1)
            self.assertEqual(stored_catalog["companies"][0]["name"], "Inference Labs AI")
            self.assertEqual(
                stored_catalog["companies"][0].get("description"),
                "Build vLLM and Ray Serve infrastructure for GPU inference.",
            )
            self.assertEqual(stored_catalog["companies"][0].get("location"), "San Francisco, CA")
            self.assertEqual(len(stored_catalog["scraped_pages"]), 1)
            self.assertEqual(
                stored_catalog["scraped_pages"][0]["url"],
                "https://www.ycombinator.com/companies/inference-labs",
            )
            self.assertEqual(stored_catalog["scraped_pages"][0]["page_type"], "yc_profile")

            responses: dict[str, FetchResponse] = {
                "https://inference.example": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Inference Labs AI</title></head>
                      <body><a href="/careers">Careers</a></body>
                    </html>
                    """,
                },
                "https://inference.example/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Careers</title></head>
                      <body>
                        <a href="/jobs/ml-infra">ML Infrastructure Engineer</a>
                      </body>
                    </html>
                    """,
                },
                "https://inference.example/jobs/ml-infra": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>ML Infrastructure Engineer</title></head>
                      <body>Build vLLM and Ray Serve systems on Kubernetes GPUs.</body>
                    </html>
                    """,
                },
            }
            scrape_company_evidence(
                company=stored_catalog["companies"][0],
                catalog_path=catalog_path,
                fetcher=lambda url: responses[url],
                now="2026-07-06T00:00:00Z",
            )
            compute_company_scores(
                catalog_path=catalog_path,
                now="2026-07-06T00:00:00Z",
                scoring_version="issue-10-v1",
            )

            rows = build_top_companies_dashboard_rows(catalog_path=catalog_path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["company_id"], "company-1")
            self.assertEqual(rows[0]["company_name"], "Inference Labs AI")
            self.assertEqual(rows[0]["best_role"], "ML Infrastructure Engineer")
            self.assertIn("vllm", rows[0]["matched_keywords"])
            self.assertIn("ray serve", rows[0]["matched_keywords"])

    def test_ingest_funding_feed_attaches_source_metadata_and_preserves_conflicts(self) -> None:
        from company_hunt.detail import get_company_detail
        from company_hunt.ingestion import ingest_funding_feed

        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog: CatalogRecord = {
                "companies": [],
                "scraped_pages": [],
                "jobs": [],
                "funding_events": [],
                "contacts": [],
                "company_scores": [],
                "reviews": [],
            }
            save_catalog(catalog_path, catalog)

            created_events = ingest_funding_feed(
                catalog_path=catalog_path,
                entries=[
                    {
                        "company_name": "Signal Forge",
                        "website_url": "https://signalforge.example",
                        "article_url": "https://news.example/signal-forge-seed",
                        "source": "funding-rss",
                        "title": "Signal Forge raises seed round",
                        "stage": "Seed",
                        "announced_at": "2026-07-02",
                        "summary": "Signal Forge builds AI infrastructure for observability pipelines.",
                    },
                    {
                        "company_name": "Signal Forge",
                        "website_url": "https://www.signalforge.example",
                        "article_url": "https://news.example/signal-forge-series-a-rumor",
                        "source": "funding-rss",
                        "title": "Signal Forge rumored for Series A",
                        "stage": "Series A",
                        "announced_at": "2026-07-03",
                        "summary": "A separate article reports a later stage.",
                    },
                ],
                now="2026-07-06T00:00:00Z",
            )

            self.assertEqual(len(created_events), 2)

            stored_catalog = load_catalog(catalog_path)
            self.assertEqual(len(stored_catalog["companies"]), 1)
            funding_events = stored_catalog.get("funding_events", [])
            self.assertEqual(len(funding_events), 2)
            self.assertEqual(
                [event.get("stage") for event in funding_events],
                ["Seed", "Series A"],
            )
            self.assertEqual(
                [event.get("url") for event in funding_events],
                [
                    "https://news.example/signal-forge-seed",
                    "https://news.example/signal-forge-series-a-rumor",
                ],
            )
            self.assertEqual(len(stored_catalog["scraped_pages"]), 2)
            self.assertEqual(
                [page["page_type"] for page in stored_catalog["scraped_pages"]],
                ["funding_article", "funding_article"],
            )

            detail = get_company_detail(catalog_path, stored_catalog["companies"][0]["id"])
            self.assertEqual(len(detail["funding_events"]), 2)
            self.assertEqual(detail["funding_events"][0].get("source"), "funding-rss")

    def test_ingest_funding_feed_falls_back_to_normalized_name_when_domain_is_missing(self) -> None:
        from company_hunt.ingestion import ingest_funding_feed

        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            catalog: CatalogRecord = {
                "companies": [
                    {
                        "id": "company-1",
                        "name": "Vector Forge",
                        "website_url": "",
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

            events = ingest_funding_feed(
                catalog_path=catalog_path,
                entries=[
                    {
                        "company_name": "VectorForge",
                        "article_url": "https://news.example/vector-forge-seed",
                        "source": "funding-rss",
                        "title": "Vector Forge raises seed round",
                        "stage": "Seed",
                        "announced_at": "2026-07-02",
                    }
                ],
                now="2026-07-06T00:00:00Z",
            )

            self.assertEqual(len(events), 1)

            stored_catalog = load_catalog(catalog_path)
            self.assertEqual(len(stored_catalog["companies"]), 1)
            self.assertEqual(stored_catalog.get("funding_events", [])[0]["company_id"], "company-1")

    def test_ingest_yc_companies_skips_blocked_domains(self) -> None:
        from company_hunt.ingestion import ingest_yc_companies

        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"

            companies = ingest_yc_companies(
                catalog_path=catalog_path,
                entries=[
                    {
                        "company_name": "Blocked Source Co",
                        "website_url": "https://www.linkedin.com/company/blocked-source-co",
                        "company_profile_url": "https://www.ycombinator.com/companies/blocked-source-co",
                    }
                ],
                now="2026-07-06T00:00:00Z",
            )

            self.assertEqual(companies, [])
            stored_catalog = load_catalog(catalog_path)
            self.assertEqual(stored_catalog["companies"], [])
            self.assertEqual(stored_catalog["scraped_pages"], [])


if __name__ == "__main__":
    unittest.main()
