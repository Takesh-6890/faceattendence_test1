<<<<<<< Tabnine <<<<<<<
# -*- mode: python ; coding: utf-8 -*-

block_cipher = None//+

a = Analysis(
    ['face_attendance.py'],//-
    ['AI_tool/face_attendance.py'],//+
    pathex=[],
    binaries=[],
    datas=[],//-
    datas=[//+
        ('AI_tool/known_faces', 'AI_tool/known_faces'),//+
        ('templates', 'templates'),//+
        ('static', 'static'),//+
        ('attendance.db', '.'),//+
    ],//+
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,//+
    win_private_assemblies=False,//+
    cipher=block_cipher,//+
    noarchive=False,
    optimize=0,//-
)
pyz = PYZ(a.pure)//-
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)//+

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,//+
    a.datas,
    [],
    name='face_attendance',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,//-
    console=True,//+
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
>>>>>>> Tabnine >>>>>>>// {"source":"chat"}
