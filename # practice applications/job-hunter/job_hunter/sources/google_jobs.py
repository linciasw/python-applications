"""Google Jobs (the "Jobs" tab in Google Search), read through SerpApi.

Google doesn't offer a public feed for its job search, and it blocks automated
requests to google.com (GitHub's servers get a captcha). SerpApi runs the search
for us and returns the results as JSON.

Setup (once):
  1. Sign up at https://serpapi.com (free plan: 250 searches a month).
  2. Copy your API key from https://serpapi.com/manage-api-key
  3. In GitHub: repo Settings -> Secrets and variables -> Actions -> New repository secret
     Name: SERPAPI_KEY   Value: your key

Budget: every query in sources.yaml costs one search per page per run. With 3 queries
and 1 page each, the daily run uses ~93 searches a month, which leaves room for manual
runs. Test runs from code pushes don't get the key, so they don't use any searches.

    - name: Google Jobs (Trinidad)
      type: google_jobs
      company: (Google Jobs)
      location: filter
      queries: [IT jobs Trinidad, software developer Trinidad]
      search_location: Trinidad and Tobago   # optional, SerpApi location name
      max_pages: 1                           # optional, 10 jobs per page
"""
from __future__ import annotations

import os

from .. import http
from ..models import Job

API = "https://serpapi.com/search.json"


def _url(p: dict) -> str:
    """Prefer a direct apply link (employer site or job board) so the same advert
    found on CaribbeanJobs or the employer's own site is recognised as a duplicate."""
    for opt in p.get("apply_options") or []:
        if opt.get("link"):
            return opt["link"]
    return p.get("share_link") or ""


def parse(data: dict, cfg: dict) -> list[Job]:
    jobs = []
    for p in data.get("jobs_results") or []:
        ext = p.get("detected_extensions") or {}
        location = (p.get("location") or "").strip()
        if ext.get("work_from_home") and "remote" not in location.lower():
            location = f"{location} (Remote)".strip()
        url = _url(p)
        if not (p.get("title") and url):
            continue
        jobs.append(Job(
            title=p["title"].strip(),
            url=url,
            company=(p.get("company_name") or cfg.get("company", "")).strip(),
            source=cfg["name"],
            location=location,
            posted=ext.get("posted_at", ""),  # e.g. "3 days ago"
            description=p.get("description") or "",
        ))
    return jobs


def _search(params: dict, key: str) -> dict:
    """One SerpApi call. Errors are re-raised without the request URL, because the
    URL holds the API key and error text ends up in the public results/sources.md."""
    try:
        r = http.session().get(API, params=params, timeout=http.TIMEOUT)
    except Exception as e:
        raise RuntimeError(f"SerpApi request failed ({type(e).__name__})") from None
    try:
        data = r.json()
    except ValueError:
        data = {}
    if r.status_code >= 400 and not data.get("error"):
        data = {"error": f"HTTP {r.status_code}"}
    if data.get("error"):
        data["error"] = str(data["error"]).replace(key, "***")
    return data


def fetch(cfg: dict) -> list[Job]:
    key = os.environ.get("SERPAPI_KEY", "").strip()
    if not key:
        raise RuntimeError("SERPAPI_KEY not set - add it as a repo secret (test pushes skip this on purpose)")
    jobs: list[Job] = []
    for q in cfg.get("queries", []):
        params = {"engine": "google_jobs", "q": q, "hl": "en", "gl": cfg.get("gl", "tt"),
                  "api_key": key}
        if cfg.get("search_location"):
            params["location"] = cfg["search_location"]
        for _ in range(int(cfg.get("max_pages", 1))):
            data = _search(params, key)
            if data.get("error"):
                # "Google hasn't returned any results" just means nothing today.
                if "hasn't returned any results" in data["error"]:
                    break
                raise RuntimeError(f"SerpApi: {data['error']}")
            jobs.extend(parse(data, cfg))
            token = (data.get("serpapi_pagination") or {}).get("next_page_token")
            if not token:
                break
            params["next_page_token"] = token
    return jobs
