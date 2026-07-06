from __future__ import annotations

from collections import deque
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin, urlparse
from uuid import uuid4

from company_hunt.models import (
    CatalogRecord,
    CompanyRecord,
    ExtractionMethod,
    FetchResponse,
    JobCandidate,
    JobRecord,
    PageType,
    ScrapeSummary,
    ScrapedPageRecord,
)
from company_hunt.storage import load_catalog, save_catalog


class _LinkAndTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self.text_blocks: list[tuple[str, str]] = []
        self._current_href: str | None = None
        self._current_link_text: list[str] = []
        self.title: str | None = None
        self._in_title = False
        self._title_chunks: list[str] = []
        self.script_blocks: list[tuple[str, str]] = []
        self._script_type: str | None = None
        self._script_chunks: list[str] = []
        self.text_chunks: list[str] = []
        self._current_text_block_tag: str | None = None
        self._current_text_block_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "a":
            self._current_href = attr_map.get("href")
            self._current_link_text = []
        elif tag == "title":
            self._in_title = True
            self._title_chunks = []
        elif tag == "script":
            self._script_type = attr_map.get("type")
            self._script_chunks = []
        elif tag in _VISIBLE_TEXT_JOB_TAGS and self._current_text_block_tag is None:
            self._current_text_block_tag = tag
            self._current_text_block_chunks = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "a":
            if self._current_href:
                self.links.append((self._current_href, _normalize_whitespace("".join(self._current_link_text))))
            self._current_href = None
            self._current_link_text = []
        elif tag == "title":
            self._in_title = False
            self.title = _normalize_whitespace("".join(self._title_chunks)) or None
        elif tag == "script":
            if self._script_type:
                self.script_blocks.append((self._script_type, "".join(self._script_chunks)))
            self._script_type = None
            self._script_chunks = []
        elif tag == self._current_text_block_tag:
            text = _normalize_whitespace("".join(self._current_text_block_chunks))
            if text:
                self.text_blocks.append((tag, text))
            self._current_text_block_tag = None
            self._current_text_block_chunks = []

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_chunks.append(data)
        elif self._script_type is not None:
            self._script_chunks.append(data)
        else:
            cleaned = _normalize_whitespace(data)
            if cleaned:
                self.text_chunks.append(cleaned)
            if self._current_href is not None:
                self._current_link_text.append(data)
            if self._current_text_block_tag is not None:
                self._current_text_block_chunks.append(data)


FORBIDDEN_DOMAINS = ("linkedin.com", "crunchbase.com", "dealroom.co")
ATS_DOMAINS = (
    "boards.greenhouse.io",
    "jobs.lever.co",
    "jobs.ashbyhq.com",
    "apply.workable.com",
    "wellfound.com",
    "www.ycombinator.com",
)
GENERIC_JOB_TITLES = {
    "apply",
    "apply now",
    "job",
    "jobs",
    "opening",
    "openings",
    "position",
    "positions",
    "role",
    "roles",
    "view job",
    "view role",
}
NON_DESCRIPTIVE_TITLE_TOKENS = {
    "apply",
    "details",
    "job",
    "jobs",
    "now",
    "opening",
    "openings",
    "position",
    "positions",
    "req",
    "role",
    "roles",
    "view",
}
PAGE_FETCH_LIMIT = 10
TARGET_ROLE_KEYWORDS = (
    "ai platform",
    "backend",
    "inference",
    "llm",
    "ml infrastructure",
    "ml platform",
    "mlops",
    "platform engineer",
)
VISIBLE_TEXT_ROLE_TOKENS = (
    "analyst",
    "architect",
    "developer",
    "designer",
    "engineer",
    "manager",
    "recruiter",
    "researcher",
    "scientist",
    "specialist",
)
VISIBLE_TEXT_NON_TITLE_PHRASES = (
    "we are hiring",
    "join our",
    "join us",
    "come build",
    "our mission",
    "email ",
    "apply ",
)
_VISIBLE_TEXT_JOB_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6", "li", "div")
EMBEDDED_JOB_PATH_TOKENS = ("job", "opening", "role", "position", "career")
EMBEDDED_JOB_URL_TOKENS = ("/job", "/jobs", "/career", "/careers", "/role", "/roles", "/position")
VISIBLE_JOB_HINT_TOKENS = ("/job", "/career", "engineer", "developer", "scientist", "manager", "recruiter")
CAREERS_LINK_TOKENS = ("careers", "jobs", "open roles", "openings")

