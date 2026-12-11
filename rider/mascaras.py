"""Gera máscara de pulmão (lungmask R231) para cada série do RIDER baixada.

Salva mascara_pulmao.nii.gz ao lado da pasta da série, com a mesma geometria da TC.
Rótulos: 1 = pulmão direito, 2 = pulmão esquerdo.
Uso: python rider/mascaras.py dados/rider_lung_ct   (precisa de: pip install lungmask==0.2.20)
"""
import glob, os, sys
import numpy as np
import SimpleITK as sitk
from lungmask import LMInferer

raiz = sys.argv[1]
inferer = LMInferer()  # modelo R231 (padrão)

for serie in sorted(glob.glob(os.path.join(raiz, "*", "*", "serie_*"))):
    saida = serie + "_mascara_pulmao.nii.gz"
    if os.path.exists(saida):
        print("ja existe", saida, flush=True)
        continue
    leitor = sitk.ImageSeriesReader()
    arquivos = leitor.GetGDCMSeriesFileNames(serie)
    leitor.SetFileNames(arquivos)
    img = leitor.Execute()
    seg = inferer.apply(img).astype(np.uint8)
    out = sitk.GetImageFromArray(seg)
    out.CopyInformation(img)
    sitk.WriteImage(out, saida)
    vox = np.prod(img.GetSpacing()) / 1e6  # litros por voxel
    print(os.path.relpath(serie, raiz), seg.shape,
          "dir %.2f L" % ((seg == 1).sum() * vox), "esq %.2f L" % ((seg == 2).sum() * vox), flush=True)
