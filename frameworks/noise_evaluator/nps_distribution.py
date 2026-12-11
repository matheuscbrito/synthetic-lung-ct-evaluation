"""Distribuição do NPS com máscara em várias versões do gerador, ao lado do juiz.

Para cada corte válido do DSR e cada versão disponível, este estudo calcula:

- o NPS com máscara de tecido mole (o mesmo do Workbench) e a diferença da
  sintética para a original em IQR das originais (quantidade, grão, grão fino);
- o veredito do juiz congelado (`calibracao/dsr-v1.json`): brilho, textura,
  par e resultado final, mais a nota por corte usada no `lung-agent-lab`.

Nada aqui muda régua, limiar ou calibração: só lê e mede. O resultado fica em
`outputs/nps_distribution/` (CSV, curvas e o relatório visual em `index.html`).

    .venv/bin/python -m frameworks.noise_evaluator.nps_distribution
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from statistics import mean

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frameworks.noise_evaluator import masked_nps  # noqa: E402
from frameworks.noise_evaluator.integration import NPS_METRICS, STATUS_ORDER, calibrate_nps, status_from_z  # noqa: E402
from wavelet.src.load_data import CasePaths  # noqa: E402
from wavelet.src.validate_cases import RejectedCase, validate_case  # noqa: E402

HISTORY = ROOT / "frameworks" / "texture_evaluator" / "calibracao" / "dsr-v1.json"
ORIGINALS = ROOT / "dados" / "Dgen"  # originais e máscaras; os pixels das originais são os mesmos do Dsr
LAB = ROOT.parent / "lung-agent-lab" / "runs" / "real"


def _lab(name: str) -> list[Path]:
    """Um lote do funil do laboratório reaproveita os cortes dos escopos menores."""
    return [LAB / f"{name}-{scope}" / sub for scope in ("full", "quick", "screen") for sub in ("synthetics", "")]


@dataclass
class Version:
    key: str
    label: str
    detail: str
    dirs: list[Path] = field(default_factory=list)

    def synthetic(self, case_id: str) -> Path | None:
        for folder in self.dirs:
            path = folder / f"{case_id}_generate.tiff"
            if path.is_file():
                return path
        return None


VERSIONS = [
    Version("dgen", "Dgen", "outro gerador, mesmas originais", [ROOT / "dados" / "Dgen"]),
    Version("dsr", "DSR", "sintéticas originais do DSR", [ROOT / "dados" / "Dsr"]),
    Version("ldm-base", "LDM baseline", "steps 25 · eta 0 · escalas 1,0", [ROOT / "dados" / "Dsr-baseline", *_lab("baseline")]),
    Version("ldm-s35", "LDM steps 35", "L2 · eta 0", _lab("candidate-01")),
    Version("ldm-e25", "LDM eta 0,25", "L8 · steps 35", _lab("candidate-07")),
    Version("ldm-e35", "LDM eta 0,35", "L9 · steps 35", _lab("candidate-08")),
    Version("ldm-m12", "LDM eta 0,4 + cond 1,4", "M12 · melhor da busca do agente", _lab("matheus-best")),
    Version("gpbo11", "GPBO-11", "steps 43 · eta 0,77 · latente 0,75 · cond 1,5", [ROOT / "dados" / "Dsr-gpbo11", *_lab("gpbo-11")]),
]


def patient_of(case_id: str) -> str:
    return case_id.split()[0].split("-")[1][:6]


def case_score(row: dict, verdicts: dict) -> float:
    """Mesma fórmula de `lung-agent-lab/generator/reporting.case_score` (nota 0–100 por corte)."""
    energy = 100.0 * float(row["glcm_energy_synthetic"]) / float(row["glcm_energy_real"])
    texture = [float(row["wavelet_fine_pct"]), float(row["wavelet_coarse_pct"]), float(row["glcm_contrast_pct"]), energy]
    texture_error = mean(min(abs(v - 100.0), 100.0) for v in texture)
    ratio_error = min(abs(float(row["wavelet_ratio"]) - 1.0) * 100.0, 100.0)
    score = 100.0 - 0.75 * texture_error - 0.25 * ratio_error
    score -= 40.0 * (verdicts["pair_status"] != "ok") + 20.0 * (verdicts["brightness"] != "aprovada")
    score -= 10.0 * (row.get("density_status") != "ok") + 5.0 * (row.get("nex_status") != "ok")
    return round(max(0.0, min(100.0, score)), 4)


JUDGE_TAG = "juiz-v1"
_RUNNER = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from frameworks.texture_evaluator import evaluate_one
for job in json.loads(Path(sys.argv[2]).read_text()):
    sys.argv = ["evaluate_one", "--original", job["original"], "--synthetic", job["synthetic"], "--mask", job["mask"],
                "--history", job["history"], "--output", job["output"]]
    try:
        evaluate_one.main()
    except SystemExit as exc:
        Path(job["output"]).write_text(json.dumps({"rejected": str(exc)}))
"""


