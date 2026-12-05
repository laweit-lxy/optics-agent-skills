#!/usr/bin/env python3
"""Prepare the pinned RefractiveIndex.INFO snapshot while online."""
from pathlib import Path
import sys
import tempfile
from zipfile import BadZipFile

from opticalglass import rii_download

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rayoptics_crosscheck as entry  # noqa: E402


def main() -> None:
    root = entry._rii_db_root()
    if root.exists():
        if not entry._rii_snapshot(root)["matches_pin"]:
            raise entry.CrossCheckError(
                f"Existing RefractiveIndex.INFO path does not match the pin: {root}. "
                f"Nothing was replaced; set {entry.RII_DB_ENV} to a different path."
            )
    else:
        if rii_download._DATABASE_SHA != entry.RII_DB_COMMIT:
            raise entry.CrossCheckError("The installed opticalglass requests a different database commit.")
        root.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="rii-setup-", dir=root.parent) as temp:
            staged = Path(temp) / "database"
            print(f"Downloading RefractiveIndex.INFO {entry.RII_DB_COMMIT[:7]} for {root}", flush=True)
            rii_download.download_database(staged)
            if not entry._rii_snapshot(staged)["matches_pin"]:
                raise entry.CrossCheckError("Downloaded RefractiveIndex.INFO snapshot does not match the pin.")
            if root.exists():
                raise FileExistsError(f"Database path appeared during installation: {root}")
            staged.rename(root)
    print(f"RefractiveIndex.INFO {entry.RII_DB_COMMIT[:7]} ready at {root}")


if __name__ == "__main__":
    try:
        main()
    except (entry.CrossCheckError, OSError, ValueError, BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
