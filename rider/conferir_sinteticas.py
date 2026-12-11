"""Confere as sintéticas: brilho e variação dentro do pulmão e uma figura com 5 cortes.

Uso: python rider/conferir_sinteticas.py dados/rider_dsr_gpbo11
"""
import json, sys, numpy as np, tifffile, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from pathlib import Path
p = Path(sys.argv[1]); casos = sorted({c["case_id"]: c for m in sorted(p.glob("manifesto*.json")) for c in json.load(open(m))}.values(), key=lambda c: c["case_id"])
d = []; 
for c in casos:
    o = tifffile.imread(p / f"{c['case_id']}.tiff"); s = tifffile.imread(p / f"{c['case_id']}_generate.tiff"); m = tifffile.imread(p / f"{c['case_id']}_mask.tiff") > 0.5
    d.append((c['case_id'], o[m].mean(), s[m].mean(), o[m].std(), s[m].std(), np.isfinite(s).all()))
print("todas finitas:", all(x[5] for x in d))
dm = np.array([x[2]-x[1] for x in d]) / 0.00241; rs = np.array([x[4]/x[3] for x in d])
print("pulmão: Δmédia (HU) mediana %.1f [%.1f, %.1f]; razão σ sint/orig mediana %.2f [%.2f, %.2f]" % (np.median(dm), dm.min(), dm.max(), np.median(rs), rs.min(), rs.max()))
sel = casos[4::max(1, len(casos) // 5)][:5]
fig, ax = plt.subplots(3, 5, figsize=(20, 12.5))
for j, c in enumerate(sel):
    o = tifffile.imread(p / f"{c['case_id']}.tiff"); s = tifffile.imread(p / f"{c['case_id']}_generate.tiff")
    hu = lambda x: (x + 0.606) / 0.00241 - 1000
    ax[0, j].imshow(hu(o), cmap="gray", vmin=-1000, vmax=300); ax[0, j].set_title(c["case_id"].replace("_", " ", 1)[:40] + "\noriginal", fontsize=8)
    ax[1, j].imshow(hu(s), cmap="gray", vmin=-1000, vmax=300); ax[1, j].set_title("sintética (gpbo-11)", fontsize=8)
    ax[2, j].imshow(hu(s)[150:350, 150:350] - hu(o)[150:350, 150:350], cmap="RdBu_r", vmin=-300, vmax=300); ax[2, j].set_title("sint − orig (centro, ±300 HU)", fontsize=8)
for a in ax.flat: a.axis("off")
plt.tight_layout(); plt.savefig(p / "conferencia_sinteticas.png", dpi=80)
