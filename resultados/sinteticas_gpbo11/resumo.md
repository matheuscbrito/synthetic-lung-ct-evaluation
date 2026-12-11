# Sintéticas do gpbo-11 em pacientes novos (régua nova)

**Data:** 11/12/2026 · **Gerador:** LDM Dsr do lung-agent-lab com os parâmetros do gpbo-11 (43 passos, DDIM,
eta 0,767, latent_noise_scale 0,75, conditioning_noise_scale 1,5, semente 42) · **Régua:**
`frameworks/regua/regua_fatias_coladas.json` (variação natural entre duas imagens reais; ver `frameworks/regua/README.md`).

O framework julga só a **sintética**: cada uma é comparada com a própria original. Até 1 régua de diferença
aprovada, até 2 revisão, acima de 2 reprovada (no brilho, rejeição).

## Vereditos (aprovadas / revisão / reprovadas)

| conjunto | cortes | brilho | textura | ruído | final |
|---|---|---|---|---|---|
| Dsr, gpbo-11 (pacientes do treino) | 37 | 5 / 23 / 9 | 15 / 20 / 2 | 7 / 8 / 22 | 4 / 24 / 9 |
| **4D-Lung, 9 pacientes novos** | 89 | 34 / 42 / 13 | 40 / 31 / 18 | 9 / 19 / 61 | **22 / 57 / 10** |
| RIDER, reamostrado para 0,98 mm | 50 | 19 / 9 / 22 | 1 / 10 / 39 | 4 / 12 / 34 | 15 / 25 / 10 |
| RIDER do Matheus (release `rider-gpbo11`, pixel 0,58 mm) | 99 | 0 / 6 / 93 | 0 / 0 / 99 | 0 / 0 / 99 | 0 / 6 / 93 |

O "final" segue a regra atual de `decision.decide`: só o filtro de brilho e a faixa fixa de detalhe (80–125%)
mudam o veredito final; o ruído e a textura por régua aparecem no painel, mas ainda não entram nele.

## Medianas (sintética comparada com a original)

| conjunto | brilho no pulmão | contraste GLCM | detalhe fino Wavelet | quantidade de ruído | tamanho do grão* |
|---|---|---|---|---|---|
| Dsr | −26 HU | 99% | 98% | 1,00× | 1,030× |
| 4D-Lung novos | −21 HU | 100% | 99% | 1,08× | 1,041× |
| RIDER (0,98 mm) | +8 HU | 82% | 81% | 1,29× | 1,046× |
| RIDER do Matheus | −66 HU | 22% | 19% | 0,42× | 0,813× |

\* frequência média do grão: acima de 1 = grão mais fino que o da original.

## O que se conclui

- **Em pacientes novos da mesma máquina (4D-Lung) o gpbo-11 funciona tão bem quanto no Dsr**: textura
  preservada e 22 de 89 cortes aprovados no final (no Dsr, 4 de 37). Os problemas são os mesmos:
  pulmão ~21 HU mais escuro e ruído de grão mais fino que o da original (61 de 89 reprovados no ruído).
- **Em outra máquina (RIDER) ele piora**: perde ~18% do detalhe e põe ~29% mais ruído, o ruído do 4D-Lung
  em cima de uma imagem mais limpa.
- **O tamanho do pixel importa muito**: com o RIDER no pixel original (0,58 mm, release do Matheus), a
  sintética perde ~80% do detalhe e todos os cortes são reprovados. Reamostrado para 0,98 mm (o pixel do
  treino), o mesmo dataset passa em 15 de 50 no final.

## Arquivos

- `por_corte_*.csv`: todas as medidas e vereditos de cada corte; `placar_*.md`: resumo do placar.
- Imagens (originais, máscaras e sintéticas): release `4dlung-rider-gpbo11` do repositório.
- Como refazer: `frameworks/regua/preparar_dataset.py` → `frameworks/regua/gerar_gpbo11.py` →
  `python -m frameworks.texture_evaluator.placar --output-dir PASTA --version gpbo11=PASTA_DAS_IMAGENS`.
