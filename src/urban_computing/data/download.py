"""Stream the study inputs into immutable raw files and verify their manifest."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZipFile

_ARCHIVE = "https://archive.opentransportdata.swiss/istdaten"
_SERVICE_NAME = "actual-date-swiss-service-point.csv"
# The portal republishes this daily export under new resource ids (38ae9c04-… until
# 4 Dec, cda514e2-… until 6 Dec, both now 404); this one checked on 6 Dec 2026.
_SERVICE_URL = (
    "https://data.opentransportdata.swiss/dataset/39e5f264-257a-4f3f-bccc-5322c37058c5/"
    "resource/7295b149-ab77-4e6e-bda1-668e2cf3dd21/download/" + _SERVICE_NAME
)
# Official timetable 2026 in HRDF, release of 29 Sep 2026 (UC-076, D-033). Pinned: a file
# with another checksum is rejected. Dataset "Timetable 2026 (HRDF) Format 5.4".
HRDF_NAME = "OeV_Sammlung_CH_HRDF_5_40_41_2026_20260929_215538.zip"
HRDF_URL = (
    "https://data.opentransportdata.swiss/dataset/ada89f1d-4483-4ae7-ae4e-b01e13dbf196/"
    "resource/f35c3896-a851-4930-a1fe-bebd8dff9de7/download/"
    "oev_sammlung_ch_hrdf_5_40_41_2026_20260929_215538.zip"
)
HRDF_SHA256 = "9eb55a710315016c1599abcf84ea7498712e7334da7299bc277260d9745ff869"
HRDF_BYTES = 554_547_470
HRDF_RELEASE = "2026-09-29"
_SOURCE = "opentransportdata.swiss"
_TERMS = "Open use. Must provide the source."
_BUFFER_BYTES = 1024 * 1024
# The portal answers 403 to Python's default client; identify the project honestly.
_USER_AGENT = "urban-computing-study/1.0 (+https://github.com/Nikhil5hetty/urban-computing)"


# D-040 (UC-099): months without a monthly archive yet (the current month) come from the
# daily files of the "ist-daten-v2" dataset, listed by the opendata.swiss catalogue API
# (the portal API answers 403; the catalogue answers plain clients).
CATALOGUE_API = "https://ckan.opendata.swiss/api/3/action/package_show?id="
IST_DATASET = "ist-daten-v2"
_DAILY_URLS: dict[str, str] = {}  # catalogue file name (lower case) -> its source URL


def catalogue_resources(dataset: str) -> list[dict]:
    """The resources of an opendata.swiss dataset (catalogue API): [{name, url, ...}]."""
    request = Request(CATALOGUE_API + dataset, headers={"User-Agent": _USER_AGENT})
    with urlopen(request, timeout=60) as response:
        payload = json.load(response)
    if not payload.get("success"):
        raise OSError(f"catalogue: dataset {dataset!r} not found")
    out = []
    for r in payload["result"]["resources"]:
        name = r.get("name")
        if isinstance(name, dict):
            name = name.get("en") or next(iter(name.values()), None)
        out.append({**r, "name": name or str(r.get("url", "")).rsplit("/", 1)[-1]})
    return out


def daily_files(resources: list[dict]) -> dict[str, str]:
    """{'YYYY-MM-DD': url} of the daily Ist-Daten CSVs among catalogue resources."""
    out = {}
    for r in resources:
        m = re.match(r"(\d{4}-\d{2}-\d{2})_istdaten\.csv$", str(r["name"]), re.IGNORECASE)
        if m and r.get("url"):
            out[m[1]] = str(r["url"])
    return out


def newest_release(dataset: str, pattern: str = r"\.zip$") -> dict:
    """The newest resource of a catalogue dataset whose name matches `pattern` (release date
    in the HRDF file name, e.g. ..._2027_20261211_212803.zip, sorts by name)."""
    candidates = [r for r in catalogue_resources(dataset) if re.search(pattern, r["name"])]
    if not candidates:
        raise OSError(f"catalogue: no file matching {pattern!r} in {dataset!r}")
    return max(candidates, key=lambda r: r["name"])


def download_release(raw_dir: Path, release: dict, folder: str = "hrdf") -> Path:
    """Fetch one catalogue file (e.g. an HRDF release) into raw_dir/folder/ unless it is
    there; read-only like every raw file; its URL is recorded for `write_manifest`."""
    name = str(release["name"])
    target = raw_dir / folder / name
    _DAILY_URLS[name.lower()] = str(release["url"])
    if target.exists():
        return target
    data_dir = raw_dir.parent
    data_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".release-", dir=data_dir) as tmp:
        staged = Path(tmp) / name
        _fetch(str(release["url"]), staged)
        _publish(staged, target, None)
    return target


def _archive_url(month: str) -> str:
    return f"{_ARCHIVE}/{month[:4]}/ist-daten-v2-{month}.zip"


def _fetch(url: str, target: Path) -> None:
    request = Request(url, headers={"User-Agent": _USER_AGENT})
    with urlopen(request, timeout=120) as response, target.open("xb") as output:
        shutil.copyfileobj(response, output, _BUFFER_BYTES)
        size = response.headers.get("Content-Length")
    if size is not None and target.stat().st_size != int(size):
        raise OSError(f"Incomplete download from {url}")


def _sha256(path: Path) -> str:
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def _entries(manifest_path: Path) -> dict[str, dict]:
    if not manifest_path.exists():
        return {}
    entries = json.loads(manifest_path.read_text(encoding="utf-8"))["files"]
    return {entry["path"]: entry for entry in entries}


def _matches(path: Path, entry: dict) -> bool:
    return (
        path.is_file()
        and path.stat().st_size == entry["bytes"]
        and _sha256(path) == entry["sha256"]
    )


def _verified(target: Path, data_dir: Path, entries: dict[str, dict]) -> bool:
    entry = entries.get(target.relative_to(data_dir).as_posix())
    if entry is None or not target.exists():
        return False
    if not _matches(target, entry):
        raise ValueError(f"Checksum mismatch in existing raw file: {target}")
    if target.stat().st_mode & 0o222:
        raise ValueError(f"Existing raw file is writable: {target}")
    return True


def _publish(staged: Path, target: Path, expected: dict | None) -> None:
    if expected is not None and not _matches(staged, expected):
        raise ValueError(f"Downloaded data differs from the manifest: {target}")
    staged.chmod(0o444)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        target.hardlink_to(staged)
    except FileExistsError:
        if not target.is_file() or _sha256(staged) != _sha256(target):
            raise ValueError(f"Existing raw file differs from source: {target}") from None
        if target.stat().st_mode & 0o222:
            raise ValueError(f"Existing raw file is writable: {target}") from None


def download_ist_daten(
    start: date, end: date, raw_dir: Path, dry_run: bool = False, workers: int = 1
) -> list[Path]:
    """Download inclusive daily CSVs and their ZIPs into raw_dir; return the CSV paths.

    A dry run prints one archive URL per month and returns canonical lookup paths.
    Downloads preserve the actual ZIP member basename, including its original casing.
    A month without a monthly archive yet (404) is taken from the daily files of the
    catalogue (D-040). `workers`: months fetched in parallel threads (UC-099).
    """
    if end < start:
        raise ValueError("Period end must be on or after its start")
    directory = raw_dir / "ist-daten"
    months: dict[str, list[str]] = {}
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        months.setdefault(day.isoformat()[:7], []).append(f"{day.isoformat()}_istdaten.csv")
    if dry_run:
        for month in months:
            print(_archive_url(month))
        return [directory / name for names in months.values() for name in names]

    data_dir = raw_dir.parent
    data_dir.mkdir(parents=True, exist_ok=True)
    entries = _entries(data_dir / "MANIFEST.json")

    def one(month: str) -> list[Path]:
        try:
            return _download_month(month, months[month], directory, data_dir, entries)
        except HTTPError as error:
            if error.code != 404:
                raise
            return _download_daily(months[month], directory, data_dir, entries)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = list(pool.map(one, list(months)))
    return [path for paths in results for path in paths]


def _download_month(
    month: str, names: list[str], directory: Path, data_dir: Path, entries: dict
) -> list[Path]:
    """One month from its archive (fetched unless a verified copy exists)."""
    downloaded = []
    url = _archive_url(month)
    archive = directory / url.rsplit("/", 1)[-1]
    have_archive = _verified(archive, data_dir, entries)
    with TemporaryDirectory(prefix=".ist-daten-", dir=data_dir) as tmp:
        staging = Path(tmp)
        zip_path = archive if have_archive else staging / archive.name
        if not have_archive:
            _fetch(url, zip_path)
        with ZipFile(zip_path) as bundle:
            wanted = set(names)
            members = {}
            for member in bundle.infolist():
                key = PurePosixPath(member.filename).name.lower()
                if key in wanted and not member.is_dir():
                    if key in members:
                        raise ValueError(f"Duplicate archive member: {key}")
                    members[key] = member
            if absent := wanted - members.keys():
                raise ValueError(f"Missing archive members: {', '.join(sorted(absent))}")
            missing = []
            for name in names:
                member = members[name]
                path = directory / PurePosixPath(member.filename).name
                downloaded.append(path)
                if _verified(path, data_dir, entries):
                    continue
                missing.append(path)
                with bundle.open(member) as src, (staging / path.name).open("xb") as dst:
                    shutil.copyfileobj(src, dst, _BUFFER_BYTES)
        if not have_archive:
            _publish(zip_path, archive, entries.get(archive.relative_to(data_dir).as_posix()))
        for path in missing:
            _publish(staging / path.name, path, entries.get(path.relative_to(data_dir).as_posix()))
    return downloaded


def _download_daily(names: list[str], directory: Path, data_dir: Path, entries: dict) -> list[Path]:
    """Days of a month without an archive, from the catalogue's daily files (D-040)."""
    urls = daily_files(catalogue_resources(IST_DATASET))
    missing = [n for n in names if n[:10] not in urls]
    if missing:
        raise ValueError(f"Not published yet (no archive, no daily file): {', '.join(missing)}")
    downloaded = []
    for name in names:
        url = urls[name[:10]]
        path = directory / url.rsplit("/", 1)[-1]
        _DAILY_URLS[path.name.lower()] = url
        downloaded.append(path)
        if _verified(path, data_dir, entries):
            continue
        with TemporaryDirectory(prefix=".ist-daten-", dir=data_dir) as tmp:
            staged = Path(tmp) / path.name
            _fetch(url, staged)
            _publish(staged, path, entries.get(path.relative_to(data_dir).as_posix()))
    return downloaded


