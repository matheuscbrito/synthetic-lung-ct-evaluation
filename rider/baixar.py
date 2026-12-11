"""Baixa da TCIA o par teste/reteste (corte fino de 1,25 mm) dos pacientes pedidos do RIDER Lung CT.

Uso:  python rider/baixar.py dados/rider_lung_ct RIDER-1129164940 RIDER-1344011628 ...

Para cada paciente pega os estudos "curados" da coleção: os que têm só 1 ou 2 séries de CT, todas com
mais de 100 imagens. São as duas tomografias do mesmo dia, as mesmas que têm as segmentações do
desafio QIN. Salva em <saida>/<paciente>/<data>_<fim do StudyUID>/serie_<n>/*.dcm.
"""
import collections, io, json, os, sys, time, urllib.request, zipfile

API = "https://services.cancerimagingarchive.net/nbia-api/services/v1/"
saida, pacientes = sys.argv[1], set(sys.argv[2:])

series = json.load(urllib.request.urlopen(API + "getSeries?Collection=RIDER%20Lung%20CT", timeout=120))
por_estudo = collections.defaultdict(list)
for s in series:
    if s["Modality"] == "CT" and s["PatientID"] in pacientes:
        por_estudo[s["StudyInstanceUID"]].append(s)
escolhidas = [s for v in por_estudo.values() if len(v) <= 2 and all(x["ImageCount"] > 100 for x in v) for s in v]
print(len(escolhidas), "séries,", round(sum(s["FileSize"] for s in escolhidas) / 1e9, 2), "GB", flush=True)

for i, s in enumerate(escolhidas, 1):
    dest = os.path.join(saida, s["PatientID"], s["StudyDate"][:10] + "_" + s["StudyInstanceUID"][-6:],
                        "serie_%d" % int(s["SeriesNumber"]))
    if os.path.isdir(dest) and len(os.listdir(dest)) >= s["ImageCount"]:
        print(i, "já existe", dest, flush=True)
        continue
    for tentativa in range(3):
        try:
            data = urllib.request.urlopen(API + "getImage?SeriesInstanceUID=" + s["SeriesInstanceUID"], timeout=600).read()
            os.makedirs(dest, exist_ok=True)
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for n in z.namelist():
                    base = os.path.basename(n)
                    if base and not base.startswith("."):
                        with open(os.path.join(dest, base), "wb") as f:
                            f.write(z.read(n))
            print(i, len(escolhidas), s["PatientID"], len(os.listdir(dest)), "arquivos", flush=True)
            break
        except Exception as e:
            print("erro", tentativa, e, flush=True)
            time.sleep(10)
