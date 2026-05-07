#!/usr/bin/env python3
import argparse
import csv
import json
import os
import queue
import re
import shutil
import threading
import traceback
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

import tkinter as tk
from tkinter import filedialog, messagebox, ttk


APP_TITLE = "LinkedIn Job Search App"
CONFIG_PATH = Path.home() / ".jobsearch_app_config.json"
OUTPUT_DIR = Path.home() / "Documents" / "JobSearchAppExports"
APIFY_ACTOR = "igolaizola/linkedin-jobs-scraper"
SEARCH_TITLES = [
    "Site Reliability Engineer",
    "Senior Manager",
    "Director",
    "Vice President",
    "Scrum Master",
]
SEARCH_LOCATION = "San Francisco, CA"
MAX_ITEMS_PER_TITLE = 50


@dataclass
class JobRecord:
    search_title: str
    job_title: str
    company_name: str
    location: str
    seniority_level: str
    years_of_experience: str
    posted_at: str
    job_url: str


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_config(config: dict[str, Any]) -> None:
    CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")


def get_saved_token() -> str:
    env_token = os.environ.get("APIFY_TOKEN", "").strip()
    if env_token:
        return env_token
    config = load_config()
    return str(config.get("apify_token", "")).strip()


def set_saved_token(token: str) -> None:
    config = load_config()
    config["apify_token"] = token.strip()
    save_config(config)


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(clean_text(item) for item in value if item)
    return str(value).strip()