def frozen_judge(jobs: list[dict], workdir: Path) -> None:
    """Roda o juiz exatamente como na tag congelada, numa cópia extraída com `git archive`.

    O `main` do avaliador já mudou regras (por exemplo o NEx) depois da tag; o laboratório
    usa a tag. Assim as notas daqui batem com as do `lung-agent-lab`.
    """
    if not jobs:
        return
    tree = workdir / f"_{JUDGE_TAG}"
    if not (tree / "frameworks").is_dir():
        tree.mkdir(parents=True, exist_ok=True)
        archive = subprocess.run(["git", "-C", str(ROOT), "archive", JUDGE_TAG, "frameworks", "wavelet"], check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(tree)], input=archive, check=True)
    job_file = workdir / "judge_jobs.json"
    job_file.write_text(json.dumps(jobs), encoding="utf-8")
    print(f"juiz {JUDGE_TAG}: avaliando {len(jobs)} pares...", flush=True)
    subprocess.run([sys.executable, "-c", _RUNNER, str(tree), str(job_file)], check=True, cwd=tree,
                   stdout=subprocess.DEVNULL)


def judge_summary(evaluation: dict) -> dict:
    if "rejected" in evaluation:
        return {"judge_final": "rejeitar", "judge_reasons": evaluation["rejected"], "judge_pair": "inválido"}
    row, verdicts = evaluation["measurements"], evaluation["verdicts"]
    return {
        "judge_final": verdicts["final"], "judge_texture": verdicts["texture"], "judge_brightness": verdicts["brightness"],
        "judge_pair": verdicts["pair_status"], "judge_reasons": verdicts["final_reasons"],
        "judge_score": case_score(row, verdicts), "pair_correlation": float(row["pair_correlation"]),
        **{key: float(row[key]) for key in ("glcm_contrast_pct", "wavelet_fine_pct", "wavelet_coarse_pct")},
    }


def _validate(case_id: str, synthetic: Path):
    return validate_case(CasePaths(case_id, ORIGINALS / f"{case_id}.tiff", synthetic,
                                   ORIGINALS / f"{case_id}_mask.tiff"), erosion_radius=2)