SERVICE_DATASET = "service-point-v2"  # catalogue id of the atlas v2 exports (D-040)


def _catalogue_service_url() -> str:
    """The catalogue's current `actual-date-swiss-service-point.csv` URL (SERVICE_DATASET):
    the portal republishes this daily export under new resource ids, so a pinned link goes
    stale."""
    for r in catalogue_resources(SERVICE_DATASET):
        if str(r["name"]).lower() == _SERVICE_NAME and r.get("url"):
            return str(r["url"])
    raise OSError(f"no {_SERVICE_NAME} in the catalogue dataset {SERVICE_DATASET!r}")


def download_service_points(raw_dir: Path, dry_run: bool = False) -> Path:
    """Download the atlas v2 CSV under raw_dir and return its destination path."""
    target = raw_dir / "service-points" / _SERVICE_NAME
    if dry_run:
        print(_SERVICE_URL)
        return target
    data_dir = raw_dir.parent
    entries = _entries(data_dir / "MANIFEST.json")
    if not _verified(target, data_dir, entries):
        data_dir.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".service-points-", dir=data_dir) as tmp:
            staged = Path(tmp) / target.name
            try:
                _fetch(_SERVICE_URL, staged)
            except HTTPError as error:  # stale pinned link: the catalogue's current one
                if error.code != 404:
                    raise
                staged.unlink(missing_ok=True)
                url = _catalogue_service_url()
                _DAILY_URLS[target.name.lower()] = url
                _fetch(url, staged)
            _publish(staged, target, entries.get(target.relative_to(data_dir).as_posix()))
    return target


