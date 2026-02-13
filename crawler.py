import time
import re
from typing import Optional
import requests
from bs4 import BeautifulSoup

ATS_PATTERNS = [
    r"https?://[^\s\"']*greenhouse\.io/[^\s\"']+",
    r"https?://[^\s\"']*lever\.co/[^\s\"']+",
    r"https?://[^\s\"']*ashbyhq\.com/[^\s\"']+",
]


def _find_ats_link(html: str) -> Optional[str]:
    if not html:
        return None
    # Quick regex scan first
    for pat in ATS_PATTERNS:
        m = re.search(pat, html, flags=re.IGNORECASE)
        if m:
            return m.group(0)

    soup = BeautifulSoup(html, "html.parser")
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "greenhouse.io" in href or "lever.co" in href or "ashbyhq.com" in href:
            return href
    return None


def discover_job_board(website_url: str, delay_s: float = 0.5) -> Optional[str]:
    if not website_url:
        return None
    if not website_url.startswith("http://") and not website_url.startswith("https://"):
        website_url = "https://" + website_url
    try:
        resp = requests.get(website_url, timeout=20)
        resp.raise_for_status()
    except requests.RequestException:
        return None

    time.sleep(delay_s)
    link = _find_ats_link(resp.text)
    if link:
        return link

    # Also try common careers/job paths
    try:
        for path in ["/careers", "/jobs", "/join", "/company/careers"]:
            url = website_url.rstrip("/") + path
            resp = requests.get(url, timeout=20)
            if resp.ok:
                time.sleep(delay_s)
                found = _find_ats_link(resp.text)
                if found:
                    return found
    except requests.RequestException:
        return None

    return None
