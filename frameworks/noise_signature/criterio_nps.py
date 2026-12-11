"""PROTÓTIPO (não ligado): critério de ruído com régua dos vizinhos, margem de erro e quatro leituras.

O juiz ativo é o `frameworks/noise_evaluator`; a proposta e o passo a passo para levá-la até
ele estão em `docs/ruido/proposta_criterio_nps.md`.

NPS no tecido mole pela autocovariância com máscara.

É o terceiro juiz do painel, ao lado de brilho e textura. Mede o NPS da real e da
sintética **nos mesmos pixels** de tecido mole homogêneo (a interseção das regiões
`host` das duas imagens; nenhuma imagem escolhe os pixels pelo próprio ruído) com a
ACF mascarada de `nps_mascara.py` (blocos de 64 px, plano por bloco, janela de lag
L = 44 ≈ ROI de 64 px). Base: `resultados/ruido_tamanho_roi/resumo.md`.

Três leituras do perfil radial:

- **quantidade** (`quantity`): σ do ruído na faixa ≥ 0,125 ciclos/pixel, em log;
- **grão** (`grain`): frequência média f_avg na faixa ≥ 0,125;
- **padrões largos** (`low_band`): energia em 0,047–0,125 ÷ energia ≥ 0,125, em log.
  Abaixo de 0,125 a medida numa imagem só é quase toda anatomia; aqui ela só entra
  como diferença pareada, e um excesso pode ser ruído largo ou anatomia alterada.

Régua: Δ = sintética − real, dividido pela escala da métrica, com os limites de
sempre (|z| ≤ 1 aprovada, 1–2 revisão, > 2 reprovada). Só pesa se o IC 95% (bootstrap
dos blocos, os mesmos nas duas imagens) não inclui zero. A escala é escolhida em
`RULER` entre:

- `"reais"`: IQR da métrica entre as CTs reais (a régua de brilho e textura);
- `"vizinhos"`: IQR do Δ entre cortes reais vizinhos da mesma série (variação da
  mesma máquina; `calibrate.neighbour_pairs`), estimado como 2 × mediana|Δ|.

A validação das duas está em `experimentos/validar_criterio_nps.py`
(`resultados/ruido_criterio_nps/resumo.md`): a régua `reais` deixa a quantidade
cega (só veria o ruído mudar mais de 2,5×, porque as CTs reais têm doses
diferentes); fica a `vizinhos`.

O veredito de ruído é a pior das quatro leituras do NPS: só conta o que se mede dentro
da região homogênea de tecido mole. O teste de **manchas no ar** do `noise_evaluator`
continua medido como diagnóstico (colunas `nps_air_*`), mas não entra no veredito.
"""
from __future__ import annotations

import numpy as np

from frameworks.noise_evaluator.integration import measure_air, natural_noise_sigma

from . import nps_mascara as nm
from .calibrate import neighbour_pairs
from .regions import soft_region

LAG = 44
BAND, LOW, FINE = 0.125, 0.047, 0.30
TILE, TILE_COVER = 64, 0.15
MIN_TILES = 3
MIN_SHARED = 0.5          # interseção < 50% da região da real = anatomias diferentes: cada imagem na sua região
BOOTSTRAPS, SEED = 300, 0
RULER = "vizinhos"        # escolhido na validação (resultados/ruido_criterio_nps/resumo.md)
REGION = "duas"           # "duas": tecido mole nas duas imagens (interseção); "original": só o da original (como a main)

NPS_METRICS = {"quantity": "Quantidade de ruído", "grain": "Tamanho do grão", "high_band": "Grão fino", "low_band": "Padrões largos"}
NOISE_READINGS = NPS_METRICS          # as manchas no ar ficam só como diagnóstico
AIR_LABEL = "Manchas no ar"
METRIC_STATUSES = ("aprovada", "revisão", "reprovada")


# ---------------------------------------------------------------- medida

