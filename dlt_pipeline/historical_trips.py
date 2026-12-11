"""Resumable loader for Capital Bikeshare's public historical trip archives."""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import logging
import os
import re
import shutil
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterator
from urllib.parse import unquote, urlparse
from xml.etree import ElementTree

import requests
from dlt_pipeline.contracts import validate_record
from dlt_pipeline.config import duckdb_path

LOG = logging.getLogger("vel_met.historical")
BUCKET = "https://capitalbikeshare-data.s3.amazonaws.com"
ARCHIVE_INDEX = "https://s3.amazonaws.com/capitalbikeshare-data/index.html"
DATA_DIR = Path(os.getenv("HISTORICAL_DATA_DIR", "data/historical"))
MANIFEST = DATA_DIR / "manifest.json"
TIMEOUT = (10, 120)

ALIASES = {
    "ride_id": ("ride_id", "trip_id"), "duration_seconds": ("duration", "duration_sec", "duration_seconds"),
    "started_at": ("started_at", "start_date", "start_time", "start date"),
    "ended_at": ("ended_at", "end_date", "end_time", "end date"),
    "start_station_name": ("start_station_name", "start station name", "start station", "from station name"),
    "start_station_id": ("start_station_id", "start station number", "from station id"),
    "end_station_name": ("end_station_name", "end station name", "end station", "to station name"),
    "end_station_id": ("end_station_id", "end station number", "to station id"),
    "member_type": ("member_type", "member type", "usertype", "user_type", "member_casual"),
}


def _column_map(headers: list[str]) -> dict[str, str]:
    normalized = {re.sub(r"[^a-z0-9]+", "_", h.strip().lower()).strip("_"): h for h in headers}
    result = {}
    for canonical, names in ALIASES.items():
        for name in names:
            key = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
            if key in normalized:
                result[canonical] = normalized[key]
                break
    return result


def normalize_row(row: dict[str, str], source_key: str, source_line: int) -> dict:
    mapping = _column_map(list(row))
    clean = {key: (row.get(source) or "").strip() or None for key, source in mapping.items()}
    if not clean.get("started_at"):
        raise ValueError("missing start timestamp")
    clean["started_at"] = _normalize_timestamp(clean["started_at"])
    if clean.get("ended_at"):
        clean["ended_at"] = _normalize_timestamp(clean["ended_at"])
    if not clean.get("ride_id"):
        # Legacy archives predate stable ride IDs; preserve source row lineage.
        clean["ride_id"] = hashlib.sha256(f"{source_key}:{source_line}".encode()).hexdigest()
    try:
        clean["duration_seconds"] = int(float(clean["duration_seconds"])) if clean.get("duration_seconds") else None
    except ValueError:
        clean["duration_seconds"] = None
    if clean["duration_seconds"] is None and clean.get("ended_at"):
        try:
            start = datetime.fromisoformat(clean["started_at"])
            end = datetime.fromisoformat(clean["ended_at"])
            clean["duration_seconds"] = max(int((end - start).total_seconds()), 0)
        except ValueError:
            pass
    clean.update(source_file=source_key, source_line_number=source_line)
    validate_record("historical_trips", clean)
    return clean


def _normalize_timestamp(value: str) -> str:
    value = value.strip()
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat(sep=" ")
    except ValueError:
        for fmt in ("%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M", "%m/%d/%Y %H:%M:%S %p", "%m/%d/%Y %I:%M:%S %p"):
            try:
                return datetime.strptime(value, fmt).isoformat(sep=" ")
            except ValueError:
                continue
    raise ValueError(f"unrecognized timestamp: {value}")


