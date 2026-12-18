"""Offline tests: scoring rules and each parser on small sample pages.

Run from the job-hunter folder:  python -m pytest -q
"""
import yaml
from pathlib import Path

from job_hunter.models import Job
from job_hunter.scoring import Scorer
from job_hunter.sources import ats, google_jobs, icims, links, oracle_hcm, successfactors, workday

ROOT = Path(__file__).resolve().parent.parent
PROFILE = yaml.safe_load((ROOT / "config" / "profile.yaml").read_text())
S = Scorer(PROFILE)


def job(title, location="Port of Spain", desc=""):
    return Job(title=title, url=f"https://x/{title}", company="X", source="t",
               location=location, description=desc)


# ---------- scoring ----------
def test_software_and_data_roles_score_high():
    for t in ["Software Developer", "Back End Developer", "Programmer Analyst", "Data Analyst",
              "Automation Engineer", "Business Intelligence Analyst"]:
        j = job(t)
        assert S.keep(j, "tt"), t
        assert j.score >= 8, (t, j.score)


def test_tracks_pick_the_right_resume():
    assert (j := job("Data Engineer")) and S.score(j) and j.track == "data"
    assert (j := job("Full Stack Developer")) and S.score(j) and j.track == "software"
    assert (j := job("RPA Developer - Automation")) and S.score(j) and j.track in {"software", "automation"}


def test_non_ict_roles_are_dropped():
    for t in ["Petroleum Engineer", "Electrical Engineer", "Teller (Temporary)", "Sales Representative",
              "Legal Counsel", "Inventory Accounting Assistant", "Heavy-T Truck Driver"]:
        assert not S.keep(job(t), "tt"), t


def test_strong_ict_word_overrides_exclusion():
    assert S.keep(job("Electrical Engineer - Automation Systems"), "tt")


def test_location_filter():
    assert S.keep(job("Software Engineer", "Trincity, Trinidad and Tobago"), "filter")
    assert not S.keep(job("Software Engineer", "Houston, Texas"), "filter")
    j = job("Data Analyst", "Remote - Anywhere")
    assert S.keep(j, "filter") and j.remote


def test_seniority_and_skills_adjust_score():
    a, b = job("IT Director"), job("IT Officer")
    S.score(a), S.score(b)
    assert a.score < b.score
    c = job("Data Analyst", desc="Python, SQL, pandas and Power BI required")
    d = job("Data Analyst")
    S.score(c), S.score(d)
    assert c.score > d.score


# ---------- parsers ----------
WD_CFG = {"name": "Shell", "company": "Shell", "base_url": "https://shell.wd3.myworkdayjobs.com",
          "tenant": "shell", "site": "ShellCareers"}


def test_workday_parse():
    data = {"total": 1, "jobPostings": [{"title": "Data Engineer", "externalPath": "/job/Port-of-Spain/Data-Engineer_R1",
                                         "locationsText": "Port of Spain", "postedOn": "Posted Today"}]}
    [j] = workday.parse(data, WD_CFG)
    assert j.url == "https://shell.wd3.myworkdayjobs.com/en-US/ShellCareers/job/Port-of-Spain/Data-Engineer_R1"
    assert j.location == "Port of Spain"


def test_oracle_parse():
    cfg = {"name": "G", "company": "Guardian", "base_url": "https://fa.example.com", "site_number": "CX_1020"}
    data = {"items": [{"TotalJobsCount": 1, "requisitionList": [
        {"Id": "1807", "Title": "Developer", "PrimaryLocation": "Port of Spain, Trinidad and Tobago",
         "PostedDate": "2026-11-20", "ShortDescriptionStr": "Python and SQL",
         "secondaryLocations": [{"Name": "Kingston, Jamaica"}]}]}]}
    jobs, total = oracle_hcm.parse(data, cfg)
    assert total == 1 and jobs[0].url.endswith("/sites/CX_1020/job/1807")
    assert "Jamaica" in jobs[0].location