PagePlanItem = tuple[PageType, str, str]


def scrape_company_evidence(
    company: CompanyRecord,
    catalog_path: Path,
    fetcher: Callable[[str], FetchResponse],
    now: str,
) -> ScrapeSummary:
    catalog = load_catalog(catalog_path)
    scraped_page_ids: list[str] = []
    extracted_job_ids: list[str] = []
    skipped_urls: list[str] = []

    page_plan = deque([_page_plan_item("homepage", company["website_url"], "seed")])
    if company["careers_url"] is not None:
        page_plan.append(_page_plan_item("careers", company["careers_url"], "seed"))

    seen_urls: set[str] = set()
    processed_pages = 0
    while page_plan and processed_pages < PAGE_FETCH_LIMIT:
        page_type, url, source = page_plan.popleft()
        if url in seen_urls or _is_forbidden_url(url):
            continue
        seen_urls.add(url)
        processed_pages += 1
        response = fetcher(url)
        page_record, page_changed = _upsert_scraped_page(
            catalog=catalog,
            company_id=company["id"],
            url=url,
            page_type=page_type,
            source=source,
            response=response,
            fetched_at=now,
        )
        scraped_page_ids.append(page_record["id"])
        html = response.get("html")
        parser = _parse_html(html)
        if not _is_successful_response(response):
            continue

        if not page_changed:
            if page_type == "careers":
                _refresh_jobs_for_source(
                    catalog=catalog,
                    company_id=company["id"],
                    source_page_url=url,
                    now=now,
                )
            skipped_urls.append(url)
            continue

        if page_type == "homepage":
            about_url = _discover_homepage_page(url, parser, "about")
            careers_url = company["careers_url"] or _discover_homepage_page(url, parser, "careers")
            if about_url is not None:
                page_plan.append(_page_plan_item("about", about_url, "homepage_link"))
            if careers_url is not None:
                page_plan.append(_page_plan_item("careers", careers_url, "homepage_link"))
            continue

        if page_type == "careers":
            candidates = _extract_job_candidates(url, html, parser)
            if candidates:
                page_record["extraction_method"] = candidates[0]["extraction_method"]
            _mark_jobs_inactive_for_source(
                catalog=catalog,
                company_id=company["id"],
                source_page_url=url,
            )
            for candidate in candidates:
                job_record = _upsert_job(
                    catalog=catalog,
                    company_id=company["id"],
                    candidate=candidate,
                    now=now,
                    source_page_url=url,
                )
                extracted_job_ids.append(job_record["id"])
                if candidate["url"] is not None and not _is_forbidden_url(candidate["url"]):
                    page_plan.append(_page_plan_item("job_detail", candidate["url"], candidate["extraction_method"]))
            continue

        if page_type == "job_detail":
            _attach_job_detail(
                catalog=catalog,
                company_id=company["id"],
                job_url=url,
                parser=parser,
                html=html,
                now=now,
            )

    save_catalog(catalog_path, catalog)
    return {
        "scraped_page_ids": scraped_page_ids,
        "extracted_job_ids": extracted_job_ids,
        "skipped_urls": skipped_urls,
    }


