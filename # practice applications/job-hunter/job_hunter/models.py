"""Shared data types."""
from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field


ID_PARAM = re.compile(r"^(id|jid|gh_jid|dj_id|job_?id)=", re.I)


@dataclass
class Job:
    title: str
    url: str
    company: str
    source: str
    location: str = ""
    posted: str = ""
    description: str = ""
    # Filled in by scoring
    score: int = 0
    track: str = ""
    reasons: list[str] = field(default_factory=list)
    remote: bool = False

    @property
    def id(self) -> str:
        """Stable ID: the job URL without query noise (falls back to title+company).
        Query parameters that ARE the job's ID (e.g. ?dj_id=123, ?Id=45) are kept."""
        base, _, query = self.url.split("#")[0].partition("?")
        keep = sorted(p for p in query.split("&") if ID_PARAM.match(p))
        key = (base.rstrip("/") + ("?" + "&".join(keep) if keep else "")).lower()
        key = key or f"{self.company}|{self.title}".lower()
        return hashlib.sha1(key.encode()).hexdigest()[:12]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["id"] = self.id
        d.pop("description", None)  # keep state files small
        return d


@dataclass
class SourceResult:
    name: str
    type: str
    jobs: list[Job] = field(default_factory=list)
    error: str = ""
    note: str = ""
