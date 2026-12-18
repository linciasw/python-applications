"""SAP SuccessFactors Career Site Builder sites.

These are the careers.<company>.com sites with /go/<Category>/<id>/ and
/search/ pages. Two designs exist:

* Classic: the search page is plain HTML with one <tr class="data-row"> per job.
* Unify (newer, e.g. jobs.aa.com): the page is an empty shell and JavaScript
  loads the jobs from POST /services/recruiting/v1/jobs. Set `design: unify`
  in sources.yaml, or leave it out and it is detected automatically.
"""
from __future__ import annotations

import re
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

from .. import http
from ..models import Job

PAGE_SIZE = 25
MAX_PAGES = 12


def parse(html: str, cfg: dict) -> tuple[list[Job], int]:
    soup = BeautifulSoup(html, "html.parser")
    base = cfg["base_url"].rstrip("/") + "/"
    jobs, seen = [], set()
    rows = soup.select("tr.data-row") or soup.select("li.job-tile, div.job-tile")
    for row in rows:
        a = row.select_one("a.jobTitle-link") or row.find("a", href=re.compile(r"/job/"))
        if not a or not a.get("href"):
            continue
        url = urljoin(base, a["href"])
        if url in seen:
            continue
        seen.add(url)
        loc = row.select_one(".jobLocation, [class*=location]")
        date = row.select_one(".jobDate, [class*=date]")
        jobs.append(Job(
            title=a.get_text(" ", strip=True),
            url=url,
            company=cfg["company"],
            source=cfg["name"],
            location=loc.get_text(" ", strip=True) if loc else "",
            posted=date.get_text(" ", strip=True) if date else "",
        ))
    # Fallback for page templates without table rows: any /job/ link.
    if not jobs:
        for a in soup.find_all("a", href=re.compile(r"/job/[^/]+/\d+/?")):
            url = urljoin(base, a["href"])
            title = a.get_text(" ", strip=True)
            if url not in seen and title:
                seen.add(url)
                jobs.append(Job(title=title, url=url, company=cfg["company"], source=cfg["name"]))
    total = 0
    label = soup.select_one(".paginationLabel")
    if label:
        m = re.search(r"of\s+([\d,]+)", label.get_text(" ", strip=True))
        if m:
            total = int(m.group(1).replace(",", ""))
    return jobs, total


def fetch(cfg: dict) -> list[Job]:
    if cfg.get("design") == "unify":
        return fetch_unify(cfg)
    base = cfg["base_url"].rstrip("/")
    loc = quote_plus(cfg.get("location_search", ""))
    q = quote_plus(cfg.get("query", ""))
    out: dict[str, Job] = {}
    for page in range(cfg.get("max_pages", MAX_PAGES)):
        url = (f"{base}/search/?q={q}&locationsearch={loc}&sortColumn=referencedate"
               f"&sortDirection=desc&startrow={page * PAGE_SIZE}")
        html = http.get(url).text
        jobs, total = parse(html, cfg)
        if page == 0 and not jobs and _looks_unify(html):
            return fetch_unify(cfg)
        new = [j for j in jobs if j.id not in out]
        for j in new:
            out[j.id] = j
        if not new or len(jobs) < PAGE_SIZE or (total and len(out) >= total):
            break
    return list(out.values())


# ---------- Unify design (JSON API) ----------

UNIFY_PAGE_SIZE = 10
_CSRF = re.compile(r"""(?:CSRFToken|csrfToken|csrf_token)["']?\s*[:=]\s*["']([^"']+)["']""")


def _looks_unify(html: str) -> bool:
    return "data-row" not in html and ("services/recruiting" in html or "rmkcdn" in html.lower())


def _first(d: dict, *keys, default=""):
    for k in keys:
        v = d.get(k)
        if v not in (None, "", []):
            return v
    return default


def parse_unify(data: dict, cfg: dict) -> tuple[list[Job], int]:
    base = cfg["base_url"].rstrip("/")
    locale = cfg.get("locale", "en_US")
    jobs = []
    for item in data.get("jobSearchResult") or []:
        r = item.get("response", item)
        jid = r.get("id")
        title = _first(r, "unifiedStandardTitle", "title", "jobTitle")
        if not jid or not title:
            continue
        slug = _first(r, "urlTitle", default=quote_plus(re.sub(r"\s+", "-", title)))
        loc = _first(r, "jobLocationShort", "jobLocation", "location")
        if isinstance(loc, list):
            loc = "; ".join(str(x) for x in loc)
        jobs.append(Job(
            title=title,
            url=f"{base}/job/{slug}/{jid}-{locale}/",
            company=cfg["company"],
            source=cfg["name"],
            location=re.sub(r"<[^>]+>", " ", str(loc)).strip(),
            posted=str(_first(r, "unifiedStandardStart", "postingStartDate", "referencedate")),
        ))
    return jobs, int(data.get("totalJobs") or 0)


def fetch_unify(cfg: dict) -> list[Job]:
    base = cfg["base_url"].rstrip("/")
    location = cfg.get("location_search", "")
    # The search page sets a session cookie and a CSRF token the API wants back.
    page_html = http.get(f"{base}/search/?q=&locationsearch={quote_plus(location)}").text
    headers = {"Origin": base, "Referer": f"{base}/search/"}
    m = _CSRF.search(page_html)
    if m:
        headers["x-csrf-token"] = m.group(1)
    out: dict[str, Job] = {}
    for page in range(cfg.get("max_pages", MAX_PAGES)):
        payload = {
            "locale": cfg.get("locale", "en_US"), "pageNumber": page, "sortBy": "date",
            "keywords": cfg.get("query", ""), "location": location, "facetFilters": {},
            "brand": "", "skills": [], "categoryId": 0, "alertId": "", "rcmCandidateId": "",
        }
        data = http.post_json(f"{base}/services/recruiting/v1/jobs", payload, headers=headers).json()
        jobs, total = parse_unify(data, cfg)
        new = [j for j in jobs if j.id not in out]
        for j in new:
            out[j.id] = j
        if not new or len(jobs) < UNIFY_PAGE_SIZE or (total and len(out) >= total):
            break
    return list(out.values())