def test_successfactors_parse():
    html = """
    <span class="paginationLabel">Results <b>1 – 2</b> of <b>2</b></span>
    <table><tr class="data-row"><td><a class="jobTitle-link" href="/job/Port-of-Spain-Developer/123/">Developer</a></td>
      <td><span class="jobLocation">Port of Spain, TT</span></td><td><span class="jobDate">Nov 20, 2026</span></td></tr>
    <tr class="data-row"><td><a class="jobTitle-link" href="/job/Kingston-Analyst/456/">Analyst</a></td>
      <td><span class="jobLocation">Kingston, JM</span></td></tr></table>"""
    cfg = {"name": "FCB", "company": "FCB", "base_url": "https://careers.firstcitizenstt.com"}
    jobs, total = successfactors.parse(html, cfg)
    assert total == 2 and len(jobs) == 2
    assert jobs[0].url == "https://careers.firstcitizenstt.com/job/Port-of-Spain-Developer/123/"
    assert jobs[0].location == "Port of Spain, TT"


def test_successfactors_unify_parse():
    data = {"totalJobs": 1, "jobSearchResult": [{"response": {
        "id": 89663, "unifiedStandardTitle": "Representative, Reservations Sales - Trinidad and Tobago POS",
        "urlTitle": "Representative%2C-Reservations-Sales-Trinidad-and-Tobago-POS",
        "jobLocationShort": ["Port Of Spain, Trinidad and Tobago"], "unifiedStandardStart": "2026-11-25"}}]}
    cfg = {"name": "American Airlines", "company": "American Airlines", "base_url": "https://jobs.aa.com"}
    jobs, total = successfactors.parse_unify(data, cfg)
    assert total == 1 and len(jobs) == 1
    assert jobs[0].url == ("https://jobs.aa.com/job/Representative%2C-Reservations-Sales-"
                           "Trinidad-and-Tobago-POS/89663-en_US/")
    assert jobs[0].location == "Port Of Spain, Trinidad and Tobago"
    assert successfactors._looks_unify('<script src="/services/recruiting/v1/x.js"></script>')
    assert not successfactors._looks_unify('<tr class="data-row"></tr>')


def test_headings_parse_trinre():
    html = """<h3>Jobs</h3>
    <div><h4><strong>CLAIMS ANALYST</strong></h4><p>Processes insurance claims.</p></div>
    <div><h4><strong>Systems Administrator</strong></h4><p>Windows Server, Active Directory,
      Microsoft 365 and PowerShell scripts.</p><form><option>Claims Analyst</option></form></div>"""
    cfg = {"name": "TRINRE", "company": "TRINRE Insurance"}
    jobs = links.parse_headings(html, "https://www.trinre.com/job-opportunities/", cfg)
    assert [j.title for j in jobs] == ["Claims Analyst", "Systems Administrator"]
    assert jobs[1].url == "https://www.trinre.com/job-opportunities/#systems-administrator"
    assert "PowerShell" in jobs[1].description and "Windows" not in jobs[0].description
    assert S.score(jobs[1]) >= PROFILE["min_score"] and S.score(jobs[0]) < PROFILE["min_score"]


def test_icims_parse():
    html = """<div class="row"><a href="https://careers-lla.icims.com/jobs/7001/data-analyst/job?in_iframe=1">
      <span>Title</span> Data Analyst</a><span>TT-Trincity</span></div>"""
    cfg = {"name": "LLA", "company": "LLA", "base_url": "https://careers-lla.icims.com"}
    [j] = icims.parse(html, cfg)
    assert j.title == "Data Analyst" and j.location.startswith("TT-Trincity")


def test_links_parse_caribbeanjobs():
    html = """<div class="job-result"><h2><a href="/System-Engineer-Job-242091.aspx">System Engineer</a></h2>
      <span>Voice Outsourcing Ltd</span><span>Port-of-Spain</span></div>
      <a href="/Login.aspx">Login</a>"""
    cfg = {"name": "CJ", "company": "", "title_from": "caribbeanjobs",
           "link_regex": r"^https?://(www\.)?caribbeanjobs\.com/[^/?#]+-Job-\d+\.aspx$"}
    [j] = links.parse_links(html, "https://www.caribbeanjobs.com/ShowResults.aspx", cfg)
    assert j.title == "System Engineer" and "Port-of-Spain" in j.location


def test_page_watch_finds_vacancies():
    html = """<nav><a href="/about">About</a></nav>
      <main><a href="/wp-content/uploads/ICT-Analyst-Vacancy.pdf">ICT Analyst – Vacancy Notice</a>
      <a href="/contact">Contact</a></main>"""
    cfg = {"name": "NGC", "company": "NGC"}
    jobs = links.parse_page_watch(html, "https://ngc.co.tt/career-opportunities/", cfg)
    assert [j.title for j in jobs] == ["ICT Analyst – Vacancy Notice"]


