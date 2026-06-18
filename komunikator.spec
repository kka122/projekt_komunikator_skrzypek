# PyInstaller spec — builds ONE standalone executable (onefile).
#
#   pip install -r requirements-dev.txt
#   pyinstaller komunikator.spec
#
# Result: dist/Komunikator  (Windows: dist/Komunikator.exe)
#
# schema.sql is bundled as data so the app can create its tables on first run.
# The .env file is intentionally NOT bundled (it holds secrets); place it next to
# the executable, or enter the connection string in the first-run dialog.

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('app/db/schema.sql', 'app/db')],
    hiddenimports=['psycopg2'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Komunikator',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,          # GUI app — no console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