def list_archive_keys() -> list[str]:
    """Discover public bucket keys through S3 ListObjectsV2; no credentials required."""
    keys, token = [], None
    listing_error = None
    while True:
        params = {"list-type": "2", "max-keys": "1000"}
        if token:
            params["continuation-token"] = token
        try:
            response = requests.get(BUCKET, params=params, timeout=TIMEOUT)
            response.raise_for_status()
            root = ElementTree.fromstring(response.content)
        except (requests.RequestException, ElementTree.ParseError) as exc:
            listing_error = exc
            LOG.warning("S3 listing unavailable; trying public HTML index: %s", exc)
            break
        keys.extend(node.text for node in root.findall(".//{*}Contents/{*}Key") if node.text and node.text.lower().endswith(".zip"))
        truncated = root.findtext(".//{*}IsTruncated") == "true"
        if not truncated:
            break
        token = root.findtext(".//{*}NextContinuationToken")
        if not token:
            break
    if not keys:
        # The bucket's HTML index is a documented public fallback when list-objects is disabled.
        response = requests.get(ARCHIVE_INDEX, timeout=TIMEOUT)
        response.raise_for_status()
        links = re.findall(r'href=["\']([^"\']+\.zip(?:\?[^"\']*)?)["\']', response.text, flags=re.IGNORECASE)
        for link in links:
            path = unquote(urlparse(html.unescape(link)).path).lstrip("/")
            if path.lower().endswith(".zip"):
                keys.append(path)
        if not keys:
            detail = f" (S3 listing error: {listing_error})" if listing_error else ""
            raise RuntimeError("Public archive index exposed no ZIP keys; inspect the official System Data page" + detail)
    return sorted(keys)


def month_keys(keys: list[str], start: date, end: date) -> list[str]:
    """Keep archive keys whose year/month tokens intersect requested inclusive dates."""
    months = set()
    cursor = date(start.year, start.month, 1)
    while cursor <= end:
        months.add(cursor.strftime("%Y%m"))
        cursor = date(cursor.year + (cursor.month == 12), 1 if cursor.month == 12 else cursor.month + 1, 1)
    years = {m[:4] for m in months}
    return [key for key in keys if any(y in key for y in years) and (not re.search(r"20\d{4}", key) or any(m in key for m in months))]


def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {"files": {}}


def save_manifest(value: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temp = MANIFEST.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2), encoding="utf-8")
    temp.replace(MANIFEST)


def download_archive(key: str) -> tuple[Path, str]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    target = DATA_DIR / Path(key).name
    if target.exists():
        digest_builder = hashlib.sha256()
        with target.open("rb") as archive_file:
            for chunk in iter(lambda: archive_file.read(1024 * 1024), b""):
                digest_builder.update(chunk)
        digest = digest_builder.hexdigest()
        return target, digest
    head = requests.head(f"{BUCKET}/{key}", timeout=TIMEOUT, allow_redirects=True)
    head.raise_for_status()
    expected_bytes = int(head.headers.get("Content-Length", "0"))
    if not expected_bytes:
        raise RuntimeError(f"Archive size unavailable for {key}; refusing an unbounded download")
    max_file_bytes = int(os.getenv("MAX_ARCHIVE_BYTES", str(2 * 1024**3)))
    free_bytes = shutil.disk_usage(DATA_DIR).free
    if expected_bytes > max_file_bytes:
        raise RuntimeError(f"Archive {key} is {expected_bytes} bytes, above MAX_ARCHIVE_BYTES={max_file_bytes}")
    if expected_bytes + 512 * 1024**2 > free_bytes:
        raise RuntimeError(f"Insufficient free disk space for {key}: size={expected_bytes}, free={free_bytes}")
    response = requests.get(f"{BUCKET}/{key}", timeout=TIMEOUT, stream=True)
    response.raise_for_status()
    tmp = target.with_suffix(target.suffix + ".part")
    digest = hashlib.sha256()
    try:
        with tmp.open("wb") as out:
            for chunk in response.iter_content(1024 * 1024):
                if chunk:
                    digest.update(chunk)
                    out.write(chunk)
                    if out.tell() > max_file_bytes:
                        raise RuntimeError(f"Archive exceeded MAX_ARCHIVE_BYTES while downloading: {key}")
        if not zipfile.is_zipfile(tmp):
            raise ValueError(f"Downloaded archive is not a ZIP file: {key}")
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)
    return target, digest.hexdigest()