def first_present(item: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = item.get(key)
        if value:
            return clean_text(value)
    return ""


def find_description(item: dict[str, Any]) -> str:
    candidates = [
        item.get("description"),
        item.get("jobDescription"),
        item.get("fullDescription"),
        item.get("descriptionText"),
        item.get("text"),
        item.get("body"),
        item.get("details"),
    ]

    metadata = item.get("metadata")
    if isinstance(metadata, dict):
        candidates.extend(
            [
                metadata.get("description"),
                metadata.get("jobDescription"),
                metadata.get("text"),
            ]
        )

    return "\n".join(clean_text(value) for value in candidates if value)


def normalize_seniority(raw_value: str, title: str, description: str) -> str:
    text = " ".join(part for part in [raw_value, title, description] if part).lower()

    if any(token in text for token in ["chief ", "c-suite", "cxo", "ceo", "cto", "cio", "cfo", "coo"]):
        return "C-Suite"
    if any(token in text for token in ["vice president", "vp ", " vp", "svp", "avp", "evp"]):
        return "VP"
    if "director" in text or "head of" in text:
        return "Director"
    if any(token in text for token in ["senior", "sr ", "lead ", "principal", "staff", "manager"]):
        return "Senior"
    if any(token in text for token in ["mid", "associate", "mid-senior", "mid senior"]):
        return "Mid"
    return "Not specified"


def parse_years_of_experience(description: str) -> str:
    text = description.lower()
    patterns = [
        r"(\d{1,2})\+?\s*years? of experience",
        r"minimum of (\d{1,2})\+?\s*years?",
        r"at least (\d{1,2})\+?\s*years?",
        r"(\d{1,2})\s*-\s*(\d{1,2})\s*years? of experience",
        r"(\d{1,2})\s*to\s*(\d{1,2})\s*years? of experience",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if not match:
            continue
        groups = [group for group in match.groups() if group]
        if len(groups) == 1:
            return f"{groups[0]} years"
        if len(groups) >= 2:
            return f"{groups[0]}-{groups[1]} years"

    return "Not specified"


def normalize_job(item: dict[str, Any], search_title: str) -> JobRecord:
    description = find_description(item)
    raw_seniority = first_present(
        item,
        "seniorityLevel",
        "experienceLevel",
        "seniority",
        "level",
    )
    job_title = first_present(item, "title", "jobTitle", "positionTitle")
    return JobRecord(
        search_title=search_title,
        job_title=job_title or "Not specified",
        company_name=first_present(item, "companyName", "company", "organizationName") or "Not specified",
        location=first_present(item, "location", "jobLocation", "formattedLocation") or "Not specified",
        seniority_level=normalize_seniority(raw_seniority, job_title, description),
        years_of_experience=parse_years_of_experience(description),
        posted_at=first_present(item, "postedAt", "publishedAt", "datePosted", "listedAt") or "Not specified",
        job_url=first_present(item, "jobUrl", "url", "applyUrl", "link"),
    )


def fetch_all_jobs(token: str, status_callback: Any | None = None) -> list[JobRecord]:
    all_results: list[JobRecord] = []
    for title in SEARCH_TITLES:
        if status_callback:
            status_callback(f"Fetching jobs for '{title}'...")
        all_results.extend(run_apify_actor(token, title))
    return all_results


def ensure_output_dir() -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUT_DIR


def write_results_csv(records: list[JobRecord], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(asdict(records[0]).keys()))
        writer.writeheader()
        for record in records:
            writer.writerow(asdict(record))


def run_headless_fetch(output_dir: Path | None = None) -> Path:
    token = get_saved_token()
    if not token:
        raise RuntimeError(
            "No Apify token found. Save it once in the app or run: "
            "python3 job_app.py --set-token YOUR_TOKEN"
        )

    results = fetch_all_jobs(token, status_callback=print)
    if not results:
        raise RuntimeError("The scraper returned no jobs.")

    target_dir = output_dir or ensure_output_dir()
    timestamp = __import__("datetime").datetime.now().strftime("%Y%m%d_%H%M%S")
    timestamped = target_dir / f"linkedin_jobs_san_francisco_{timestamp}.csv"
    latest = target_dir / "linkedin_jobs_san_francisco_latest.csv"
    write_results_csv(results, timestamped)
    shutil.copyfile(timestamped, latest)
    print(f"Wrote {len(results)} jobs to {timestamped}")
    print(f"Updated latest snapshot at {latest}")
    return timestamped


def run_apify_actor(token: str, keyword: str) -> list[JobRecord]:
    params = urllib.parse.urlencode({"token": token})
    url = f"https://api.apify.com/v2/acts/{APIFY_ACTOR}/run-sync-get-dataset-items?{params}"
    payload = {
        "keywords": keyword,
        "location": SEARCH_LOCATION,
        "publishedAt": "past24Hours",
        "maxItems": MAX_ITEMS_PER_TITLE,
        "fetchDetails": True,
    }

    request = urllib.request.Request(
        url=url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            raw = response.read().decode("utf-8")
            items = json.loads(raw)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Apify request failed for '{keyword}' ({exc.code}): {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error while fetching '{keyword}': {exc.reason}") from exc

    if not isinstance(items, list):
        raise RuntimeError(f"Unexpected response for '{keyword}': {items}")

    return [normalize_job(item, keyword) for item in items if isinstance(item, dict)]


class JobSearchApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("1180x700")
        self.root.minsize(980, 620)

        self.config = load_config()
        self.results: list[JobRecord] = []
        self.worker_queue: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.fetch_in_progress = False

        self.token_var = tk.StringVar(value=get_saved_token())
        self.status_var = tk.StringVar(value="Enter your Apify token and click Fetch Jobs.")

        self._build_ui()
        self._poll_worker_queue()

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        controls = ttk.Frame(self.root, padding=16)
        controls.grid(row=0, column=0, sticky="ew")
        controls.columnconfigure(1, weight=1)

        ttk.Label(controls, text="Apify Token").grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.token_entry = ttk.Entry(controls, textvariable=self.token_var, show="*", width=50)
        self.token_entry.grid(row=0, column=1, sticky="ew")

        self.fetch_button = ttk.Button(controls, text="Fetch Jobs", command=self.start_fetch)
        self.fetch_button.grid(row=0, column=2, padx=(12, 0))

        self.export_button = ttk.Button(controls, text="Export CSV", command=self.export_csv)
        self.export_button.grid(row=0, column=3, padx=(8, 0))

        ttk.Label(
            controls,
            text=(
                "Searches: Site Reliability Engineer, Senior Manager, Director, "
                "Vice President, Scrum Master | Location: San Francisco, CA | Posted: Last 24 hours"
            ),
            wraplength=1000,
        ).grid(row=1, column=0, columnspan=4, sticky="w", pady=(10, 0))

        ttk.Label(
            controls,
            text="Up to 50 jobs are requested per title with full details enabled for experience parsing.",
        ).grid(row=2, column=0, columnspan=4, sticky="w", pady=(4, 0))

        table_frame = ttk.Frame(self.root, padding=(16, 0, 16, 8))
        table_frame.grid(row=1, column=0, sticky="nsew")
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        columns = (
            "search_title",
            "job_title",
            "company_name",
            "location",
            "seniority_level",
            "years_of_experience",
            "posted_at",
            "job_url",
        )
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings")
        headings = {
            "search_title": "Search Title",
            "job_title": "Job Title",
            "company_name": "Company Name",
            "location": "Location",
            "seniority_level": "Seniority Level",
            "years_of_experience": "Years of Experience",
            "posted_at": "Posted At",
            "job_url": "Job URL",
        }
        widths = {
            "search_title": 170,
            "job_title": 240,
            "company_name": 190,
            "location": 160,
            "seniority_level": 120,
            "years_of_experience": 130,
            "posted_at": 130,
            "job_url": 260,
        }
        for column in columns:
            self.tree.heading(column, text=headings[column])
            self.tree.column(column, width=widths[column], anchor="w")

        y_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        x_scroll = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        self.tree.bind("<Double-1>", self.open_selected_url)

        status_bar = ttk.Label(self.root, textvariable=self.status_var, padding=(16, 8))
        status_bar.grid(row=2, column=0, sticky="ew")

    def start_fetch(self) -> None:
        if self.fetch_in_progress:
            return

        token = self.token_var.get().strip()
        if not token:
            messagebox.showwarning("Missing Token", "Enter a valid Apify token before fetching jobs.")
            return

        set_saved_token(token)

        self.fetch_in_progress = True
        self.fetch_button.state(["disabled"])
        self.results = []
        self.clear_table()
        self.status_var.set("Starting LinkedIn job fetch...")

        worker = threading.Thread(target=self.fetch_jobs_worker, args=(token,), daemon=True)
        worker.start()

    def fetch_jobs_worker(self, token: str) -> None:
        try:
            all_results = fetch_all_jobs(token, status_callback=lambda text: self.worker_queue.put(("status", text)))
            self.worker_queue.put(("done", all_results))
        except Exception as exc:  # noqa: BLE001
            self.worker_queue.put(("error", f"{exc}\n\n{traceback.format_exc()}"))

    def _poll_worker_queue(self) -> None:
        try:
            while True:
                event, payload = self.worker_queue.get_nowait()
                if event == "status":
                    self.status_var.set(str(payload))
                elif event == "done":
                    self.finish_fetch(payload)
                elif event == "error":
                    self.handle_fetch_error(str(payload))
        except queue.Empty:
            pass

        self.root.after(150, self._poll_worker_queue)

    def finish_fetch(self, results: list[JobRecord]) -> None:
        self.fetch_in_progress = False
        self.fetch_button.state(["!disabled"])
        self.results = results
        self.populate_table(results)
        self.status_var.set(f"Fetched {len(results)} jobs across {len(SEARCH_TITLES)} search titles.")

    def handle_fetch_error(self, error_message: str) -> None:
        self.fetch_in_progress = False
        self.fetch_button.state(["!disabled"])
        self.status_var.set("Job fetch failed. See the error dialog for details.")
        messagebox.showerror("Fetch Failed", error_message)

    def populate_table(self, results: list[JobRecord]) -> None:
        self.clear_table()
        for record in results:
            self.tree.insert("", "end", values=tuple(asdict(record).values()))

    def clear_table(self) -> None:
        for item_id in self.tree.get_children():
            self.tree.delete(item_id)

    def export_csv(self) -> None:
        if not self.results:
            messagebox.showinfo("No Results", "Fetch jobs first, then export the results to CSV.")
            return

        default_name = "linkedin_jobs_san_francisco.csv"
        file_path = filedialog.asksaveasfilename(
            title="Export Results to CSV",
            defaultextension=".csv",
            initialfile=default_name,
            filetypes=[("CSV files", "*.csv")],
        )
        if not file_path:
            return

        with open(file_path, "w", newline="", encoding="utf-8") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=list(asdict(self.results[0]).keys()))
            writer.writeheader()
            for record in self.results:
                writer.writerow(asdict(record))

        self.status_var.set(f"Exported {len(self.results)} jobs to {file_path}")

    def open_selected_url(self, _event: Any) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        values = self.tree.item(selection[0], "values")
        if not values:
            return
        url = values[7]
        if not url:
            return
        import webbrowser

        webbrowser.open(url)


def main() -> None:
    parser = argparse.ArgumentParser(description="LinkedIn job search app powered by Apify.")
    parser.add_argument("--headless", action="store_true", help="Run the scraper without opening the desktop UI.")
    parser.add_argument("--set-token", dest="set_token", help="Save the Apify token locally for the UI and scheduler.")
    parser.add_argument("--output-dir", help="Directory where headless CSV exports should be written.")
    args = parser.parse_args()

    if args.set_token:
        set_saved_token(args.set_token)
        print(f"Saved Apify token to {CONFIG_PATH}")
        return

    if args.headless:
        output_dir = Path(args.output_dir).expanduser() if args.output_dir else None
        run_headless_fetch(output_dir)
        return

    root = tk.Tk()
    try:
        root.iconname("Job App")
    except tk.TclError:
        pass
    app = JobSearchApp(root)
    app.root.mainloop()


if __name__ == "__main__":
    main()