def _upsert_scraped_page(
    catalog: CatalogRecord,
    company_id: str,
    url: str,
    page_type: PageType,
    source: str,
    response: FetchResponse,
    fetched_at: str,
) -> tuple[ScrapedPageRecord, bool]:
    html = response.get("html")
    parser = _parse_html(html)
    content_hash = _hash_content(html)
    existing_page = _find_page(catalog, company_id, url)

    if existing_page is not None and existing_page["content_hash"] == content_hash:
        existing_page["fetched_at"] = fetched_at
        existing_page["http_status"] = response.get("status")
        existing_page["error"] = response.get("error")
        return existing_page, False

    page_data = _scraped_page_data(
        company_id=company_id,
        url=url,
        page_type=page_type,
        source=source,
        response=response,
        html=html,
        fetched_at=fetched_at,
        parser=parser,
        content_hash=content_hash,
    )

    if existing_page is None:
        catalog["scraped_pages"].append(page_data)
        return page_data, True

    _update_scraped_page(existing_page, page_data)
    return existing_page, True


def _scraped_page_data(
    company_id: str,
    url: str,
    page_type: PageType,
    source: str,
    response: FetchResponse,
    html: str | None,
    fetched_at: str,
    parser: _LinkAndTextParser,
    content_hash: str | None,
) -> ScrapedPageRecord:
    return {
        "id": str(uuid4()),
        "company_id": company_id,
        "url": url,
        "page_type": page_type,
        "source": source,
        "fetched_at": fetched_at,
        "http_status": response.get("status"),
        "content_hash": content_hash,
        "title": parser.title,
        "raw_html": html,
        "clean_text": _clean_text(parser),
        "extraction_method": "none",
        "error": response.get("error"),
    }


def _update_scraped_page(page_record: ScrapedPageRecord, page_data: ScrapedPageRecord) -> None:
    page_record["page_type"] = page_data["page_type"]
    page_record["source"] = page_data["source"]
    page_record["fetched_at"] = page_data["fetched_at"]
    page_record["http_status"] = page_data["http_status"]
    page_record["content_hash"] = page_data["content_hash"]
    page_record["title"] = page_data["title"]
    page_record["raw_html"] = page_data["raw_html"]
    page_record["clean_text"] = page_data["clean_text"]
    page_record["extraction_method"] = page_data["extraction_method"]
    page_record["error"] = page_data["error"]


def _find_page(catalog: CatalogRecord, company_id: str, url: str) -> ScrapedPageRecord | None:
    for page in catalog["scraped_pages"]:
        if page["company_id"] == company_id and page["url"] == url:
            return page
    return None


def _extract_structured_jobs(page_url: str, html: str) -> list[JobCandidate]:
    jobs: list[JobCandidate] = []
    for script_type, script_body in _parse_html(html).script_blocks:
        if script_type == "application/ld+json":
            for payload in _load_json_documents(script_body):
                jobs.extend(_job_candidates_from_payload(page_url, payload))
            continue
        if script_type != "application/json":
            continue
        for payload in _load_json_documents(script_body):
            jobs.extend(_embedded_job_candidates_from_payload(page_url, payload, ()))
    return jobs


def _extract_job_candidates(
    page_url: str,
    html: str | None,
    parser: _LinkAndTextParser,
) -> list[JobCandidate]:
    structured_jobs = _extract_structured_jobs(page_url, html or "")
    if structured_jobs:
        return structured_jobs

    ats_jobs = _extract_ats_jobs(page_url, parser)
    if ats_jobs:
        return ats_jobs

    visible_jobs = _extract_visible_jobs(page_url, parser)
    if visible_jobs:
        return visible_jobs

    return _extract_visible_text_jobs(html, parser)


def _job_candidates_from_payload(page_url: str, payload: object) -> list[JobCandidate]:
    if isinstance(payload, list):
        jobs: list[JobCandidate] = []
        for item in payload:
            jobs.extend(_job_candidates_from_payload(page_url, item))
        return jobs

    if isinstance(payload, dict):
        payload_dict = payload
        node_type = payload_dict.get("@type")
        if node_type == "JobPosting":
            title = payload_dict.get("title")
            description = payload_dict.get("description")
            if isinstance(title, str) and title.strip():
                return [
                    _job_candidate(
                        title=title.strip(),
                        url=_absolute_url(page_url, payload_dict.get("url")),
                        extraction_method="structured_data",
                        description=description if isinstance(description, str) else None,
                    )
                ]
        graph = payload_dict.get("@graph")
        if graph is not None:
            return _job_candidates_from_payload(page_url, graph)

    return []


