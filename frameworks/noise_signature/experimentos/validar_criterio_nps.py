"""Validação do critério de ruído (`criterio_nps.py`) antes de fixá-lo no framework.

Pergunta: com os limites de 1 e 2 IQR, o critério aprova o que deve aprovar e
reprova o que deve reprovar? Testa as duas réguas (`reais` e `vizinhos`).

- **Devem aprovar** (controles negativos):
  - vizinho real da mesma série (mesma máquina, outro corte);
  - nova realização do ruído: D + resíduo do Wiener deslocado (`controls.residual_shift_control`);
  - brilho deslocado (+0,05) sem mexer no ruído.
- **Devem ser apontados** (defeitos conhecidos, aplicados na real, com tamanho crescente):
  - ruído a mais (σ × 1,15 / 1,3 / 1,5) e a menos (D + α·R, α = 0,8 / 0,6);
  - grão mais grosso sem mudar a quantidade (resíduo borrado e reescalado);
  - borrar a imagem inteira (σ = 0,5 / 0,8 px);
  - padrões largos (ruído borrado com σ = 3 px somado, 30% / 60% do ruído).
- **Sintéticas reais**: Dsr, Dsr-baseline, Dsr-gpbo11 (estudo de 12/11: Dsr tem grão mais grosso).

Uso: .venv/bin/python -m frameworks.noise_signature.experimentos.validar_criterio_nps --output-dir resultados/ruido_criterio_nps
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter

from frameworks.noise_signature import criterio_nps as cn
from frameworks.noise_signature import evaluate as ns_eval
from frameworks.noise_signature.controls import residual_shift_control
from frameworks.noise_signature.regions import soft_region
from frameworks.noise_signature.residual import wiener_denoise

DSR, DGEN = Path("dados/Dsr"), Path("dados/Dgen")
SETS = {"Dsr": Path("dados/Dsr"), "Dsr-baseline": Path("dados/Dsr-baseline"), "Dsr-gpbo11": Path("dados/Dsr-gpbo11")}
SEED = 20261210

# (nome, grupo, o que se espera)
CONDITIONS = [
    ("vizinho real (mesma série)", "controle", "aprovar"),
    ("nova realização do ruído", "controle", "aprovar"),
    ("brilho +0,05", "controle", "aprovar"),
    ("ruído × 1,15", "defeito: quantidade", "apontar"),
    ("ruído × 1,3", "defeito: quantidade", "apontar"),
    ("ruído × 1,5", "defeito: quantidade", "apontar"),
    ("ruído × 0,8", "defeito: quantidade", "apontar"),
    ("ruído × 0,6", "defeito: quantidade", "apontar"),
    ("grão grosso leve (resíduo borrado 0,6 px)", "defeito: grão", "apontar"),
    ("grão grosso forte (resíduo borrado 1,0 px)", "defeito: grão", "apontar"),
    ("imagem borrada 0,5 px", "defeito: borrado", "apontar"),
    ("imagem borrada 0,8 px", "defeito: borrado", "apontar"),
    ("padrões largos 30%", "defeito: padrões largos", "apontar"),
    ("padrões largos 60%", "defeito: padrões largos", "apontar"),
] + [(name, "sintética", "?") for name in SETS]


def defects(case, rng) -> dict[str, np.ndarray]:
    """As imagens alteradas de um corte real (mesma anatomia).

    A escala do ruído `s` é o σ que o próprio critério mede na real (faixa ≥ 0,125).
    O resíduo R = I − D vem de um Wiener com σ0 = 2s: com o σ0 global (0,027) o
    resíduo pega só ~55% do ruído destas imagens (ruído correlacionado), e "ruído × 0,6"
    mexeria pouco na faixa medida. O tamanho real de cada defeito sai na tabela (% medido).
    """
    img = np.asarray(case.original, float)
    region = soft_region(img, case.lung_mask).host
    s = float(np.exp(cn.measure_image(img, region)["quantity"]))
    d = wiener_denoise(img, 2 * s)
    r = img - d
    out = {"brilho +0,05": img + 0.05}
    for f in (1.15, 1.3, 1.5):
        out[f"ruído × {str(f).replace('.', ',')}"] = img + rng.standard_normal(img.shape) * s * np.sqrt(f * f - 1)
    for a in (0.8, 0.6):
        out[f"ruído × {str(a).replace('.', ',')}"] = d + a * r
    for blur, name in ((0.6, "leve (resíduo borrado 0,6 px)"), (1.0, "forte (resíduo borrado 1,0 px)")):
        rb = gaussian_filter(r, blur)
        gain = np.std(r[region]) / max(np.std(rb[region]), 1e-12) if region.any() else 1.0
        out[f"grão grosso {name}"] = d + gain * rb
    for blur in (0.5, 0.8):
        out[f"imagem borrada {str(blur).replace('.', ',')} px"] = gaussian_filter(img, blur)
    low = gaussian_filter(rng.standard_normal(img.shape), 3.0)
    low /= low.std()
    for a in (0.3, 0.6):
        out[f"padrões largos {int(a * 100)}%"] = img + a * s * low
    out["nova realização do ruído"] = residual_shift_control(img, 2 * s, case.lung_mask, region)[0]
    return out


def flat(cond: str, case_id: str, partner: str, row: dict) -> dict:
    keep = {"condition": cond, "case_id": case_id, "partner_id": partner, "available": row.get("nps_available"),
            "region": row.get("nps_region"), "tiles": row.get("nps_tiles")}
    for key in cn.NPS_METRICS:
        for part in ("real", "synthetic", "d", "d_low", "d_high", "certain"):   # d e o IC independem da régua
            keep[f"{key}_{part}"] = row.get(f"nps_{key}_{part}")
    return keep


def run_case(task):
    index, case_id, ref, synth, partner, region = task
    valid, _ = load()
    case = valid[case_id]
    rng = np.random.default_rng(SEED + index)
    rows = []
    for name, image in defects(case, rng).items():
        rows.append(flat(name, case_id, "", cn.evaluate_pair(case.original, image, case.lung_mask, ref, region=region)))
    for name, image in synth.items():
        rows.append(flat(name, case_id, "", cn.evaluate_pair(case.original, image, case.lung_mask, ref, region=region)))
    if partner:
        other = valid[partner]
        rows.append(flat("vizinho real (mesma série)", case_id, partner, cn.evaluate_pair(case.original, other.original, case.lung_mask, ref, region=region)))
    return rows


_CACHE = {}


def load():
    if "valid" not in _CACHE:
        valid, _ = ns_eval.load_valid(DSR, DGEN)
        _CACHE["valid"] = {c.paths.case_id: c for c in valid}
    return _CACHE["valid"], None


def status(row: dict, key: str, scale: float) -> str:
    d = row.get(f"{key}_d")
    if d in (None, ""):
        return "inconclusivo"
    certain = str(row[f"{key}_certain"]) in {"True", "true", "1"}
    return cn.status_from_z(float(d) / scale) if certain else "aprovada"


def verdict(row: dict, scales: dict) -> tuple[str, dict]:
    per = {key: status(row, key, scales[key]) for key in cn.NPS_METRICS}
    found = [s for s in per.values() if s in cn.METRIC_STATUSES]
    return (max(found, key=cn.METRIC_STATUSES.index) if found else "inconclusivo"), per


def summarize(rows: list[dict], reference: dict) -> list[dict]:
    out = []
    for ruler in ("reais", "vizinhos"):
        scales = {key: cn.scale(reference, key, ruler) for key in cn.NPS_METRICS}
        for name, group, expected in CONDITIONS:
            subset = [r for r in rows if r["condition"] == name]
            if not subset:
                continue
            verdicts, metric_counts = Counter(), {key: Counter() for key in cn.NPS_METRICS}
            for r in subset:
                v, per = verdict(r, scales)
                verdicts[v] += 1
                for key, s in per.items():
                    metric_counts[key][s] += 1
            n = len(subset)
            line = {"ruler": ruler, "condition": name, "group": group, "expected": expected, "n": n,
                    **{f"pct_{s}": 100 * verdicts[s] / n for s in (*cn.METRIC_STATUSES, "inconclusivo")}}
            for key in cn.NPS_METRICS:
                pct = [100 * np.exp(float(r[f"{key}_d"])) if key not in ("grain", "high_band") else 100 * float(r[f"{key}_synthetic"]) / float(r[f"{key}_real"])
                       for r in subset if r.get(f"{key}_d") not in (None, "")]
                line[f"{key}_median_pct"] = float(np.median(pct)) if pct else float("nan")
                line[f"{key}_flagged_pct"] = 100 * (metric_counts[key]["revisão"] + metric_counts[key]["reprovada"]) / n
            out.append(line)
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=Path("resultados/ruido_criterio_nps"))
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--region", choices=("duas", "original"), default=cn.REGION,
                        help="duas: tecido mole das duas imagens (interseção); original: só o da original, como a main")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    valid, _ = load()
    ids = sorted(valid)
    reference = cn.calibrate([valid[i] for i in ids])
    (args.output_dir / "calibracao.json").write_text(json.dumps(reference, indent=2, ensure_ascii=False))
    partners = {a: b for a, b in reference["neighbour_pairs"]}

    synth = {i: {} for i in ids}
    for name, folder in SETS.items():
        other, _ = ns_eval.load_valid(folder, DGEN)
        for case in other:
            if case.paths.case_id in synth:
                assert np.array_equal(case.original, valid[case.paths.case_id].original)
                synth[case.paths.case_id][name] = case.synthetic

    tasks = [(k, i, reference, synth[i], partners.get(i, ""), args.region) for k, i in enumerate(ids)]
    suffix = "" if args.region == cn.REGION else f"_regiao_{args.region}"
    rows = []
    with ProcessPoolExecutor(args.workers) as pool:
        for part in pool.map(run_case, tasks):
            rows.extend(part)
    write_csv(args.output_dir / f"por_corte{suffix}.csv", rows)
    table = summarize(rows, reference)
    write_csv(args.output_dir / f"resumo_condicoes{suffix}.csv", table)
    for line in table:
        print(f"{line['ruler']:9s} {line['condition']:45s} n={line['n']:2d} "
              f"apr {line['pct_aprovada']:5.1f} rev {line['pct_revisão']:5.1f} rep {line['pct_reprovada']:5.1f} inc {line['pct_inconclusivo']:4.1f} | "
              + " ".join(f"{k} {line[f'{k}_median_pct']:6.1f}%/{line[f'{k}_flagged_pct']:4.0f}" for k in cn.NPS_METRICS))


if __name__ == "__main__":
    main()
