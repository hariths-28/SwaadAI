import os
import tempfile
from pathlib import Path

# Must run before app modules are imported: keep tests off the real swaad.db.
os.environ["SWAAD_DB_PATH"] = str(Path(tempfile.mkdtemp()) / "test_swaad.db")
