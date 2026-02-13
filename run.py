import hashlib
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv

from ats import fetch_jobs_for_board, extract_contact_title
from db import get_conn, insert_jobs, get_company_board, upsert_company_board, delete_jobs_before
from filters import is_target_title, is_us_location
from sources import load_csv_sources, load_yc_companies, merge_sources, attach_job_board_urls
from crawler import discover_job_board


def _job_hash(source: str, company: str, title: str, url: str, location: str) -> str:
    base = "|".join([source or "", company or "", title or "", url or "", location or ""]).encode("utf-8")
    return hashlib.sha256(base).hexdigest()


def _parse_posted_date(value):
    if not value:
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc)
    if isinstance(value, str):
        v = value.strip()
        try:
            if v.endswith("Z"):
                return datetime.fromisoformat(v.replace("Z", "+00:00"))
            return datetime.fromisoformat(v)
        except Exception:
            return None
    return None


def _format_cst(dt: datetime) -> str:
    if not dt:
        return ""
    cst = dt.astimezone(ZoneInfo("America/Chicago"))
    return cst.strftime("%Y-%m-%d | %H:%M CST")


def _normalize_company_name(raw):
    if not raw:
        return None
    return str(raw).strip()


def _candidate_job_board_url(company: dict):
    # Prefer explicit job board URL if present
    for key in ["job_board_url", "jobs", "careers_page_url", "careers_url", "job_board"]:
        val = company.get(key)
        if val:
            return val
    # Some YC entries include website + jobs page
    website = company.get("website") or company.get("website_url")
    if website:
        # Heuristic: many companies use Greenhouse/Lever/Ashby directly, but skip guessing
        return None
    return None


def fetch_all_jobs():
    load_dotenv()
    yc_limit = int(os.getenv("YC_COMPANY_LIMIT", "0"))
    crawl_enabled = os.getenv("CRAWL_ENABLED", "1") == "1"
    crawl_limit = int(os.getenv("CRAWL_LIMIT", "0"))
    crawl_delay = float(os.getenv("CRAWL_DELAY", "0.5"))
    crawl_ttl_hours = float(os.getenv("CRAWL_TTL_HOURS", "24"))

    yc_companies = load_yc_companies(limit=yc_limit)
    csv_sources = load_csv_sources("startup_sources.csv")
    companies = merge_sources(yc_companies, csv_sources)
    conn = get_conn(os.getenv("DB_PATH", "data/jobs.db"))

    # Discover ATS job boards by crawling company websites if needed
    discovered = {}
    if crawl_enabled:
        crawled = 0
        for c in companies:
            if crawl_limit and crawled >= crawl_limit:
                break
            if c.get("job_board_url"):
                continue
            website = c.get("website") or c.get("website_url")
            if not website:
                continue
            name = _normalize_company_name(c.get("name") or c.get("company_name"))
            if not name:
                continue
            cached = get_company_board(conn, name)
            if cached:
                board_url, last_checked_at = cached
                if board_url:
                    discovered[name.lower()] = board_url
                    continue
                if last_checked_at:
                    last = datetime.fromisoformat(last_checked_at.replace("Z", "+00:00"))
                    age_hours = (datetime.now(last.tzinfo) - last).total_seconds() / 3600
                    if age_hours < crawl_ttl_hours:
                        continue
            board = discover_job_board(website, delay_s=crawl_delay)
            crawled += 1
            if board:
                discovered[name.lower()] = board
            upsert_company_board(conn, name, website, board or "", datetime.now(timezone.utc).isoformat())

    if discovered:
        companies = attach_job_board_urls(companies, discovered)
    total_with_boards = sum(1 for c in companies if c.get("job_board_url"))
    print(f"Companies total: {len(companies)} | boards discovered: {len(discovered)} | companies with boards: {total_with_boards}")

    all_jobs = []
    matched_jobs = 0
    debug = os.getenv("DEBUG_SAMPLE_JOBS", "0") == "1"
    sample_printed = 0
    cutoff = datetime(2026, 1, 19, tzinfo=timezone.utc)
    for c in companies:
        company_name = _normalize_company_name(c.get("name") or c.get("company_name"))
        job_board_url = c.get("job_board_url") or _candidate_job_board_url(c)
        if not company_name or not job_board_url:
            continue

        try:
            jobs = fetch_jobs_for_board(job_board_url)
        except requests.RequestException:
            continue

        for j in jobs:
            title = j.get("title")
            location = j.get("location") or ""
            if debug and sample_printed < 5:
                print(f"SAMPLE JOB: {company_name} | {title} | {location}")
                sample_printed += 1
            if not is_target_title(title):
                continue
            if not is_us_location(location):
                continue

            posted_dt = _parse_posted_date(j.get("posted_date"))
            if not posted_dt:
                continue
            if posted_dt < cutoff:
                continue

            role_url = j.get("url")
            source = job_board_url
            job_hash = _job_hash(source, company_name, title, role_url, location)
            all_jobs.append({
                "job_hash": job_hash,
                "company_name": company_name,
                "role_title": title,
                "role_url": role_url,
                "location": location,
                "posted_date": posted_dt.astimezone(timezone.utc).isoformat(),
                "source": source,
                "contact_title": extract_contact_title(j),
            })
            matched_jobs += 1

    print(f"Matched after filters: {matched_jobs}")
    return all_jobs


