"""Gera `CASO_generate.tiff` para cada original de uma pasta com o gerador do lung-agent-lab, nos parâmetros do gpbo-11.

Roda com o Python do lung-agent-lab (é lá que estão o modelo e as dependências):

    ../lung-agent-lab/.venv/bin/python frameworks/regua/gerar_gpbo11.py data/sinteticas/4DLung-novos

Pula as que já têm `_generate.tiff`, então pode ser interrompido e retomado.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

LAB = Path(__file__).resolve().parents[3] / "lung-agent-lab"
sys.path.insert(0, str(LAB / "generator"))

from generate_one import generate_image  # noqa: E402
from models import DEFAULT_AEKL, DEFAULT_CONFIG, DEFAULT_LDM, choose_device, load_models  # noqa: E402

PARAMS = json.loads((LAB / "runs/real/gpbo-11-full/parametros.json").read_text())["candidate"]


def main() -> None:
    folder = Path(sys.argv[1])
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else None
    originals = sorted(p for p in folder.glob("*.tiff") if not p.name.endswith(("_generate.tiff", "_mask.tiff")))
    todo = [p for p in originals if not p.with_name(f"{p.stem}_generate.tiff").exists()][:limit]
    device = choose_device("auto")
    stage1, diffusion, config = load_models(device, DEFAULT_CONFIG, DEFAULT_AEKL, DEFAULT_LDM)
    print(f"{len(todo)} de {len(originals)} a gerar · {device} · {PARAMS}", flush=True)
    for i, src in enumerate(todo, 1):
        t = time.time()
        generate_image(src, src.with_name(f"{src.stem}_generate.tiff"), stage1, diffusion, config, device,
                       steps=PARAMS["steps"], noise_level=PARAMS["noise_level"], scale_factor=PARAMS["scale_factor"],
                       seed=PARAMS["seed"], eta=PARAMS["eta"], latent_noise_scale=PARAMS["latent_noise_scale"],
                       conditioning_noise_scale=PARAMS["conditioning_noise_scale"])
        print(f"[{i}/{len(todo)}] {src.stem} · {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    main()
