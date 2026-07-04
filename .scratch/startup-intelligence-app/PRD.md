Status: ready-for-agent
Title: Startup Intelligence App MVP

## Problem Statement

The user is searching for startup opportunities that match a specific AI infrastructure and platform engineering profile. The target roles include AI Platform Engineer, MLOps Engineer, ML Infrastructure Engineer, Inference Engineer, LLM Engineer, and Backend/Platform Engineer for AI infrastructure companies.

The current discovery workflow is too manual and noisy. Recently funded companies appear across YC, funding news, company websites, careers pages, Crunchbase, Dealroom, GitHub, LinkedIn, and other sources. Many companies mention AI, but only a smaller subset are likely to need the user's specific skills in Python, FastAPI, Kubernetes, AWS/EKS, Terraform, Docker, vLLM, LLM inference, QLoRA/PEFT/TRL, RAG, LangGraph, Ray Serve, Prometheus/Grafana/DCGM, and MLOps.

The user needs a daily ranked list of 25 high-priority companies, ordered from highest to lowest priority, with enough evidence to decide which companies to review, shortlist, contact, apply to, or ignore. The system should favor immediate role fit and hiring evidence over hype, brand name, or generic AI positioning.

## Solution

Build a personal startup intelligence MVP that ingests recently funded or manually seeded companies, stores canonical company records in Postgres/Supabase, enriches them with scraped evidence from company-owned and easy-to-parse sources, uses LLM analysis for classification and role-fit explanation, uses pgvector for supporting semantic similarity, computes auditable priority scores, and presents a daily Top 25 review workflow in Streamlit.

The MVP starts with a hybrid Phase 0 approach: build the real data model and pipeline shape, but use CSV/manual seed import as the first ingestion path. This validates the product brain before spending time on broad automated funding-source scraping. Phase 1 adds reliable source ingestion such as YC/company directory ingestion and simple funding RSS/article ingestion.

The core daily output is a ranked list of 25 companies. Each row should show rank, company name, priority score, category, funding stage, funding or announcement date, location, hiring signal summary, best matching role, top matched keywords, review status, and a primary action. A detail page should show the score breakdown, evidence, jobs, funding history, contacts, company analysis, outreach recommendations, and review notes.

## User Stories

