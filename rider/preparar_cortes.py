"""Separa 10 cortes por tomografia do RIDER e salva no formato do Dsr.

Escala: a mesma de frameworks/noise_evaluator/regions.py (ar −1000 HU → −0,606; 1 unidade = 1/0,00241 HU),
com o ar abaixo de −1000 HU cortado, como nas originais do Dsr.
Cortes: 10, espaçados por igual entre o primeiro e o último corte em que o pulmão tem ≥ 50% da área máxima.
Máscara: 1,0 = pulmão (lungmask, os dois lados), 0 = resto.
Uso: python rider/preparar_cortes.py dados/rider_lung_ct dados/rider_dsr_gpbo11 <seu_nome>
O manifesto sai como manifesto_<seu_nome>.json, para os de cada pessoa não se sobrescreverem ao juntar.
"""
import glob, json, os, sys
import numpy as np, SimpleITK as sitk, tifffile

raiz, saida, nome = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(saida, exist_ok=True)
N = 10
manifesto = []
for serie in sorted(glob.glob(os.path.join(raiz, "*", "*", "serie_*[0-9]"))):
    r = sitk.ImageSeriesReader(); r.SetFileNames(r.GetGDCMSeriesFileNames(serie))
    hu = sitk.GetArrayFromImage(r.Execute()).astype(np.float32)
    m = sitk.GetArrayFromImage(sitk.ReadImage(serie + "_mascara_pulmao.nii.gz")) > 0
    area = m.sum((1, 2)); zs = np.where(area >= 0.5 * area.max())[0]
    escolhidos = np.unique(np.round(np.linspace(zs.min(), zs.max(), N)).astype(int))
    pac, estudo, ser = os.path.relpath(serie, raiz).split(os.sep)
    for z in escolhidos:
        caso = f"{pac}_{estudo}_{ser}_z{z:03d}"
        x = (np.maximum(hu[z], -1000.0) + 1000.0) * 0.00241 - 0.606
        tifffile.imwrite(os.path.join(saida, caso + ".tiff"), x.astype(np.float32))
        tifffile.imwrite(os.path.join(saida, caso + "_mask.tiff"), m[z].astype(np.float32))
        manifesto.append({"case_id": caso, "paciente": pac, "estudo": estudo, "serie": ser, "corte": int(z),
                          "fatias_na_serie": int(hu.shape[0])})
    print(pac, estudo, ser, list(escolhidos), flush=True)
json.dump(manifesto, open(os.path.join(saida, f"manifesto_{nome}.json"), "w"), indent=1, ensure_ascii=False)
print(len(manifesto), "cortes")
