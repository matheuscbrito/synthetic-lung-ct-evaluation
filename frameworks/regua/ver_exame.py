"""Abre um exame (NIfTI do 4D-Lung ou pasta DICOM do RIDER) numa janela para passar as fatias.

Controles: setas ↑/↓ ou rodinha do mouse passam a fatia; a régua embaixo também;
tecla `j` troca a janela de pulmão (−600/1500 HU) ↔ tecido mole (40/400 HU).

    python -m frameworks.regua.ver_exame data/monai_physio_pilot/TCIA-4DLung/103_HM10395/103_HM10395_g000.nii.gz
    python -m frameworks.regua.ver_exame data/RIDER-Lung-CT/RIDER-1225316081/exame1
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.widgets import Slider

WINDOWS = [("pulmão", -600, 1500), ("tecido mole", 40, 400)]


def load(path: Path) -> np.ndarray:
    """Volume em HU, (fatias, linhas, colunas)."""
    if path.is_dir():
        import pydicom
        ds = sorted((pydicom.dcmread(f) for f in path.glob("*.dcm")), key=lambda d: float(d.ImagePositionPatient[2]))
        return np.stack([d.pixel_array * float(d.RescaleSlope) + float(d.RescaleIntercept) for d in ds])
    import nibabel as nib
    vol = np.asarray(nib.load(str(path)).dataobj, dtype=np.float32)
    return np.stack([np.rot90(vol[:, :, k]) for k in range(vol.shape[2])])


def main() -> None:
    path = Path(sys.argv[1])
    vol = load(path)
    state = {"k": len(vol) // 2, "w": 0}
    fig, ax = plt.subplots(figsize=(8, 8.6))
    plt.subplots_adjust(bottom=0.1)

    def bounds():
        _, level, width = WINDOWS[state["w"]]
        return level - width / 2, level + width / 2

    lo, hi = bounds()
    img = ax.imshow(vol[state["k"]], cmap="gray", vmin=lo, vmax=hi)
    ax.axis("off")
    slider = Slider(plt.axes([0.15, 0.03, 0.7, 0.03]), "fatia", 0, len(vol) - 1, valinit=state["k"], valstep=1)

    def draw():
        img.set_data(vol[state["k"]])
        img.set_clim(*bounds())
        ax.set_title(f"{path.name} · fatia {state['k'] + 1}/{len(vol)} · janela {WINDOWS[state['w']][0]} (tecla j)")
        fig.canvas.draw_idle()

    def go(k):
        state["k"] = int(np.clip(k, 0, len(vol) - 1))
        if slider.val != state["k"]:
            slider.set_val(state["k"])
        draw()

    slider.on_changed(lambda v: go(v))
    fig.canvas.mpl_connect("scroll_event", lambda e: go(state["k"] + (1 if e.button == "up" else -1)))

    def key(e):
        if e.key in ("up", "right"):
            go(state["k"] + 1)
        elif e.key in ("down", "left"):
            go(state["k"] - 1)
        elif e.key == "j":
            state["w"] = 1 - state["w"]
            draw()

    fig.canvas.mpl_connect("key_press_event", key)
    draw()
    plt.show()


if __name__ == "__main__":
    main()
