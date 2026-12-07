"""Mode mapping between hushgrid and Faultline.

The rule is exact identity: every mode the dispatcher may enter must exist in the Faultline
network under the same id, with the same set of sources in service. Anything else raises
:class:`MappingError`. There is no fuzzy matching and no default, because a wrong mapping would
let the dispatcher enter a mode that was never checked.
"""

from __future__ import annotations

from collections.abc import Iterable

from hushgrid import Site, mode_table


class MappingError(ValueError):
    """A hushgrid mode has no exact Faultline counterpart, or a schedule left the mapping."""


def map_modes(site: Site, network: dict) -> dict[str, str]:
    """Return ``{hushgrid mode id: Faultline mode id}`` (identity), or raise MappingError."""
    if not site.modes:
        raise MappingError(
            "the hushgrid site declares no modes; declare them with the Faultline mode ids so "
            "that every mode the dispatcher can enter is named and checked")
    fl = {m["id"]: m for m in network.get("modes", [])}
    fl_sources = {s["id"] for s in network.get("sources", [])}
    problems = []
    declared = {m.id for m in site.modes}
    for row in mode_table(site):
        mid, src = row["id"], set(row["sources"])
        unknown = src - fl_sources
        if unknown:
            problems.append(f"mode {mid!r}: hushgrid sources {sorted(unknown)} are not Faultline "
                            "sources")
        if mid not in fl:
            problems.append(f"mode {mid!r} is not a Faultline mode")
            continue
        if set(fl[mid]["sources"]) != src:
            problems.append(f"mode {mid!r}: hushgrid sources {sorted(src)} differ from Faultline "
                            f"sources {sorted(fl[mid]['sources'])}")
    dropped = declared - {r["id"] for r in mode_table(site)}
    if dropped:
        problems.append(f"declared modes {sorted(dropped)} have no grid-forming source")
    if problems:
        raise MappingError("; ".join(problems))
    return {r["id"]: r["id"] for r in mode_table(site)}


def allowed_modes(mapping: dict[str, str], verified: Iterable[str]) -> list[str]:
    """The hushgrid mode ids whose Faultline modes are verified, in hushgrid order."""
    ok = set(verified)
    return [h for h, f in mapping.items() if f in ok]


def check_schedule(modes: Iterable[str], mapping: dict[str, str],
                   allowed: Iterable[str] | None = None) -> None:
    """Raise if a scheduled mode is unmapped, or (with ``allowed``) not allowed."""
    modes = list(modes)
    unmapped = sorted({m for m in modes if m not in mapping})
    if unmapped:
        raise MappingError(f"schedule uses unmapped modes {unmapped}")
    if allowed is not None:
        ok = set(allowed)
        bad = sorted({m for m in modes if m not in ok})
        if bad:
            raise MappingError(f"schedule enters modes outside the allowed set: {bad}")
