"""Create full and incremental update packages from a PyInstaller onedir build."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_relative(path: str) -> str:
    normalized = str(path).replace("\\", "/")
    parsed = PurePosixPath(normalized)
    if parsed.is_absolute() or not parsed.parts or any(part in ("", ".", "..") for part in parsed.parts):
        raise ValueError(f"Unsafe relative path: {path!r}")
    if ":" in parsed.parts[0]:
        raise ValueError(f"Drive-qualified path is not allowed: {path!r}")
    return parsed.as_posix()


def request_json(url: str):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Silumin-Vostok-AHF-ReleaseBuilder",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def version_tuple(value: str) -> tuple[int, ...]:
    return tuple(int(item) for item in re.findall(r"\d+", value or "")) or (0,)


def previous_manifest(repo: str, new_version: str):
    try:
        release = request_json(f"https://api.github.com/repos/{repo}/releases/latest")
        previous_version = str(release.get("tag_name", "")).lstrip("vV")
        if not previous_version or version_tuple(previous_version) >= version_tuple(new_version):
            print("No older release available for delta generation.")
            return None
        asset = next(
            (item for item in (release.get("assets") or [])
             if item.get("name") == "AHF-Silumin-Manifest.json"),
            None,
        )
        if asset is None:
            print("Previous release is a legacy one-file build; this release will be the migration installer.")
            return None
        request = urllib.request.Request(
            asset["browser_download_url"],
            headers={"User-Agent": "Silumin-Vostok-AHF-ReleaseBuilder"},
        )
        with urllib.request.urlopen(request, timeout=45) as response:
            data = json.loads(response.read().decode("utf-8"))
        if not isinstance(data.get("files"), list):
            raise ValueError("Previous release manifest has an unsupported format.")
        print(f"Previous installed manifest found: {data.get('version')}")
        return data
    except Exception as exc:
        print(f"Could not load previous manifest ({exc}); creating a full migration package only.")
        return None


def collect_files(root: Path) -> list[dict]:
    entries = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.name == "install_manifest.json":
            continue
        relative = safe_relative(path.relative_to(root).as_posix())
        entries.append({
            "path": relative,
            "size": path.stat().st_size,
            "sha256": sha256_file(path),
        })
    if not entries:
        raise RuntimeError(f"No application files found in {root}")
    return entries


def write_update_zip(
    output: Path,
    payload_root: Path,
    manifest: dict,
    files: list[dict],
    mode: str,
    from_version: str | None,
    deleted_files: list[str],
):
    update_meta = {
        "schema_version": 1,
        "mode": mode,
        "from_version": from_version,
        "to_version": manifest["version"],
        "files": files,
        "deleted_files": sorted(set(deleted_files)),
    }
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for item in files:
            relative = safe_relative(item["path"])
            source = payload_root.joinpath(*PurePosixPath(relative).parts)
            archive.write(source, f"files/{relative}")
        archive.writestr(
            "install_manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"),
        )
        archive.writestr(
            "update.json",
            json.dumps(update_meta, ensure_ascii=False, indent=2).encode("utf-8"),
        )
    print(f"Created {output.name}: {output.stat().st_size / 1048576:.1f} MB; files={len(files)}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--payload", default="dist/Silumin-Vostok_AHF_Control")
    args = parser.parse_args()

    payload = Path(args.payload).resolve()
    if not payload.is_dir():
        raise RuntimeError(f"PyInstaller onedir output does not exist: {payload}")
    if not (payload / "Silumin-Vostok_AHF_Control.exe").is_file():
        raise RuntimeError("Application EXE is missing from the onedir output.")

    dist = Path("dist").resolve()
    dist.mkdir(parents=True, exist_ok=True)
    entries = collect_files(payload)
    manifest = {
        "schema_version": 1,
        "version": args.version,
        "executable": "Silumin-Vostok_AHF_Control.exe",
        "files": entries,
    }
    manifest_bytes = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
    (payload / "install_manifest.json").write_bytes(manifest_bytes)
    (dist / "AHF-Silumin-Manifest.json").write_bytes(manifest_bytes)

    write_update_zip(
        dist / "AHF-Silumin-FullUpdate.zip",
        payload,
        manifest,
        entries,
        "full",
        None,
        [],
    )

    previous = previous_manifest(args.repo, args.version)
    if previous:
        old_version = str(previous.get("version", ""))
        old_files = {
            safe_relative(item["path"]): str(item.get("sha256", "")).lower()
            for item in previous.get("files", [])
            if isinstance(item, dict) and item.get("path")
        }
        new_by_path = {item["path"]: item for item in entries}
        changed = [
            item for item in entries
            if old_files.get(item["path"]) != item["sha256"].lower()
        ]
        deleted = sorted(set(old_files) - set(new_by_path))
        if changed or deleted:
            patch_name = f"AHF-Silumin-Patch-from-{old_version}.zip"
            write_update_zip(
                dist / patch_name,
                payload,
                manifest,
                changed,
                "patch",
                old_version,
                deleted,
            )
        else:
            print("No file changes compared with previous release; no delta archive required.")
    else:
        print("No incremental patch created for the first installer migration release.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
