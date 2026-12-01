import os
import tempfile
from pathlib import Path

# Tests use a throwaway database file, never the real sentinel.db.
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["DATABASE_URL"] = "sqlite:///" + Path(_tmp.name).as_posix()