def run(versions: list[Version], output: Path, judge_cache: Path, limit: int | None = None) -> dict:
    history = json.loads(HISTORY.read_text(encoding="utf-8"))
    case_ids = sorted(history["originals"])[:limit]
    bases = {cid: _validate(cid, ORIGINALS / f"{cid}.tiff") for cid in case_ids}
    if any(isinstance(b, RejectedCase) for b in bases.values()):
        raise RuntimeError("uma original da régua foi recusada; confira dados/Dgen")
    reference = calibrate_nps(list(bases.values()))

    rows, n_freq = [], masked_nps.NFFT // 2 + 1
    profiles = np.full((len(case_ids), len(versions) + 1, n_freq), np.nan)
    pooled = {"original": [np.zeros((1, *_lag_shape())), np.zeros(_lag_shape()), 0]}
    pooled |= {v.key: [np.zeros((2, *_lag_shape())), np.zeros(_lag_shape()), 0] for v in versions}
    judge_cache.mkdir(parents=True, exist_ok=True)
    jobs = []
    for cid in case_ids:
        for v in versions:
            path, cache = v.synthetic(cid), judge_cache / v.key / f"{cid}.json"
            if path is not None and not cache.is_file():
                cache.parent.mkdir(parents=True, exist_ok=True)
                jobs.append({"original": str(ORIGINALS / f"{cid}.tiff"), "synthetic": str(path),
                             "mask": str(ORIGINALS / f"{cid}_mask.tiff"), "history": str(HISTORY), "output": str(cache)})
    frozen_judge(jobs, output)

    for i, cid in enumerate(case_ids):
        base = bases[cid]
        present, cases = [], []
        for v in versions:
            path = v.synthetic(cid)
            if path is None:
                rows.append({"case_id": cid, "patient": patient_of(cid), "version": v.key, "available": False})
                continue
            case = _validate(cid, path)
            if isinstance(case, RejectedCase):
                rows.append({"case_id": cid, "patient": patient_of(cid), "version": v.key, "available": False,
                             "judge_final": "rejeitar", "judge_reasons": case.reason})
                continue
            present.append(v)
            cases.append(case)
        host = masked_nps.soft_tissue_host(base.original, base.lung_mask)
        sums = masked_nps.masked_sums(host, base.original, *(c.synthetic for c in cases))
        try:
            freq, prof = masked_nps.radial_profiles(sums.products, sums.pairs)
        except ValueError:
            freq, prof = None, None
        if prof is not None:
            profiles[i, 0] = prof[0]
            real = masked_nps.decision_features(freq, prof[0])
            pooled["original"][0][0] += sums.products[0]
            pooled["original"][1] += sums.pairs
            pooled["original"][2] += 1
        for j, (v, case) in enumerate(zip(present, cases), start=1):
            verdict = judge_summary(json.loads((judge_cache / v.key / f"{cid}.json").read_text(encoding="utf-8")))
            row = {"case_id": cid, "patient": patient_of(cid), "version": v.key, "available": True,
                   "tiles": sums.tiles, "unique_pixels": int(sums.used.sum()),
                   "zero_lag_pairs": int(sums.pairs[masked_nps.LAG, masked_nps.LAG]), **verdict}
            if prof is not None and verdict.get("judge_pair") != "ok":
                row["nps_verdict"] = "inconclusivo"
                row["nps_note"] = "anatomia não alinhada: a máscara da original não cai no mesmo tecido"
            elif prof is not None:
                k = 1 + versions.index(v)
                profiles[i, k] = prof[j]
                gen = masked_nps.decision_features(freq, prof[j])
                zs = {}
                for key in NPS_METRICS:
                    z = (gen[key] - real[key]) / reference["metrics"][key]["iqr"]
                    zs[key] = z
                    row.update({f"nps_{key}_real": real[key], f"nps_{key}_synthetic": gen[key],
                                f"nps_{key}_z": z, f"nps_{key}_status": status_from_z(z)})
                row["nps_quantity_ratio"] = gen["quantity"] / real["quantity"]
                row["nps_worst_abs_z"] = max(abs(z) for z in zs.values())
                row["nps_verdict"] = max((row[f"nps_{k}_status"] for k in NPS_METRICS), key=STATUS_ORDER.get)
                acc = pooled[v.key]
                acc[0][0] += sums.products[0]
                acc[0][1] += sums.products[j]
                acc[1] += sums.pairs
                acc[2] += 1
            else:
                row["nps_verdict"] = "inconclusivo"
            rows.append(row)
        print(f"[{i + 1}/{len(case_ids)}] {cid}: {len(present)} versões", flush=True)

    freq = np.arange(n_freq) / masked_nps.NFFT
    ensemble = {}
    for key, (products, pairs, count) in pooled.items():
        if count:
            _, p = masked_nps.radial_profiles(products, pairs)
            ensemble[key] = {"cases": count, "original": p[0].tolist(), "synthetic": p[-1].tolist()}
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output / "curves.npz", freq=freq, profiles=profiles, case_ids=np.array(case_ids),
                        versions=np.array(["original", *[v.key for v in versions]]))
    fields = sorted({k for r in rows for k in r}, key=lambda k: (k not in ("case_id", "patient", "version"), k))
    with (output / "per_slice.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        writer.writerows(rows)
    meta = {"reference": reference, "case_ids": case_ids, "freq": freq.tolist(), "ensemble": ensemble,
            "versions": [{"key": v.key, "label": v.label, "detail": v.detail,
                          "dirs": [str(d) for d in v.dirs if d.is_dir()]} for v in versions],
            "bands": {"low": masked_nps.LOW, "grain": masked_nps.GRAIN, "fine": masked_nps.FINE}}
    (output / "study.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"rows": rows, "meta": meta}


def _lag_shape() -> tuple[int, int]:
    n = 2 * masked_nps.LAG + 1
    return n, n


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "nps_distribution")
    parser.add_argument("--only", nargs="*", help="chaves das versões a incluir (padrão: todas)")
    parser.add_argument("--report-only", action="store_true", help="só refaz o relatório a partir do CSV salvo")
    parser.add_argument("--limit", type=int, help="só os primeiros N cortes (teste rápido)")
    args = parser.parse_args()
    versions = [v for v in VERSIONS if not args.only or v.key in args.only]
    if not args.report_only:
        run(versions, args.output_dir, args.output_dir / "judge", args.limit)
    from frameworks.noise_evaluator.nps_distribution_report import build_report
    print(f"Relatório: {build_report(args.output_dir, versions)}")


if __name__ == "__main__":
    main()
