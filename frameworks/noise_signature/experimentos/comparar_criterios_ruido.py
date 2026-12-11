"""Compara o critério de ruído antigo do framework com o novo, nos mesmos cortes e nos mesmos testes.

- **Antigo** (`noise_evaluator.integration`, até 10/12/2026): NPS local no pulmão, ROIs de 32 px,
  quatro leituras (quantidade, grão, padrões largos, grão fino), régua = IQR entre CTs reais.
- **Novo** (`noise_signature.criterio_nps`): NPS pela autocovariância com máscara no tecido mole,
  três leituras (quantidade, grão, padrões largos), régua = cortes vizinhos da mesma série.

Os dois têm o mesmo teste de manchas no ar, que fica fora desta comparação (só o NPS é comparado).
Os testes são os de `validar_criterio_nps.py`: cópia perfeita com outro ruído, brilho, vizinho real,
defeitos conhecidos e as sintéticas Dsr, Dsr-baseline e Dsr-gpbo11.

Atenção: o "antigo" aqui é o `noise_evaluator` da branch `ruido-experimental-matheus` antes do merge
(NPS do pulmão). Depois do merge com a main, `frameworks.noise_evaluator.integration` é o juiz com máscara
no tecido mole; para refazer a comparação com o NPS do pulmão, rode o script no commit 7176b00.
A comparação com o juiz da main está em `resultados/ruido_criterio_nps/comparacao.md`.

Uso: .venv/bin/python -W ignore -m frameworks.noise_signature.experimentos.comparar_criterios_ruido \\
         --old-history CAMINHO/historico_antigo.json --new-history outputs/placar/historico.json
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from frameworks.noise_evaluator import integration as old
from frameworks.noise_signature import criterio_nps as cn
from frameworks.noise_signature.experimentos import validar_criterio_nps as v

STATUSES = ("aprovada", "revisão", "reprovada")
OLD_METRICS = old.NPS_METRICS


def old_nps_verdict(row: dict) -> tuple[str, dict]:
    if not row.get("nps_available"):
        return "inconclusivo", {}
    per = {key: row[f"nps_{key}_status"] for key in OLD_METRICS}
    return max(per.values(), key=STATUSES.index), per


def new_nps_verdict(row: dict) -> tuple[str, dict]:
    if not row.get("nps_available"):
        return "inconclusivo", {}
    per = {key: row[f"nps_{key}_status"] for key in cn.NPS_METRICS}
    return max(per.values(), key=STATUSES.index), per


def run_case(task):
    index, case_id, refs, synth, partner = task
    valid, _ = v.load()
    case = valid[case_id]
    rng = np.random.default_rng(v.SEED + index)   # os mesmos defeitos da validação
    images = {**v.defects(case, rng), **synth}
    if partner:
        images["vizinho real (mesma série)"] = valid[partner].original
    rows = []
    for name, image in images.items():
        a = old.evaluate_nps_pair(case.original, image, case.lung_mask, refs["old"])
        b = cn.evaluate_pair(case.original, image, case.lung_mask, refs["new"])
        va, pa = old_nps_verdict(a)
        vb, pb = new_nps_verdict(b)
        rows.append({"condition": name, "case_id": case_id, "old": va, "new": vb,
                     **{f"old_{k}": s for k, s in pa.items()}, **{f"new_{k}": s for k, s in pb.items()},
                     "old_rois": a.get("nps_roi_count", 0), "new_tiles": b.get("nps_tiles", 0)})
    return rows


def pct(counter: Counter, n: int, key: str) -> float:
    return 100 * counter[key] / n if n else float("nan")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--old-history", type=Path, required=True)
    parser.add_argument("--new-history", type=Path, default=Path("outputs/placar/historico.json"))
    parser.add_argument("--output-dir", type=Path, default=Path("resultados/ruido_criterio_nps"))
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    refs = {"old": json.loads(args.old_history.read_text())["calibration"]["nps_reference"],
            "new": json.loads(args.new_history.read_text())["calibration"]["nps_reference"]}

    valid, _ = v.load()
    ids = sorted(valid)
    partners = {a: b for a, b in refs["new"]["neighbour_pairs"]}
    synth = {i: {} for i in ids}
    for name, folder in v.SETS.items():
        other, _ = v.ns_eval.load_valid(folder, v.DGEN)
        for case in other:
            if case.paths.case_id in synth:
                synth[case.paths.case_id][name] = case.synthetic
    tasks = [(k, i, refs, synth[i], partners.get(i, "")) for k, i in enumerate(ids)]
    rows = []
    with ProcessPoolExecutor(args.workers) as pool:
        for part in pool.map(run_case, tasks):
            rows.extend(part)
    v.write_csv(args.output_dir / "comparacao_por_corte.csv", rows)

    table = []
    for name, group, expected in v.CONDITIONS:
        sub = [r for r in rows if r["condition"] == name]
        n = len(sub)
        line = {"condition": name, "group": group, "expected": expected, "n": n}
        for side in ("old", "new"):
            c = Counter(r[side] for r in sub)
            line.update({f"{side}_{s}": pct(c, n, s) for s in (*STATUSES, "inconclusivo")})
        metrics = {"old": OLD_METRICS, "new": cn.NPS_METRICS}
        for side, keys in metrics.items():
            for key in keys:
                line[f"{side}_{key}_apontada"] = pct(Counter(r.get(f"{side}_{key}") in {"revisão", "reprovada"} for r in sub), n, True)
        table.append(line)
        print(f"{name:45s} n={n:2d} | antigo apr {line['old_aprovada']:5.1f} rep {line['old_reprovada']:5.1f} inc {line['old_inconclusivo']:4.1f}"
              f" | novo apr {line['new_aprovada']:5.1f} rep {line['new_reprovada']:5.1f} inc {line['new_inconclusivo']:4.1f}"
              f" | antigo por leitura " + " ".join(f"{k} {line[f'old_{k}_apontada']:3.0f}" for k in OLD_METRICS))
    v.write_csv(args.output_dir / "comparacao_condicoes.csv", table)
    rois = [r["old_rois"] for r in rows if r["condition"] == "Dsr"]
    tiles = [r["new_tiles"] for r in rows if r["condition"] == "Dsr"]
    print("ROIs (antigo) por corte: mediana", np.median(rois), "min", min(rois), "| blocos (novo): mediana", np.median(tiles), "min", min(tiles))


if __name__ == "__main__":
    main()
