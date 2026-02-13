import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from flask import Flask, render_template_string
from db import get_conn, get_recent_jobs

TEMPLATE = """
<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>Startup Jobs</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&display=swap');
  </style>
  <style>
    :root {
      --bg: #f6f7fb;
      --bg-accent: #ffffff;
      --text: #0f172a;
      --muted: #475569;
      --card: #ffffff;
      --border: #e2e8f0;
      --accent: #0ea5e9;
      --accent-2: #22c55e;
      --shadow: 0 10px 30px rgba(2, 6, 23, 0.08);
    }
    [data-theme="dark"] {
      --bg: #0b1220;
      --bg-accent: #0f172a;
      --text: #e2e8f0;
      --muted: #94a3b8;
      --card: #0f172a;
      --border: #1f2a44;
      --accent: #38bdf8;
      --accent-2: #22c55e;
      --shadow: 0 10px 30px rgba(0, 0, 0, 0.45);
    }
    body {
      margin: 0;
      font-family: "Space Grotesk", sans-serif;
      background: radial-gradient(1200px 600px at 10% -10%, #e0f2fe 0%, rgba(224, 242, 254, 0) 60%),
                  radial-gradient(1000px 800px at 100% 0%, #dcfce7 0%, rgba(220, 252, 231, 0) 55%),
                  var(--bg);
      color: var(--text);
    }
    [data-theme="dark"] body {
      background: radial-gradient(1200px 600px at 10% -10%, rgba(14, 165, 233, 0.2) 0%, rgba(14, 165, 233, 0) 60%),
                  radial-gradient(1000px 800px at 100% 0%, rgba(34, 197, 94, 0.18) 0%, rgba(34, 197, 94, 0) 55%),
                  var(--bg);
    }
    .page {
      padding: 28px 36px 40px 36px;
      max-width: 1280px;
      margin: 0 auto;
    }
    .header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 18px;
    }
    .title h1 {
      margin: 0 0 6px 0;
      font-size: 28px;
      font-weight: 700;
      letter-spacing: -0.02em;
    }
    .title p {
      margin: 0;
      color: var(--muted);
      font-size: 14px;
    }
    .toggle {
      background: var(--card);
      border: 1px solid var(--border);
      padding: 8px 14px;
      border-radius: 999px;
      cursor: pointer;
      font-size: 13px;
      color: var(--text);
      box-shadow: var(--shadow);
    }
    .metrics {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 14px;
      margin: 18px 0 22px 0;
    }
    .metric-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 16px 18px;
      box-shadow: var(--shadow);
    }
    .metric-card .label {
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }
    .metric-card .value {
      font-size: 22px;
      font-weight: 700;
      margin-top: 8px;
    }
    .table-wrap {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 16px;
      overflow: hidden;
      box-shadow: var(--shadow);
    }
    table {
      border-collapse: collapse;
      width: 100%;
    }
    th, td {
      padding: 12px 14px;
      text-align: left;
      border-bottom: 1px solid var(--border);
      font-size: 14px;
    }
    th {
      background: var(--bg-accent);
      color: var(--muted);
      font-weight: 600;
      text-transform: uppercase;
      font-size: 11px;
      letter-spacing: 0.08em;
    }
    tr:hover td {
      background: rgba(56, 189, 248, 0.06);
    }
    a {
      color: var(--accent);
      text-decoration: none;
      font-weight: 600;
    }
    .posted {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace;
      color: var(--muted);
      font-size: 12px;
    }
    .badge {
      display: inline-block;
      background: rgba(34, 197, 94, 0.15);
      color: var(--accent-2);
      padding: 4px 8px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
    }
    .footer {
      margin-top: 16px;
      color: var(--muted);
      font-size: 12px;
    }
  </style>
</head>
<body>
  <div class="page">
    <div class="header">
      <div class="title">
        <h1>Startup Jobs Radar</h1>
        <p>Latest US software roles since 2026-01-19</p>
      </div>
      <button class="toggle" id="themeToggle">Toggle Pro Mode</button>
    </div>

    <div class="metrics">
      <div class="metric-card">
        <div class="label">New Jobs</div>
        <div class="value">{{ metrics.new_jobs }}</div>
      </div>
      <div class="metric-card">
        <div class="label">Unique Companies</div>
        <div class="value">{{ metrics.unique_companies }}</div>
      </div>
      <div class="metric-card">
        <div class="label">Latest Posted</div>
        <div class="value">{{ metrics.latest_posted or "—" }}</div>
      </div>
      <div class="metric-card">
        <div class="label">Run Status</div>
        <div class="value"><span class="badge">Ready</span></div>
      </div>
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Company</th>
            <th>Role</th>
            <th>Location</th>
            <th>Posted (CST)</th>
            <th>Point of Contact</th>
          </tr>
        </thead>
        <tbody>
          {% for row in rows %}
          <tr>
            <td>{{ row[0] }}</td>
            <td><a href="{{ row[2] }}" target="_blank">{{ row[1] }}</a></td>
            <td>{{ row[3] or "" }}</td>
            <td class="posted">{{ row[4] or "" }}</td>
            <td>{{ row[6] or "" }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>

    <div class="footer">Times shown in CST. Use the toggle for light/dark professional mode.</div>
  </div>

  <script>
    const root = document.documentElement;
    const saved = localStorage.getItem("theme");
    if (saved) root.setAttribute("data-theme", saved);
    document.getElementById("themeToggle").addEventListener("click", () => {
      const current = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", current);
      localStorage.setItem("theme", current);
    });
  </script>
</body>
</html>
"""

app = Flask(__name__)


@app.route("/")
def index():
    load_dotenv()
    db_path = os.getenv("DB_PATH", "data/jobs.db")
    conn = get_conn(db_path)
    cutoff = datetime(2026, 1, 19, tzinfo=timezone.utc).isoformat()
    rows_raw = get_recent_jobs(conn, limit=500, posted_after=cutoff)

    def fmt_cst(iso_val):
        if not iso_val:
            return ""
        try:
            dt = datetime.fromisoformat(str(iso_val).replace("Z", "+00:00"))
        except Exception:
            return str(iso_val)
        cst = dt.astimezone(ZoneInfo("America/Chicago"))
        return cst.strftime("%Y-%m-%d | %H:%M CST")

    rows = []
    for r in rows_raw:
        r = list(r)
        r[4] = fmt_cst(r[4])
        rows.append(r)

    companies = {r[0] for r in rows}
    latest_posted = rows[0][4] if rows else ""
    metrics = {
        "new_jobs": len(rows),
        "unique_companies": len(companies),
        "latest_posted": latest_posted,
    }
    return render_template_string(TEMPLATE, rows=rows, metrics=metrics)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8001, debug=False)
