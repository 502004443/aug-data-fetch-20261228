from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import zipfile

SOURCES = [
    {
        "source_id": "AUG_OBJECTS",
        "drive_file_id": "1ibXXBSxPekuOwmJJEfocVdGkJNhipOff",
        "source_url": "https://drive.google.com/file/d/1ibXXBSxPekuOwmJJEfocVdGkJNhipOff/view?usp=sharing",
        "download_as": "object_annotations.bin",
    },
    {
        "source_id": "AUG_ATTRIBUTES_RELATIONS",
        "drive_file_id": "1wHVMlJaMcv97PZaP8eDFZt7lt4cfNifL",
        "source_url": "https://drive.google.com/file/d/1wHVMlJaMcv97PZaP8eDFZt7lt4cfNifL/view?usp=sharing",
        "download_as": "attribute_relation_annotations.bin",
    },
]
OUT = Path("downloads")
OUT.mkdir(exist_ok=True)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_file(path):
    record = {
        "actual_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
        "magic_hex": path.read_bytes()[:16].hex(),
    }
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            record["container"] = "zip"
            record["archive_member_count"] = len(archive.infolist())
            record["archive_members"] = [
                {"name": info.filename, "bytes": info.file_size}
                for info in archive.infolist()[:100]
            ]
        return record
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        record["container"] = "json"
        record["json_parse_ok"] = True
        record["top_level_type"] = type(data).__name__
        record["top_level_keys"] = list(data) if isinstance(data, dict) else []
        record["top_level_length"] = len(data) if isinstance(data, (dict, list)) else None
    except Exception as exc:
        record["container"] = "unknown"
        record["json_parse_ok"] = False
        record["json_error"] = f"{type(exc).__name__}: {exc}"
    return record


manifest = []
for source in SOURCES:
    target = OUT / source["download_as"]
    subprocess.run([sys.executable, "-m", "gdown", "--fuzzy", source["source_url"], "-O", str(target)], check=True)
    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError(f"Download failed or empty: {source['source_id']}")
    record = dict(source)
    record["downloaded_at_utc"] = datetime.now(timezone.utc).isoformat()
    record.update(inspect_file(target))
    manifest.append(record)

(OUT / "download_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(manifest, ensure_ascii=False, indent=2))