def build_email_html(rows, subject, total_count: int):
    if not rows:
        return f"<h3>{subject}</h3><p>No new jobs found.</p>"

    def row_html(r):
        contact = r.get("contact_title") or ""
        posted = r.get("posted_date") or ""
        location = r.get("location") or ""
        return (
            f"<tr>"
            f"<td>{r['company_name']}</td>"
            f"<td><a href=\"{r['role_url']}\">{r['role_title']}</a></td>"
            f"<td>{location}</td>"
            f"<td>{posted}</td>"
            f"<td>{contact}</td>"
            f"</tr>"
        )

    table = "".join(row_html(r) for r in rows)
    extra_note = ""
    if total_count > len(rows):
        extra_note = f"<p>Showing {len(rows)} of {total_count} new jobs. See dashboard for full list.</p>"
    return (
        f"<h3>{subject}</h3>"
        f"{extra_note}"
        f"<table border=\"1\" cellpadding=\"6\" cellspacing=\"0\">"
        f"<thead><tr>"
        f"<th>Company</th><th>Role</th><th>Location</th><th>Posted</th><th>Point of Contact</th>"
        f"</tr></thead><tbody>"
        f"{table}"\
        f"</tbody></table>"
    )


def send_email(rows):
    import smtplib
    from email.mime.text import MIMEText

    host = os.getenv("SMTP_HOST")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER")
    password = os.getenv("SMTP_PASS")
    email_from = os.getenv("EMAIL_FROM", user)
    email_to = os.getenv("EMAIL_TO", user)
    subject = os.getenv("EMAIL_SUBJECT", "Checkout new startup jobs")
    max_rows = int(os.getenv("EMAIL_MAX_ROWS", "0"))

    if not (host and user and password and email_from and email_to):
        print("Missing email configuration; skipping email.")
        return

    total_count = len(rows)
    if max_rows and max_rows > 0:
        rows = rows[:max_rows]
    html = build_email_html(rows, subject, total_count)
    msg = MIMEText(html, "html")
    msg["Subject"] = subject
    msg["From"] = email_from
    msg["To"] = email_to

    with smtplib.SMTP(host, port) as server:
        server.starttls()
        server.login(user, password)
        server.sendmail(email_from, [email_to], msg.as_string())


def main():
    load_dotenv()
    db_path = os.getenv("DB_PATH", "data/jobs.db")
    conn = get_conn(db_path)

    # Optional: purge old jobs before cutoff so dashboard stays clean
    cutoff = datetime(2026, 1, 19, tzinfo=timezone.utc).isoformat()
    if os.getenv("PURGE_OLD_JOBS", "0") == "1":
        delete_jobs_before(conn, cutoff)

    jobs = fetch_all_jobs()
    new_jobs = insert_jobs(conn, jobs)

    print(f"Found {len(jobs)} matching jobs. New: {len(new_jobs)}")
    send_email(new_jobs)


if __name__ == "__main__":
    main()
