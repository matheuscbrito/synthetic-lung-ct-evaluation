"""Relatório visual do estudo `nps_distribution` (HTML estático + figuras PNG)."""
from __future__ import annotations

import csv
import html
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import TwoSlopeNorm  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402
from matplotlib.ticker import NullFormatter  # noqa: E402

from frameworks.noise_evaluator import masked_nps  # noqa: E402

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
STATUS = {"aprovada": "#0aac23", "revisão": "#fbb315", "reprovada": "#dc3c3d", "inconclusivo": "#bdbdbd",
          "revisar": "#fbb315", "rejeitar": "#dc3c3d"}
JUDGE_LABEL = {"aprovada": "aprovada", "revisar": "revisar", "rejeitar": "rejeitada"}
METRICS = [("quantity", "Quantidade de ruído", "mais ruído ↑ · menos ruído ↓"),
           ("grain", "Tamanho do grão (frequência média)", "grão mais fino ↑ · mais grosso ↓"),
           ("high_band", "Parcela de grão fino (≥ 0,30 c/px)", "mais grão fino ↑ · menos ↓")]
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#bbbbbb", "axes.labelcolor": TEXT, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "figure.dpi": 110,
                     "savefig.bbox": "tight", "savefig.dpi": 140})


_ORDER: list[str] = []


def _color(v) -> int:
    return _ORDER.index(v.key) % len(SERIES) if v.key in _ORDER else 0