def iter_archive(path: Path, source_key: str, start: date | None = None, end: date | None = None,
                 stats: dict | None = None, quarantined: list | None = None) -> Iterator[dict]:
    with zipfile.ZipFile(path) as archive:
        csv_names = [
            n for n in archive.namelist()
            if n.lower().endswith(".csv")
            and not n.replace("\\", "/").startswith("__MACOSX/")
            and not Path(n).name.startswith("._")
        ]
        if not csv_names:
            raise ValueError(f"No CSV found in {source_key}")
        for name in csv_names:
            record_source = f"{source_key}::{name}"
            with archive.open(name) as binary:
                text = io.TextIOWrapper(binary, encoding="utf-8-sig", errors="replace", newline="")
                reader = csv.DictReader(text)
                if not reader.fieldnames:
                    continue
                rows_scanned = 0
                for line_number, row in enumerate(reader, start=2):
                    rows_scanned += 1
                    if stats is not None:
                        stats["raw_rows"] = stats.get("raw_rows", 0) + 1
                    if rows_scanned % 50000 == 0:
                        LOG.info("Scanned %s rows=%d", source_key, rows_scanned)
                    try:
                        normalized = normalize_row(row, record_source, line_number)
                        trip_day = datetime.fromisoformat(normalized["started_at"]).date()
                        if (start is None or trip_day >= start) and (end is None or trip_day <= end):
                            yield normalized
                    except (ValueError, KeyError) as exc:
                        LOG.warning("Rejected %s:%d (%s)", source_key, line_number, exc)
                        if stats is not None:
                            stats["rejected_rows"] = stats.get("rejected_rows", 0) + 1
                        rejected_at = datetime.now(timezone.utc).isoformat()
                        rejected_record = {"record_id": hashlib.sha256(f"{record_source}:{line_number}".encode()).hexdigest(),
                            "source_name": "capital_bikeshare_trips", "source_file": record_source,
                            "source_line_number": line_number, "raw_payload": row,
                            "rejection_reason": str(exc), "rejected_at": rejected_at}
                        if quarantined is not None:
                            quarantined.append(rejected_record)
                        quarantine_path = DATA_DIR / "quarantine_records.jsonl"
                        with quarantine_path.open("a", encoding="utf-8") as sink:
                            sink.write(json.dumps(rejected_record, default=str) + "\n")


def backfill(start: date, end: date) -> dict:
    if end < start:
        raise ValueError("end date must be on or after start date")
    keys = month_keys(list_archive_keys(), start, end)
    if not keys:
        raise RuntimeError(f"No public archive keys found for {start}..{end}")
    import dlt
    manifest = load_manifest()
    stats = {"files": 0, "rows": 0, "skipped": 0, "raw_rows": 0, "rejected_rows": 0}
    destination = dlt.destinations.duckdb(credentials=duckdb_path())
    pipeline = dlt.pipeline(pipeline_name="vel_met_historical", destination=destination, dataset_name="raw_data")
    for key in keys:
        entry = manifest["files"].get(key, {})
        if entry.get("sha256") and any(
            date.fromisoformat(r[0]) <= start and date.fromisoformat(r[1]) >= end
            for r in entry.get("loaded_ranges", [])
        ):
            stats["skipped"] += 1
            continue
        path, digest = download_archive(key)
        prior_ranges = entry.get("loaded_ranges", []) if entry.get("sha256") == digest else []
        manifest["files"][key] = {"status": "loading", "sha256": digest,
            "downloaded_at": datetime.now(timezone.utc).isoformat(), "loaded_ranges": prior_ranges}
        save_manifest(manifest)
        count = 0
        file_stats = {"raw_rows": 0, "rejected_rows": 0}
        quarantine_rows: list[dict] = []
        def rows():
            nonlocal count
            for record in iter_archive(path, key, start, end, file_stats, quarantine_rows):
                count += 1
                yield record
        info = pipeline.run(rows(), table_name="capital_bikeshare_trips", write_disposition="merge", primary_key="ride_id")
        if quarantine_rows:
            pipeline.run(quarantine_rows, table_name="quarantine_records", write_disposition="merge", primary_key="record_id")
        prior_ranges = manifest["files"][key].get("loaded_ranges", [])
        if [start.isoformat(), end.isoformat()] not in prior_ranges:
            prior_ranges.append([start.isoformat(), end.isoformat()])
        manifest["files"][key].update(status="loaded", accepted_rows=count, rejected_rows=file_stats["rejected_rows"],
                                       raw_rows=file_stats["raw_rows"], loaded_ranges=prior_ranges, load_info=str(info))
        save_manifest(manifest)
        stats["files"] += 1
        stats["rows"] += count
        stats["raw_rows"] += file_stats["raw_rows"]
        stats["rejected_rows"] += file_stats["rejected_rows"]
        LOG.info("Loaded %s rows=%d", key, count)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-date", required=True, type=date.fromisoformat)
    parser.add_argument("--end-date", required=True, type=date.fromisoformat)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(json.dumps(backfill(args.start_date, args.end_date), indent=2))


if __name__ == "__main__":
    main()
