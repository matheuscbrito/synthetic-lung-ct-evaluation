"""Régua das fatias coladas: quanto cada medida do framework muda entre duas fatias reais lado a lado.

A sintética é comparada com a **própria** original (mesmo corte, mesma anatomia, mesma dose).
A pergunta certa para a régua é: "quanto essa medida muda naturalmente entre duas imagens reais
que deveríamos aceitar como equivalentes?". A régua antiga respondia com a variação entre CTs de
pacientes diferentes, que mistura dose, tamanho do corpo e anatomia, e por isso fica larga demais.

Aqui a resposta vem de volumes completos (todas as fatias de uma fase do exame):

- **coladas**: fatia k e k+1 da mesma fase (mesma máquina, mesma dose, 3 mm de distância, ruído independente).
  Régua = 2 × mediana |Δ|, que é o IQR de uma diferença simétrica.
- **entre CTs**: IQR da medida entre todas as fatias de pacientes diferentes (a régua antiga), para comparar.

Uso:
    python -m frameworks.regua.fatias_coladas --volumes PASTA_4DLUNG --output resultados/regua_fatias_coladas
A pasta tem uma subpasta por paciente com `*_gNNN.nii.gz` (uma fase por arquivo), em HU.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi
from skimage.measure import label, regionprops

# unidades do Dsr: ar −1000 HU → −0,606; tecido mole +40 HU → 1,9 (README, conversão pelos picos do histograma)
AIR_VALUE, SOFT_VALUE, SOFT_HU = -0.606, 1.9, 40.0
SLOPE = (SOFT_VALUE - AIR_VALUE) / (SOFT_HU + 1000.0)
# mesmos filtros de validate_case
MIN_COMPONENT, MIN_AREA, MAX_AREA = 800, 0.03, 0.35
REGUA_FILE = Path(__file__).with_name("regua_fatias_coladas.json")


def hu_to_dsr(hu: np.ndarray) -> np.ndarray:
    return ((np.maximum(hu, -1000.0) + 1000.0) * SLOPE + AIR_VALUE).astype(np.float64)


def lung_mask(hu: np.ndarray) -> np.ndarray:
    """Pulmão por limiar: ar dentro do corpo (< −400 HU), sem o ar de fora, com vasos preenchidos."""
    air = hu < -400
    labels = label(air)
    border = set(np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]])))
    inside = np.isin(labels, [r.label for r in regionprops(labels) if r.label not in border and r.area >= MIN_COMPONENT])
    inside = ndi.binary_closing(inside, structure=np.ones((5, 5)), iterations=2)
    filled = ndi.binary_fill_holes(inside)
    return filled & (hu < 200)


def valid_slice(mask: np.ndarray) -> bool:
    components = [r for r in regionprops(label(mask)) if r.area >= MIN_COMPONENT]
    return len(components) >= 2 and MIN_AREA <= mask.mean() <= MAX_AREA


def volume_slices(path: Path):
    """(índice, imagem em unidades do Dsr, máscara do pulmão) das fatias válidas de um volume NIfTI."""
    import nibabel as nib
    vol = np.asarray(nib.load(str(path)).dataobj, dtype=np.float32)
    for k in range(vol.shape[2]):
        hu = np.rot90(vol[:, :, k])
        mask = lung_mask(hu)
        if valid_slice(mask):
            yield k, hu_to_dsr(hu), mask


def measure_slice(image: np.ndarray, mask: np.ndarray, ctx) -> dict[str, float]:
    """As mesmas medidas que as réguas do placar usam (brilho, textura e ruído), numa imagem só."""
    from frameworks.noise_evaluator import masked_nps
    from frameworks.texture_evaluator.glcm.src import extract_glcm
    from frameworks.texture_evaluator.nex_referencia import measure as nex_measure
    from wavelet.src.wavelet_brightness import ll_mean
    from wavelet.src.wavelet_diagnostico import raw_readings

    ruler = ctx.ruler
    g = extract_glcm(image, mask, ctx.scale)
    w = raw_readings(image, mask, ruler, ctx.settings)
    out = {
        "mean": float(image[mask].mean()),
        "ll": float(ll_mean(image, mask, ruler["p1"], ruler["p99"], "haar", 2, .9)),
        "glcm_contrast": float(g["glcm_contrast"]), "glcm_energy": float(g["glcm_energy"]),
        "wavelet_fine": w["fine"], "wavelet_coarse": w["coarse"], "wavelet_entropy": w["entropy"],
    }
    nex = nex_measure(image, mask)
    out["nex"] = float("nan") if nex["poucas_janelas"] else float(nex["nex_roi"])
    try:
        _, freq, profiles = masked_nps.measure(image, mask)
        nps = masked_nps.decision_features(freq, profiles[0])
    except ValueError:
        nps = {"quantity": np.nan, "grain": np.nan, "high_band": np.nan}
    out.update({f"nps_{k}": float(v) for k, v in nps.items()})
    return out


METRICS = ("mean", "ll", "glcm_contrast", "glcm_energy", "wavelet_fine", "wavelet_coarse", "wavelet_entropy",
           "nex", "nps_quantity", "nps_grain", "nps_high_band")


def paired_ruler(rows: list[dict], metric: str, step: int = 1) -> tuple[float, int]:
    """2 × mediana |Δ| entre fatias a `step` de distância, na mesma fase do mesmo paciente."""
    by_volume: dict[tuple, dict[int, float]] = {}
    for r in rows:
        by_volume.setdefault((r["patient"], r["phase"]), {})[int(r["slice"])] = float(r[metric])
    deltas = [v[k + step] - v[k] for v in by_volume.values() for k in v if k + step in v]
    deltas = np.abs([d for d in deltas if np.isfinite(d)])
    return (float(2 * np.median(deltas)) if deltas.size else float("nan")), int(deltas.size)


def between_ct_iqr(rows: list[dict], metric: str) -> float:
    values = np.array([float(r[metric]) for r in rows])
    values = values[np.isfinite(values)]
    return float(np.subtract(*np.percentile(values, (75, 25)))) if values.size else float("nan")


def load_regua(path: Path = REGUA_FILE) -> dict | None:
    """Réguas das fatias coladas por métrica (chaves de METRICS), ou None se o arquivo não existe."""
    return json.loads(path.read_text())["regua"] if path.exists() else None


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--volumes", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--history", type=Path, default=Path("outputs/placar/historico.json"),
                   help="histórico do placar: usa a mesma régua de tons (GLCM/Wavelet) já congelada")
    p.add_argument("--phases", default="g000", help="fases a usar, separadas por vírgula")
    p.add_argument("--save-regua", action="store_true", help=f"grava {REGUA_FILE.name}, lido pelo placar")
    args = p.parse_args()

    from frameworks.texture_evaluator.run_mvp import context_from_dict
    ctx = context_from_dict(json.loads(args.history.read_text())["calibration"])
    phases = args.phases.split(",")
    args.output.mkdir(parents=True, exist_ok=True)
    rows = []
    for patient_dir in sorted(d for d in args.volumes.iterdir() if d.is_dir()):
        for phase in phases:
            files = list(patient_dir.glob(f"*_{phase}.nii.gz"))
            if not files:
                continue
            n0 = len(rows)
            for k, image, mask in volume_slices(files[0]):
                rows.append({"patient": patient_dir.name, "phase": phase, "slice": k, **measure_slice(image, mask, ctx)})
            print(f"{patient_dir.name} {phase}: {len(rows) - n0} fatias válidas", flush=True)

    with open(args.output / "por_fatia.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    summary = {}
    for m in METRICS:
        colada, n1 = paired_ruler(rows, m, 1)
        seis, n6 = paired_ruler(rows, m, 6)
        summary[m] = {"coladas": colada, "pares_coladas": n1, "seis_fatias": seis, "pares_seis": n6,
                      "entre_cts_4dlung": between_ct_iqr(rows, m)}
    result = {"fonte": str(args.volumes), "fases": phases, "n_fatias": len(rows),
              "pacientes": sorted({r["patient"] for r in rows}), "metricas": summary}
    (args.output / "resumo.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
    if args.save_regua:
        regua = {m: s["coladas"] for m, s in summary.items()}
        REGUA_FILE.write_text(json.dumps({**result, "regua": regua}, indent=2, ensure_ascii=False))
    for m, s in summary.items():
        print(f"{m:16s} coladas {s['coladas']:.4g}  6 fatias {s['seis_fatias']:.4g}  entre CTs {s['entre_cts_4dlung']:.4g}")


if __name__ == "__main__":
    main()