def test_word_boundaries_and_remote_regions():
    assert not S.keep(job("Enterprise Banking Lead", "Remote, United Kingdom"), "filter")
    assert not S.keep(job("Enterprise Banking Lead"), "tt")  # "erp" inside "Enterprise"
    assert not S.keep(job("Software Engineer", "Remote - USA"), "filter")
    assert S.keep(job("Software Engineer", "Remote - Caribbean"), "filter")


def test_links_skip_expired():
    html = """<div><a href="https://untalent.org/jobs/information-systems-officer-12">INFORMATION SYSTEMS OFFICER</a>
      <span>Deadline passed</span></div>
      <div><a href="https://untalent.org/jobs/it-assistant-9">IT ASSISTANT</a><span>7 days left</span></div>"""
    cfg = {"name": "UN", "company": "", "skip_if_context": "deadline passed|expired",
           "link_regex": r"^https?://(www\.)?untalent\.org/jobs/[a-z0-9-]+$"}
    assert [j.title for j in links.parse_links(html, "https://untalent.org/", cfg)] == ["IT ASSISTANT"]


# ---------- remote job boards (ats.py) ----------
def cfg_(t):
    return {"name": t, "company": t, "board": "acme"}


def test_ashby_parse_marks_remote():
    data = {"jobs": [
        {"title": "Data Engineer", "location": "Latin America", "isRemote": True, "isListed": True,
         "jobUrl": "https://jobs.ashbyhq.com/acme/1", "publishedAt": "2026-11-20T10:00:00Z",
         "descriptionPlain": "Python and SQL"},
        {"title": "Hidden", "isListed": False, "jobUrl": "https://jobs.ashbyhq.com/acme/2"},
    ]}
    [j] = ats.parse_ashby(data, cfg_("Ashby"))
    assert j.location == "Latin America (Remote)" and j.posted == "2026-11-20"
    assert S.keep(j, "filter")


def test_lever_greenhouse_workable_recruitee_breezy_smartrecruiters_parse():
    [lv] = ats.parse_lever([{"text": "Automation Engineer", "hostedUrl": "https://jobs.lever.co/acme/1",
                             "workplaceType": "remote", "createdAt": 1764000000000,
                             "categories": {"location": "Worldwide"}}], cfg_("Lever"))
    [gh] = ats.parse_greenhouse({"jobs": [{"title": "Data Analyst", "absolute_url": "https://g/1",
                                           "location": {"name": "Remote - Latin America"},
                                           "content": "&lt;p&gt;Power BI&lt;/p&gt;"}]}, cfg_("GH"))
    [wk] = ats.parse_workable({"jobs": [{"title": "Systems Administrator", "url": "https://w/1",
                                         "city": "", "country": "Brazil", "telecommuting": True}]}, cfg_("W"))
    [rc] = ats.parse_recruitee({"offers": [{"title": ".NET Developer", "careers_url": "https://r/1",
                                            "location": "Uruguay", "remote": False}]}, cfg_("R"))
    [bz] = ats.parse_breezy([{"name": "IT Support Specialist", "url": "https://b/1",
                              "location": {"name": "Worldwide", "is_remote": True}}], cfg_("B"))
    [sr] = ats.parse_smartrecruiters({"content": [{"name": "Software Engineer", "id": "99",
                                                   "location": {"fullLocation": "Americas", "remote": True}}]},
                                     {**cfg_("S"), "board": "Acme1"})
    assert lv.location == "Worldwide (Remote)" and S.keep(lv, "filter")
    assert gh.description == "Power BI" and S.keep(gh, "filter")
    assert wk.location == "Brazil (Remote)" and not S.keep(wk, "filter")   # Brazil-only remote
    assert not S.keep(rc, "filter")                                         # office job abroad
    assert S.keep(bz, "filter")
    assert sr.url == "https://jobs.smartrecruiters.com/Acme1/99" and S.keep(sr, "filter")