1. As a job seeker targeting AI infrastructure roles, I want a ranked daily list of 25 companies, so that I can focus on the most promising companies first.
2. As a job seeker, I want companies ranked by immediate role fit rather than hype, so that I do not waste time on companies that merely mention AI.
3. As a job seeker, I want the system to prioritize AI infra, MLOps, inference, ML platform, developer tooling, data infrastructure, and serious applied AI companies, so that the list matches my skills.
4. As a job seeker, I want companies with active AI platform, MLOps, ML infrastructure, inference, LLM, backend, or platform roles to rank highly, so that I can find companies likely to hire me.
5. As a job seeker, I want adjacent engineering roles with strong infra or AI keywords to count as useful hiring signals, so that I do not miss companies that name roles differently.
6. As a job seeker, I want recently funded companies from the last 90 days to be prioritized, so that I can contact companies when hiring momentum is likely.
7. As a job seeker, I want funding announcements from the last 30 days to receive the strongest recency boost, so that fresh opportunities rise to the top.
8. As a job seeker, I want Seed, Series A, and Series B companies prioritized, so that the app targets companies with both urgency and realistic hiring needs.
9. As a job seeker, I want Pre-seed companies upgraded only when they show strong AI infra or hiring evidence, so that very early companies do not crowd out stronger prospects.
10. As a job seeker, I want Series C+ companies included only when they show exact role match or strong remote/global hiring signals, so that mature companies do not dominate the founder-outreach strategy.
11. As a job seeker, I want unknown-stage companies retained when other evidence is strong, so that missing stage data does not incorrectly eliminate good leads.
12. As a job seeker, I want public or acquired companies deprioritized, so that the system stays focused on recently funded startup outreach.
13. As a job seeker, I want a clear priority score out of 100, so that I can compare companies quickly.
14. As a job seeker, I want role fit to be the largest score component, so that the app optimizes for companies likely to need my exact skills.
15. As a job seeker, I want hiring signal to be a major score component, so that companies with relevant active jobs rank above vague prospects.
16. As a job seeker, I want funding timing to affect the score, so that newly funded companies are easier to identify.
17. As a job seeker, I want technical stack match to affect the score, so that companies mentioning vLLM, Ray Serve, Kubernetes, GPUs, model serving, RAG, or MLOps stand out.
18. As a job seeker, I want company stage fit to affect the score, so that the app reflects the kind of startup where my profile is most useful.
19. As a job seeker, I want outreachability to break ties, so that companies with a founder, CTO, engineering leader, recruiter, or clear contact path are easier to act on.
20. As a job seeker, I want every score to be auditable, so that I can trust why a company ranked highly.
21. As a job seeker, I want raw scraped evidence stored separately, so that LLM outputs can be traced back to website, careers, job, or funding source text.
22. As a job seeker, I want canonical company records, so that the same company is not duplicated every time it appears in a new source.
23. As a job seeker, I want dedupe by domain first and normalized name second, so that duplicate seed rows or funding mentions collapse into one company record.
24. As a job seeker, I want funding events stored separately from company identity, so that funding history is preserved over time.
25. As a job seeker, I want multiple funding events per company, so that conflicting or repeated funding signals do not overwrite each other.
26. As a job seeker, I want ranking to use the most recent reliable funding event by default, so that the current priority score reflects recent momentum.
27. As a job seeker, I want jobs stored separately from companies, so that many job postings can belong to one company.
28. As a job seeker, I want inactive jobs preserved rather than deleted, so that I can understand stale or changing hiring signals.
29. As a job seeker, I want jobs refreshed regularly with last-seen timestamps, so that stale roles can be detected.
30. As a job seeker, I want matched target role, matched keywords, and relevance notes stored on jobs, so that hiring signal scores are explainable.
31. As a job seeker, I want company website, about, careers, jobs index, job detail, funding article, YC profile, GitHub, and other source pages classified by page type, so that evidence can be organized.
32. As a job seeker, I want content hashes for scraped pages, so that unchanged pages do not need reprocessing.
33. As a job seeker, I want failed fetches stored with status and error message, so that scraper behavior can be debugged.
34. As a job seeker, I want LLM analysis stored separately from raw evidence, so that analysis can be versioned and compared over time.
35. As a job seeker, I want company analysis to include summary, category, subcategory, AI infra relevance, role fit summary, why relevant, why not relevant, best role angle, outreach angle, confidence, and evidence references, so that I can make faster decisions.
36. As a job seeker, I want company analysis versioned by model, prompt version, input snapshot, and evidence changes, so that I can compare analysis quality over time.
37. As a job seeker, I want numeric scores stored separately from LLM analysis, so that deterministic scoring can evolve independently.
38. As a job seeker, I want scoring versioned, so that score changes caused by new weights or rules are traceable.
39. As a job seeker, I want pgvector embeddings for company descriptions, scraped clean text, job descriptions, and my target profile, so that semantic similarity can support role-fit scoring.
40. As a job seeker, I want pgvector to support ranking rather than replace explicit scoring, so that transparent business rules remain primary.
41. As a job seeker, I want the LLM to act as an analyst rather than an autopilot, so that I retain control over outreach decisions.
42. As a job seeker, I want the LLM to suggest outreach angles but not send messages automatically, so that I can review and personalize before contacting anyone.
43. As a job seeker, I want contacts stored separately, so that founders, CTOs, engineering leaders, hiring managers, recruiters, and general contacts can attach to companies.
44. As a job seeker, I want only public, official, or manually added contact data stored, so that the workflow remains ethical.
45. As a job seeker, I want LinkedIn data limited to manual or officially accessible links, so that the MVP avoids brittle or questionable scraping.
46. As a job seeker, I want Crunchbase and Dealroom used only with API, export, or legal access, so that the system avoids unauthorized scraping.
47. As a job seeker, I want GitHub used only for public technical signals, so that public repositories can support stack relevance without overreaching.
48. As a job seeker, I want the Phase 0 seed CSV to require only company name and website URL, so that I can quickly validate the workflow.
49. As a job seeker, I want optional CSV fields for source, description, funding, investors, location, careers URL, and notes, so that richer seed rows can create better evidence.
50. As a job seeker, I want CSV import to create initial funding events when funding fields are present, so that seeded funding context is not lost.
51. As a job seeker, I want careers URLs from CSV to guide scraping, so that the scraper does not have to discover every careers page.
52. As a job seeker, I want Phase 0 scraping limited to homepage, about, careers/jobs, and job detail pages, so that scraping remains narrow and reliable.
53. As a job seeker, I want the scraper to avoid entire website crawls, blog archives, docs sites, gated pages, LinkedIn pages, Crunchbase pages, Dealroom pages, and blocked pages, so that the MVP stays legal and maintainable.
54. As a job seeker, I want the scraper capped at 10 pages per company with timeouts and polite delays, so that scraping remains controlled.
55. As a job seeker, I want the scraper to respect robots.txt, so that the system behaves ethically.
56. As a job seeker, I want the user agent to identify the tool as a personal research tool, so that requests are transparent.
57. As a job seeker, I want job extraction to prefer structured data first, so that JSON-LD and embedded job JSON are used before weaker methods.
58. As a job seeker, I want common ATS links detected, so that Greenhouse, Lever, Ashby, Workable, Wellfound, and YC Work at a Startup jobs can be found.
59. As a job seeker, I want visible careers page links parsed for job-like URLs, so that simple company career pages still work.
60. As a job seeker, I want LLM job extraction only as a fallback on cleaned careers text, so that the system does not hallucinate jobs.
61. As a job seeker, I want active jobs to require a clear title and URL or clear title on careers page, so that vague hiring copy is not treated as a real posting.
62. As a job seeker, I want vague "we are hiring" language stored as hiring evidence rather than as jobs, so that hiring signal remains honest.
63. As a job seeker, I want Streamlit as the first dashboard, so that the MVP can be built quickly in Python without a custom frontend.
64. As a job seeker, I want the Top 25 row layout compact and scannable, so that I can decide which companies deserve deeper review.
65. As a job seeker, I want a detail page ordered by decision, explanation, role angle, hiring evidence, funding context, analysis, contacts, raw evidence, and notes, so that the most useful information appears first.
66. As a job seeker, I want review statuses like unreviewed, shortlisted, applied, contacted, follow-up, rejected, and ignored, so that the app remembers my workflow.
67. As a job seeker, I want ignored, contacted, or applied companies to stop appearing as new, so that daily review does not repeat old decisions.
68. As a job seeker, I want notes, next action, and next action date, so that the app becomes a lightweight outreach CRM.
69. As a job seeker, I want Supabase Postgres as the primary MVP database, so that hosted Postgres and pgvector reduce setup friction.
70. As a developer, I want the schema portable to regular Postgres, so that local Docker Postgres can be used later for development or tests.
71. As a developer, I want normal SQL migrations, so that the database can be managed without locking core logic to Supabase-specific features.
72. As a developer, I want credentials stored in environment variables, so that secrets are not committed.
73. As a developer, I want a simple Python repository structure, so that ingestion, scraping, enrichment, scoring, and dashboard code remain easy to navigate.
74. As a developer, I want pipeline orchestration modules for seed and daily workflows, so that end-to-end runs can be invoked consistently.
75. As a developer, I want deterministic scoring separated from LLM analysis, so that scoring rules can be tested and tuned independently.
76. As a developer, I want OpenAI behind a small provider wrapper, so that model choices can change without changing the schema.
77. As a developer, I want model names stored on analysis and embedding records, so that outputs are traceable.
78. As a developer, I want prompt versions stored, so that analysis changes are explainable.
79. As a developer, I want the first implementation to add scoring stubs before LLM analysis, so that the dashboard can work early.
80. As a developer, I want the MVP done definition to require a working seed-to-dashboard loop, so that the project does not stop at tables or mocks.

