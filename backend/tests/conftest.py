"""Test configuration: an isolated data directory and the local planner."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

TMP = Path(tempfile.mkdtemp(prefix="datamind-tests-"))
os.environ["DATAMIND_DATA_DIR"] = str(TMP)
os.environ["LLM_PROVIDER"] = "local"
os.environ["EMBEDDING_PROVIDER"] = "hashing"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

SESSION = "testsession0001"


@pytest.fixture(scope="session")
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        c.headers.update({"X-Session-Id": SESSION})
        yield c


@pytest.fixture(scope="session")
def demo_dataset(client):
    res = client.post("/api/datasets/demo")
    assert res.status_code == 200, res.text
    return res.json()["dataset"]


@pytest.fixture(scope="session")
def dataset_id(demo_dataset):
    return demo_dataset["id"]