def test_remote_allowed_regions_override_blocked_countries():
    assert S.keep(job("Data Engineer", "EMEA, Americas (Remote)"), "filter")
    assert not S.keep(job("Data Engineer", "EMEA (Remote)"), "filter")
    assert S.keep(job("Data Engineer", "Worldwide"), "remote")
    assert not S.keep(job("Data Engineer", "United States"), "remote")


def test_digipreneur_links_keep_distinct_ids():
    html = """<div><a href="https://digipreneur.network/jobs/field/software-and-it/?dj_id=1#dnj-results">Data Engineer</a>
    Acme Americas Full Time</div>
    <div><a href="https://digipreneur.network/jobs/field/software-and-it/?dj_id=2#dnj-results">Software Developer</a>
    Beta Worldwide Full Time</div>
    <a href="https://digipreneur.network/jobs/field/software-and-it/?dj_page=2#dnj-results">2</a>"""
    cfg = {"name": "Digipreneur", "company": "(Digipreneur)",
           "link_regex": r"^https?://digipreneur\.network/jobs/field/[a-z0-9-]+/\?(?:[^#]*&)?dj_id=\d+"}
    jobs = links.parse_links(html, "https://digipreneur.network/jobs/field/software-and-it/", cfg)
    assert [j.title for j in jobs] == ["Data Engineer", "Software Developer"]
    assert len({j.id for j in jobs}) == 2


def test_senior_roles_are_removed():
    for t in ["Senior Software Engineer", "Sr. Data Analyst", "Group IT Audit Senior", "Tech Lead - Python",
              "Lead Developer", "Principal Engineer, Data", "Head of Digital Innovation",
              "Manager, Networks and Infrastructure", "IT Director", "Chief Information Officer",
              "SENIOR INFORMATION SYSTEMS ASSISTANT", "Staff+ Software Engineer, AI", "Staff Backend Engineer",
              "IT Solution Architect (Azure)"]:
        assert not S.keep(job(t), "tt"), t
    for t in ["Software Engineer II", "Data Analyst", "Systems Business Analyst",
              "Junior Power Platform Developer", "Information Systems Officer",
              "Semi Senior Full Stack PHP Developer", "Semi Sr. - QA Engineer (Data)", "Technology Risk Staff"]:
        assert S.keep(job(t), "tt"), t


# ---------- Google Jobs (SerpApi) ----------
GOOGLE = {"jobs_results": [
    {"title": "Junior Software Developer", "company_name": "Massy Technologies",
     "location": "Port of Spain, Trinidad and Tobago", "description": "Python, SQL and Power BI",
     "detected_extensions": {"posted_at": "2 days ago"},
     "apply_options": [{"title": "CaribbeanJobs", "link": "https://www.caribbeanjobs.com/Dev-Job-123.aspx"}],
     "share_link": "https://www.google.com/search?ibp=htl;jobs#x"},
    {"title": "Data Analyst", "company_name": "Acme", "location": "Anywhere",
     "detected_extensions": {"work_from_home": True}, "share_link": "https://www.google.com/search?ibp=htl;jobs#y"},
    {"title": "No link at all", "company_name": "Nobody"},
]}


def test_google_jobs_parse():
    cfg = {"name": "Google Jobs (Trinidad)", "company": "(Google Jobs)"}
    jobs = google_jobs.parse(GOOGLE, cfg)
    assert [j.title for j in jobs] == ["Junior Software Developer", "Data Analyst"]
    assert jobs[0].url.startswith("https://www.caribbeanjobs.com/")  # direct link preferred
    assert jobs[0].company == "Massy Technologies" and jobs[0].posted == "2 days ago"
    assert "(Remote)" in jobs[1].location
    assert S.keep(jobs[0], "filter") and S.keep(jobs[1], "filter")


def test_google_jobs_without_key_fails_cleanly(monkeypatch):
    monkeypatch.delenv("SERPAPI_KEY", raising=False)
    import pytest
    with pytest.raises(RuntimeError, match="SERPAPI_KEY"):
        google_jobs.fetch({"name": "g", "queries": ["IT jobs Trinidad"]})


def test_related_software_titles_are_kept():
    for t in ["Associate Software Developer", "Application Developer", "Integration Engineer",
              "QA Automation Engineer", "Implementation Engineer", "Technical Solutions Engineer",
              "Software Support Engineer", "Junior Data Engineer"]:
        j = job(t)
        assert S.keep(j, "tt"), t
        assert j.score >= 7, (t, j.score)