def _embedded_job_candidates_from_payload(
    page_url: str,
    payload: object,
    path: tuple[str, ...],
) -> list[JobCandidate]:
    if isinstance(payload, list):
        jobs: list[JobCandidate] = []
        for item in payload:
            jobs.extend(_embedded_job_candidates_from_payload(page_url, item, path))
        return jobs

    if not isinstance(payload, dict):
        return []

    payload_dict = payload
    candidate = _embedded_job_candidate_from_dict(page_url, payload_dict, path)
    if candidate is not None:
        return [candidate]

    jobs: list[JobCandidate] = []
    for key, value in payload_dict.items():
        jobs.extend(_embedded_job_candidates_from_payload(page_url, value, path + (key.lower(),)))
    return jobs


def _embedded_job_candidate_from_dict(
    page_url: str,
    payload_dict: dict[str, object],
    path: tuple[str, ...],
) -> JobCandidate | None:
    title = payload_dict.get("title")
    if not isinstance(title, str) or not title.strip():
        alternate_title = payload_dict.get("name")
        if not isinstance(alternate_title, str) or not alternate_title.strip():
            return None
        title = alternate_title

    raw_url = (
        payload_dict.get("url")
        or payload_dict.get("absolute_url")
        or payload_dict.get("absoluteUrl")
        or payload_dict.get("jobUrl")
        or payload_dict.get("path")
    )
    url = _absolute_url(page_url, raw_url)

    path_haystack = " ".join(path)
    if not _is_job_shaped_embedded_payload(path_haystack, url):
        return None

    description = payload_dict.get("description")
    return _job_candidate(
        title=title.strip(),
        url=url,
        extraction_method="structured_data",
        description=description if isinstance(description, str) else None,
    )


def _is_job_shaped_embedded_payload(path_haystack: str, url: str | None) -> bool:
    path_matches = any(token in path_haystack for token in EMBEDDED_JOB_PATH_TOKENS)
    if path_matches:
        return True
    if url is None:
        return False
    url_haystack = url.lower()
    return any(token in url_haystack for token in EMBEDDED_JOB_URL_TOKENS)


def _upsert_job(
    catalog: CatalogRecord,
    company_id: str,
    candidate: JobCandidate,
    now: str,
    source_page_url: str,
) -> JobRecord:
    matched_role_fields = _matched_role_fields(
        title=candidate["title"],
        clean_description=candidate.get("clean_description"),
        raw_description=candidate.get("raw_description"),
    )
    existing_job = _find_matching_job(catalog, company_id, candidate["title"], candidate["url"])
    if existing_job is not None:
        existing_job["last_seen_at"] = now
        existing_job["is_active"] = True
        existing_job["extraction_method"] = candidate["extraction_method"]
        existing_job["raw_description"] = candidate.get("raw_description")
        existing_job["clean_description"] = candidate.get("clean_description")
        existing_job["matched_role_fields"] = matched_role_fields
        return existing_job

    job_record: JobRecord = {
        "id": str(uuid4()),
        "company_id": company_id,
        "title": candidate["title"],
        "url": candidate["url"],
        "is_active": True,
        "last_seen_at": now,
        "extraction_method": candidate["extraction_method"],
        "matched_role_fields": matched_role_fields,
        "raw_description": candidate.get("raw_description"),
        "clean_description": candidate.get("clean_description"),
        "source_page_url": source_page_url,
    }
    catalog["jobs"].append(job_record)
    return job_record


def _find_matching_job(
    catalog: CatalogRecord,
    company_id: str,
    title: str,
    url: str | None,
) -> JobRecord | None:
    for job in catalog["jobs"]:
        if job["company_id"] == company_id and job["title"] == title and job["url"] == url:
            return job
    return None


def _mark_jobs_inactive_for_source(
    catalog: CatalogRecord,
    company_id: str,
    source_page_url: str,
) -> None:
    for job in _jobs_for_source(catalog, company_id, source_page_url):
        job["is_active"] = False


