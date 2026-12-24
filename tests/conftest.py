import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault("MARZOUK_SECRET", "test-secret-not-for-production")

from app import db  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def catalogue_db():
    tmp = Path(tempfile.mkdtemp(prefix="marzouk-test-"))
    db.set_db_path(tmp / "test.db")
    db.init_db(force=True)
    yield
