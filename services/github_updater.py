"""Public GitHub updater for installed one-folder AHF Control."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

from PySide6.QtCore import QThread, Signal, QStandardPaths

from version import GITHUB_OWNER, GITHUB_REPOSITORY

_REPO = f"{GITHUB_OWNER}/{GITHUB_REPOSITORY}"
_API = f"https://api.github.com/repos/{_REPO}"
_SETUP_ASSET = "AHF-Silumin-Setup.exe"
_FULL_UPDATE_ASSET = "AHF-Silumin-FullUpdate.zip"


def _app_data_dir() -> Path:
    path = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))
    path.mkdir(parents=True, exist_ok=True)
    return path


def clear_saved_token() -> None:
    try:
        (_app_data_dir() / "github_token.dpapi").unlink(missing_ok=True)
    except OSError:
        pass


def _version_tuple(value: str) -> tuple[int, ...]:
    found = re.findall(r"\d+", value or "")
    return tuple(int(x) for x in found) if found else (0,)


def _request(url: str, accept: str = "application/vnd.github+json"):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Silumin-Vostok-AHF-Control-Updater",
            "Accept": accept,
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    return urllib.request.urlopen(request, timeout=60)


def _safe_relative(value: str) -> str:
    normalized = str(value).replace("\\", "/")
    parsed = PurePosixPath(normalized)
    if parsed.is_absolute() or not parsed.parts or any(part in ("", ".", "..") for part in parsed.parts):
        raise ValueError(f"Unsafe update path: {value!r}")
    if ":" in parsed.parts[0]:
        raise ValueError(f"Drive-qualified update path: {value!r}")
    return parsed.as_posix()


def _read_sidecar(asset_name: str, assets: list[dict]) -> str:
    checksum_name = asset_name + ".sha256"
    checksum_asset = next(
        (item for item in assets if str(item.get("name", "")).lower() == checksum_name.lower()),
        None,
    )
    if checksum_asset is None:
        raise RuntimeError(f"В релизе отсутствует контрольная сумма для {asset_name}.")
    with _request(f"{_API}/releases/assets/{checksum_asset['id']}", "application/octet-stream") as response:
        checksum_text = response.read(4096).decode("utf-8", errors="replace")
    match = re.search(r"\b([0-9a-fA-F]{64})\b", checksum_text)
    if not match:
        raise RuntimeError(f"Файл SHA-256 для {asset_name} имеет неверный формат.")
    return match.group(1).lower()


def _download_asset(asset: dict, expected_hash: str, temp_dir: Path, worker) -> tuple[Path, str]:
    asset_name = Path(str(asset.get("name", "AHF-update.bin"))).name
    destination = temp_dir / asset_name
    digest = hashlib.sha256()
    downloaded = 0
    try:
        total = int(asset.get("size") or 0)
    except (TypeError, ValueError):
        total = 0
    with _request(f"{_API}/releases/assets/{asset['id']}", "application/octet-stream") as response, destination.open("wb") as target:
        try:
            total = int(response.headers.get("Content-Length") or total or 0)
        except (TypeError, ValueError):
            total = 0
        worker.download_progress.emit(0, max(total, 0))
        last_percent = -1
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            target.write(chunk)
            digest.update(chunk)
            downloaded += len(chunk)
            if total > 0:
                percent = min(99, int(downloaded * 100 / total))
                if percent != last_percent:
                    worker.download_progress.emit(downloaded, total)
                    last_percent = percent
            else:
                worker.download_progress.emit(downloaded, 0)
    actual = digest.hexdigest().lower()
    worker.download_progress.emit(downloaded, total if total > 0 else downloaded)
    if actual != expected_hash:
        destination.unlink(missing_ok=True)
        raise RuntimeError(f"SHA-256 не совпал для {asset_name}. Файл удалён.")
    return destination, actual


class GithubReleaseWorker(QThread):
    progress = Signal(str)
    download_progress = Signal(int, int)
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, current_version: str, parent=None):
        super().__init__(parent)
        self.current_version = current_version

    def run(self):
        try:
            self.download_progress.emit(-1, 0)
            self.progress.emit("Проверка публичных GitHub Releases…")
            with _request(f"{_API}/releases/latest") as response:
                release = json.loads(response.read().decode("utf-8"))
            tag = str(release.get("tag_name", "")).strip()
            latest_version = tag.lstrip("vV")
            if not latest_version:
                raise RuntimeError("В последнем релизе GitHub не указан номер версии.")
            if _version_tuple(latest_version) <= _version_tuple(self.current_version):
                self.succeeded.emit({
                    "update": False, "current": self.current_version,
                    "latest": latest_version, "release": release,
                })
                return

            assets = release.get("assets") or []
            executable_dir = Path(sys.executable).resolve().parent
            local_manifest_path = executable_dir / "install_manifest.json"
            installed = bool(getattr(sys, "frozen", False) and local_manifest_path.is_file())
            local_version = None

            if not installed:
                asset = next((x for x in assets if x.get("name") == _SETUP_ASSET), None)
                if asset is None:
                    raise RuntimeError("В релизе нет установщика AHF-Silumin-Setup.exe.")
                kind = "installer"
                self.progress.emit(f"Подготовка установщика версии {latest_version}…")
            else:
                local_manifest = json.loads(local_manifest_path.read_text(encoding="utf-8"))
                local_version = str(local_manifest.get("version", self.current_version))
                patch_name = f"AHF-Silumin-Patch-from-{local_version}.zip"
                asset = next((x for x in assets if x.get("name") == patch_name), None)
                kind = "patch" if asset else "full"
                if asset is None:
                    asset = next((x for x in assets if x.get("name") == _FULL_UPDATE_ASSET), None)
                if asset is None:
                    raise RuntimeError("В релизе отсутствует ZIP-пакет обновления.")
                self.progress.emit(
                    f"Подготовка {'инкрементального' if kind == 'patch' else 'полного'} пакета {latest_version}…"
                )

            asset_name = Path(str(asset["name"])).name
            expected_hash = _read_sidecar(asset_name, assets)
            temp_dir = Path(tempfile.mkdtemp(prefix="ahf_update_"))
            self.progress.emit(f"Загрузка пакета {asset_name}…")
            downloaded, actual_hash = _download_asset(asset, expected_hash, temp_dir, self)

            if kind == "installer":
                with downloaded.open("rb") as stream:
                    if stream.read(2) != b"MZ":
                        raise RuntimeError("Загруженный установщик не является Windows EXE.")
            else:
                self.progress.emit("Проверка ZIP-архива обновления…")
                with zipfile.ZipFile(downloaded, "r") as archive:
                    bad = archive.testzip()
                    if bad:
                        raise RuntimeError(f"В ZIP-архиве повреждён файл {bad}.")
                    meta = json.loads(archive.read("update.json").decode("utf-8"))
                    if str(meta.get("to_version")) != latest_version:
                        raise RuntimeError("Версия внутри ZIP не совпадает с GitHub Release.")
                    if kind == "patch" and str(meta.get("from_version")) != local_version:
                        raise RuntimeError("Патч предназначен для другой установленной версии.")

            self.succeeded.emit({
                "update": True, "kind": kind, "current": self.current_version,
                "installed": local_version, "latest": latest_version, "name": asset_name,
                "path": str(downloaded), "sha256": actual_hash,
                "url": release.get("html_url", ""), "notes": release.get("body", ""),
            })
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                self.failed.emit("Публичных релизов или файлов обновления пока нет.")
            elif exc.code == 403:
                self.failed.emit("GitHub временно ограничил запросы. Повторите проверку позже.")
            else:
                self.failed.emit(f"GitHub вернул HTTP {exc.code}.")
        except Exception as exc:
            self.failed.emit(str(exc))


def launch_installer(installer_path: str) -> None:
    path = Path(installer_path)
    if not path.is_file():
        raise RuntimeError("Файл установщика не найден.")
    with path.open("rb") as stream:
        if stream.read(2) != b"MZ":
            raise RuntimeError("Файл установки не является Windows EXE.")
    subprocess.Popen([str(path)], close_fds=True)