## Implementation Decisions

- Build a personal startup intelligence MVP for daily review of recently funded companies relevant to AI infrastructure and platform engineering roles.
- The core product output is a ranked daily Top 25 company list ordered by a 100-point priority score.
- Priority ranking optimizes for immediate role fit and hiring likelihood, not hype, funding amount, or brand name.
- The official MVP score weights are:
  - role fit: 35 points
  - hiring signal: 25 points
  - funding timing: 15 points
  - technical stack match: 10 points
  - company stage fit: 10 points
  - outreachability: 5 points
- Funding recency uses a 90-day window by default, with strongest boost for 0-30 days, medium boost for 31-60 days, smaller boost for 61-90 days, minimal boost for 91-180 days, and no default boost beyond 180 days.
- Company stage fit prioritizes Series A, Seed, and Series B. Pre-seed, Series C+, Unknown, Public, and Acquired stages can be upgraded only under specific evidence conditions.
- Technical fit favors AI infrastructure, MLOps/ML platform, inference, LLM platform, developer tools, data infrastructure, and applied AI products with serious infra needs.
- Generic B2B SaaS with AI features, vertical AI apps, consumer apps, marketplaces, fintech, HR tech, no-code tools, edtech, crypto, and ecommerce are lower fit unless there is explicit ML infra/platform hiring evidence.
- Hiring signal uses exact target roles, adjacent infra/AI engineering roles, general engineering hiring, growth-only hiring language, and weak/no evidence buckets.
- Technical stack matching gives higher weight to rare and specific terms such as vLLM, Ray Serve, EKS, QLoRA, PEFT, TRL, and DCGM than generic terms like Python.
- Outreachability is a small tie-breaker based on public or manually added contact paths for founders, CTOs, engineering leaders, hiring managers, recruiters, or general company contacts.
- Use Phase 0 hybrid ingestion: build the real data model and pipeline shape, but start with CSV/manual seed import.
- Phase 0 imports 25-100 companies from CSV or manually curated URLs, dedupes them, scrapes company websites and careers pages, stores scraped pages and jobs, runs company analysis, computes scores, and shows the Top 25 in Streamlit.
- Phase 1 adds YC/company directory ingestion and simple funding RSS/article ingestion.
- Use reliable, legal, easy-to-parse sources first. Primary sources are YC-style company data, company websites, company careers/jobs pages, and simple funding-news RSS/article pages.
- Use Crunchbase and Dealroom only if API, export, or legal access is available.
- Use GitHub only for public technical signals.
- Use LinkedIn only as manual links or officially accessible data; do not perform aggressive LinkedIn scraping.
- The MVP success threshold is daily ingestion of 25-100 raw companies, enrichment of 25-50 companies, and a Top 25 list where at least 10 companies are worth reviewing and at least 3-5 are worth contacting.
- The canonical durable company entity stores stable identity and lifecycle fields only.
- Funding events, scraped pages, jobs, contacts, LLM analysis, scores, and review notes attach to canonical companies through a company identifier.
- Companies dedupe primarily by domain. If domain is missing, fall back to normalized name and treat confidence as lower.
- Funding events are separate from companies and are the source of truth for funding history.
- A company can have many funding events. Ranking uses the most recent reliable funding event by default.
- If funding date is missing, use announcement date.
- If funding sources conflict, keep all events instead of overwriting.
- Jobs are separate from companies because one company can have many postings and postings change over time.
- Jobs are not deleted when stale; they are marked inactive.
- Jobs store raw and clean descriptions, matched target role, matched keywords, relevance notes, extraction method, discovery date, and last-seen timestamp.
- Scraped pages are separate evidence records with page type, URL, source, fetch timestamp, HTTP status, content hash, title, raw HTML, clean text, extraction method, and error message.
- Scraped pages use content hashes to avoid reprocessing unchanged pages.
- Failed fetches are stored for debugging.
- LLM output is stored in a versioned company analysis table named `company_analysis`.
- `company_analysis` is append-only. A new row is created when prompt version, model name, input snapshot hash, or important source evidence changes.
- Numeric scores are stored separately in versioned company score records.
- Score records reference the analysis row used where applicable.
- pgvector stores embeddings for company descriptions, scraped clean text, job descriptions, and the target profile.
- pgvector supports role-fit scoring but does not replace the explicit scoring model.
- The LLM is used for summary, category, subcategory, AI infra relevance, role fit explanation, why relevant, why not relevant, best role angle, outreach angle, confidence, and evidence references.
- The LLM does not send outreach automatically, perform deep founder research, conduct autonomous browsing, or discover contacts through hallucination-prone inference.
- Contacts are lightweight and store public, official, or manually added information.
- Company reviews are included from day one to track unreviewed, shortlisted, applied, contacted, follow-up, rejected, and ignored states.
- Streamlit is the first dashboard. Do not introduce FastAPI until another client needs an API.
- Supabase Postgres is the primary MVP database with pgvector enabled, while keeping the schema portable to regular Postgres.
- The codebase starts as Python CLI scripts plus Streamlit, with no custom frontend and no FastAPI service.
- The repo structure includes configuration, database helpers, migrations, seed data, ingestion, scraping, enrichment, embeddings, deterministic scoring, pipeline orchestration, dashboard, and utilities.
- Add a pipeline module for end-to-end workflows such as seed and daily runs.
- Keep deterministic scoring in a dedicated scoring module, separate from AI analysis.
- The first build order is: scaffold, environment example, requirements, README, migration, seed CSV, CSV import with dedupe, basic scraping, scoring stubs, Streamlit Top 25 dashboard, OpenAI analysis and embeddings, then improved job extraction and detail page.
- The MVP is complete only when the Phase 0 loop works end to end, not when schema or mocks exist.

