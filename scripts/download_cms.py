#!/usr/bin/env python3
"""Download CMS source files and write Texas extracts.

The script first asks the Provider Data Catalog metastore for the current CSV
URL, then downloads that file. If the CSV host blocks the request, it falls
back to the public datastore API (1,500 rows per page). FY 2026 HRRP payment
files come from CMS.gov.

If a live download fails and a committed Texas extract is already on disk, the
script keeps the committed file and records that fact in the manifest. It never
invents rows.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import shutil
import signal
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
FULL = RAW / "full"
MANIFEST = RAW / "download_manifest.json"

USER_AGENT = (
    "Mozilla/5.0 (compatible; texas-hospital-readmissions/1.0; "
    "+https://github.com/chooseyourtacoday/texas-hospital-readmissions)"
)

DATASETS = {
    "hrrp": {
        "id": "9n3s-kdb3",
        "title": "Hospital Readmissions Reduction Program",
        "landing": "https://data.cms.gov/provider-data/dataset/9n3s-kdb3",
        "texas_file": "texas_hrrp.csv",
        "state_field_csv": "State",
        "state_field_api": "state",
    },
    "hospital_general_information": {
        "id": "xubh-q36u",
        "title": "Hospital General Information",
        "landing": "https://data.cms.gov/provider-data/dataset/xubh-q36u",
        "texas_file": "texas_hospital_general_information.csv",
        "state_field_csv": "State",
        "state_field_api": "state",
    },
    "hcahps": {
        "id": "dgck-syfz",
        "title": "Patient survey (HCAHPS) - Hospital",
        "landing": "https://data.cms.gov/provider-data/dataset/dgck-syfz",
        "texas_file": "texas_hcahps.csv",
        "state_field_csv": "State",
        "state_field_api": "state",
    },
}

FOOTNOTE_DATASET_ID = "y9us-9xdf"
METASTORE = "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/{dataset_id}?show-reference-ids=false"
DATASTORE = "https://data.cms.gov/provider-data/api/1/datastore/query/{dataset_id}/0"
FY2026_ZIP_URLS = [
    "https://www.cms.gov/files/zip/fy2026-hospital-readmissions-reduction-program-supplemental-data-file.zip",
    "https://www.cms.gov/files/zip/fy-2026-ipps-final-rule-hospital-readmissions-reduction-program-supplemental-data-file.zip",
]
FY2026_PAGE = (
    "https://www.cms.gov/medicare/payment/prospective-payment-systems/"
    "acute-inpatient-pps/fy-2026-ipps-final-rule-home-page"
)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def http_get(url: str, timeout: int = 120) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urlopen(request, timeout=timeout) as response:
        return response.read()


def http_get_json(url: str, timeout: int = 120) -> Any:
    return json.loads(http_get(url, timeout=timeout).decode("utf-8"))


def chrome_available() -> bool:
    return shutil.which("google-chrome") is not None or shutil.which("google-chrome-stable") is not None


def chrome_get_json(url: str) -> Any:
    """Fetch JSON through headless Chrome when urllib is blocked (HTTP 403)."""
    chrome = shutil.which("google-chrome") or shutil.which("google-chrome-stable")
    if not chrome:
        raise RuntimeError("Chrome is not installed")
    tmp_dir = ROOT / "data" / "raw" / ".chrome_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    html_path = tmp_dir / "page.html"
    err_path = tmp_dir / "page.err"
    profile = tmp_dir / "profile"
    if html_path.exists():
        html_path.unlink()
    command = [
        chrome,
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        f"--user-data-dir={profile}",
        "--virtual-time-budget=20000",
        "--dump-dom",
        url,
    ]
    with html_path.open("w", encoding="utf-8") as stdout, err_path.open("w", encoding="utf-8") as stderr:
        process = subprocess.Popen(command, stdout=stdout, stderr=stderr)
        deadline = time.time() + 40
        last_size = 0
        stable = 0
        while time.time() < deadline:
            size = html_path.stat().st_size if html_path.exists() else 0
            if size > 80 and size == last_size:
                stable += 1
                if stable >= 3:
                    break
            else:
                stable = 0
            last_size = size
            if process.poll() is not None:
                break
            time.sleep(0.2)
        if process.poll() is None:
            process.send_signal(signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
    html = html_path.read_text(encoding="utf-8")
    start = html.find("{")
    end = html.rfind("}")
    if start < 0 or end < 0:
        raise RuntimeError(f"Chrome did not return JSON for {url}")
    return json.loads(html[start : end + 1])


def get_json(url: str) -> Any:
    try:
        return http_get_json(url)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
        if chrome_available():
            return chrome_get_json(url)
        raise


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def filter_texas_csv(raw_bytes: bytes, state_field: str) -> tuple[list[str], list[dict[str, str]]]:
    text = raw_bytes.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise ValueError("CSV has no header row")
    fieldnames = list(reader.fieldnames)
    if state_field not in fieldnames:
        raise ValueError(f"Expected column {state_field!r} in {fieldnames}")
    rows = [row for row in reader if (row.get(state_field) or "").strip().upper() == "TX"]
    return fieldnames, rows


def metastore_csv_url(dataset_id: str) -> str:
    payload = get_json(METASTORE.format(dataset_id=dataset_id))
    distributions = payload.get("distribution") or []
    for item in distributions:
        data = item.get("data") if isinstance(item, dict) else None
        if isinstance(data, dict) and data.get("downloadURL"):
            return data["downloadURL"]
        if isinstance(item, dict) and item.get("downloadURL"):
            return item["downloadURL"]
    raise RuntimeError(f"No downloadURL in metastore record for {dataset_id}")


def datastore_texas_rows(dataset_id: str) -> tuple[list[str], list[dict[str, str]], int]:
    rows: list[dict[str, str]] = []
    offset = 0
    expected = None
    fieldnames: list[str] | None = None
    while True:
        query = urlencode(
            {
                "limit": 1500,
                "offset": offset,
                "results": "true",
                "count": "true",
                "conditions[0][property]": "state",
                "conditions[0][value]": "TX",
                "conditions[0][operator]": "=",
            }
        )
        payload = get_json(f"{DATASTORE.format(dataset_id=dataset_id)}?{query}")
        batch = payload.get("results") or []
        if expected is None:
            expected = payload.get("count")
        if not batch:
            break
        if fieldnames is None:
            fieldnames = list(batch[0].keys())
        rows.extend(batch)
        offset += len(batch)
        if expected is not None and offset >= int(expected):
            break
        if len(batch) < 1500:
            break
        time.sleep(0.15)
    if fieldnames is None:
        raise RuntimeError(f"Datastore API returned no Texas rows for {dataset_id}")
    if expected is not None and len(rows) != int(expected):
        raise RuntimeError(
            f"Datastore row count mismatch for {dataset_id}: got {len(rows)}, expected {expected}"
        )
    return fieldnames, rows, int(expected or len(rows))


def download_provider_dataset(key: str, spec: dict[str, str]) -> dict[str, Any]:
    texas_path = RAW / spec["texas_file"]
    record: dict[str, Any] = {
        "dataset_id": spec["id"],
        "title": spec["title"],
        "landing_page": spec["landing"],
        "retrieved_at_utc": utc_now(),
        "status": "failed",
        "method": None,
        "source_url": None,
        "texas_rows": None,
        "texas_file": str(texas_path.relative_to(ROOT)),
        "notes": [],
    }
    FULL.mkdir(parents=True, exist_ok=True)

    try:
        csv_url = metastore_csv_url(spec["id"])
        record["source_url"] = csv_url
        raw_bytes = http_get(csv_url)
        full_path = FULL / f"{key}.csv"
        full_path.write_bytes(raw_bytes)
        fieldnames, texas_rows = filter_texas_csv(raw_bytes, spec["state_field_csv"])
        write_csv(texas_path, texas_rows, fieldnames)
        record.update(
            {
                "status": "downloaded",
                "method": "metastore_csv",
                "full_file_sha256": sha256_bytes(raw_bytes),
                "full_file_bytes": len(raw_bytes),
                "texas_rows": len(texas_rows),
                "texas_sha256": sha256_file(texas_path),
            }
        )
        return record
    except (HTTPError, URLError, TimeoutError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        record["notes"].append(f"CSV download failed: {type(exc).__name__}: {exc}")

    try:
        fieldnames, texas_rows, expected = datastore_texas_rows(spec["id"])
        write_csv(texas_path, texas_rows, fieldnames)
        record.update(
            {
                "status": "downloaded",
                "method": "datastore_api_texas_filter",
                "source_url": DATASTORE.format(dataset_id=spec["id"]),
                "texas_rows": len(texas_rows),
                "api_count": expected,
                "texas_sha256": sha256_file(texas_path),
            }
        )
        return record
    except (HTTPError, URLError, TimeoutError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        record["notes"].append(f"Datastore API download failed: {type(exc).__name__}: {exc}")

    if texas_path.exists():
        with texas_path.open(newline="", encoding="utf-8") as handle:
            texas_rows = list(csv.DictReader(handle))
        record.update(
            {
                "status": "used_committed_extract",
                "method": "committed_texas_extract",
                "texas_rows": len(texas_rows),
                "texas_sha256": sha256_file(texas_path),
            }
        )
        record["notes"].append(
            "Live CMS download failed in this environment. The committed Texas extract was left unchanged."
        )
        return record

    record["notes"].append("No committed Texas extract was available.")
    return record


def download_footnotes() -> dict[str, Any]:
    path = RAW / "cms_footnote_crosswalk.csv"
    record: dict[str, Any] = {
        "dataset_id": FOOTNOTE_DATASET_ID,
        "title": "CMS footnote crosswalk",
        "retrieved_at_utc": utc_now(),
        "status": "failed",
        "file": str(path.relative_to(ROOT)),
        "notes": [],
    }
    try:
        query = urlencode({"limit": 1500, "offset": 0, "results": "true", "count": "true"})
        payload = get_json(f"{DATASTORE.format(dataset_id=FOOTNOTE_DATASET_ID)}?{query}")
        rows = payload.get("results") or []
        if not rows:
            raise RuntimeError("Footnote crosswalk API returned no rows")
        write_csv(path, rows, ["footnote", "footnote_text"])
        record.update(
            {
                "status": "downloaded",
                "method": "datastore_api",
                "source_url": DATASTORE.format(dataset_id=FOOTNOTE_DATASET_ID),
                "rows": len(rows),
                "sha256": sha256_file(path),
            }
        )
        return record
    except (HTTPError, URLError, TimeoutError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        record["notes"].append(f"Footnote download failed: {type(exc).__name__}: {exc}")
    if path.exists():
        record.update({"status": "used_committed_extract", "method": "committed_file", "sha256": sha256_file(path)})
        record["notes"].append("Kept the committed footnote crosswalk.")
    return record


def download_fy2026_supplemental() -> dict[str, Any]:
    dest_dir = RAW / "fy2026_hrrp_supplemental"
    dest_dir.mkdir(parents=True, exist_ok=True)
    zip_path = dest_dir / "fy2026_hrrp_supplemental_file.zip"
    record: dict[str, Any] = {
        "title": "FY 2026 IPPS HRRP Supplemental Data File",
        "landing_page": FY2026_PAGE,
        "retrieved_at_utc": utc_now(),
        "status": "failed",
        "notes": [],
    }
    last_error = None
    for url in FY2026_ZIP_URLS:
        try:
            raw = http_get(url)
            if not raw.startswith(b"PK"):
                raise RuntimeError(f"{url} did not return a zip file")
            zip_path.write_bytes(raw)
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                archive.extractall(dest_dir)
                names = archive.namelist()
            record.update(
                {
                    "status": "downloaded",
                    "method": "cms_zip",
                    "source_url": url,
                    "zip_bytes": len(raw),
                    "zip_sha256": sha256_bytes(raw),
                    "extracted_files": names,
                }
            )
            return record
        except (HTTPError, URLError, TimeoutError, RuntimeError, zipfile.BadZipFile) as exc:
            last_error = f"{url}: {type(exc).__name__}: {exc}"
            record["notes"].append(last_error)

    txt_path = dest_dir / "FR FY 2026.txt"
    if txt_path.exists() and zip_path.exists():
        record.update(
            {
                "status": "used_committed_extract",
                "method": "committed_file",
                "zip_sha256": sha256_file(zip_path),
            }
        )
        record["notes"].append("Live FY 2026 download failed. Kept the committed supplemental file.")
        return record

    record["notes"].append(last_error or "FY 2026 supplemental file was not obtained.")
    return record


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {
        "project": "texas-hospital-readmissions",
        "retrieved_at_utc": utc_now(),
        "geography_filter": "Texas (State = TX) for Provider Data Catalog extracts",
        "sources": {},
    }

    failures = 0
    for key, spec in DATASETS.items():
        print(f"Downloading {spec['title']} ({spec['id']})...")
        record = download_provider_dataset(key, spec)
        manifest["sources"][key] = record
        print(f"  {record['status']} via {record['method']}: {record.get('texas_rows')} Texas rows")
        if record["status"] == "failed":
            failures += 1

    print("Downloading CMS footnote crosswalk...")
    manifest["sources"]["footnotes"] = download_footnotes()
    print(f"  {manifest['sources']['footnotes']['status']}")

    print("Downloading FY 2026 HRRP supplemental file...")
    manifest["sources"]["fy2026_hrrp_supplemental"] = download_fy2026_supplemental()
    print(f"  {manifest['sources']['fy2026_hrrp_supplemental']['status']}")
    if manifest["sources"]["fy2026_hrrp_supplemental"]["status"] == "failed":
        failures += 1

    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {MANIFEST.relative_to(ROOT)}")
    if failures:
        print(f"{failures} required source(s) failed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
