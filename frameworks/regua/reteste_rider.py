"""Confere a régua das fatias coladas num segundo conjunto: RIDER Lung CT (duas tomografias do mesmo dia).

Duas perguntas:

1. **A régua se repete em outro aparelho?** Mede a variação entre fatias coladas no RIDER (GE LightSpeed16,
   2,5 mm) e compara com a do 4D-Lung (`regua_fatias_coladas.json`).
2. **Duas tomografias reais do mesmo paciente, feitas com minutos de diferença, passam?** Elas deveriam ser
   julgadas equivalentes. Cada fatia do exame 1 é pareada com a fatia na mesma altura do exame 2 (o
   deslocamento da mesa é achado pelo perfil da área do pulmão) e a diferença é julgada com a régua antiga
   (IQR entre CTs) e com a nova (fatias coladas): |Δ| ≤ 1 régua aprovada, ≤ 2 revisão, > 2 reprovada.

As imagens são reamostradas para o pixel do Dsr (0,98 mm) e levadas às mesmas unidades (`hu_to_dsr`).

Uso:
    python -m frameworks.regua.reteste_rider --data data/RIDER-Lung-CT --output resultados/regua_rider
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

from .fatias_coladas import METRICS, REGUA_FILE, hu_to_dsr, load_regua, lung_mask, measure_slice, paired_ruler, valid_slice

PIXEL_MM, SIZE = 0.98, 512


def load_exam(folder: Path):
    """[(z em mm, HU reamostrado para 0,98 mm e 512 × 512)] ordenado por z."""
    import pydicom
    ds = sorted((pydicom.dcmread(f) for f in folder.glob("*.dcm")), key=lambda d: float(d.ImagePositionPatient[2]))
    out = []
    for d in ds:
        hu = d.pixel_array.astype(np.float32) * float(d.RescaleSlope) + float(d.RescaleIntercept)
        hu = ndi.zoom(hu, float(d.PixelSpacing[0]) / PIXEL_MM, order=1)
        canvas = np.full((SIZE, SIZE), -1000.0, np.float32)
        h, w = min(SIZE, hu.shape[0]), min(SIZE, hu.shape[1])
        y0, x0 = (hu.shape[0] - h) // 2, (hu.shape[1] - w) // 2
        Y0, X0 = (SIZE - h) // 2, (SIZE - w) // 2
        canvas[Y0:Y0 + h, X0:X0 + w] = hu[y0:y0 + h, x0:x0 + w]
        out.append((float(d.ImagePositionPatient[2]), canvas))
    return out


def table_shift(area1: np.ndarray, area2: np.ndarray, max_shift: int = 30) -> int:
    """Deslocamento s (em fatias) que melhor alinha o perfil de área do pulmão: fatia k do exame 1 ↔ k + s do 2."""
    best, best_s = -np.inf, 0
    for s in range(-max_shift, max_shift + 1):
        a = area1[max(0, -s):len(area1) - max(0, s + len(area1) - len(area2))]
        b = area2[max(0, s):max(0, s) + len(a)]
        if len(a) > 20 and np.std(a) > 0 and np.std(b) > 0:
            r = np.corrcoef(a, b)[0, 1]
            if r > best:
                best, best_s = r, s
    return best_s


def status(z: float) -> str:
    return "aprovada" if abs(z) <= 1 else "revisão" if abs(z) <= 2 else "reprovada"


def old_ruler(history: Path) -> dict:
    cal = json.loads(history.read_text())["calibration"]
    entre = cal.get("iqr_entre_cts") or {}
    nps = cal["nps_reference"]["metrics"]
    old = {"mean": cal["mean_iqr"], "ll": cal["ll_iqr"], "nex": cal["nex_reference"]["iqr"],
           **{f"glcm_{k}": v for k, v in cal["glcm_iqr"].items()}, **{f"wavelet_{k}": v for k, v in cal["wavelet_iqr"].items()},
           **{f"nps_{k}": v.get("iqr_entre_cts", v["iqr"]) for k, v in nps.items()}}
    return {**old, **entre}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--history", type=Path, default=Path("outputs/placar/historico.json"),
                   help="histórico com a calibração antiga (régua entre CTs e régua de tons)")
    p.add_argument("--save-regua", action="store_true",
                   help="grava no regua_fatias_coladas.json a régua final = max(fatias coladas, reteste) por métrica")
    args = p.parse_args()

    from frameworks.texture_evaluator.run_mvp import context_from_dict
    ctx = context_from_dict(json.loads(args.history.read_text())["calibration"])
    regua_nova, regua_velha = load_regua(), old_ruler(args.history)
    args.output.mkdir(parents=True, exist_ok=True)

    slices, retest = [], []
    for patient in sorted(d for d in args.data.iterdir() if d.is_dir()):
        exams = []
        for e in ("exame1", "exame2"):
            vol = load_exam(patient / e)
            masks = [lung_mask(hu) for _, hu in vol]
            exams.append((vol, masks))
        shift = table_shift(*(np.array([m.mean() for m in masks]) for _, masks in exams))
        measured = []
        for e, (vol, masks) in enumerate(exams, 1):
            values = {}
            for k, ((z, hu), mask) in enumerate(zip(vol, masks)):
                if valid_slice(mask):
                    values[k] = measure_slice(hu_to_dsr(hu), mask, ctx)
                    slices.append({"patient": patient.name, "phase": f"exame{e}", "slice": k, **values[k]})
            measured.append(values)
        for k, v1 in measured[0].items():
            v2 = measured[1].get(k + shift)
            if v2:
                retest.append({"patient": patient.name, "slice1": k, "slice2": k + shift,
                               **{m: v2[m] - v1[m] for m in METRICS}})
        print(f"{patient.name}: {len(measured[0])} + {len(measured[1])} fatias válidas, deslocamento {shift} fatias", flush=True)

    for name, rows in (("por_fatia.csv", slices), ("reteste_por_par.csv", retest)):
        with open(args.output / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    summary = {}
    for m in METRICS:
        deltas = np.array([r[m] for r in retest], float)
        deltas = deltas[np.isfinite(deltas)]
        colada_rider, _ = paired_ruler(slices, m, 1)
        line = {"regua_coladas_4dlung": regua_nova[m], "regua_coladas_rider": colada_rider, "regua_entre_cts": regua_velha[m],
                "reteste_2x_mediana": float(2 * np.median(np.abs(deltas))), "pares_reteste": int(deltas.size)}
        for label, ruler in (("velha", regua_velha[m]), ("nova", regua_nova[m])):
            st = [status(d / ruler) for d in deltas]
            line[f"reteste_{label}"] = {s: round(100 * st.count(s) / len(st), 1) for s in ("aprovada", "revisão", "reprovada")}
        summary[m] = line
    (args.output / "resumo.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    if args.save_regua:
        data = json.loads(REGUA_FILE.read_text())
        data["reteste_rider"] = {m: s["reteste_2x_mediana"] for m, s in summary.items()}
        data["regua"] = {m: max(data["metricas"][m]["coladas"], data["reteste_rider"][m]) for m in METRICS}
        data["regra"] = ("régua = max(variação entre fatias coladas do 4D-Lung, variação entre duas tomografias do mesmo "
                         "paciente no mesmo dia do RIDER), cada uma como 2 × mediana |Δ|")
        REGUA_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    print(f"\n{'métrica':16s} {'coladas 4D':>10s} {'coladas RIDER':>13s} {'entre CTs':>10s} {'reteste':>9s}   reteste aprov/rev/repr: régua velha | nova")
    for m, s in summary.items():
        v, n = s["reteste_velha"], s["reteste_nova"]
        print(f"{m:16s} {s['regua_coladas_4dlung']:10.4g} {s['regua_coladas_rider']:13.4g} {s['regua_entre_cts']:10.4g} {s['reteste_2x_mediana']:9.4g}"
              f"   {v['aprovada']:5.1f}/{v['revisão']:5.1f}/{v['reprovada']:5.1f} | {n['aprovada']:5.1f}/{n['revisão']:5.1f}/{n['reprovada']:5.1f}")


if __name__ == "__main__":
    main()
