from __future__ import annotations

import time
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "scenario"
SMALL = ROOT / "scenario-small"


@pytest.fixture(scope="session")
def overlay() -> dict:
    return yaml.safe_load((SCENARIO / "overlay.yaml").read_text())


@pytest.fixture(scope="session")
def fixes() -> dict:
    return {f["id"]: f for f in yaml.safe_load((SCENARIO / "fixes.yaml").read_text())["fixes"]}


@pytest.fixture(scope="session")
def base_build(overlay):
    from protected_dispatch.network import build_network

    return build_network(SCENARIO / "site_sld.dxf", overlay, "test")


@pytest.fixture(scope="session")
def site():
    from hushgrid import load_site

    return load_site(SCENARIO / "site.yaml")


@pytest.fixture(scope="session")
def small_result():
    """The whole pipeline on the small scenario, run once per session, with its wall time."""
    from protected_dispatch.pipeline import run_pipeline

    t = time.perf_counter()
    r = run_pipeline(SMALL, log=lambda s: None)
    return r, time.perf_counter() - t
