from __future__ import annotations

from pathlib import Path

import pytest

from protected_dispatch.naval import naval_markdown, naval_study

from .conftest import ROOT

NAVAL = ROOT / "scenario-naval"
FAULTLINE_EXAMPLE = ROOT.parent / "faultline" / "examples" / "naval_type26_proxy.yaml"

pytestmark = pytest.mark.skipif(not FAULTLINE_EXAMPLE.exists(),
                                reason="needs the sibling faultline repository")


def test_naval_variant():
    res = naval_study(NAVAL)
    rows = {r["tau_s"]: r for r in res["rows"]}
    # no magazine: outside the deviation and ramp limits
    assert not rows[0.0]["mil_std_ok"] and not rows[0.0]["verified"]
    # Faultline's README gives 0.64 s as the smallest compliant tau for this load
    assert not rows[0.5]["verified"] and rows[0.64]["verified"]
    assert all(r["dc_ok"] for r in res["rows"])
    low = res["choices"][0]
    assert not low["unconstrained"]["verified"]
    assert low["constrained"]["tau_s"] >= 0.64 and low["cost_of_constraint"] > 0
    md = naval_markdown(res)
    assert "not the Type 26" in md
    assert Path(NAVAL / "scenario.yaml").exists()
