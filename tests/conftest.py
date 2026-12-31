import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from taxi_sql_agent.warehouse import ChdbWarehouse  # noqa: E402
from tests import fixture  # noqa: E402


@pytest.fixture(scope="session")
def wh():
    d = tempfile.mkdtemp(prefix="taxi-chdb-")
    w = ChdbWarehouse(path=d)
    fixture.build(w)
    return w
