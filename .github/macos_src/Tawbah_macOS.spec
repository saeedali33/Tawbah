# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller Multi-Target Spec for Tawbah macOS Unified Edition (v1.4.0)
Builds Tawbah.app (Cocoa GUI bundle) + Save Guard companion binary sharing frameworks cleanly.
"""

from PyInstaller.utils.hooks import collect_submodules

block_cipher = None

added_datas = [
    ('build/web', 'web'),
    ('assets/logo.png', 'assets'),
    ('assets/audio', 'assets/audio'),
]

webview_hidden = collect_submodules('webview')

main_a = Analysis(
    ['tawbah_macos_launcher.py'],
    pathex=[],
    binaries=[],
    datas=added_datas,
    hiddenimports=webview_hidden + [
        'webview',
        'webview.platforms.cocoa',
        'objc',
        'Cocoa',
        'AppKit',
        'Foundation',
        'WebKit',
        'Quartz',
        'Security',
        'UniformTypeIdentifiers',
        'PyObjCTools',
        'PyObjCTools.AppHelper',
        'bottle',
        'proxy_tools',
        'typing_extensions',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'numpy', 'scipy', 'pandas'],
    noarchive=False,
)
main_pyz = PYZ(main_a.pure, main_a.zipped_data, cipher=block_cipher)

guard_a = Analysis(
    ['Save_Guard_Mac.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'webview', 'PIL'],
    noarchive=False,
)
guard_pyz = PYZ(guard_a.pure, guard_a.zipped_data, cipher=block_cipher)

import os
_target_arch = os.environ.get('TAWBAH_TARGET_ARCH') or None

main_exe = EXE(
    main_pyz,
    main_a.scripts,
    [],
    exclude_binaries=True,
    name='Tawbah',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    argv_emulation=False,
    target_arch=_target_arch,
)

guard_exe = EXE(
    guard_pyz,
    guard_a.scripts,
    [],
    exclude_binaries=True,
    name='Save Guard',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    argv_emulation=False,
    target_arch=_target_arch,
)

coll = COLLECT(
    main_exe,
    main_a.binaries,
    main_a.zipfiles,
    main_a.datas,
    guard_exe,
    guard_a.binaries,
    guard_a.zipfiles,
    guard_a.datas,
    strip=False,
    upx=False,
    name='Tawbah',
)

app = BUNDLE(
    coll,
    name='Tawbah.app',
    icon='assets/logo.icns',
    bundle_identifier='com.saeedali.tawbah',
    info_plist={
        'CFBundleExecutable': 'Tawbah',
        'CFBundleName': 'Tawbah',
        'CFBundleDisplayName': 'تَوْبَة - Tawbah',
        'CFBundleShortVersionString': '1.4.0',
        'CFBundleVersion': '10',
        'LSMinimumSystemVersion': '11.0',
        'NSHighResolutionCapable': True,
        'NSAppleEventsUsageDescription': 'يستخدم برنامج تَوْبَة التحكم التلقائي لإيقاف الوسائط وقت الأذان وحجب المقاطع القصيرة والمواقع الملهية لحماية تركيزك وصلاتك.',
    },
)
