"""Distribuição entre versões: `GET /api/spread?dataset=&axis=`.

A aba Generators › Distribution mostra, para um eixo, como as leituras de cada corte se espalham
em todas as versões ao mesmo tempo. Os pontos, vereditos e cruzamentos entre eixos saem de
`/api/items` (um pedido por versão, no front). Esta rota acrescenta o que não existe por item:
as curvas por frequência de todos os cortes e versões, no eixo que tem espectro (ruído).

Payload genérico: rótulos, eixos e faixas vêm daqui; o front não conhece o nome da medida.
O cálculo reaproveita o NPS com máscara do inspetor de ruído (mesmos pixels da original e da
sintética) e fica em cache enquanto `historico.json` não muda.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from fastapi import APIRouter, HTTPException, Query

from frameworks.noise_evaluator import masked_nps
from frameworks.texture_evaluator import placar
from workbench.api import datasets as ds, images
from workbench.api.contract import AXES, versions
from workbench.api.data import NotFound, Workbench

CURVE_AXIS = "noise"
_CACHE: dict[tuple[str, float], dict] = {}


def _ratio_curves(wb: Workbench) -> dict:
    """Para cada versão e corte: NPS da sintética ÷ NPS da original, de 0,047 a 0,5 ciclos/pixel."""
    names = [entry["name"] for entry in wb.history["versions"]]
    meta = versions.load_meta(Path(wb.history_dir))
    items = sorted(wb.history["originals"])
    freq = np.arange(masked_nps.NFFT // 2 + 1) / masked_nps.NFFT
    keep = freq >= masked_nps.LOW
    per_version: dict[str, list[dict]] = {name: [] for name in names}
    for item in items:
        cases = []
        for name in names:
            try:
                cases.append((name, images.case(wb, name, item)))
            except (NotFound, OSError, placar.PlacarError):
                continue
        if not cases:
            continue
        first = cases[0][1]
        host = masked_nps.soft_tissue_host(first.original, first.lung_mask)
        sums = masked_nps.masked_sums(host, first.original, *(case.synthetic for _, case in cases))
        try:
            _, profiles = masked_nps.radial_profiles(sums.products, sums.pairs)
        except ValueError:  # tecido mole insuficiente: o corte fica de fora das curvas
            continue
        real = profiles[0][keep]
        if not np.all(real > 0):
            continue
        for (name, _), profile in zip(cases, profiles[1:]):
            ratio = profile[keep] / real
            per_version[name].append({"id": item, "y": [round(float(v), 5) if np.isfinite(v) and v > 0 else None
                                                         for v in ratio]})
    series = []
    for name in names:
        rows = per_version[name]
        stack = np.array([[np.nan if v is None else v for v in r["y"]] for r in rows]) if rows else None
        summary = (np.nanpercentile(stack, (25, 50, 75), axis=0) if stack is not None and len(stack)
                   else np.full((3, int(keep.sum())), np.nan))
        series.append({"version": name, "label": versions.version_label(name, wb.history, meta), "n": len(rows),
                       "p25": _clean(summary[0]), "median": _clean(summary[1]), "p75": _clean(summary[2]),
                       "items": rows})
    return {
        "title": "Where in frequency the difference sits",
        "hint": ("Each line is one slice: noise power of the synthetic divided by its own original, frequency by "
                 "frequency. Above 1× the synthetic has more noise at that scale, below 1× less. Left is coarser "
                 "grain, right is finer grain. The band is the middle half of the slices; the thick line is the median."),
        "x": {"label": "Spatial frequency (cycles/pixel)", "values": [round(float(v), 5) for v in freq[keep]]},
        "y": {"label": "Synthetic ÷ original", "scale": "log", "ticks": [0.25, 0.5, 1, 2, 4],
              "min": 0.2, "max": 5, "reference": 1},
        "shade": [{"from": masked_nps.LOW, "to": masked_nps.GRAIN,
                   "label": "Broad patterns: anatomy can dominate, outside the verdict"}],
        "markers": [{"x": masked_nps.FINE, "label": "fine grain starts"}],
        "series": series,
    }


def _clean(values) -> list[float | None]:
    return [round(float(v), 5) if np.isfinite(v) else None for v in values]


def spread_json(wb: Workbench, axis: str) -> dict:
    labels = dict(AXES)
    if axis not in labels:
        raise HTTPException(400, f"unknown axis: {axis} (choices: {', '.join(labels)})")
    curves = None
    if axis == CURVE_AXIS:
        path = Path(wb.history_dir) / placar.HISTORY_FILE
        key = (str(path.resolve()), path.stat().st_mtime)
        if key not in _CACHE:
            for old in [k for k in _CACHE if k[0] == key[0]]:
                del _CACHE[old]
            _CACHE[key] = _ratio_curves(wb)
        curves = _CACHE[key]
    return {"axis": axis, "curves": curves}


def router(datasets: dict) -> APIRouter:
    api = APIRouter()

    @api.get("/api/spread")
    def spread(axis: str = Query(CURVE_AXIS), dataset: str = Query(ds.DEFAULT)):
        return spread_json(ds.wb_for(dataset, datasets), axis)

    return api