def download_hrdf(
    raw_dir: Path,
    dry_run: bool = False,
    source: Path | None = None,
    *,
    sha256: str = HRDF_SHA256,
) -> Path:
    """Fetch the pinned HRDF timetable zip into raw_dir/hrdf/ and return its path.

    `source`: a manually copied zip used instead of the download (e.g. when the cluster
    cannot reach the portal). Either way the file must have the pinned SHA-256, otherwise
    ValueError; it is published read-only like every raw file. An existing verified copy
    is kept. A dry run prints the URL.
    """
    target = raw_dir / "hrdf" / HRDF_NAME
    if dry_run:
        print(HRDF_URL)
        return target
    if target.exists():
        if _sha256(target) != sha256:
            raise ValueError(f"Checksum mismatch in existing raw file: {target}")
        return target
    data_dir = raw_dir.parent
    data_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".hrdf-", dir=data_dir) as tmp:
        staged = Path(tmp) / HRDF_NAME
        if source is not None:
            shutil.copyfile(source, staged)
        else:
            try:
                _fetch(HRDF_URL, staged)
            except OSError as error:
                raise OSError(
                    f"Cannot download {HRDF_URL} ({error}). Fetch it on a machine with access "
                    f"and pass it with `--hrdf-zip PATH` (make data-transfer-times "
                    f"HRDF_ZIP=PATH); it must have SHA-256 {sha256}."
                ) from error
        digest = _sha256(staged)
        if digest != sha256:
            raise ValueError(f"HRDF zip has SHA-256 {digest}, expected {sha256}")
        _publish(staged, target, None)
    return target


