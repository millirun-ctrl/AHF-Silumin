"""Public GitHub updater for installed one-folder AHF Control."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile

import truststore
from pathlib import Path, PurePosixPath

from PySide6.QtCore import QThread, Signal, QStandardPaths, QSettings

from version import GITHUB_OWNER, GITHUB_REPOSITORY

_REPO = f"{GITHUB_OWNER}/{GITHUB_REPOSITORY}"
_API = f"https://api.github.com/repos/{_REPO}"
_SETUP_ASSET = "AHF-Silumin-Setup.exe"
_FULL_UPDATE_ASSET = "AHF-Silumin-FullUpdate.zip"

# Use the Windows system certificate store (CryptoAPI) without disabling TLS checks.
_SYSTEM_SSL_CONTEXT = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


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
    return urllib.request.urlopen(request, timeout=60, context=_SYSTEM_SSL_CONTEXT)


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


def _network_error_message(exc: urllib.error.URLError) -> str:
    """Explain certificate-chain failures without weakening HTTPS verification."""
    reason = getattr(exc, "reason", exc)
    if (
        isinstance(reason, ssl.SSLCertVerificationError)
        or "CERTIFICATE_VERIFY_FAILED" in str(reason).upper()
    ):
        return (
            "Не удалось проверить SSL-сертификат GitHub через хранилище сертификатов Windows. "
            "Проверьте дату и время компьютера. Если сеть использует HTTPS-прокси или "
            "проверку HTTPS антивирусом, корневой сертификат этой службы должен быть "
            "установлен в Windows в «Доверенные корневые центры сертификации». "
            "Проверка SSL остаётся включённой."
        )
    return str(exc)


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
        except urllib.error.URLError as exc:
            self.failed.emit(_network_error_message(exc))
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


class SelfUpdateWorker(QThread):
    """Validate an update ZIP, stage only changed files, then apply after app exit."""

    progress = Signal(int, str)
    prepared = Signal()
    failed = Signal(str)

    def __init__(self, package_path: str, expected_sha256: str, target_version: str, parent=None):
        super().__init__(parent)
        self.package_path = Path(package_path)
        self.expected_sha256 = str(expected_sha256 or "").strip().lower()
        self.target_version = str(target_version)

    @staticmethod
    def _hash_file(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest().lower()

    def run(self):
        stage: Path | None = None
        try:
            if not getattr(sys, "frozen", False):
                raise RuntimeError("Инкрементальная установка доступна только в установленной EXE-версии.")
            install_dir = Path(sys.executable).resolve().parent
            manifest_path = install_dir / "install_manifest.json"
            if not manifest_path.is_file():
                raise RuntimeError("Не найден install_manifest.json. Сначала запустите Setup.")
            if not self.package_path.is_file():
                raise RuntimeError("ZIP-пакет обновления не найден.")
            if not re.fullmatch(r"[0-9a-f]{64}", self.expected_sha256):
                raise RuntimeError("Некорректная контрольная сумма SHA-256.")

            self.progress.emit(0, "Проверка SHA-256 ZIP-пакета…")
            if self._hash_file(self.package_path) != self.expected_sha256:
                raise RuntimeError("Контрольная сумма ZIP-пакета не совпала. Установка отменена.")

            current_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            current_version = str(current_manifest.get("version", ""))
            stage = Path(tempfile.mkdtemp(prefix="ahf_update_stage_"))

            with zipfile.ZipFile(self.package_path, "r") as archive:
                bad = archive.testzip()
                if bad:
                    raise RuntimeError(f"Повреждён ZIP-архив: {bad}.")
                meta = json.loads(archive.read("update.json").decode("utf-8"))
                new_manifest = json.loads(archive.read("install_manifest.json").decode("utf-8"))

                if str(meta.get("to_version")) != self.target_version:
                    raise RuntimeError("Версия в ZIP-пакете не совпадает с релизом.")
                if str(new_manifest.get("version")) != self.target_version:
                    raise RuntimeError("Версия install_manifest.json не совпадает с релизом.")

                mode = meta.get("mode")
                if mode == "patch" and str(meta.get("from_version")) != current_version:
                    raise RuntimeError("Этот патч предназначен для другой установленной версии.")
                if mode not in ("patch", "full"):
                    raise RuntimeError("Неизвестный режим пакета обновления.")

                manifest_files = {
                    _safe_relative(item["path"]): item
                    for item in new_manifest.get("files", [])
                }
                update_files = meta.get("files", [])
                if mode == "full":
                    included = {_safe_relative(item["path"]) for item in update_files}
                    if included != set(manifest_files):
                        raise RuntimeError("Полный пакет не содержит все файлы итогового manifest.")

                total_count = max(1, len(update_files))
                for index, item in enumerate(update_files, 1):
                    relative = _safe_relative(item["path"])
                    expected = manifest_files.get(relative)
                    if expected is None:
                        raise RuntimeError(f"Файл {relative} отсутствует в итоговом manifest.")
                    if str(item.get("sha256", "")).lower() != str(expected.get("sha256", "")).lower():
                        raise RuntimeError(f"SHA-256 {relative} в метаданных не совпадает с manifest.")
                    try:
                        info = archive.getinfo(f"files/{relative}")
                    except KeyError as exc:
                        raise RuntimeError(f"Файл {relative} отсутствует в ZIP-пакете.") from exc
                    if info.file_size != int(expected.get("size", -1)):
                        raise RuntimeError(f"Размер файла {relative} не совпадает с manifest.")

                    destination = stage.joinpath("files", *PurePosixPath(relative).parts)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    digest = hashlib.sha256()
                    with archive.open(info, "r") as source, destination.open("wb") as target:
                        while True:
                            chunk = source.read(1024 * 1024)
                            if not chunk:
                                break
                            target.write(chunk)
                            digest.update(chunk)
                    if digest.hexdigest().lower() != str(expected.get("sha256", "")).lower():
                        raise RuntimeError(f"Контрольная сумма файла {relative} не совпадает.")
                    percent = min(99, int(index * 100 / total_count))
                    self.progress.emit(
                        percent,
                        f"Проверка и подготовка изменённых файлов: {index}/{len(update_files)}",
                    )

                deleted = [_safe_relative(x) for x in meta.get("deleted_files", [])]
                if mode == "full":
                    old_names = {
                        _safe_relative(item["path"])
                        for item in current_manifest.get("files", [])
                    }
                    deleted = sorted(old_names - set(manifest_files))
                if set(deleted) & set(manifest_files):
                    raise RuntimeError("Пакет одновременно удаляет и устанавливает один файл.")

                (stage / "install_manifest.json").write_text(
                    json.dumps(new_manifest, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                (stage / "apply.json").write_text(
                    json.dumps(
                        {
                            "files": [{"path": _safe_relative(item["path"])} for item in update_files],
                            "deleted_files": deleted,
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )

            executable_name = Path(str(new_manifest.get("executable", ""))).name
            if not executable_name or not (install_dir / executable_name).is_file():
                raise RuntimeError("В установленной папке не найден основной EXE-файл.")

            ui_language = str(
                QSettings("Sinexcel AHF Control", "Sinexcel AHF Control").value("ui/interface_language", "ru")
            )
            if ui_language == "en":
                update_error_prefix = "Could not complete the AHF Control update: "
                update_log_label = "Log: "
                update_window_title = "AHF Control Update"
            else:
                update_error_prefix = "Не удалось завершить обновление AHF Control: "
                update_log_label = "Журнал: "
                update_window_title = "Обновление AHF Control"

            ps_lines = [
                "param([int]$ParentPid,[string]$InstallDir,[string]$StageDir,[string]$ExeName)",
                '$ErrorActionPreference = "Stop"',
                "try {",
                "    try { Wait-Process -Id $ParentPid -ErrorAction Stop } catch {}",
                "    $installRoot = [IO.Path]::GetFullPath($InstallDir) + [IO.Path]::DirectorySeparatorChar",
                "    $stageRoot = [IO.Path]::GetFullPath($StageDir)",
                '    $filesRoot = [IO.Path]::GetFullPath((Join-Path $stageRoot "files")) + [IO.Path]::DirectorySeparatorChar',
                '    $meta = Get-Content -LiteralPath (Join-Path $stageRoot "apply.json") -Raw | ConvertFrom-Json',
                "    foreach ($relative in $meta.deleted_files) {",
                "        $relativeWin = ([string]$relative).Replace('/', [string][char]92)",
                "        $destination = [IO.Path]::GetFullPath((Join-Path $installRoot $relativeWin))",
                "        if (!$destination.StartsWith($installRoot, [StringComparison]::OrdinalIgnoreCase)) { throw 'Unsafe delete path' }",
                "        if (Test-Path -LiteralPath $destination -PathType Leaf) { Remove-Item -LiteralPath $destination -Force }",
                "    }",
                "    foreach ($entry in $meta.files) {",
                "        $relativeWin = ([string]$entry.path).Replace('/', [string][char]92)",
                "        $source = [IO.Path]::GetFullPath((Join-Path $filesRoot $relativeWin))",
                "        $destination = [IO.Path]::GetFullPath((Join-Path $installRoot $relativeWin))",
                "        if (!$source.StartsWith($filesRoot, [StringComparison]::OrdinalIgnoreCase)) { throw 'Unsafe source path' }",
                "        if (!$destination.StartsWith($installRoot, [StringComparison]::OrdinalIgnoreCase)) { throw 'Unsafe destination path' }",
                "        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null",
                "        Copy-Item -LiteralPath $source -Destination $destination -Force",
                "    }",
                '    Copy-Item -LiteralPath (Join-Path $stageRoot "install_manifest.json") -Destination (Join-Path $installRoot "install_manifest.json") -Force',
                "    Start-Process -FilePath (Join-Path $installRoot $ExeName) -WorkingDirectory $installRoot",
                "} catch {",
                f"    $message = '{update_error_prefix}' + $_.Exception.Message",
                "    $log = Join-Path $env:TEMP 'AHF-Control-Update-Error.log'",
                "    Set-Content -LiteralPath $log -Value $message -Encoding UTF8",
                f"    try {{ Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.MessageBox]::Show($message + [Environment]::NewLine + '{update_log_label}' + $log, '{update_window_title}') | Out-Null }} catch {{}}",
                "}",
            ]
            script = stage / "apply_update.ps1"
            script.write_text("\r\n".join(ps_lines), encoding="utf-8-sig")

            self.progress.emit(-1, "Ожидание закрытия AHF Control для замены изменённых файлов…")
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.Popen(
                [
                    "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                    "-File", str(script),
                    "-ParentPid", str(os.getpid()),
                    "-InstallDir", str(install_dir),
                    "-StageDir", str(stage),
                    "-ExeName", executable_name,
                ],
                creationflags=flags,
                close_fds=True,
            )
            self.prepared.emit()
        except Exception as exc:
            if stage is not None:
                shutil.rmtree(stage, ignore_errors=True)
            self.failed.emit(str(exc))
