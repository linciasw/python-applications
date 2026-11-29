"""Hosted applicant-tracking systems (ATS) that remote-first companies use.

Each of these has a public JSON feed of a company's open jobs, so one adapter
covers every company on that platform - you only need the company's slug
(the part of the URL that names the company).

    type: ashby            jobs.ashbyhq.com/{board}/...
    type: lever            jobs.lever.co/{board}/...
    type: greenhouse       job-boards.greenhouse.io/{board}/jobs/...
    type: workable         apply.workable.com/{board}/j/...
    type: recruitee        {board}.recruitee.com/o/...   (or base_url for a custom domain)
    type: breezy           {board}.breezy.hr/p/...
    type: smartrecruiters  jobs.smartrecruiters.com/{board}/...

Remote jobs get "(Remote)" added to their location text, so the normal
location rules in profile.yaml (allow_remote / remote_blocked / remote_allowed)
decide whether you can do them from T&T. Office-based jobs are left as-is and
get dropped unless they're in Trinidad.
"""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone

from .. import http
from ..models import Job

TAGS = re.compile(r"<[^>]+>")


def _text(s: str | None) -> str:
    """HTML (possibly entity-escaped, as Greenhouse sends it) -> plain text."""
    if not s:
        return ""
    s = html.unescape(html.unescape(s))
    return re.sub(r"\s+", " ", TAGS.sub(" ", s)).strip()


def _loc(location: str, remote: bool) -> str:
    location = (location or "").strip()
    if remote and not re.search(r"\bremote\b", location, re.I):
        location = f"{location} (Remote)".strip()
    return location


def _job(cfg: dict, title: str, url: str, location: str, remote: bool,
         posted: str = "", description: str = "") -> Job:
    return Job(title=(title or "").strip(), url=url, company=cfg["company"], source=cfg["name"],
               location=_loc(location, remote), posted=(posted or "")[:10], description=description)


# ---------------- Ashby ----------------
def parse_ashby(data: dict, cfg: dict) -> list[Job]:
    jobs = []
    for p in data.get("jobs", []):
        if p.get("isListed") is False:
            continue
        locs = [p.get("location", "")] + [s.get("location", "") for s in p.get("secondaryLocations") or []]
        remote = bool(p.get("isRemote")) or (p.get("workplaceType") or "").lower() == "remote"
        jobs.append(_job(cfg, p.get("title"), p.get("jobUrl") or p.get("applyUrl", ""),
                         ", ".join(x for x in locs if x), remote, p.get("publishedAt", ""),
                         p.get("descriptionPlain") or _text(p.get("descriptionHtml"))))
    return jobs


def fetch_ashby(cfg: dict) -> list[Job]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{cfg['board']}?includeCompensation=false"
    return parse_ashby(http.get(url).json(), cfg)


# ---------------- Lever ----------------
def parse_lever(data: list, cfg: dict) -> list[Job]:
    jobs = []
    for p in data:
        cat = p.get("categories") or {}
        locs = cat.get("allLocations") or [cat.get("location", "")]
        remote = (p.get("workplaceType") or "").lower() == "remote"
        posted = ""
        if p.get("createdAt"):
            posted = datetime.fromtimestamp(p["createdAt"] / 1000, timezone.utc).date().isoformat()
        jobs.append(_job(cfg, p.get("text"), p.get("hostedUrl", ""), ", ".join(x for x in locs if x),
                         remote, posted, p.get("descriptionPlain", "")))
    return jobs


def fetch_lever(cfg: dict) -> list[Job]:
    return parse_lever(http.get(f"https://api.lever.co/v0/postings/{cfg['board']}?mode=json").json(), cfg)


# ---------------- Greenhouse ----------------
def parse_greenhouse(data: dict, cfg: dict) -> list[Job]:
    jobs = []
    for p in data.get("jobs", []):
        loc = (p.get("location") or {}).get("name", "")
        jobs.append(_job(cfg, p.get("title"), p.get("absolute_url", ""), loc,
                         bool(re.search(r"\bremote\b", loc, re.I)), p.get("updated_at", ""),
                         _text(p.get("content"))))
    return jobs