def _refresh_jobs_for_source(
    catalog: CatalogRecord,
    company_id: str,
    source_page_url: str,
    now: str,
) -> None:
    for job in _jobs_for_source(catalog, company_id, source_page_url):
        job["is_active"] = True
        job["last_seen_at"] = now


def _attach_job_detail(
    catalog: CatalogRecord,
    company_id: str,
    job_url: str,
    parser: _LinkAndTextParser,
    html: str | None,
    now: str,
) -> None:
    clean_text = _clean_text(parser)
    job = _find_job_by_url(catalog, company_id, job_url)
    if job is None:
        return

    if parser.title and not job["title"]:
        job["title"] = parser.title
    job["raw_description"] = html
    job["clean_description"] = clean_text
    job["matched_role_fields"] = _matched_role_fields(
        title=job["title"],
        clean_description=job["clean_description"],
        raw_description=job["raw_description"],
    )
    job["last_seen_at"] = now


def _parse_html(html: str | None) -> _LinkAndTextParser:
    parser = _LinkAndTextParser()
    if html:
        parser.feed(html)
    return parser


def _load_json_documents(script_body: str) -> list[object]:
    try:
        return [json.loads(script_body)]
    except json.JSONDecodeError:
        return []


def _hash_content(html: str | None) -> str | None:
    if html is None:
        return None
    return hashlib.sha256(html.encode("utf-8")).hexdigest()


def _job_candidate(
    title: str,
    url: str | None,
    extraction_method: ExtractionMethod,
    description: str | None = None,
) -> JobCandidate:
    return {
        "title": title,
        "url": url,
        "extraction_method": extraction_method,
        "raw_description": description,
        "clean_description": _normalize_whitespace(description) if description is not None else None,
    }


def _is_successful_response(response: FetchResponse) -> bool:
    status = response.get("status")
    return status is not None and 200 <= status < 300


def _clean_text(parser: _LinkAndTextParser) -> str | None:
    text = _normalize_whitespace(" ".join(parser.text_chunks))
    return text or None


def _absolute_url(base_url: str, maybe_url: object) -> str | None:
    if not isinstance(maybe_url, str) or not maybe_url.strip():
        return None
    return urljoin(base_url, maybe_url)


def _normalize_whitespace(value: str | None) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def _discover_homepage_page(base_url: str, parser: _LinkAndTextParser, kind: str) -> str | None:
    for href, text in parser.links:
        absolute_url = _absolute_url(base_url, href)
        if absolute_url is None or _is_forbidden_url(absolute_url):
            continue
        haystack = f"{href} {text}".lower()
        if kind == "about" and "about" in haystack:
            return absolute_url
        if kind == "careers" and any(token in haystack for token in CAREERS_LINK_TOKENS):
            return absolute_url
    return None


def _extract_ats_jobs(page_url: str, parser: _LinkAndTextParser) -> list[JobCandidate]:
    jobs: list[JobCandidate] = []
    for href, text in parser.links:
        absolute_url = _absolute_url(page_url, href)
        if absolute_url is None or not _is_ats_url(absolute_url):
            continue
        title = text or _title_from_url(absolute_url)
        if not _is_clear_job_title(title):
            continue
        jobs.append(_job_candidate(title=title, url=absolute_url, extraction_method="ats_link"))
    return jobs


def _extract_visible_jobs(page_url: str, parser: _LinkAndTextParser) -> list[JobCandidate]:
    jobs: list[JobCandidate] = []
    base_hostname = urlparse(page_url).hostname
    for href, text in parser.links:
        absolute_url = _absolute_url(page_url, href)
        if absolute_url is None or _is_forbidden_url(absolute_url):
            continue
        absolute_hostname = urlparse(absolute_url).hostname
        if absolute_hostname != base_hostname:
            continue
        lowered = f"{href} {text}".lower()
        if not any(token in lowered for token in VISIBLE_JOB_HINT_TOKENS):
            continue
        title = text or _title_from_url(absolute_url)
        if not title:
            continue
        jobs.append(_job_candidate(title=title, url=absolute_url, extraction_method="visible_link"))
    return jobs


