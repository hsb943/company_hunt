from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from company_hunt.detail import get_company_detail
from company_hunt.models import CatalogRecord, CompanyRecord, FetchResponse
from company_hunt.scraper import scrape_company_evidence
from company_hunt.storage import load_catalog, save_catalog


class ScraperTests(unittest.TestCase):
    def test_scrape_company_evidence_extracts_structured_jobs_from_careers_page(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Example AI</title></head>
                      <body><a href="/careers">Careers</a></body>
                    </html>
                    """,
                },
                "https://example.ai/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head>
                        <title>Careers</title>
                        <script type="application/ld+json">
                          {
                            "@context": "https://schema.org",
                            "@type": "JobPosting",
                            "title": "ML Infrastructure Engineer",
                            "description": "Build inference systems",
                            "url": "https://example.ai/jobs/ml-infra"
                          }
                        </script>
                      </head>
                      <body><h1>Careers</h1></body>
                    </html>
                    """,
                },
                "https://example.ai/jobs/ml-infra": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>ML Infrastructure Engineer</title></head>
                      <body>Build inference systems</body>
                    </html>
                    """,
                },
            }

            summary = scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: responses[url],
                now="2026-07-05T00:00:00Z",
            )

            self.assertEqual(len(summary["scraped_page_ids"]), 3)
            self.assertEqual(len(summary["extracted_job_ids"]), 1)

            catalog = load_catalog(catalog_path)
            self.assertEqual(len(catalog["scraped_pages"]), 3)
            self.assertEqual(len(catalog["jobs"]), 1)
            self.assertEqual(
                catalog["jobs"][0]["title"],
                "ML Infrastructure Engineer",
            )
            self.assertEqual(
                catalog["jobs"][0]["url"],
                "https://example.ai/jobs/ml-infra",
            )
            self.assertEqual(
                catalog["jobs"][0]["extraction_method"],
                "structured_data",
            )
            self.assertEqual(
                catalog["jobs"][0]["matched_role_fields"],
                ["title", "clean_description"],
            )
            careers_page = next(page for page in catalog["scraped_pages"] if page["page_type"] == "careers")
            self.assertEqual(careers_page["extraction_method"], "structured_data")

    def test_scrape_company_evidence_extracts_embedded_json_jobs_from_careers_page(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": "<html><head><title>Example AI</title></head><body></body></html>",
                },
                "https://example.ai/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head>
                        <title>Careers</title>
                        <script type="application/json">
                          {
                            "props": {
                              "pageProps": {
                                "jobs": [
                                  {
                                    "title": "Inference Engineer",
                                    "url": "/jobs/inference-engineer",
                                    "description": "Own model serving reliability"
                                  }
                                ]
                              }
                            }
                          }
                        </script>
                      </head>
                      <body>
                        <a href="https://jobs.ashbyhq.com/example/req-123">Fallback ATS Job</a>
                      </body>
                    </html>
                    """,
                },
                "https://example.ai/jobs/inference-engineer": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Inference Engineer</title></head>
                      <body>Own model serving reliability</body>
                    </html>
                    """,
                },
                "https://jobs.ashbyhq.com/example/req-123": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Fallback ATS Job</title></head>
                      <body>Ignore this fallback role.</body>
                    </html>
                    """,
                },
            }

            scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: responses[url],
                now="2026-07-05T00:00:00Z",
            )

            catalog = load_catalog(catalog_path)
            self.assertEqual(len(catalog["jobs"]), 1)
            self.assertEqual(catalog["jobs"][0]["title"], "Inference Engineer")
            self.assertEqual(
                catalog["jobs"][0]["url"],
                "https://example.ai/jobs/inference-engineer",
            )
            self.assertEqual(catalog["jobs"][0]["extraction_method"], "structured_data")
            self.assertEqual(
                catalog["jobs"][0]["clean_description"],
                "Own model serving reliability",
            )

    def test_scrape_company_evidence_extracts_embedded_json_jobs_without_detail_urls(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            fetched_urls: list[str] = []
            responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": "<html><head><title>Example AI</title></head><body></body></html>",
                },
                "https://example.ai/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head>
                        <title>Careers</title>
                        <script type="application/json">
                          {
                            "props": {
                              "pageProps": {
                                "jobs": [
                                  {
                                    "title": "LLM Platform Engineer",
                                    "description": "Build GPU inference systems"
                                  }
                                ]
                              }
                            }
                          }
                        </script>
                      </head>
                      <body>
                        <h1>Careers</h1>
                      </body>
                    </html>
                    """,
                },
            }

            scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: fetched_urls.append(url) or responses[url],
                now="2026-07-05T00:00:00Z",
            )

            catalog = load_catalog(catalog_path)
            self.assertEqual(
                fetched_urls,
                [
                    "https://example.ai",
                    "https://example.ai/careers",
                ],
            )
            self.assertEqual(len(catalog["jobs"]), 1)
            self.assertEqual(catalog["jobs"][0]["title"], "LLM Platform Engineer")
            self.assertIsNone(catalog["jobs"][0]["url"])
            self.assertEqual(catalog["jobs"][0]["extraction_method"], "structured_data")
            self.assertEqual(catalog["jobs"][0]["matched_role_fields"], ["title", "clean_description"])

    def test_scrape_company_evidence_stores_failed_fetches(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": "<html><head><title>Home</title></head><body></body></html>",
                },
                "https://example.ai/careers": {
                    "status": 504,
                    "error": "timeout",
                },
            }

            scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: responses[url],
                now="2026-07-05T00:00:00Z",
            )

            catalog = load_catalog(catalog_path)
            careers_page = next(page for page in catalog["scraped_pages"] if page["url"].endswith("/careers"))
            self.assertEqual(careers_page["http_status"], 504)
            self.assertEqual(careers_page["error"], "timeout")
            self.assertIsNone(careers_page["content_hash"])
            self.assertEqual(catalog["jobs"], [])

    def test_scrape_company_evidence_does_not_extract_jobs_from_gated_careers_pages(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            fetched_urls: list[str] = []
            responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": "<html><head><title>Home</title></head><body></body></html>",
                },
                "https://example.ai/careers": {
                    "status": 403,
                    "error": "forbidden",
                    "html": """
                    <html>
                      <head><title>Careers</title></head>
                      <body>
                        <p>Please sign in to continue.</p>
                        <a href="https://jobs.ashbyhq.com/example/req-123">ML Platform Engineer</a>
                      </body>
                    </html>
                    """,
                },
            }

            summary = scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: fetched_urls.append(url) or responses[url],
                now="2026-07-05T00:00:00Z",
            )

            self.assertEqual(summary["extracted_job_ids"], [])
            self.assertEqual(
                fetched_urls,
                [
                    "https://example.ai",
                    "https://example.ai/careers",
                ],
            )

            catalog = load_catalog(catalog_path)
            self.assertEqual(catalog["jobs"], [])
            careers_page = next(page for page in catalog["scraped_pages"] if page["url"].endswith("/careers"))
            self.assertEqual(careers_page["http_status"], 403)
            self.assertEqual(careers_page["error"], "forbidden")
            self.assertEqual(careers_page["extraction_method"], "none")

    def test_scrape_company_evidence_skips_reprocessing_when_hash_is_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": "<html><head><title>Home</title></head><body></body></html>",
                },
                "https://example.ai/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head>
                        <title>Careers</title>
                        <script type="application/ld+json">
                          {"@type": "JobPosting", "title": "Platform Engineer", "url": "/jobs/platform"}
                        </script>
                      </head>
                      <body></body>
                    </html>
                    """,
                },
                "https://example.ai/jobs/platform": {
                    "status": 200,
                    "html": "<html><head><title>Platform Engineer</title></head><body>Build systems</body></html>",
                },
            }

            first_summary = scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: responses[url],
                now="2026-07-05T00:00:00Z",
            )
            second_summary = scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: responses[url],
                now="2026-07-06T00:00:00Z",
            )

            self.assertEqual(second_summary["extracted_job_ids"], [])
            self.assertIn("https://example.ai/careers", second_summary["skipped_urls"])

            catalog = load_catalog(catalog_path)
            self.assertEqual(len(catalog["jobs"]), 1)
            self.assertEqual(len(catalog["scraped_pages"]), 3)
            self.assertEqual(len(first_summary["extracted_job_ids"]), 1)

    def test_scrape_company_evidence_refreshes_existing_jobs_when_careers_page_hash_is_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": "<html><head><title>Home</title></head><body></body></html>",
                },
                "https://example.ai/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head>
                        <title>Careers</title>
                        <script type="application/ld+json">
                          {"@type": "JobPosting", "title": "Platform Engineer", "url": "/jobs/platform"}
                        </script>
                      </head>
                      <body></body>
                    </html>
                    """,
                },
                "https://example.ai/jobs/platform": {
                    "status": 200,
                    "html": "<html><head><title>Platform Engineer</title></head><body>Build systems</body></html>",
                },
            }

            scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: responses[url],
                now="2026-07-05T00:00:00Z",
            )

            catalog = load_catalog(catalog_path)
            catalog["jobs"][0]["is_active"] = False
            save_catalog(catalog_path, catalog)

            second_summary = scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: responses[url],
                now="2026-07-06T00:00:00Z",
            )

            self.assertEqual(second_summary["extracted_job_ids"], [])
            self.assertIn("https://example.ai/careers", second_summary["skipped_urls"])

            catalog = load_catalog(catalog_path)
            self.assertTrue(catalog["jobs"][0]["is_active"])
            self.assertEqual(catalog["jobs"][0]["last_seen_at"], "2026-07-06T00:00:00Z")

    def test_scrape_company_evidence_marks_missing_jobs_inactive_when_careers_page_changes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            first_responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": "<html><head><title>Home</title></head><body></body></html>",
                },
                "https://example.ai/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Careers</title></head>
                      <body>
                        <a href="/jobs/platform-engineer">Platform Engineer</a>
                        <a href="/jobs/ml-engineer">ML Engineer</a>
                      </body>
                    </html>
                    """,
                },
                "https://example.ai/jobs/platform-engineer": {
                    "status": 200,
                    "html": "<html><head><title>Platform Engineer</title></head><body>Build systems.</body></html>",
                },
                "https://example.ai/jobs/ml-engineer": {
                    "status": 200,
                    "html": "<html><head><title>ML Engineer</title></head><body>Train models.</body></html>",
                },
            }
            second_responses: dict[str, FetchResponse] = {
                "https://example.ai": first_responses["https://example.ai"],
                "https://example.ai/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Careers</title></head>
                      <body>
                        <a href="/jobs/platform-engineer">Platform Engineer</a>
                      </body>
                    </html>
                    """,
                },
                "https://example.ai/jobs/platform-engineer": first_responses["https://example.ai/jobs/platform-engineer"],
            }

            scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: first_responses[url],
                now="2026-07-05T00:00:00Z",
            )
            scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: second_responses[url],
                now="2026-07-06T00:00:00Z",
            )

            catalog = load_catalog(catalog_path)
            jobs_by_title = {job["title"]: job for job in catalog["jobs"]}
            self.assertTrue(jobs_by_title["Platform Engineer"]["is_active"])
            self.assertEqual(jobs_by_title["Platform Engineer"]["last_seen_at"], "2026-07-06T00:00:00Z")
            self.assertFalse(jobs_by_title["ML Engineer"]["is_active"])
            self.assertEqual(jobs_by_title["ML Engineer"]["last_seen_at"], "2026-07-05T00:00:00Z")

    def test_scrape_company_evidence_limits_scope_and_prefers_ats_links(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": None,
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            fetched_urls: list[str] = []
            responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Home</title></head>
                      <body>
                        <a href="/about">About</a>
                        <a href="/careers">Jobs</a>
                        <a href="https://linkedin.com/company/example-ai">LinkedIn</a>
                        <a href="https://crunchbase.com/organization/example-ai">Crunchbase</a>
                        <a href="/blog">Blog</a>
                      </body>
                    </html>
                    """,
                },
                "https://example.ai/about": {
                    "status": 200,
                    "html": "<html><head><title>About</title></head><body>About us</body></html>",
                },
                "https://example.ai/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Careers</title></head>
                      <body>
                        <p>We are hiring across the team.</p>
                        <a href="https://jobs.ashbyhq.com/example/req-123">ML Platform Engineer</a>
                        <a href="/careers/founding-recruiter">Founding Recruiter</a>
                      </body>
                    </html>
                    """,
                },
                "https://jobs.ashbyhq.com/example/req-123": {
                    "status": 200,
                    "html": "<html><head><title>ML Platform Engineer</title></head><body>Operate Kubernetes inference systems.</body></html>",
                },
            }

            scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: fetched_urls.append(url) or responses[url],
                now="2026-07-05T00:00:00Z",
            )

            self.assertEqual(
                fetched_urls,
                [
                    "https://example.ai",
                    "https://example.ai/about",
                    "https://example.ai/careers",
                    "https://jobs.ashbyhq.com/example/req-123",
                ],
            )

            catalog = load_catalog(catalog_path)
            self.assertEqual(
                [page["page_type"] for page in catalog["scraped_pages"]],
                ["homepage", "about", "careers", "job_detail"],
            )
            self.assertEqual(len(catalog["jobs"]), 1)
            self.assertEqual(catalog["jobs"][0]["title"], "ML Platform Engineer")
            self.assertEqual(catalog["jobs"][0]["extraction_method"], "ats_link")

    def test_scrape_company_evidence_uses_visible_job_links_when_no_structured_or_ats_jobs_exist(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": "<html><head><title>Home</title></head><body></body></html>",
                },
                "https://example.ai/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Careers</title></head>
                      <body>
                        <a href="/jobs/backend-platform-engineer">Backend Platform Engineer</a>
                        <p>We are hiring great people.</p>
                      </body>
                    </html>
                    """,
                },
                "https://example.ai/jobs/backend-platform-engineer": {
                    "status": 200,
                    "html": "<html><head><title>Backend Platform Engineer</title></head><body>Build APIs.</body></html>",
                },
            }

            scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: responses[url],
                now="2026-07-05T00:00:00Z",
            )

            catalog = load_catalog(catalog_path)
            self.assertEqual(len(catalog["jobs"]), 1)
            self.assertEqual(
                catalog["jobs"][0]["url"],
                "https://example.ai/jobs/backend-platform-engineer",
            )
            self.assertEqual(catalog["jobs"][0]["extraction_method"], "visible_link")

    def test_scrape_company_evidence_ignores_ats_links_without_a_clear_job_title(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            fetched_urls: list[str] = []
            responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": "<html><head><title>Home</title></head><body></body></html>",
                },
                "https://example.ai/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Careers</title></head>
                      <body>
                        <a href="https://jobs.ashbyhq.com/example/req-123">Apply now</a>
                      </body>
                    </html>
                    """,
                },
            }

            scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: fetched_urls.append(url) or responses[url],
                now="2026-07-05T00:00:00Z",
            )

            detail = get_company_detail(catalog_path, "company-1")
            self.assertEqual(detail["jobs"], [])
            self.assertEqual(
                fetched_urls,
                [
                    "https://example.ai",
                    "https://example.ai/careers",
                ],
            )
            careers_page = next(page for page in detail["scraped_pages"] if page["page_type"] == "careers")
            self.assertEqual(careers_page["extraction_method"], "none")

    def test_scrape_company_evidence_keeps_vague_hiring_copy_as_evidence_only(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": "<html><head><title>Home</title></head><body></body></html>",
                },
                "https://example.ai/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Careers</title></head>
                      <body>
                        <p>We are hiring exceptional people to join our mission.</p>
                      </body>
                    </html>
                    """,
                },
            }

            scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: responses[url],
                now="2026-07-05T00:00:00Z",
            )

            detail = get_company_detail(catalog_path, "company-1")
            self.assertEqual(detail["jobs"], [])
            self.assertEqual(len(detail["scraped_pages"]), 2)
            self.assertIn("We are hiring exceptional people", detail["scraped_pages"][1]["clean_text"] or "")

    def test_scrape_company_evidence_extracts_clear_title_only_jobs_from_careers_page_text(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            fetched_urls: list[str] = []
            responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": "<html><head><title>Home</title></head><body></body></html>",
                },
                "https://example.ai/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Careers</title></head>
                      <body>
                        <h2>Senior Backend Platform Engineer</h2>
                        <p>Build AI infrastructure and operate Python services.</p>
                        <p>Email careers@example.ai to apply.</p>
                      </body>
                    </html>
                    """,
                },
            }

            scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: fetched_urls.append(url) or responses[url],
                now="2026-07-05T00:00:00Z",
            )

            detail = get_company_detail(catalog_path, "company-1")
            self.assertEqual(
                fetched_urls,
                [
                    "https://example.ai",
                    "https://example.ai/careers",
                ],
            )
            self.assertEqual(len(detail["jobs"]), 1)
            self.assertEqual(detail["jobs"][0]["title"], "Senior Backend Platform Engineer")
            self.assertIsNone(detail["jobs"][0]["url"])
            self.assertEqual(detail["jobs"][0]["extraction_method"], "visible_text")
            self.assertEqual(detail["jobs"][0]["matched_role_fields"], ["title", "clean_description"])
            careers_page = next(page for page in detail["scraped_pages"] if page["page_type"] == "careers")
            self.assertEqual(careers_page["extraction_method"], "visible_text")

    def test_scrape_company_evidence_extracts_clear_title_only_jobs_from_common_container_text(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            catalog_path = Path(temp_dir) / "catalog.json"
            company: CompanyRecord = {
                "id": "company-1",
                "name": "Example AI",
                "website_url": "https://example.ai",
                "careers_url": "https://example.ai/careers",
            }
            catalog: CatalogRecord = {"companies": [company], "scraped_pages": [], "jobs": []}
            save_catalog(
                catalog_path,
                catalog,
            )

            responses: dict[str, FetchResponse] = {
                "https://example.ai": {
                    "status": 200,
                    "html": "<html><head><title>Home</title></head><body></body></html>",
                },
                "https://example.ai/careers": {
                    "status": 200,
                    "html": """
                    <html>
                      <head><title>Careers</title></head>
                      <body>
                        <section>
                          <div>Senior ML Infrastructure Engineer</div>
                          <div>Build GPU inference systems and Python services.</div>
                        </section>
                      </body>
                    </html>
                    """,
                },
            }

            scrape_company_evidence(
                company=company,
                catalog_path=catalog_path,
                fetcher=lambda url: responses[url],
                now="2026-07-05T00:00:00Z",
            )

            detail = get_company_detail(catalog_path, "company-1")
            self.assertEqual(len(detail["jobs"]), 1)
            self.assertEqual(detail["jobs"][0]["title"], "Senior ML Infrastructure Engineer")
            self.assertIsNone(detail["jobs"][0]["url"])
            self.assertEqual(detail["jobs"][0]["extraction_method"], "visible_text")
            self.assertEqual(detail["jobs"][0]["matched_role_fields"], ["title", "clean_description"])


if __name__ == "__main__":
    unittest.main()
