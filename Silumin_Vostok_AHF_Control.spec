# -*- mode: python ; coding: utf-8 -*-
# One-folder PyInstaller build.
# noarchive=True stores Python bytecode as individual .pyc files in the output folder,
# allowing later releases to replace only modules that actually changed.
from PyInstaller.utils.hooks import collect_submodules

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('registers/register_map.json', 'registers'),
        ('ui/assets/silumin_vostok.ico', 'ui/assets'),
        ('ui/assets/silumin_vostok_logo.jpg', 'ui/assets'),
        ('ui/assets/arrow_*.svg', 'ui/assets'),
    ],
    hiddenimports=collect_submodules('PySide6') + collect_submodules('truststore'),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=True,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Silumin-Vostok_AHF_Control',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='ui/assets/silumin_vostok.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='Silumin-Vostok_AHF_Control',
)
