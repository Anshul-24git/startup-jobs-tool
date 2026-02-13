import re
import requests
from typing import Dict, List, Optional
from bs4 import BeautifulSoup


def detect_ats(job_board_url: str) -> Optional[str]:
    if not job_board_url:
        return None
    url = job_board_url.lower()
    if "greenhouse.io" in url:
        return "greenhouse"
    if "lever.co" in url:
        return "lever"
    if "ashbyhq.com" in url or "ashby" in url:
        return "ashby"
    return None


def _extract_contact_title(description_html: str) -> Optional[str]:
    if not description_html:
        return None
    text = BeautifulSoup(description_html, "html.parser").get_text(" ")
    # Heuristic: look for recruiter/hiring manager lines
    patterns = [
        r"recruiter:\s*([^\n]+)",
        r"hiring manager:\s*([^\n]+)",
        r"contact:\s*([^\n]+)",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            return m.group(1).strip()[:120]
    return None


def fetch_greenhouse_jobs(job_board_url: str) -> List[Dict]:
    # Greenhouse public job board JSON
    # Example: https://boards.greenhouse.io/{company}?json=1
    m = re.search(r"greenhouse.io/([^/?#]+)", job_board_url)
    if not m:
        return []
    company = m.group(1)
    api = f"https://boards.greenhouse.io/{company}?json=1"
    resp = requests.get(api, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    jobs = []
    for j in data.get("jobs", []):
        jobs.append({
            "title": j.get("title"),
            "location": (j.get("location") or {}).get("name"),
            "url": j.get("absolute_url"),
            "posted_date": j.get("updated_at") or j.get("created_at"),
            "description_html": j.get("content"),
        })
    return jobs


def fetch_lever_jobs(job_board_url: str) -> List[Dict]:
    # Lever public postings API
    # Example: https://api.lever.co/v0/postings/{company}?mode=json
    m = re.search(r"lever.co/([^/?#]+)", job_board_url)
    if not m:
        return []
    company = m.group(1)
    api = f"https://api.lever.co/v0/postings/{company}?mode=json"
    resp = requests.get(api, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    jobs = []
    for j in data:
        jobs.append({
            "title": j.get("text"),
            "location": j.get("categories", {}).get("location") or j.get("location"),
            "url": j.get("hostedUrl") or j.get("applyUrl"),
            "posted_date": j.get("createdAt"),
            "description_html": j.get("description"),
        })
    return jobs


def fetch_ashby_jobs(job_board_url: str) -> List[Dict]:
    # Ashby public job board API
    # Example: https://api.ashbyhq.com/posting-api/job-board/{board}
    m = re.search(r"ashbyhq.com/([^/?#]+)", job_board_url)
    if not m:
        return []
    board = m.group(1)
    api = f"https://api.ashbyhq.com/posting-api/job-board/{board}"
    resp = requests.get(api, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    jobs = []
    for j in data.get("jobs", []):
        jobs.append({
            "title": j.get("title"),
            "location": j.get("location"),
            "url": j.get("jobUrl"),
            "posted_date": j.get("publishedAt"),
            "description_html": j.get("descriptionHtml"),
        })
    return jobs


def fetch_jobs_for_board(job_board_url: str) -> List[Dict]:
    ats = detect_ats(job_board_url)
    if ats == "greenhouse":
        return fetch_greenhouse_jobs(job_board_url)
    if ats == "lever":
        return fetch_lever_jobs(job_board_url)
    if ats == "ashby":
        return fetch_ashby_jobs(job_board_url)
    return []


def extract_contact_title(job: Dict) -> Optional[str]:
    return _extract_contact_title(job.get("description_html") or "")
