import csv
import os
from typing import Dict, List
import requests

YC_API = "https://yc-oss.github.io/api/companies/all.json"


def load_yc_companies(limit: int = 0) -> List[Dict]:
    resp = requests.get(YC_API, timeout=30)
    resp.raise_for_status()
    companies = resp.json()
    if limit and limit > 0:
        companies = companies[:limit]
    return companies


def load_csv_sources(path: str) -> List[Dict]:
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            if not r.get("company_name") or not r.get("job_board_url"):
                continue
            rows.append({"name": r["company_name"].strip(), "job_board_url": r["job_board_url"].strip()})
    return rows


def merge_sources(yc_companies: List[Dict], csv_sources: List[Dict]) -> List[Dict]:
    merged = []
    seen = set()

    for c in yc_companies:
        name = c.get("name") or c.get("company_name")
        if not name:
            continue
        key = name.strip().lower()
        if key in seen:
            continue
        seen.add(key)
        merged.append(c)

    for c in csv_sources:
        name = c.get("name")
        if not name:
            continue
        key = name.strip().lower()
        if key in seen:
            continue
        seen.add(key)
        merged.append(c)

    return merged


def attach_job_board_urls(companies: List[Dict], discovered: Dict[str, str]) -> List[Dict]:
    out = []
    for c in companies:
        name = c.get("name") or c.get("company_name")
        if not name:
            out.append(c)
            continue
        key = name.strip().lower()
        if key in discovered and not c.get("job_board_url"):
            c = {**c, "job_board_url": discovered[key]}
        out.append(c)
    return out