## Testing Decisions

- The highest-value test seam is the end-to-end Phase 0 tracer bullet: Seed CSV to canonical company data to scraped evidence/jobs to analysis/scoring to Top 25 review dashboard.
- Tests should verify external behavior rather than implementation details.
- The primary acceptance test should prove that a seed set becomes a ranked, auditable Top 25 list with review actions.
- The ideal number of high-level seams is one: the daily review workflow.
- Lower-level tests may support the workflow, but should not replace the end-to-end proof.
- CSV import tests should verify that required fields create canonical companies, optional funding fields create funding events, careers URLs become scrape hints, and duplicates are deduped by domain first.
- Dedupe tests should verify normalized name fallback only when domain is missing.
- Scraping tests should verify the scraper fetches only allowed page types, respects page caps, records failed fetches, stores content hashes, and skips unchanged pages.
- Job extraction tests should verify extraction order and behavior for JSON-LD JobPosting, embedded job JSON, common ATS links, visible job-like links, and LLM fallback boundaries.
- Job extraction tests should verify vague hiring copy is not stored as an active job.
- Scoring tests should verify the 100-point score components and bucket rules for role fit, hiring signal, funding timing, technical stack, company stage, and outreachability.
- Stage scoring tests should cover Series A, Seed, Series B, Pre-seed upgrades, Series C+ upgrades, Unknown upgrades, and Public/Acquired deprioritization.
- Hiring signal tests should cover exact target roles, adjacent roles with strong keywords, general engineering hiring, growth-only signals, and weak/no evidence.
- Technical stack tests should verify rare keywords carry more weight than generic keywords.
- Analysis tests should verify versioning behavior for prompt version, model name, input snapshot hash, and evidence changes.
- Score tests should verify score versioning and linkage to the analysis row used.
- Embedding tests should verify text hash dedupe and that pgvector records are created for target profile, companies, scraped pages, and jobs.
- Dashboard tests should verify the Top 25 row fields, ordering by latest score, exclusion or demotion of ignored/rejected companies, detail page sections, and review status updates.
- No prior application tests exist in the repo yet because the application code has not been created. The first implementation should establish these seams as part of the MVP scaffold.

