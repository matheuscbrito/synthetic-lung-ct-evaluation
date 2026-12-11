"""Gera a sintética de cada corte do RIDER com os parâmetros do gpbo-11 (lung-agent-lab).

Uso (com o Python do lung-agent-lab, que tem torch e os pesos):
  ../lung-agent-lab/.venv/bin/python rider/gerar.py dados/rider_dsr_gpbo11
O lung-agent-lab é procurado ao lado deste repositório; outra pasta: variável LUNG_AGENT_LAB.
Cada sintética leva ~40 s na GPU de um Mac M5. Pula as que já existem.
"""
import json, os, sys
from pathlib import Path

LAB = Path(os.environ.get("LUNG_AGENT_LAB", Path(__file__).resolve().parents[2] / "lung-agent-lab"))
sys.path.insert(0, str(LAB / "generator"))
from generate_one import generate_image  # noqa: E402
from models import choose_device, load_models  # noqa: E402

pasta = Path(sys.argv[1])
p = json.loads((LAB / "runs/placar/gpbo-11-eta0.77-lat0.75-cond1.5/parametros.json").read_text())["candidate"]
device = choose_device("auto")
stage1, diffusion, config = load_models(device)
casos = sorted({c["case_id"]: c for m in sorted(pasta.glob("manifesto*.json")) for c in json.loads(m.read_text())}.values(), key=lambda c: c["case_id"])
for i, c in enumerate(casos, 1):
    out = pasta / f"{c['case_id']}_generate.tiff"
    if out.exists():
        continue
    meta = generate_image(pasta / f"{c['case_id']}.tiff", out, stage1, diffusion, config, device,
                          steps=p["steps"], noise_level=p["noise_level"], scale_factor=p["scale_factor"],
                          seed=p["seed"], eta=p["eta"], latent_noise_scale=p["latent_noise_scale"],
                          conditioning_noise_scale=p["conditioning_noise_scale"])
    print(f"{i}/{len(casos)} {c['case_id']} {meta['elapsed_seconds']:.0f}s", flush=True)
