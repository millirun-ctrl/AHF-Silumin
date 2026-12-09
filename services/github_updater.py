"""Public GitHub Releases updater for Silumin-Vostok AHF Control.

The release repository is public, so clients do not need a Personal Access Token.
Downloaded installers are checked against the SHA-256 sidecar before installation.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from PySide6.QtCore import QThread, Signal, QStandardPaths

from version import GITHUB_OWNER, GITHUB_REPOSITORY

_REPO = f"{GITHUB_OWNER}/{GITHUB_REPOSITORY}"
_API = f"https://api.github.com/repos/{_REPO}"


def _app_data_dir() -> Path:
    path = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))
    path.mkdir(parents=True, exist_ok=True)
    return path


def clear_saved_token() -> None:
    """Delete a legacy DPAPI token file from older builds, if one exists."""
    try:
        (_app_data_dir() / "github_token.dpapi").unlink(missing_ok=True)
    except OSError:
        pass


def _version_tuple(value: str) -> tuple[int, ...]:
    found = re.findall(r"\d+", value or "")
    return tuple(int(x) for x in found) if found else (0,)


def _request(url: str, accept: str = "application/vnd.github+json"):
    headers = {
        "User-Agent": "Silumin-Vostok-AHF-Control-Updater",
        "Accept": accept,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    request = urllib.request.Request(url, headers=headers)
    return urllib.request.urlopen(request, timeout=45)


class GithubReleaseWorker(QThread):
    progress = Signal(str)
    download_progress = Signal(int, int)  # downloaded bytes, total bytes (0 = unknown)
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
                    "update": False,
                    "current": self.current_version,
                    "latest": latest_version,
                    "release": release,
                })
                return

            assets = release.get("assets") or []
            exe_assets = [a for a in assets if str(a.get("name", "")).lower().endswith(".exe")]
            if not exe_assets:
                raise RuntimeError("В последнем публичном релизе нет установочного EXE-файла.")
            asset = next(
                (a for a in exe_assets if "ahf-silumin-windows" in str(a.get("name", "")).lower()),
                exe_assets[0],
            )
            asset_name = Path(str(asset.get("name", "AHF-Silumin.exe"))).name
            checksum_name = asset_name + ".sha256"
            checksum_asset = next(
                (a for a in assets if str(a.get("name", "")).lower() == checksum_name.lower()),
                None,
            )
            if checksum_asset is None:
                raise RuntimeError("В релизе отсутствует SHA-256 файл. Установка остановлена для проверки целостности.")

            self.progress.emit(f"Проверка контрольной суммы версии {latest_version}…")
            with _request(
                f"{_API}/releases/assets/{checksum_asset['id']}",
                "application/octet-stream",
            ) as response:
                checksum_text = response.read(4096).decode("utf-8", errors="replace")
            match = re.search(r"\b([0-9a-fA-F]{64})\b", checksum_text)
            if not match:
                raise RuntimeError("Файл контрольной суммы имеет неверный формат.")
            expected_hash = match.group(1).lower()

            temp_dir = Path(tempfile.mkdtemp(prefix="ahf_update_"))
            downloaded = temp_dir / asset_name
            digest = hashlib.sha256()
            self.progress.emit(f"Загрузка версии {latest_version}…")
            downloaded_bytes = 0
            with _request(
                f"{_API}/releases/assets/{asset['id']}",
                "application/octet-stream",
            ) as response, downloaded.open("wb") as target:
                try:
                    total_bytes = int(response.headers.get("Content-Length") or asset.get("size") or 0)
                except (TypeError, ValueError):
                    total_bytes = 0
                self.download_progress.emit(0, max(0, total_bytes))
                last_percent = -1
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    target.write(chunk)
                    digest.update(chunk)
                    downloaded_bytes += len(chunk)
                    if total_bytes > 0:
                        percent = min(99, int(downloaded_bytes * 100 / total_bytes))
                        if percent != last_percent:
                            self.download_progress.emit(downloaded_bytes, total_bytes)
                            last_percent = percent
                    else:
                        self.download_progress.emit(downloaded_bytes, 0)

            self.download_progress.emit(downloaded_bytes, total_bytes if total_bytes > 0 else downloaded_bytes)
            self.progress.emit("Загрузка завершена. Проверка SHA-256 и формата EXE…")
            actual_hash = digest.hexdigest().lower()
            if actual_hash != expected_hash:
                downloaded.unlink(missing_ok=True)
                raise RuntimeError("Контрольная сумма SHA-256 не совпала. Файл обновления удалён.")
            with downloaded.open("rb") as file:
                if file.read(2) != b"MZ":
                    downloaded.unlink(missing_ok=True)
                    raise RuntimeError("Загруженный файл не является Windows EXE.")

            self.succeeded.emit({
                "update": True,
                "current": self.current_version,
                "latest": latest_version,
                "tag": tag,
                "name": asset_name,
                "path": str(downloaded),
                "sha256": actual_hash,
                "url": release.get("html_url", ""),
                "notes": release.get("body", ""),
            })
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                self.failed.emit("Публичных релизов пока нет. Сначала опубликуйте первую версию через PUBLISH_RELEASE.bat.")
            elif exc.code == 403:
                self.failed.emit("GitHub временно ограничил запросы. Повторите проверку позже.")
            else:
                self.failed.emit(f"GitHub вернул HTTP {exc.code}.")
        except Exception as exc:
            self.failed.emit(str(exc))


class SelfUpdateWorker(QThread):
    """Copy a verified update beside the running EXE, then hand over to a restart script."""

    progress = Signal(int, str)  # percent; -1 means the final hand-off phase is indeterminate
    prepared = Signal()
    failed = Signal(str)

    def __init__(self, new_exe: str, expected_sha256: str, parent=None):
        super().__init__(parent)
        self.new_exe = Path(new_exe)
        self.expected_sha256 = str(expected_sha256 or "").strip().lower()

    def run(self):
        staged: Path | None = None
        try:
            if not getattr(sys, "frozen", False):
                raise RuntimeError("Автоматическая установка доступна только в собранной EXE-версии.")
            target = Path(sys.executable).resolve()
            if not target.is_file():
                raise RuntimeError("Не удалось определить путь установленной программы.")
            if not self.new_exe.is_file():
                raise RuntimeError("Загруженный файл обновления не найден.")
            if not re.fullmatch(r"[0-9a-f]{64}", self.expected_sha256):
                raise RuntimeError("Не передана корректная контрольная сумма SHA-256.")

            total_bytes = self.new_exe.stat().st_size
            if total_bytes < 1024 * 1024:
                raise RuntimeError("Файл обновления слишком мал; установка отменена.")

            staged = target.with_name(target.stem + ".update.exe")
            digest = hashlib.sha256()
            copied = 0
            last_percent = -1
            self.progress.emit(0, "Подготовка EXE к установке…")

            with self.new_exe.open("rb") as source, staged.open("wb") as destination:
                while True:
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    destination.write(chunk)
                    digest.update(chunk)
                    copied += len(chunk)
                    percent = min(99, int(copied * 100 / total_bytes))
                    if percent != last_percent:
                        self.progress.emit(
                            percent,
                            f"Подготовка установочного файла: {copied / 1048576:.1f} / "
                            f"{total_bytes / 1048576:.1f} МБ ({percent}%)",
                        )
                        last_percent = percent
                destination.flush()
                os.fsync(destination.fileno())

            if copied != total_bytes:
                raise RuntimeError("Размер подготовленного EXE не совпадает с исходным файлом.")
            if digest.hexdigest().lower() != self.expected_sha256:
                raise RuntimeError("SHA-256 подготовленной копии не совпадает. Установка отменена.")
            with staged.open("rb") as file:
                if file.read(2) != b"MZ":
                    raise RuntimeError("Подготовленный файл не является Windows EXE.")
            shutil.copystat(self.new_exe, staged)

            batch = Path(tempfile.gettempdir()) / f"ahf_update_{os.getpid()}.cmd"
            def q(value: str) -> str:
                return '"' + value.replace('"', '""') + '"'
            script = "\r\n".join([
                "@echo off",
                "setlocal",
                "timeout /t 2 /nobreak >nul",
                f"set APP={q(str(target))}",
                f"set NEW={q(str(staged))}",
                "set /a tries=0",
                ":retry",
                "set /a tries+=1",
                "move /Y %NEW% %APP% >nul 2>nul",
                "if not errorlevel 1 goto launch",
                "if %tries% GEQ 40 goto failed",
                "timeout /t 1 /nobreak >nul",
                "goto retry",
                ":launch",
                'start "" %APP%',
                'del "%~f0"',
                "exit /b 0",
                ":failed",
                'echo Could not replace the application. Close other instances and run the update again.',
                "pause",
                'del "%~f0"',
            ])
            batch.write_text(script, encoding="utf-8")
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.Popen(
                ["cmd.exe", "/c", str(batch)],
                creationflags=flags,
                close_fds=True,
            )
            self.progress.emit(-1, "Ожидание закрытия программы: выполняется замена EXE и перезапуск…")
            self.prepared.emit()
        except Exception as exc:
            if staged is not None:
                try:
                    staged.unlink(missing_ok=True)
                except OSError:
                    pass
            self.failed.emit(str(exc))