## Out of Scope

- Automated outreach or sending messages.
- Fully automated personalized email generation beyond suggested outreach angles.
- Deep founder background research.
- Multi-step agent browsing.
- Aggressive LinkedIn scraping.
- Scraping Crunchbase or Dealroom pages without API, export, or legal access.
- Trying to cover every funding-news source in Phase 0.
- Browser automation against sites that fight automation.
- Full website crawling, blog archive crawling, docs crawling, gated-page scraping, or login-required scraping.
- A custom React frontend.
- A FastAPI service or public API layer.
- Multi-user admin features.
- Local model hosting.
- Optimizing for massive company volume before validating ranking quality.
- Treating vague "we are hiring" copy as active job postings.
- Letting LLM output silently mutate canonical company identity fields.

## Further Notes

- The local issue tracker convention stores PRDs as markdown files under `.scratch/<feature-slug>/PRD.md`.
- This PRD is published with `Status: ready-for-agent`.
- The current repo has no application implementation yet. It currently contains Git metadata, local skill definitions, and local issue-tracker/triage skill documentation.
- The agreed product direction came from a grilling session and should be treated as the MVP baseline. Later implementation can tune scoring weights and source coverage once the seed-to-dashboard loop is working.
- The most important product discipline is avoiding a data swamp. Source coverage should expand only after the scoring workflow produces trustworthy daily decisions.
