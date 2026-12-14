"""Assemble a portable Python CLI containing the two numerical input tables."""

from pathlib import Path
from zipfile import ZipFile, ZipInfo

root = Path(__file__).resolve().parents[1]
package = root / "src" / "edconsensus"
dest = root / "dist" / "edconsensus.pyz"


def build():
    dest.parent.mkdir(exist_ok=True)
    with ZipFile(dest, "w") as out:
        out.writestr(ZipInfo("__main__.py"), "from edconsensus.cli import main\nraise SystemExit(main())\n")
        for file in (root / "LICENSE", root / "NOTICE.md"):
            out.writestr(ZipInfo(file.name), file.read_bytes())
        for file in sorted([*package.glob("*.py"), *package.glob("data/*.csv")]):
            out.writestr(ZipInfo(file.relative_to(root / "src").as_posix()), file.read_bytes())


if __name__ == "__main__":
    build()
    print(dest)
