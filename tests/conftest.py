import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)


@pytest.fixture(scope="session")
def source_db(tmp_path_factory):
    from recon.source import build_source

    path = tmp_path_factory.mktemp("src") / "source.db"
    build_source(str(path), n=3000)
    return str(path)


@pytest.fixture(scope="session")
def clean_target(source_db, tmp_path_factory):
    from recon.etl import run

    path = tmp_path_factory.mktemp("tgt") / "target.db"
    run(source_db, str(path), "v1.0")
    return str(path)