def _tiles(image: np.ndarray, mask: np.ndarray) -> list[tuple[int, int]]:
    out = []
    for y in range(0, image.shape[0] - TILE + 1, TILE // 2):
        for x in range(0, image.shape[1] - TILE + 1, TILE // 2):
            if mask[y:y + TILE, x:x + TILE].mean() >= TILE_COVER:
                out.append((y, x))
    return out


def tile_acf(image: np.ndarray, mask: np.ndarray, tiles) -> tuple[np.ndarray, np.ndarray]:
    """(num, den) da ACF mascarada de cada bloco: arrays (n_blocos, 2L+1, 2L+1)."""
    image = np.asarray(image, float)
    nums, dens = [], []
    for y, x in tiles:
        m = mask[y:y + TILE, x:x + TILE]
        patch = image[y:y + TILE, x:x + TILE]
        resid = np.where(m, patch - nm._weighted_plane(patch, m.astype(float)), 0.0)
        num, den = nm.acf_sums(resid, m, LAG)
        nums.append(num)
        dens.append(den)
    return np.asarray(nums), np.asarray(dens)


def radial_profile(num: np.ndarray, den: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(frequências em ciclos/pixel, NPS radial) da ACF mascarada somada nos blocos."""
    return nm.radial(nm.nps_from_acf(num, den))


def profile_metrics(num: np.ndarray, den: np.ndarray) -> dict:
    """Leituras de um perfil radial (num e den já somados nos blocos)."""
    freqs, prof = radial_profile(num, den)
    band = freqs >= BAND - 1e-9
    low = (freqs >= LOW - 1e-9) & ~band
    step = freqs[1] - freqs[0]
    energy = float(np.sum(freqs[band] * prof[band]) * 2 * np.pi * step)
    return {"quantity": float(0.5 * np.log(max(energy, 1e-30))),          # log σ
            "grain": float(np.sum(freqs[band] * prof[band]) / prof[band].sum()),
            # parcela da energia (f·NPS) acima de 0,30 ciclos/pixel dentro da faixa do ruído, como na main
            "high_band": float(np.sum((freqs * np.maximum(prof, 0))[freqs >= FINE - 1e-9]) / max(np.sum((freqs * np.maximum(prof, 0))[band]), 1e-30)),
            "low_band": float(np.log(max(prof[low].sum(), 1e-30) / prof[band].sum()))}


def pair_regions(original: np.ndarray, synthetic: np.ndarray, lung_mask: np.ndarray, region: str | None = None) -> tuple[np.ndarray, np.ndarray, bool]:
    """Pixels de cada imagem.

    - `"duas"`: a interseção do tecido mole das duas imagens (mesmos pixels; nenhuma escolhe sozinha);
      se as anatomias diferem (interseção < 50% da região da real), cada uma usa a sua;
    - `"original"`: o tecido mole da original, aplicado nas duas (como o `noise_evaluator` da main).
    """
    real = soft_region(original, lung_mask).host
    if (region or REGION) == "original":
        return real, real, True
    synth = soft_region(synthetic, lung_mask).host
    shared = real & synth
    if real.sum() and shared.sum() >= MIN_SHARED * real.sum():
        return shared, shared, True
    return real, synth, False


def measure_image(image: np.ndarray, region: np.ndarray) -> dict:
    tiles = _tiles(image, region)
    if len(tiles) < MIN_TILES:
        return {"n_tiles": len(tiles)}
    num, den = tile_acf(image, region, tiles)
    return {"n_tiles": len(tiles), "pixels": int(region.sum()), "num": num, "den": den,
            **profile_metrics(num.sum(0), den.sum(0))}


# ---------------------------------------------------------------- calibração (só reais)

def _iqr(values) -> float:
    values = np.asarray([v for v in values if np.isfinite(v)], float)
    if values.size < 4:
        return float("nan")
    p25, p75 = np.percentile(values, (25, 75))
    return float(p75 - p25)


def calibrate(cases) -> dict:
    """Escalas de cada métrica a partir só das CTs reais (`cases`: objetos com case_id/original/lung_mask)."""
    cases = list(cases)
    ids = [c.paths.case_id if hasattr(c, "paths") else c.case_id for c in cases]
    readings = []
    for case in cases:
        reading = measure_image(case.original, soft_region(case.original, case.lung_mask).host)
        readings.append({k: reading.get(k, float("nan")) for k in NPS_METRICS})
    pairs = neighbour_pairs(ids, "same_series")
    metrics = {}
    for key in NPS_METRICS:
        values = [r[key] for r in readings]
        deltas = [readings[j][key] - readings[i][key] for i, j in pairs]
        finite = np.asarray([d for d in deltas if np.isfinite(d)])
        metrics[key] = {"reais": _iqr(values), "vizinhos": float(2 * np.median(np.abs(finite))) if finite.size else float("nan"),
                        "median_real": float(np.nanmedian(values)), "n_neighbour_pairs": int(finite.size)}
    sigmas = [natural_noise_sigma(case.original, case.lung_mask) for case in cases]
    return {"method": "ACF mascarada no tecido mole", "lag": LAG, "band": BAND, "low": LOW, "tile": TILE,
            "ruler": RULER, "n_cases": len(cases), "metrics": metrics,
            "air_fallback_sigma": float(np.nanmedian(sigmas)),
            "neighbour_pairs": [[ids[i], ids[j]] for i, j in pairs]}


def scale(reference: dict, key: str, ruler: str | None = None) -> float:
    return float(reference["metrics"][key][ruler or reference.get("ruler", RULER)])


# ---------------------------------------------------------------- par real × sintética

def status_from_z(z: float) -> str:
    return "reprovada" if abs(z) > 2 else "revisão" if abs(z) > 1 else "aprovada"


def evaluate_pair(original: np.ndarray, synthetic: np.ndarray, lung_mask: np.ndarray, reference: dict,
                  ruler: str | None = None, bootstraps: int = BOOTSTRAPS, region: str | None = None) -> dict:
    """Mede um par e devolve as colunas `nps_*` (planas, para o CSV)."""
    region_real, region_synth, shared = pair_regions(original, synthetic, lung_mask, region)
    real, synth = measure_image(original, region_real), measure_image(synthetic, region_synth)
    out: dict[str, object] = measure_air(original, synthetic, lung_mask, reference["air_fallback_sigma"])
    out.update({"nps_region": "mesmos pixels" if shared else "região de cada imagem",
                "nps_tiles": real["n_tiles"], "nps_pixels": int(region_real.sum())})
    if "num" not in real or "num" not in synth:
        out.update({"nps_available": False, "nps_error": f"tecido mole insuficiente ({real['n_tiles']} blocos de {TILE} px; mínimo {MIN_TILES})"})
        out["nps_verdict"] = noise_verdict(out)
        return out
    out.update({"nps_available": True, "nps_error": ""})
    rng = np.random.default_rng(SEED)
    n_r, n_s = len(real["num"]), len(synth["num"])
    draws = {key: [] for key in NPS_METRICS}
    for _ in range(bootstraps):
        idx_r = rng.integers(0, n_r, n_r)
        idx_s = idx_r if shared else rng.integers(0, n_s, n_s)   # mesmos blocos nas duas imagens
        a = profile_metrics(real["num"][idx_r].sum(0), real["den"][idx_r].sum(0))
        b = profile_metrics(synth["num"][idx_s].sum(0), synth["den"][idx_s].sum(0))
        for key in NPS_METRICS:
            draws[key].append(b[key] - a[key])
    for key in NPS_METRICS:
        s = scale(reference, key, ruler)
        d = synth[key] - real[key]
        lo, hi = np.percentile(draws[key], (2.5, 97.5))
        z = d / s
        certain = bool(lo > 0 or hi < 0)
        out.update({f"nps_{key}_real": real[key], f"nps_{key}_synthetic": synth[key], f"nps_{key}_d": d,
                    f"nps_{key}_d_low": float(lo), f"nps_{key}_d_high": float(hi),
                    f"nps_{key}_z": z, f"nps_{key}_z_low": float(lo / s), f"nps_{key}_z_high": float(hi / s),
                    f"nps_{key}_certain": certain, f"nps_{key}_status": status_from_z(z) if certain else "aprovada"})
    out["nps_quantity_pct"] = float(100 * np.exp(out["nps_quantity_d"]))
    out["nps_grain_pct"] = float(100 * out["nps_grain_synthetic"] / out["nps_grain_real"])
    out["nps_low_band_pct"] = float(100 * np.exp(out["nps_low_band_d"]))
    out["nps_high_band_pct"] = float(100 * out["nps_high_band_synthetic"] / max(out["nps_high_band_real"], 1e-30))
    out["nps_verdict"] = noise_verdict(out)
    return out


# ---------------------------------------------------------------- veredito

def _flag(row: dict, key: str) -> bool:
    return str(row.get(key, "False")).lower() in {"true", "1"}


def noise_statuses(row: dict) -> dict[str, str]:
    ok = _flag(row, "nps_available")
    return {label: row[f"nps_{key}_status"] if ok else "inconclusivo" for key, label in NPS_METRICS.items()}


def noise_verdict(row: dict) -> str:
    """A pior das quatro leituras do NPS decide; sem tecido mole suficiente, inconclusivo."""
    found = [s for s in noise_statuses(row).values() if s in METRIC_STATUSES]
    return max(found, key=METRIC_STATUSES.index) if found else "inconclusivo"


def pt(value: float, digits: int = 1, sign: bool = False) -> str:
    return f"{value:{'+' if sign else ''}.{digits}f}".replace(".", ",")


PCT_TEXT = {"quantity": "do ruído da original", "grain": "da frequência média do grão da original (menos = grão mais grosso)",
            "high_band": "da parcela de grão fino da original",
            "low_band": "da energia em padrões largos da original"}


def noise_reason(row: dict, key: str) -> str:
    if key == "air":
        if not _flag(row, "nps_air_available"):
            return f"{AIR_LABEL} (diagnóstico): sem ar livre suficiente para medir."
        return (f"{AIR_LABEL} (diagnóstico, não decide): {pt(float(row['nps_air_synthetic']))}% do ar com desvio maior que 3× "
                f"o ruído natural (original: {pt(float(row['nps_air_real']))}%).")
    label = NPS_METRICS[key]
    if not _flag(row, "nps_available"):
        return f"{label}: {row.get('nps_error') or 'tecido mole insuficiente para medir.'}"
    z, low, high = float(row[f"nps_{key}_z"]), float(row[f"nps_{key}_z_low"]), float(row[f"nps_{key}_z_high"])
    status = row[f"nps_{key}_status"]
    text = (f"{label}: a sintética tem {pt(float(row[f'nps_{key}_pct']), 0)}% {PCT_TEXT[key]}, "
            f"{pt(abs(z))} IQR {'acima' if z > 0 else 'abaixo'} — {status}")
    interval = f"IC 95% de {pt(low, sign=True)} a {pt(high, sign=True)} IQR"
    if not _flag(row, f"nps_{key}_certain") and abs(z) > 1:
        text += f" ({interval}: dentro da incerteza deste corte, não pesa)"
    else:
        text += f" ({interval})"
    if key == "low_band":
        text += "; abaixo de 0,125 ciclos/pixel a medida mistura ruído largo e anatomia"
    return text + "."
