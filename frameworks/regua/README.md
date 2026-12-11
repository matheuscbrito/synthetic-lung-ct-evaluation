# Régua de brilho, textura e ruído

Cada medida compara a sintética com a **própria** original e divide a diferença por uma régua:
até 1 régua aprovada, até 2 revisão, acima de 2 reprovada (no brilho, acima de 2 é rejeição).

## O que mudou (11/12/2026)

**Antes:** a régua era o IQR da medida entre CTs de pacientes diferentes. Isso mistura dose, tamanho do corpo
e anatomia. A régua ficava de 3 a 12 vezes mais larga que a variação natural, e quase nada era apontado
(o brilho aceitava até ~130 HU de mudança no pulmão).

**Agora:** régua = a maior de duas variações naturais, cada uma como 2 × mediana |Δ|:

1. **fatias coladas** (`fatias_coladas.py`): fatia k e k+1 da mesma fase, em 11 volumes completos do 4D-Lung
   (a mesma coleção e aparelho do Dsr), 4 fases, 2 095 fatias.
2. **reteste** (`reteste_rider.py`): duas tomografias do mesmo paciente no mesmo dia (RIDER Lung CT, 5 pacientes,
   5–13 min entre elas), na mesma altura.

Só as fatias coladas seriam rígidas demais: duas tomografias reais do mesmo dia seriam reprovadas em ~30% no
brilho e ~40% na energia GLCM. Com o máximo das duas, a régua é a menor que ainda aceita duas aquisições reais
equivalentes.

| medida | entre CTs (antes) | fatias coladas | reteste | **régua final** |
|---|---|---|---|---|
| brilho Δμ | 0,314 | 0,025 | 0,046 | **0,046** (~19 HU) |
| Wavelet LL | 0,115 | 0,0093 | 0,017 | **0,017** |
| GLCM contraste | 1,63 | 0,40 | 0,56 | **0,56** |
| GLCM energia | 0,041 | 0,0052 | 0,016 | **0,016** |
| Wavelet fina / grossa / entropia | 0,0007 / 0,0050 / 0,017 | 0,0002 / 0,0016 / 0,0035 | 0,0003 / 0,0021 / 0,0044 | **reteste** |
| NEx | 0,231 | 0,207 | 0,177 | **0,207** |
| NPS quantidade | 0,040 | 0,0052 | 0,0048 | **0,0052** |
| NPS grão | 0,0136 | 0,0055 | 0,0138 | **0,0138** |
| NPS grão fino | 0,036 | 0,025 | 0,064 | **0,064** |

O arquivo `regua_fatias_coladas.json` guarda os números. `run_mvp.calibrate` e `integration.calibrate_nps` usam
a régua dele quando ele existe; o IQR entre CTs continua salvo como `iqr_entre_cts`. Para voltar à régua antiga,
basta tirar o arquivo.

## Cuidados

- O RIDER é outro aparelho (GE LightSpeed16, 2,5 mm, filtro STANDARD), reamostrado para 0,98 mm. Grão e grão fino
  dependem do filtro, então a régua deles pode estar folgada para o aparelho do Dsr.
- São 5 pacientes no reteste e 11 nos volumes. Mais pacientes do RIDER (32 no total) deixariam a régua mais firme.
- A máscara de pulmão dos volumes é por limiar (Dice 0,98 contra as máscaras oficiais do Dsr).

## Rodar de novo

```bash
python -m frameworks.regua.fatias_coladas --volumes data/monai_physio_pilot/TCIA-4DLung --output resultados/regua_fatias_coladas --phases g000,g020,g050,g080 --save-regua
python -m frameworks.regua.reteste_rider --data data/RIDER-Lung-CT --output resultados/regua_rider --save-regua
```
