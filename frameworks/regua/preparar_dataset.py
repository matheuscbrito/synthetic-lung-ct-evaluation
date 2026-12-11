"""Prepara originais e máscaras no formato do Dsr a partir de volumes do 4D-Lung (NIfTI) ou do RIDER (DICOM).

Saída numa pasta plana, como o Dsr: `CASO.tiff` (original em unidades do Dsr, 512 × 512, float32) e
`CASO_mask.tiff` (pulmão = 1). Depois o gerador escreve `CASO_generate.tiff` ao lado.

- Só entram fatias que passam no filtro de cortes válidos do avaliador (dois pulmões, área 3–35%).
- Por paciente, `--per-patient` fatias espaçadas por igual entre as válidas.
- 4D-Lung: as fatias giram pelas 10 fases (g000…g090), como no Dsr, que mistura fases.
- RIDER: só o `exame1`, reamostrado para o pixel do Dsr (0,98 mm).
- Máscara automática por limiar (`fatias_coladas.lung_mask`; Dice 0,98 contra as máscaras do Dsr).

    python -m frameworks.regua.preparar_dataset 4dlung data/monai_physio_pilot/TCIA-4DLung data/sinteticas/4DLung-novos --skip 100_HM10395,117_HM10395
    python -m frameworks.regua.preparar_dataset rider data/RIDER-Lung-CT data/sinteticas/RIDER
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import tifffile

from .fatias_coladas import hu_to_dsr, lung_mask, valid_slice
from .reteste_rider import load_exam


def spread(items: list, n: int) -> list:
    if len(items) <= n:
        return items
    return [items[int(round(i))] for i in np.linspace(0, len(items) - 1, n)]


def save(out: Path, case: str, hu: np.ndarray, mask: np.ndarray) -> None:
    tifffile.imwrite(out / f"{case}.tiff", hu_to_dsr(hu).astype(np.float32))
    tifffile.imwrite(out / f"{case}_mask.tiff", mask.astype(np.float32))


def from_4dlung(src: Path, out: Path, per_patient: int, skip: set[str]) -> int:
    import nibabel as nib
    count = 0
    for patient in sorted(d for d in src.iterdir() if d.is_dir() and d.name not in skip):
        phases = sorted(patient.glob("*_g*.nii.gz"))
        if not phases:
            continue
        ref = np.asarray(nib.load(str(phases[0])).dataobj, dtype=np.float32)
        valid = [k for k in range(ref.shape[2]) if valid_slice(lung_mask(np.rot90(ref[:, :, k])))]
        cache = {}
        for i, k in enumerate(spread(valid, per_patient)):
            path = phases[i % len(phases)]
            if path not in cache:
                cache[path] = np.asarray(nib.load(str(path)).dataobj, dtype=np.float32)
            hu = np.rot90(cache[path][:, :, k]).astype(np.float32)
            mask = lung_mask(hu)
            if valid_slice(mask):
                save(out, f"4DL-{patient.name.split('_')[0]}-{path.name[-10:-7]}-s{k:03d}", hu, mask)
                count += 1
        print(f"{patient.name}: {count} cortes até agora", flush=True)
    return count


def from_rider(src: Path, out: Path, per_patient: int) -> int:
    count = 0
    for patient in sorted(d for d in src.iterdir() if d.is_dir()):
        vol = load_exam(patient / "exame1")
        valid = [(k, hu, m) for k, (_, hu) in enumerate(vol) if valid_slice(m := lung_mask(hu))]
        for k, hu, mask in spread(valid, per_patient):
            save(out, f"RIDER-{patient.name.split('-')[1]}-s{k:03d}", hu, mask)
            count += 1
        print(f"{patient.name}: {count} cortes até agora", flush=True)
    return count


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("kind", choices=("4dlung", "rider"))
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--per-patient", type=int, default=10)
    p.add_argument("--skip", default="", help="pacientes a pular (os que já estão no Dsr), separados por vírgula")
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    n = (from_4dlung(args.source, args.output, args.per_patient, set(filter(None, args.skip.split(","))))
         if args.kind == "4dlung" else from_rider(args.source, args.output, args.per_patient))
    print(f"{n} cortes em {args.output}")


if __name__ == "__main__":
    main()
