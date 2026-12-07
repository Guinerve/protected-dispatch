"""Overlay: add what boardcheck's export does not carry, with explicit merge rules.

boardcheck reads a drawing into a Faultline network, but its export has gaps for a multi-mode
study (docs/pipeline.md, "Export gaps"):

* no inverter sources (boardcheck has no inverter block),
* one mode (``normal``) with every source in service,
* one setting group per trip unit (the ``GROUP`` attribute),
* no ``has_load: false`` on inverter terminal buses that carry no source boardcheck knows,
* no study parameters and no grounding elements.

An overlay is a YAML mapping. Each key has one merge rule, and every rule fails loudly on an
id that does not exist or already exists. Unknown keys are an error.

========================  ======================================================================
Key                       Rule
========================  ======================================================================
``name``                  Replace the network name.
``description``           Replace the description.
``schema_version``        Replace (for example ``"0.2"``).
``study``                 Shallow-merge into ``study``.
``add_sources``           Append sources. Error if the id exists. An inverter must be drawn
                          (its id must be in ``drawn_inverters``) when that list is given.
``patch_sources``         ``{id: {field: value}}``. Shallow-merge into an existing source.
``patch_buses``           ``{id: {field: value}}``. Shallow-merge into an existing bus.
``add_grounding``         Append grounding elements.
``add_setting_groups``    ``{device_id: {group: settings}}``. Add a group to a trip unit. Error if
                          the device has no ``settings`` or already has that group.
``patch_settings``        ``{device_id: {group: {field: value}}}``. Change an existing group.
``patch_devices``         ``{device_id: {field: value}}``. Shallow-merge into a device (for
                          example an MCB ``curve``).
``modes``                 Replace the mode list. Every source id must exist.
``patch_modes``           ``{mode_id: {field: value}}``. Shallow-merge into an existing mode (for
                          example its intended ``setting_group``).
``assumptions``           Append to the assumptions.
========================  ======================================================================
"""

from __future__ import annotations

import copy
from collections.abc import Iterable

KEYS = {
    "name", "description", "schema_version", "study", "add_sources", "patch_sources",
    "patch_buses", "add_grounding", "add_setting_groups", "patch_settings", "patch_devices",
    "modes", "patch_modes", "assumptions",
}


class OverlayError(ValueError):
    """An overlay names something that does not exist, or would overwrite something."""


def _index(items: list[dict], what: str) -> dict[str, dict]:
    out = {}
    for it in items:
        out[it["id"]] = it
    return out


def _get(idx: dict[str, dict], key: str, what: str, label: str) -> dict:
    if key not in idx:
        raise OverlayError(f"{label}: {what} {key!r} is not in the network")
    return idx[key]


def apply_overlay(net: dict, overlay: dict, *, label: str = "overlay",
                  drawn_inverters: Iterable[str] | None = None) -> dict:
    """Return a new network mapping with ``overlay`` merged into ``net``."""
    overlay = overlay or {}
    unknown = set(overlay) - KEYS
    if unknown:
        raise OverlayError(f"{label}: unknown keys {sorted(unknown)}")
    out = copy.deepcopy(net)
    for key in ("name", "description", "schema_version"):
        if key in overlay:
            out[key] = overlay[key]
    if "study" in overlay:
        out["study"] = {**out.get("study", {}), **overlay["study"]}

    sources = out.setdefault("sources", [])
    buses = _index(out.get("buses", []), "bus")
    drawn = None if drawn_inverters is None else set(drawn_inverters)
    for s in overlay.get("add_sources", []) or []:
        ids = {x["id"] for x in sources}
        if s["id"] in ids:
            raise OverlayError(f"{label}: source {s['id']!r} already exists")
        if s.get("bus") not in buses:
            raise OverlayError(f"{label}: source {s['id']!r} is on unknown bus {s.get('bus')!r}")
        if s.get("kind") == "inverter" and drawn is not None and s["id"] not in drawn:
            raise OverlayError(f"{label}: inverter {s['id']!r} is not drawn as an SLD_INV block")
        sources.append(copy.deepcopy(s))
    src_idx = _index(sources, "source")
    for sid, patch in (overlay.get("patch_sources") or {}).items():
        _get(src_idx, sid, "source", label).update(copy.deepcopy(patch))
    for bid, patch in (overlay.get("patch_buses") or {}).items():
        _get(buses, bid, "bus", label).update(copy.deepcopy(patch))
    for g in overlay.get("add_grounding", []) or []:
        if g.get("bus") not in buses:
            raise OverlayError(f"{label}: grounding {g.get('id')!r} on unknown bus")
        out.setdefault("grounding", []).append(copy.deepcopy(g))

    devs = _index(out.get("devices", []), "device")
    for did, groups in (overlay.get("add_setting_groups") or {}).items():
        d = _get(devs, did, "device", label)
        if "settings" not in d:
            raise OverlayError(f"{label}: device {did!r} has no setting groups (not a trip unit)")
        for g, s in groups.items():
            if g in d["settings"]:
                raise OverlayError(f"{label}: device {did!r} already has group {g!r}")
            d["settings"][g] = copy.deepcopy(s)
    for did, groups in (overlay.get("patch_settings") or {}).items():
        d = _get(devs, did, "device", label)
        for g, patch in groups.items():
            if g not in d.get("settings", {}):
                raise OverlayError(f"{label}: device {did!r} has no group {g!r}")
            d["settings"][g].update(copy.deepcopy(patch))
    for did, patch in (overlay.get("patch_devices") or {}).items():
        _get(devs, did, "device", label).update(copy.deepcopy(patch))

    if "modes" in overlay:
        ids = {s["id"] for s in sources}
        for m in overlay["modes"]:
            bad = [s for s in m.get("sources", []) if s not in ids]
            if bad:
                raise OverlayError(f"{label}: mode {m['id']!r} names unknown sources {bad}")
        out["modes"] = copy.deepcopy(overlay["modes"])
    if overlay.get("patch_modes"):
        modes = _index(out.get("modes", []), "mode")
        for mid, patch in overlay["patch_modes"].items():
            m = _get(modes, mid, "mode", label)
            if "sources" in patch:
                raise OverlayError(f"{label}: patch_modes may not change the sources of {mid!r}")
            m.update(copy.deepcopy(patch))
    if overlay.get("assumptions"):
        out["assumptions"] = list(out.get("assumptions", [])) + list(overlay["assumptions"])
    return out


def without_source(net: dict, source_id: str, label: str) -> dict:
    """A copy of ``net`` with ``source_id`` taken out of every mode (for example PV at night)."""
    out = copy.deepcopy(net)
    for m in out["modes"]:
        m["sources"] = [s for s in m["sources"] if s != source_id]
    out["name"] = f"{out.get('name', 'network')} ({label})"
    return out