def _f(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def _load(out: Path):
    rows = list(csv.DictReader((out / "per_slice.csv").open(encoding="utf-8")))
    meta = json.loads((out / "study.json").read_text(encoding="utf-8"))
    curves = np.load(out / "curves.npz")
    return rows, meta, curves


def _short(case_id: str) -> str:
    return case_id.rsplit("-", 3)[-3][-5:] + "-" + case_id.rsplit("-", 2)[-1] if "-" in case_id else case_id


def _bands(ax, horizontal=True):
    span = ax.axhspan if horizontal else ax.axvspan
    span(-1, 1, color="#0aac23", alpha=0.10, lw=0)
    for s in (-1, 1):
        span(s * 1, s * 2, color="#fbb315", alpha=0.10, lw=0)
    (ax.axhline if horizontal else ax.axvline)(0, color="#888888", lw=0.8)


def fig_reference(rows, meta, figs: Path) -> str:
    originals = {}
    for r in rows:
        if r.get("available") == "True" and r["case_id"] not in originals and r.get("nps_quantity_real"):
            originals[r["case_id"]] = r
    patients = sorted({r["patient"] for r in originals.values()})
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.1))
    rng = np.random.default_rng(0)
    for ax, (key, label, _) in zip(axes, METRICS):
        ref = meta["reference"]["metrics"][key]
        ax.axhspan(ref["p25"], ref["p75"], color="#cccccc", alpha=0.45, lw=0, label="P25–P75 (1 IQR)")
        ax.axhline(ref["median"], color="#888888", lw=1)
        for i, p in enumerate(patients):
            vals = [_f(r[f"nps_{key}_real"]) for r in originals.values() if r["patient"] == p]
            ax.scatter(i + rng.uniform(-0.15, 0.15, len(vals)), vals, s=22, color=SERIES[0],
                       edgecolor="white", linewidth=0.8, zorder=3)
        ax.set_xticks(range(len(patients)), [f"{p}\n(n={sum(r['patient'] == p for r in originals.values())})"
                                             for p in patients])
        ax.set_title(label, loc="left", fontsize=9.5, color=TEXT)
        ax.grid(axis="x", visible=False)
    axes[0].legend(frameon=False, fontsize=8, loc="upper left")
    fig.suptitle("A régua: como o NPS varia entre as 37 CTs reais (só originais)", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    path = figs / "reference.png"
    fig.savefig(path)
    plt.close(fig)
    return path.name


def _case_arrays(case_id: str, versions, root: Path):
    from frameworks.noise_evaluator.nps_distribution import _validate, ORIGINALS
    base = _validate(case_id, ORIGINALS / f"{case_id}.tiff")
    synth = {}
    for v in versions:
        path = v.synthetic(case_id)
        if path is not None:
            case = _validate(case_id, path)
            if hasattr(case, "synthetic"):
                synth[v.key] = case.synthetic
    return base, synth


def _window(image, mask):
    vals = image[mask] if mask.any() else image.ravel()
    lo, hi = np.percentile(vals, (1, 99))
    pad = (hi - lo) * 0.6
    return lo - pad, hi + pad


def _crop_box(sums, shape, size=128):
    best = max(sums.blocks, key=lambda b: b.pixels)
    cy, cx = best.y + 32, best.x + 32
    y0 = int(np.clip(cy - size // 2, 0, shape[0] - size))
    x0 = int(np.clip(cx - size // 2, 0, shape[1] - size))
    return y0, x0, size


def fig_method(case_id: str, versions, figs: Path, root: Path) -> str:
    base, _ = _case_arrays(case_id, versions, root)
    host = masked_nps.soft_tissue_host(base.original, base.lung_mask)
    sums = masked_nps.masked_sums(host, base.original)
    freq, prof = masked_nps.radial_profiles(sums.products, sums.pairs)
    lo, hi = _window(base.original, host)
    fig, axes = plt.subplots(2, 3, figsize=(12, 7.6))
    ax = axes[0, 0]
    ax.imshow(base.original, cmap="gray", vmin=np.percentile(base.original, 1), vmax=np.percentile(base.original, 99.5))
    ax.imshow(np.ma.masked_where(~base.lung_mask, base.lung_mask), cmap="Blues", alpha=0.25, vmin=0, vmax=1.3)
    ax.imshow(np.ma.masked_where(~host, host), cmap="Greens", alpha=0.55, vmin=0, vmax=1.2)
    for b in sums.blocks:
        ax.add_patch(Rectangle((b.x, b.y), 64, 64, fill=False, ec="white", lw=0.5, alpha=0.7))
    ax.set_title(f"1 · Tecido mole (verde)\n{sums.tiles} blocos 64×64 aceitos", loc="left", fontsize=9)
    ax = axes[0, 1]
    y0, x0, size = _crop_box(sums, base.original.shape)
    crop = np.s_[y0:y0 + size, x0:x0 + size]
    ax.imshow(base.original[crop], cmap="gray", vmin=lo, vmax=hi)
    ax.imshow(np.ma.masked_where(~sums.used[crop], sums.used[crop]), cmap="Greens", alpha=0.35, vmin=0, vmax=1.2)
    ax.set_title("2 · Recorte ampliado\npixels usados na conta", loc="left", fontsize=9)
    ax = axes[0, 2]
    lag = masked_nps.LAG
    im = ax.imshow(np.log10(np.maximum(sums.pairs, 1)), cmap="Blues",
                   extent=[-lag - .5, lag + .5, lag + .5, -lag - .5])
    fig.colorbar(im, ax=ax, fraction=0.046, label="log₁₀ nº de pares")
    ax.set_xlabel("Δx (px)")
    ax.set_ylabel("Δy (px)")
    ax.set_title(f"3 · Pares de pixels válidos por deslocamento Δ\n(ambos na máscara e no mesmo bloco; "
                 f"Δ=0: {int(sums.pairs[lag, lag]):,} pixels)".replace(",", "."), loc="left", fontsize=9)
    ax = axes[1, 0]
    cov = np.divide(sums.products[0], sums.pairs, out=np.zeros_like(sums.pairs), where=sums.pairs >= masked_nps.MIN_PAIRS)
    vmax = np.abs(cov).max() or 1
    im = ax.imshow(cov[lag - 12:lag + 13, lag - 12:lag + 13], cmap="RdBu_r", norm=TwoSlopeNorm(0, -vmax, vmax),
                   extent=[-12.5, 12.5, 12.5, -12.5])
    fig.colorbar(im, ax=ax, fraction=0.046)
    ax.set_xlabel("Δx (px)")
    ax.set_ylabel("Δy (px)")
    ax.set_title("4 · Autocovariância: média de r(p)·r(p+Δ) sobre os pares\n(zoom em |Δ| ≤ 12)", loc="left", fontsize=9)
    ax = axes[1, 1]
    _, lags, window, *_ = masked_nps._geometry()
    grid = np.zeros((masked_nps.NFFT, masked_nps.NFFT))
    idx = lags % masked_nps.NFFT
    grid[idx[:, None], idx] = cov * window
    power = np.fft.fftshift(np.fft.fft2(grid).real)
    ext = [-0.5, 0.5, 0.5, -0.5]
    im = ax.imshow(np.maximum(power, 0), cmap="magma", extent=ext)
    for f, style in ((masked_nps.GRAIN, "--"), (masked_nps.FINE, ":")):
        ax.add_patch(plt.Circle((0, 0), f, fill=False, ec="white", ls=style, lw=1))
    ax.set_xlabel("fx (ciclos/px)")
    ax.set_ylabel("fy (ciclos/px)")
    ax.grid(False)
    ax.set_title("5 · Espectro 2D (Fourier da autocovariância)\ncírculos: 0,125 e 0,30 c/px", loc="left", fontsize=9)
    ax = axes[1, 2]
    _spectrum_axes(ax)
    ax.plot(freq, prof[0], color=TEXT, lw=2)
    ax.set_ylim(0, prof[0][freq >= masked_nps.LOW].max() * 1.1)
    ax.set_title("6 · NPS radial (média por anel)", loc="left", fontsize=9)
    for a in axes.flat[:2]:
        a.set_xticks([])
        a.set_yticks([])
        a.grid(False)
    fig.suptitle(f"Como o NPS com máscara é medido — corte {_short(case_id)}", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    path = figs / "method.png"
    fig.savefig(path)
    plt.close(fig)
    return path.name


def _spectrum_axes(ax, labels=True):
    ax.axvspan(0, masked_nps.LOW, color="#f2f2f2", lw=0)
    ax.axvspan(masked_nps.LOW, masked_nps.GRAIN, color="#e9e9e9", lw=0)
    ax.axvline(masked_nps.FINE, color="#999999", ls=":", lw=0.9)
    ax.set_xlim(0, 0.5)
    if labels:
        ax.set_xlabel("frequência espacial (ciclos/pixel)")
        ax.set_ylabel("NPS")


def fig_distribution(rows, versions, figs: Path) -> str:
    fig, axes = plt.subplots(4, 1, figsize=(11, 12.5), sharex=True)
    rng = np.random.default_rng(1)
    ax = axes[0]
    ax.axhspan(0.85, 1.15, color="#0aac23", alpha=0.10, lw=0)
    ax.axhline(1, color="#888888", lw=0.8)
    for i, v in enumerate(versions):
        q = np.array([_f(r.get("nps_quantity_ratio")) for r in rows if r["version"] == v.key and r.get("nps_quantity_z")])
        q = q[np.isfinite(q)]
        if q.size:
            q1, med, q3 = np.percentile(q, (25, 50, 75))
            ax.add_patch(Rectangle((i - 0.28, q1), 0.56, q3 - q1, fc="none", ec="#555555", lw=1, zorder=2))
            ax.plot([i - 0.28, i + 0.28], [med, med], color=TEXT, lw=2, zorder=4)
            ax.scatter(i + rng.uniform(-0.2, 0.2, q.size), q, s=16, color=SERIES[_color(v)], edgecolor="white",
                       linewidth=0.6, zorder=3)
    ax.set_yscale("log")
    ax.set_yticks([0.5, 0.7, 1, 1.4, 2], ["0,5×", "0,7×", "1×", "1,4×", "2×"])
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_ylabel("sintética ÷ original\n(no mesmo corte)")
    ax.set_title("Quantidade de ruído como razão no próprio corte  ·  faixa verde: 0,85–1,15× (referência do avaliador antigo)",
                 loc="left", fontsize=9.5)
    ax.grid(axis="x", visible=False)
    for ax, (key, label, direction) in zip(axes[1:], METRICS):
        _bands(ax)
        for i, v in enumerate(versions):
            z = np.array([_f(r.get(f"nps_{key}_z")) for r in rows if r["version"] == v.key])
            z = z[np.isfinite(z)]
            if not z.size:
                continue
            q1, med, q3 = np.percentile(z, (25, 50, 75))
            ax.add_patch(Rectangle((i - 0.28, q1), 0.56, q3 - q1, fc="none", ec="#555555", lw=1, zorder=2))
            ax.plot([i - 0.28, i + 0.28], [med, med], color=TEXT, lw=2, zorder=4)
            ax.scatter(i + rng.uniform(-0.2, 0.2, z.size), np.clip(z, -5, 5), s=16, color=SERIES[_color(v)],
                       edgecolor="white", linewidth=0.6, zorder=3, alpha=0.9)
            n_out = int((np.abs(z) > 5).sum())
            if n_out:
                ax.text(i, 5.15 if med > 0 else -5.4, f"{n_out} fora", ha="center", fontsize=7, color=MUTED)
        ax.set_ylim(-5.5, 5.5)
        ax.set_ylabel("sintética − original\n(em IQR das originais)")
        ax.set_title(f"{label}   ·   {direction}", loc="left", fontsize=9.5)
        ax.grid(axis="x", visible=False)
    axes[-1].set_xticks(range(len(versions)), [v.label.replace(" + ", "\n+ ") for v in versions], rotation=0, fontsize=8)
    handles = [Patch(color="#0aac23", alpha=0.25, label="±1 IQR: aprovada"),
               Patch(color="#fbb315", alpha=0.25, label="1–2 IQR: revisão"),
               Patch(fc="none", ec="#555555", label="caixa: P25–P75 · traço: mediana")]
    axes[1].legend(handles=handles, frameon=False, fontsize=8, ncol=3, loc="upper left")
    fig.suptitle("Distribuição do NPS por corte em cada versão (cada ponto = 1 corte; valores além de ±5 encostam na borda)",
                 x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    path = figs / "distribution.png"
    fig.savefig(path)
    plt.close(fig)
    return path.name


def fig_verdicts(rows, versions, figs: Path) -> str:
    fig, axes = plt.subplots(1, 2, figsize=(11, 0.45 * len(versions) + 1.4), sharey=True)
    for ax, (field, order, title) in zip(axes, [
        ("nps_verdict", ["aprovada", "revisão", "reprovada", "inconclusivo"], "NPS (pior das três leituras)"),
        ("judge_final", ["aprovada", "revisar", "rejeitar"], "Juiz congelado (resultado final)"),
    ]):
        for i, v in enumerate(versions):
            sub = [r for r in rows if r["version"] == v.key and r.get(field)]
            left = 0
            for s in order:
                n = sum(r[field] == s for r in sub)
                if n:
                    ax.barh(i, n, left=left, color=STATUS[s], edgecolor="white", linewidth=2, height=0.7)
                    ax.text(left + n / 2, i, str(n), ha="center", va="center", fontsize=8,
                            color="white" if s in ("aprovada", "reprovada", "rejeitar") else TEXT)
                    left += n
        ax.set_title(title, loc="left", fontsize=9.5)
        ax.set_xlabel("nº de cortes")
        ax.grid(axis="y", visible=False)
        ax.legend(handles=[Patch(color=STATUS[s], label=JUDGE_LABEL.get(s, s)) for s in order], frameon=False,
                  fontsize=8, ncol=len(order), loc="lower left", bbox_to_anchor=(0, 1.06))
    axes[0].set_yticks(range(len(versions)), [v.label for v in versions])
    axes[0].invert_yaxis()
    fig.tight_layout()
    path = figs / "verdicts.png"
    fig.savefig(path)
    plt.close(fig)
    return path.name


def fig_curves(meta, curves, versions, figs: Path) -> str:
    freq = curves["freq"]
    prof = curves["profiles"]
    keep = freq >= masked_nps.LOW
    cols = 4
    nrow = int(np.ceil(len(versions) / cols))
    fig, axes = plt.subplots(nrow, cols, figsize=(12, 3.0 * nrow), sharex=True, sharey=True)
    order = [str(x) for x in curves["versions"]]
    for i, (ax, v) in enumerate(zip(axes.flat, versions)):
        k = order.index(v.key)
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = prof[:, k, :] / prof[:, 0, :]
        valid = np.isfinite(ratio[:, keep]).all(axis=1)
        ax.axhline(1, color="#888888", lw=0.8)
        ax.axvspan(masked_nps.LOW, masked_nps.GRAIN, color="#eeeeee", lw=0)
        if valid.any():
            r = ratio[valid][:, keep]
            for line in r:
                ax.plot(freq[keep], line, color=SERIES[_color(v)], lw=0.5, alpha=0.18)
            p25, p50, p75 = np.nanpercentile(r, (25, 50, 75), axis=0)
            ax.fill_between(freq[keep], p25, p75, color=SERIES[_color(v)], alpha=0.25, lw=0)
            ax.plot(freq[keep], p50, color=SERIES[_color(v)], lw=2)
        ens = meta["ensemble"].get(v.key)
        if ens:
            e = np.array(ens["synthetic"]) / np.array(ens["original"])
            ax.plot(freq[keep], e[keep], color=TEXT, lw=1.2, ls="--")
        ax.set_yscale("log")
        ax.set_ylim(0.2, 5)
        ax.set_yticks([0.25, 0.5, 1, 2, 4], ["¼×", "½×", "1×", "2×", "4×"])
        ax.yaxis.set_minor_formatter(NullFormatter())
        ax.set_title(f"{v.label}  (n={int(valid.sum())})", loc="left", fontsize=9)
        ax.set_xlim(masked_nps.LOW, 0.5)
    for ax in axes.flat[len(versions):]:
        ax.set_visible(False)
    for ax in axes[-1]:
        ax.set_xlabel("ciclos/pixel")
    for ax in axes[:, 0]:
        ax.set_ylabel("NPS sintética ÷ original")
    fig.suptitle("Em que frequências cada versão tem ruído demais (>1×) ou de menos (<1×) — "
                 "linhas finas: cortes · faixa: P25–P75 · linha grossa: mediana · tracejado: conjunto",
                 x=0.01, ha="left", fontsize=10)
    fig.tight_layout()
    path = figs / "curves.png"
    fig.savefig(path)
    plt.close(fig)
    return path.name


def fig_heatmap(rows, meta, versions, figs: Path) -> tuple[str, list[str]]:
    cases = sorted(meta["case_ids"], key=lambda c: (c.split()[0].split("-")[1][:6], c))
    index = {(r["case_id"], r["version"]): r for r in rows}
    fig, axes = plt.subplots(1, 3, figsize=(13, 0.22 * len(cases) + 2), sharey=True)
    norm = TwoSlopeNorm(0, -5, 5)
    for n, (ax, (key, label, _)) in enumerate(zip(axes, METRICS)):
        data = np.array([[_f(index.get((c, v.key), {}).get(f"nps_{key}_z")) for v in versions] for c in cases])
        if n == 0:
            data = np.log2([[_f(index.get((c, v.key), {}).get("nps_quantity_ratio")) for v in versions] for c in cases])
            qim = ax.imshow(np.clip(data, -1, 1), cmap="RdBu_r", norm=TwoSlopeNorm(0, -1, 1), aspect="auto",
                            interpolation="nearest")
            label = "Quantidade de ruído: razão no corte"
            cq = fig.colorbar(qim, ax=ax, orientation="horizontal", fraction=0.025, pad=0.16)
            cq.set_ticks([-1, -0.5, 0, 0.5, 1], labels=["½×", "0,7×", "1×", "1,4×", "2×"])
        else:
            im = ax.imshow(np.clip(data, -5, 5), cmap="RdBu_r", norm=norm, aspect="auto", interpolation="nearest")
        bad = ~np.isfinite(data)
        ax.imshow(np.ma.masked_where(~bad, bad), cmap="Greys", vmin=0, vmax=3, aspect="auto", interpolation="nearest")
        ax.set_xticks(range(len(versions)), [v.label for v in versions], rotation=55, ha="right", fontsize=7.5)
        ax.set_title(label, loc="left", fontsize=9)
        ax.grid(False)
        prev = None
        for y, c in enumerate(cases):
            p = c.split()[0].split("-")[1][:6]
            if prev and p != prev:
                ax.axhline(y - 0.5, color="black", lw=1.2)
            prev = p
    axes[0].set_yticks(range(len(cases)), [f"{c.split()[0].split('-')[1][:6]} · {_short(c)}" for c in cases], fontsize=7)
    cb = fig.colorbar(im, ax=axes[1:], fraction=0.03, pad=0.01)
    cb.set_label("grão e grão fino: sintética − original (IQR) · vermelho = acima · azul = abaixo · cinza = sem imagem")
    fig.suptitle("Corte a corte: o desvio de NPS é do corte (linha toda) ou da versão (coluna toda)?",
                 x=0.01, ha="left", fontsize=11)
    path = figs / "heatmap.png"
    fig.savefig(path)
    plt.close(fig)
    return path.name, cases


def fig_judge(rows, versions, figs: Path) -> str:
    cols = 4
    nrow = int(np.ceil(len(versions) / cols))
    fig, axes = plt.subplots(nrow, cols, figsize=(12, 3.1 * nrow), sharex=True, sharey=True)
    for i, (ax, v) in enumerate(zip(axes.flat, versions)):
        sub = [r for r in rows if r["version"] == v.key and r.get("judge_score") and np.isfinite(_f(r.get("nps_worst_abs_z")))]
        ax.axhspan(0, 1, color="#0aac23", alpha=0.08, lw=0)
        ax.axhspan(1, 2, color="#fbb315", alpha=0.10, lw=0)
        for s in ("aprovada", "revisar", "rejeitar"):
            pts = [(_f(r["judge_score"]), min(_f(r["nps_worst_abs_z"]), 6)) for r in sub if r["judge_final"] == s]
            if pts:
                x, y = zip(*pts)
                ax.scatter(x, y, s=20, color=STATUS[s], edgecolor="white", linewidth=0.6, zorder=3,
                           label=f"juiz: {JUDGE_LABEL[s]}")
        ax.set_ylim(0, 6.3)
        ax.set_yticks([0, 1, 2, 3, 4, 5, 6], ["0", "1", "2", "3", "4", "5", "≥6"])
        ax.set_title(v.label, loc="left", fontsize=9)
    for ax in axes.flat[len(versions):]:
        ax.set_visible(False)
    for ax in axes[-1]:
        ax.set_xlabel("nota do juiz no corte (0–100)")
    for ax in axes[:, 0]:
        ax.set_ylabel("pior desvio do NPS (IQR)")
    axes.flat[0].legend(frameon=False, fontsize=7.5, loc="upper left")
    fig.suptitle("NPS × juiz, corte a corte — embaixo = NPS aprova; à direita = juiz dá nota alta",
                 x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    path = figs / "judge_vs_nps.png"
    fig.savefig(path)
    plt.close(fig)
    return path.name


def fig_case(case_id: str, rows, versions, figs: Path, root: Path) -> str:
    base, synth = _case_arrays(case_id, versions, root)
    host = masked_nps.soft_tissue_host(base.original, base.lung_mask)
    present = [v for v in versions if v.key in synth]
    sums = masked_nps.masked_sums(host, base.original, *(synth[v.key] for v in present))
    index = {r["version"]: r for r in rows if r["case_id"] == case_id}
    cols = len(present) + 1
    fig = plt.figure(figsize=(1.55 * cols + 0.5, 5.4))
    gs = fig.add_gridspec(2, cols, height_ratios=[1, 1.15])
    try:
        freq, prof = masked_nps.radial_profiles(sums.products, sums.pairs)
        y0, x0, size = _crop_box(sums, base.original.shape)
    except (ValueError, IndexError):
        freq, prof, (y0, x0, size) = None, None, (192, 192, 128)
    crop = np.s_[y0:y0 + size, x0:x0 + size]
    lo, hi = _window(base.original, host)
    width = hi - lo
    images = [("Original", base.original, TEXT, "")] + [
        (v.label, synth[v.key], SERIES[_color(v)],
         f"NPS: {index.get(v.key, {}).get('nps_verdict', '–')}\njuiz: {JUDGE_LABEL.get(index.get(v.key, {}).get('judge_final'), '–')}")
        for v in present]
    for j, (label, img, color, note) in enumerate(images):
        ax = fig.add_subplot(gs[0, j])
        center = float(np.median(img[host])) if host.any() else (lo + hi) / 2
        ax.imshow(img[crop], cmap="gray", vmin=center - width / 2, vmax=center + width / 2, interpolation="nearest")
        ax.contour(host[crop], levels=[0.5], colors=["#3b82f6"], linewidths=0.6)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
        for s in ax.spines.values():
            s.set_visible(True)
            s.set_edgecolor(color)
            s.set_linewidth(2)
        ax.set_title(label, fontsize=7.5)
        if note:
            ax.text(0.5, -0.04, note, transform=ax.transAxes, ha="center", va="top", fontsize=7, color=MUTED)
    ax = fig.add_subplot(gs[1, :])
    if prof is not None:
        _spectrum_axes(ax)
        keep = freq >= masked_nps.LOW
        ax.plot(freq[keep], prof[0][keep], color=TEXT, lw=2.2, label="Original")
        for j, v in enumerate(present, start=1):
            ax.plot(freq[keep], prof[j][keep], color=SERIES[_color(v)], lw=1.3, label=v.label)
        positive = prof[:, keep][prof[:, keep] > 0]
        ax.set_yscale("log")
        ax.set_xlim(masked_nps.LOW, 0.5)
        if positive.size:
            ax.set_ylim(max(positive.min(), positive.max() * 1e-3), positive.max() * 1.5)
        ax.set_ylabel("NPS (escala log)")
        ax.legend(frameon=False, fontsize=7, ncol=min(5, cols), loc="upper right")
    else:
        ax.text(0.5, 0.5, "tecido mole insuficiente para medir o NPS", ha="center", transform=ax.transAxes)
    fig.suptitle(f"{case_id}  ·  {sums.tiles} blocos · {int(sums.used.sum())} pixels medidos · recorte {size}×{size} px, "
                 "mesma largura de janela, centrada no tecido mole de cada imagem · contorno azul = máscara", x=0.01, ha="left", fontsize=8.5)
    fig.tight_layout()
    name = f"case_{_short(case_id)}.png"
    fig.savefig(figs / name)
    plt.close(fig)
    return name


def _summary(rows, versions, meta):
    out = []
    for v in versions:
        sub = [r for r in rows if r["version"] == v.key and r.get("available") == "True"]
        nps = [r for r in sub if r.get("nps_verdict") in ("aprovada", "revisão", "reprovada")]
        both = [r for r in nps if r.get("judge_final")]

        def pct(cond, pool):
            return 100 * sum(map(cond, pool)) / len(pool) if pool else float("nan")

        out.append({
            "v": v, "n": len(sub), "nps_n": len(nps),
            "nps_ok": pct(lambda r: r["nps_verdict"] == "aprovada", nps),
            "nps_bad": pct(lambda r: r["nps_verdict"] == "reprovada", nps),
            "judge_ok": pct(lambda r: r["judge_final"] == "aprovada", sub),
            "judge_score": float(np.mean([_f(r["judge_score"]) for r in sub])) if sub else float("nan"),
            **{f"med_{k}": float(np.nanmedian([_f(r.get(f"nps_{k}_z")) for r in nps])) if nps else float("nan")
               for k, *_ in METRICS},
            "qratio": float(np.nanmedian([_f(r.get("nps_quantity_ratio")) for r in nps])) if nps else float("nan"),
            "hidden": sum(r["judge_final"] == "aprovada" and r["nps_verdict"] == "reprovada" for r in both),
            "judge_approved": sum(r["judge_final"] == "aprovada" for r in both),
        })
    return out


def _n(x, d=1, sign=False):
    if not np.isfinite(x):
        return "–"
    return f"{x:{'+' if sign else ''}.{d}f}".replace(".", ",")


def _status_cell(nps, judge):
    def chip(s, text):
        return f'<span class="chip" style="background:{STATUS.get(s, "#ddd")}">{text}</span>'
    if not nps and not judge:
        return '<td class="na">–</td>'
    return f"<td>{chip(nps, 'N')}{chip(judge, 'J')}</td>"


def build_report(out: Path, versions) -> Path:
    root = Path(__file__).resolve().parents[2]
    rows, meta, curves = _load(out)
    keys = {v["key"] for v in meta["versions"]}
    versions = [v for v in versions if v.key in keys]
    _ORDER[:] = [v.key for v in versions]
    measured = {r["version"] for r in rows if r.get("nps_verdict") in ("aprovada", "revisão", "reprovada")}
    nps_versions = [v for v in versions if v.key in measured]
    skipped = [v for v in versions if v.key not in measured]
    figs = out / "figuras"
    figs.mkdir(parents=True, exist_ok=True)
    example = next((c for c in meta["case_ids"] if c.endswith("40067-1-047")), meta["case_ids"][0])
    names = {
        "reference": fig_reference(rows, meta, figs),
        "method": fig_method(example, versions, figs, root),
        "distribution": fig_distribution(rows, nps_versions, figs),
        "verdicts": fig_verdicts(rows, versions, figs),
        "curves": fig_curves(meta, curves, nps_versions, figs),
        "judge": fig_judge(rows, nps_versions, figs),
    }
    names["heatmap"], ordered = fig_heatmap(rows, meta, nps_versions, figs)
    case_figs = {c: fig_case(c, rows, nps_versions, figs, root) for c in ordered}
    summary = _summary(rows, versions, meta)
    index = {(r["case_id"], r["version"]): r for r in rows}

    def img(key, alt):
        return f'<img src="figuras/{names[key]}" alt="{html.escape(alt)}">'

    summary_rows = "".join(
        f"<tr><td><b>{html.escape(s['v'].label)}</b><br><span class='muted'>{html.escape(s['v'].detail)}</span></td>"
        f"<td>{s['nps_n']}/{len(meta['case_ids'])}</td><td>{_n(s['nps_ok'], 0)}%</td><td>{_n(s['nps_bad'], 0)}%</td>"
        f"<td>{_n(s['med_quantity'], 1, True)}</td><td>{_n(s['qratio'], 2)}×</td><td>{_n(s['med_grain'], 1, True)}</td>"
        f"<td>{_n(s['med_high_band'], 1, True)}</td><td>{_n(s['judge_ok'], 0)}%</td><td>{_n(s['judge_score'], 1)}</td>"
        f"<td>{s['hidden']} de {s['judge_approved']}</td></tr>" for s in summary)
    head = "".join(f"<th>{html.escape(v.label)}</th>" for v in versions)
    case_rows = []
    for c in ordered:
        cells = "".join(_status_cell(index.get((c, v.key), {}).get("nps_verdict"), index.get((c, v.key), {}).get("judge_final"))
                        for v in versions)
        detail = "".join(
            f"<tr><td>{html.escape(v.label)}</td>" + "".join(
                f"<td>{_n(_f(index.get((c, v.key), {}).get(f'nps_{k}_z')), 1, True)}</td>" for k, *_ in METRICS)
            + f"<td>{_n(_f(index.get((c, v.key), {}).get('judge_score')), 1)}</td>"
              f"<td class='muted'>{html.escape(str(index.get((c, v.key), {}).get('judge_reasons', '') or ''))}</td></tr>"
            for v in versions if (c, v.key) in index)
        case_rows.append(
            f"<tr><td class='case'><details><summary>{c.split()[0].split('-')[1][:6]} · {_short(c)}</summary>"
            f"<img src='figuras/{case_figs[c]}' alt='painel do corte {html.escape(c)}'>"
            f"<table class='inner'><tr><th>versão</th><th>quantidade z</th><th>grão z</th><th>grão fino z</th>"
            f"<th>nota juiz</th><th>motivo do juiz</th></tr>{detail}</table></details></td>{cells}</tr>")
    ref = meta["reference"]["metrics"]
    skipped_note = "".join(
        f"<p class='muted'><b>{html.escape(v.label)}</b> aparece só no resumo e na tabela: o juiz considera os pares "
        f"desalinhados (a sintética não tem a mesma anatomia da original). Então a máscara da original cairia em outro "
        f"tecido, e o NPS por par não é comparável.</p>" for v in skipped)
    page = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>NPS com máscara · distribuição entre versões</title>
<style>
body{{font-family:-apple-system,Segoe UI,Roboto,sans-serif;color:#191919;max-width:1180px;margin:2rem auto;padding:0 1rem;line-height:1.5}}
h1{{font-size:1.6rem;margin-bottom:.2rem}} h2{{margin-top:2.6rem;border-top:1px solid #e6e6e6;padding-top:1.2rem}}
img{{max-width:100%;display:block;margin:.8rem 0}} .muted{{color:#666;font-size:.85em}}
table{{border-collapse:collapse;font-size:.85rem;margin:.8rem 0}} th,td{{padding:.35rem .5rem;border-bottom:1px solid #eee;text-align:left;vertical-align:top}}
th{{background:#fafafa;font-weight:600}} .chip{{display:inline-block;width:1.25rem;text-align:center;border-radius:4px;color:#fff;font-size:.7rem;margin-right:2px}}
td.na{{color:#bbb}} td.case{{min-width:220px}} details summary{{cursor:pointer}} details[open]{{background:#fcfcfc}}
table.inner{{font-size:.78rem}} .box{{background:#f6f8fb;border-left:3px solid #257de0;padding:.7rem 1rem;margin:1rem 0}}
.legend span{{margin-right:1rem}}
</style></head><body>
<h1>NPS com máscara: como o ruído se distribui entre as versões</h1>
<p class="muted">37 cortes válidos do DSR (3 pacientes) · máscara de tecido mole da original, aplicada nas mesmas coordenadas da sintética ·
juiz congelado <code>dsr-v1.json</code> · gerado por <code>frameworks/noise_evaluator/nps_distribution.py</code></p>

<div class="box"><b>Como ler.</b> Para cada corte, comparamos o ruído da sintética com o da original em três leituras.
A diferença é dada em <b>IQR das originais</b>: quanto as 37 CTs reais já variam entre si.
Até 1 IQR, a diferença está dentro do que é normal entre CTs reais (<i>aprovada</i>); de 1 a 2, <i>revisão</i>; acima de 2, <i>reprovada</i>.
O veredito do NPS é a pior das três leituras. São critérios de triagem do projeto, não limites clínicos.</div>

<h2>1. Resumo por versão</h2>
{skipped_note}
<table><tr><th>versão</th><th>cortes com NPS</th><th>NPS aprova</th><th>NPS reprova</th><th>quantidade<br>mediana (IQR)</th>
<th>quantidade<br>sintética÷original</th><th>grão<br>mediana (IQR)</th><th>grão fino<br>mediana (IQR)</th><th>juiz aprova</th><th>nota média<br>do juiz</th>
<th>juiz aprova<br>mas NPS reprova</th></tr>{summary_rows}</table>
<p class="muted">Medianas positivas: a sintética fica acima da original (mais ruído, grão mais fino, mais grão fino). A última coluna é o
cruzamento: cortes que o juiz atual aprova e o NPS reprova, ou seja, o problema de ruído que o juiz não enxerga.</p>

<h2>2. A régua: quanto o ruído varia entre as CTs reais</h2>
<p>Antes de julgar sintéticas, vale ver o alvo. Cada ponto é uma CT real. A faixa cinza é o IQR, a unidade de todas as comparações abaixo.
IQR atual: quantidade {_n(ref['quantity']['iqr'], 4)} · frequência média {_n(ref['grain']['iqr'], 4)} c/px · grão fino {_n(ref['high_band']['iqr'], 3)}.</p>
{img('reference', 'distribuição das leituras de NPS nas originais por paciente')}
<div class="box"><b>Atenção à quantidade de ruído.</b> Ela muda muito de paciente para paciente (P4P105 fica quase todo abaixo da faixa, P4P117 quase todo acima).
Por isso o IQR da quantidade é largo e a diferença em IQR quase não sai do zero, mesmo quando a sintética tem 20% menos ruído que a sua original.
Para a quantidade, leia também a <b>razão no próprio corte</b> (primeiro painel da seção 4 e coluna "sintética÷original" do resumo).
Grão e grão fino variam bem menos entre pacientes, então a régua em IQR é mais sensível para eles.</div>

<h2>3. Como a medida é feita: máscara, blocos e pares de pixels</h2>
<p>A máscara (verde) é o tecido mole da original. Ele é varrido em blocos de 64×64 px que andam 32 px. Em cada bloco removemos um plano de brilho e,
para cada deslocamento Δ, só entram os pares de pixels em que os <b>dois</b> estão na máscara e no mesmo bloco (painel 3). A média de
r(p)·r(p+Δ) sobre esses pares é a autocovariância (4). A transformada de Fourier dela dá o espectro 2D (5), e a média por anel dá o NPS (6).</p>
{img('method', 'passo a passo do NPS com máscara')}

<h2>4. Distribuição por corte em cada versão</h2>
<p>A pergunta aqui é se a versão erra em todos os cortes do mesmo jeito (a nuvem toda deslocada) ou só em alguns (pontos soltos).</p>
{img('distribution', 'distribuição dos desvios de NPS por versão')}
{img('verdicts', 'contagem de vereditos do NPS e do juiz por versão')}

<h2>5. Em que frequências está a diferença</h2>
<p>Razão entre o NPS da sintética e o da original em cada frequência. Acima de 1×, a sintética tem mais ruído naquela escala.
A faixa cinza (0,047–0,125 c/px) são padrões largos, onde a anatomia ainda pesa. O veredito usa só ≥ 0,125.</p>
{img('curves', 'razão de NPS por frequência em cada versão')}

<h2>6. Corte a corte</h2>
<p>Linha inteira vermelha ou azul: o corte é difícil para qualquer versão. Coluna inteira: é uma característica da versão.</p>
{img('heatmap', 'mapa de calor dos desvios por corte e versão')}

<h2>7. NPS × juiz</h2>
<div class="box">Hoje o juiz olha brilho, textura (GLCM, Wavelet, NEx) e o par. Aqui colocamos o NPS ao lado dele em cada corte.
<b>Canto inferior direito</b>: os dois concordam que o corte está bom. <b>Canto superior direito</b>: o juiz dá nota alta, mas o ruído
está fora do normal. É isso que o NPS acrescenta. Se esse canto estiver sempre vazio, o NPS só repete o juiz. Se tiver cortes,
vale incluí-lo como mais um critério do juiz, numa versão nova e congelada da régua.</div>
{img('judge', 'nota do juiz contra o pior desvio do NPS')}

<h2>8. Todos os cortes</h2>
<p class="legend muted"><span><b>N</b> = NPS</span><span><b>J</b> = juiz</span>
<span style="color:#0aac23">■ aprovada</span><span style="color:#d29e05">■ revisão/revisar</span><span style="color:#dc3c3d">■ reprovada/rejeitada</span>
<span style="color:#999">■ inconclusivo</span> · clique no corte para ver o painel com recortes e curvas.</p>
<table><tr><th>corte</th>{head}</tr>{''.join(case_rows)}</table>
</body></html>"""
    path = out / "index.html"
    path.write_text(page, encoding="utf-8")
    return path