def write_manifest(files: list[Path], manifest_path: Path) -> None:
    """Write SHA-256, byte length, source URL and UTC publication time per raw file.

    Manifest paths are relative to the directory containing the manifest.
    """
    existing = _entries(manifest_path)
    data_dir = manifest_path.parent.resolve()
    # Preserve prior periods and include the monthly ZIPs corresponding to daily CSVs.
    selected = {path.resolve() for path in files}
    for path in files:
        if path.suffix.lower() == ".csv" and path.parent.name == "ist-daten":
            archive = path.with_name(f"ist-daten-v2-{path.name[:7]}.zip")
            if archive.is_file():
                selected.add(archive.resolve())
    for path in sorted(selected):
        relative = path.relative_to(data_dir).as_posix()
        if relative in existing:
            if not _matches(path, existing[relative]):
                raise ValueError(f"Checksum mismatch in existing raw file: {path}")
            continue
        stat = path.stat()
        if path.name == _SERVICE_NAME:
            url = _DAILY_URLS.get(path.name.lower(), _SERVICE_URL)
        elif path.name == HRDF_NAME:
            url = HRDF_URL
        elif path.suffix == ".zip":
            url = _archive_url(path.stem[-7:])
        elif path.name.lower() in _DAILY_URLS:  # D-040: catalogue files (daily CSVs, HRDF 2027)
            url = _DAILY_URLS[path.name.lower()]
        elif path.parent.name == "ist-daten" and path.name.lower() in _DAILY_URLS:
            url = _DAILY_URLS[path.name.lower()]  # D-040: daily file of the catalogue
        elif path.parent.name == "ist-daten":
            url = _archive_url(path.name[:7])
        else:
            raise ValueError(f"Unknown source for raw file: {path}")
        existing[relative] = {
            "path": relative,
            "url": url,
            "sha256": _sha256(path),
            "bytes": stat.st_size,
            "downloaded_at": datetime.fromtimestamp(stat.st_mtime, UTC).isoformat(),
        }

    manifest = {
        "files": [existing[key] for key in sorted(existing)],
        "source": _SOURCE,
        "terms": _TERMS,
    }
    with TemporaryDirectory(prefix=".manifest-", dir=data_dir) as tmp:
        staged = Path(tmp) / manifest_path.name
        staged.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        staged.replace(manifest_path)


def verify_manifest(manifest_path: Path) -> list[str]:
    """Return sorted manifest-relative paths of missing or mismatching files."""
    if not manifest_path.is_file():
        raise FileNotFoundError(manifest_path)
    entries = _entries(manifest_path)
    return [
        path
        for path, entry in sorted(entries.items())
        if not _matches(manifest_path.parent / path, entry)
    ]