def fetch_greenhouse(cfg: dict) -> list[Job]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{cfg['board']}/jobs?content=true"
    return parse_greenhouse(http.get(url).json(), cfg)


# ---------------- Workable ----------------
def parse_workable(data: dict, cfg: dict) -> list[Job]:
    jobs = []
    for p in data.get("jobs", []):
        locs = p.get("locations") or [{"city": p.get("city", ""), "country": p.get("country", "")}]
        loc = "; ".join(", ".join(x for x in (l.get("city"), l.get("country")) if x) for l in locs)
        url = p.get("url") or p.get("shortlink") or ""
        jobs.append(_job(cfg, p.get("title"), url, loc, bool(p.get("telecommuting")),
                         p.get("published_on", "")))
    return jobs


def fetch_workable(cfg: dict) -> list[Job]:
    url = f"https://apply.workable.com/api/v1/widget/accounts/{cfg['board']}?details=false"
    return parse_workable(http.get(url).json(), cfg)


# ---------------- Recruitee ----------------
def parse_recruitee(data: dict, cfg: dict) -> list[Job]:
    jobs = []
    for p in data.get("offers", []):
        loc = p.get("location") or ", ".join(x for x in (p.get("city"), p.get("country")) if x)
        jobs.append(_job(cfg, p.get("title"), p.get("careers_url", ""), loc, bool(p.get("remote")),
                         p.get("published_at", ""), _text(p.get("description"))))
    return jobs


def fetch_recruitee(cfg: dict) -> list[Job]:
    base = (cfg.get("base_url") or f"https://{cfg['board']}.recruitee.com").rstrip("/")
    return parse_recruitee(http.get(f"{base}/api/offers/").json(), cfg)


# ---------------- Breezy HR ----------------
def parse_breezy(data: list, cfg: dict) -> list[Job]:
    jobs = []
    for p in data:
        loc = p.get("location") or {}
        name = loc.get("name", "") if isinstance(loc, dict) else str(loc)
        remote = bool(isinstance(loc, dict) and loc.get("is_remote"))
        jobs.append(_job(cfg, p.get("name"), p.get("url", ""), name, remote, p.get("published_date", "")))
    return jobs


def fetch_breezy(cfg: dict) -> list[Job]:
    return parse_breezy(http.get(f"https://{cfg['board']}.breezy.hr/json").json(), cfg)


# ---------------- SmartRecruiters ----------------
def parse_smartrecruiters(data: dict, cfg: dict) -> list[Job]:
    jobs = []
    for p in data.get("content", []):
        loc = p.get("location") or {}
        where = loc.get("fullLocation") or ", ".join(x for x in (loc.get("city"), loc.get("country")) if x)
        url = f"https://jobs.smartrecruiters.com/{cfg['board']}/{p.get('id', '')}"
        jobs.append(_job(cfg, p.get("name"), url, where, bool(loc.get("remote")), p.get("releasedDate", "")))
    return jobs


def fetch_smartrecruiters(cfg: dict) -> list[Job]:
    jobs: list[Job] = []
    for offset in range(0, 1000, 100):
        url = f"https://api.smartrecruiters.com/v1/companies/{cfg['board']}/postings?limit=100&offset={offset}"
        data = http.get(url).json()
        jobs += parse_smartrecruiters(data, cfg)
        if offset + 100 >= data.get("totalFound", 0):
            break
    return jobs


FETCHERS = {
    "ashby": fetch_ashby,
    "lever": fetch_lever,
    "greenhouse": fetch_greenhouse,
    "workable": fetch_workable,
    "recruitee": fetch_recruitee,
    "breezy": fetch_breezy,
    "smartrecruiters": fetch_smartrecruiters,
}
