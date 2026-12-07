from __future__ import annotations

import json

import numpy as np
import pytest

from protected_dispatch.cli import main
from protected_dispatch.dispatching import ConstraintInfeasible, DispatchRun, run_constrained
from protected_dispatch.report import to_markdown, write_outputs

from .conftest import SMALL


def test_small_pipeline_is_fast(small_result):
    _, seconds = small_result
    assert seconds < 30.0


def test_constrained_never_enters_an_unverified_mode(small_result):
    r, _ = small_result
    con = r.constrained
    assert isinstance(con, DispatchRun)
    assert set(con.schedule.modes) <= set(r.verified)
    assert "BESS" not in r.verified
    # no battery-only mode is verified, so the silent window is breached, and counted
    assert con.silent_relaxed
    assert con.metrics["silent_violation_h"] == pytest.approx(
        r.unconstrained.metrics["silent_required_h"])
    assert con.metrics["silent_h"] == 0


def test_unconstrained_enters_the_unverified_silent_mode(small_result):
    r, _ = small_result
    u = r.unverified
    assert u["hours_in_silent_windows"] == pytest.approx(
        r.unconstrained.metrics["silent_required_h"])
    assert "BESS" in u["by_mode"]
    sched = r.unconstrained.schedule
    silent = np.asarray(sched.silent, bool)
    assert all(m == "BESS" for m, s in zip(sched.modes, silent, strict=True) if s)


def test_remediation_lowers_the_cost(small_result):
    r, _ = small_result
    assert r.best is not None and r.best.fix.id == "low-set-one-group"
    best = r.best.by_policy["strict"]
    assert "BESS" in best["verified"]
    run = best["run"]
    assert set(run.schedule.modes) <= set(best["verified"])
    assert run.metrics["silent_violation_h"] == 0
    assert run.metrics["exposure"] < r.constrained.metrics["exposure"]
    assert run.metrics["fuel_l"] < r.constrained.metrics["fuel_l"]
    # the island group helps only if the group change is interlocked
    ig = next(f for f in r.fixes if f.fix.id == "island-group")
    assert "BESS" not in ig.by_policy["strict"]["verified"]
    assert "BESS" in ig.by_policy["intended"]["verified"]


def test_claim_and_board(small_result):
    r, _ = small_result
    assert r.claim["held"] is True
    assert r.board["dv_status"] == "pass"
    assert all(c["status"] == "pass" for c in r.board["cross_checks"])
    v = {x["mode"]: x for x in r.board["protection_by_mode"]}
    assert v["BESS"]["failures_at_board"] > 0 and v["G1+BESS"]["failures_at_board"] == 0


def test_fail_policy_raises(small_result):
    r, _ = small_result
    with pytest.raises(ConstraintInfeasible):
        run_constrained(r.site, r.mapping, r.allowed, r.unconstrained, silent_policy="fail")


def test_outputs(small_result, tmp_path):
    r, _ = small_result
    files = write_outputs(r, tmp_path, plots=False)
    names = {f.name for f in files}
    assert {"report.md", "report.json", "network.yaml", "schedule.unconstrained.csv",
            "schedule.constrained.csv", "MSB_A.dv.md"} <= names
    data = json.loads((tmp_path / "report.json").read_text())
    assert data["claim"]["held"] is True
    assert data["verified_modes"] == r.verified
    md = to_markdown(r)
    assert "the claim HELD" in md and "\u2014" not in md and "\u2013" not in md


def test_cli_small(tmp_path):
    assert main(["run", str(SMALL), "--out", str(tmp_path), "--no-plots", "--no-fixes"]) == 0
    assert (tmp_path / "report.md").exists()
