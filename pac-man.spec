# PyInstaller spec: builds dist/pac-man/ for the current system.
# Run it with `make package`; the executable is built by the system it runs
# on (Windows or Linux), PyInstaller does not cross-compile.
import shutil
from pathlib import Path

ROOT = Path(SPECPATH)
SHIPPED = (ROOT / "config.json", ROOT / "packaging" / "README.txt")

# Start from an empty folder: a highscores.json left by a test run of the
# previous build must not be shipped.
shutil.rmtree(DISTPATH, ignore_errors=True)

analysis = Analysis(
    [str(ROOT / "pacman" / "launcher.py")],
    pathex=[str(ROOT)],
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    name="pac-man",
    # A console keeps the one-line error messages visible; without one,
    # stderr is closed on Windows and they would be lost.
    console=True,
)

for path in SHIPPED:
    shutil.copy(path, Path(DISTPATH) / path.name)