def _extract_visible_text_jobs(html: str | None, parser: _LinkAndTextParser) -> list[JobCandidate]:
    clean_text = _clean_text(parser)
    seen_titles: set[str] = set()
    jobs: list[JobCandidate] = []
    for _, text in parser.text_blocks:
        if not _looks_like_visible_text_job_title(text):
            continue
        normalized_title = _normalize_whitespace(text)
        title_key = normalized_title.lower()
        if title_key in seen_titles:
            continue
        seen_titles.add(title_key)
        jobs.append(
            {
                **_job_candidate(
                    title=normalized_title,
                    url=None,
                    extraction_method="visible_text",
                    description=html,
                ),
                "clean_description": clean_text,
            }
        )
    return jobs


def _is_forbidden_url(url: str) -> bool:
    return _matches_domain(url, FORBIDDEN_DOMAINS)


def _is_ats_url(url: str) -> bool:
    return _matches_domain(url, ATS_DOMAINS)


def _title_from_url(url: str) -> str:
    path = urlparse(url).path.rsplit("/", maxsplit=1)[-1]
    title = path.replace("-", " ").replace("_", " ").strip()
    return title.title()


def _is_clear_job_title(title: str) -> bool:
    normalized = _normalize_whitespace(title).lower()
    if not normalized or normalized in GENERIC_JOB_TITLES:
        return False

    tokens = re.findall(r"[a-z0-9]+", normalized)
    if not tokens:
        return False

    descriptive_tokens = [
        token
        for token in tokens
        if token not in NON_DESCRIPTIVE_TITLE_TOKENS and re.search(r"[a-z]", token) is not None
    ]
    return any(len(token) >= 3 for token in descriptive_tokens)


def _looks_like_visible_text_job_title(text: str) -> bool:
    if not _is_clear_job_title(text):
        return False
    normalized = _normalize_whitespace(text)
    if len(normalized) > 120:
        return False
    haystack = normalized.lower()
    if len(re.findall(r"[a-z0-9]+", haystack)) > 8:
        return False
    if any(phrase in haystack for phrase in VISIBLE_TEXT_NON_TITLE_PHRASES):
        return False
    if re.search(r"[.!?@]", normalized) is not None:
        return False
    return any(token in haystack for token in VISIBLE_TEXT_ROLE_TOKENS)


def _matched_role_fields(
    title: str,
    clean_description: str | None,
    raw_description: str | None,
) -> list[str]:
    matched_fields: list[str] = []
    if _contains_target_role_keyword(title):
        matched_fields.append("title")
    if clean_description is not None and _contains_target_role_keyword(clean_description):
        matched_fields.append("clean_description")
    elif raw_description is not None and _contains_target_role_keyword(raw_description):
        matched_fields.append("raw_description")
    return matched_fields


def _contains_target_role_keyword(value: str) -> bool:
    haystack = value.lower()
    return any(keyword in haystack for keyword in TARGET_ROLE_KEYWORDS)


def _page_plan_item(page_type: PageType, url: str, source: str) -> PagePlanItem:
    return (page_type, url, source)


def _jobs_for_source(
    catalog: CatalogRecord,
    company_id: str,
    source_page_url: str,
) -> list[JobRecord]:
    return [
        job
        for job in catalog["jobs"]
        if job["company_id"] == company_id and job["source_page_url"] == source_page_url
    ]


def _find_job_by_url(catalog: CatalogRecord, company_id: str, job_url: str) -> JobRecord | None:
    for job in catalog["jobs"]:
        if job["company_id"] == company_id and job["url"] == job_url:
            return job
    return None


def _matches_domain(url: str, domains: tuple[str, ...]) -> bool:
    hostname = urlparse(url).hostname
    if hostname is None:
        return False
    return any(hostname == domain or hostname.endswith(f".{domain}") for domain in domains)
