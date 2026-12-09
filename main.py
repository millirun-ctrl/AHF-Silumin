"""Silumin-Vostok AHF Control — Modbus TCP monitoring and configuration application."""
import sys
import os
import ctypes
from pathlib import Path

# Help the Windows DLL loader find the frozen Qt and Shiboken libraries before
# importing PySide6 extensions. PyInstaller keeps them in these app folders.
_DLL_DIRECTORY_HANDLES = []
if getattr(sys, "frozen", False):
    bundle_root = Path(sys._MEIPASS)
    # PyInstaller's one-file extraction layout may have an _internal child;
    # support both layouts and preload Qt DLLs from the matching bundle.
    roots = (bundle_root, bundle_root / "_internal")
    qt_dir = next((root / "PySide6" for root in roots if (root / "PySide6" / "Qt6Widgets.dll").is_file()), None)
    for dll_dir in tuple(root / name for root in roots for name in ("PySide6", "shiboken6")):
        if dll_dir.is_dir():
            _DLL_DIRECTORY_HANDLES.append(os.add_dll_directory(str(dll_dir)))
    if qt_dir:
        # SetDllDirectory fixes Windows' dependent-DLL lookup for PySide's
        # Qt6Core/Gui/Widgets libraries in both one-file and onedir bundles.
        _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        _kernel32.SetDllDirectoryW.argtypes = (ctypes.c_wchar_p,)
        _kernel32.SetDllDirectoryW.restype = ctypes.c_int
        _kernel32.SetDllDirectoryW(str(qt_dir))

from PySide6.QtWidgets import QApplication

from ui.connection_window import ConnectionWindow, STYLE
from ui.interface_language import InterfaceLanguage


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Silumin-Vostok AHF Control")
    app.setOrganizationName("Silumin-Vostok")
    app.setStyleSheet(STYLE)
    app.interface_language = InterfaceLanguage(app)
    window = ConnectionWindow()
    app.aboutToQuit.connect(window.stop_worker)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
