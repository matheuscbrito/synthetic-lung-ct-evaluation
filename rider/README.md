# RIDER Lung CT → sintéticas do gerador Dsr (gpbo-11)

Tomografias reais de um dataset público, passadas pelo gerador Dsr com os parâmetros que o GP-BO
escolheu. Cada pessoa processa os seus pacientes e anexa um zip na mesma Release. Os arquivos não
se repetem entre pessoas, então para juntar basta descompactar todos os zips na mesma pasta.

## Baixar e juntar

Os zips ficam na Release [`rider-gpbo11`](https://github.com/matheuscbrito/synthetic-lung-ct-evaluation/releases/tag/rider-gpbo11).
Para anexar o seu zip: `gh release upload rider-gpbo11 rider_dsr_gpbo11_<nome>.zip` (precisa ser colaborador do repositório; se não for, mande o zip para o Matheus anexar).

```bash
mkdir -p dados/rider_dsr_gpbo11
unzip rider_dsr_gpbo11_matheus.zip -d dados/rider_dsr_gpbo11
unzip rider_dsr_gpbo11_<amigo>.zip -d dados/rider_dsr_gpbo11
```

A pasta já está no `.gitignore`. Os scripts leem todos os `manifesto_*.json` da pasta juntos.

## Formato (o mesmo do Dsr)

Para cada caso `RIDER-<paciente>_<data>_<estudo>_serie_<n>_z<corte>`:

| arquivo | conteúdo |
|---|---|
| `caso.tiff` | original, 512×512, float32, na escala do gerador |
| `caso_mask.tiff` | pulmão = 1,0, resto = 0 (lungmask R231) |
| `caso_generate.tiff` | sintética |
| `caso_generate.tiff.json` | parâmetros, tempo e estatísticas da geração |
| `manifesto_<nome>.json` | paciente, estudo, série e corte de cada caso |

## Como foi feito (refaça igual para os seus pacientes)

1. **Pacientes**: lista em [`pacientes.json`](pacientes.json). Não repita os de outra pessoa.
2. **Baixar**: `python rider/baixar.py dados/rider_lung_ct RIDER-... RIDER-...`. Baixa só o par
   teste/reteste em corte fino de 1,25 mm (≈ 250 MB por paciente).
3. **Máscaras**: `python rider/mascaras.py dados/rider_lung_ct` (lungmask 0.2.20, modelo R231
   padrão; o RIDER não traz máscara de pulmão, as segmentações dele são só de tumor).
4. **Cortes**: `python rider/preparar_cortes.py dados/rider_lung_ct dados/rider_dsr_gpbo11 <seu_nome>`.
   Separa 10 cortes por tomografia, espaçados por igual onde o pulmão tem ≥ 50% da área máxima.
   - Escala: `x = (max(HU, −1000) + 1000) × 0,00241 − 0,606`, a mesma de
     `frameworks/noise_evaluator/regions.py`. Ela foi **estimada pelo histograma**, não veio do
     código de treino; falta confirmar com o Dayvison.
5. **Gerar**: `../lung-agent-lab/.venv/bin/python rider/gerar.py dados/rider_dsr_gpbo11`. Usa
   `runs/placar/gpbo-11-eta0.77-lat0.75-cond1.5/parametros.json` do lung-agent-lab: 43 passos,
   noise_level 2, eta 0,767, latent_noise_scale 0,75, conditioning_noise_scale 1,5, semente 42.
   Leva ~40 s por imagem na GPU de um Mac M5.
6. **Conferir**: `python rider/conferir_sinteticas.py dados/rider_dsr_gpbo11`.

## O que se viu nos 5 primeiros pacientes

Dentro do pulmão, comparando com a original (mediana dos 100 cortes):

| | RIDER + gpbo-11 | Dsr-gpbo11 (dados de treino) |
|---|---|---|
| brilho, sintética − original | −62 HU | −25 HU |
| σ sintética / σ original | 0,72 | 1,02 |

A anatomia é preservada, mas as sintéticas saem mais lisas e mais escuras do que no Dsr. As causas
prováveis são a escala acima e o campo de visão menor do RIDER (pixel de 0,58 mm). As duas ainda
precisam ser confirmadas.

## Fonte e licença

RIDER Lung CT, The Cancer Imaging Archive, licença CC BY 4.0.
Zhao B, Schwartz LH, Kris MG. *Data From RIDER_Lung CT*. The Cancer Imaging Archive, 2015.
https://doi.org/10.7937/K9/TCIA.2015.U1X8A5NR
