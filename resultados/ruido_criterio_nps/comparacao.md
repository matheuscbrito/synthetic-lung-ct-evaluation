# Critério de ruído: o que tinha no framework × o que entrou agora

> **Atualização (10/12/2026, mais tarde):** a `main` já tem um juiz de ruído mais novo que o do pulmão. O Lucas levou o NPS pela autocovariância com máscara para o `noise_evaluator` e para o QC Workbench (commit 59184e7, 12/11/2026). Ele usa quantidade, grão e grão fino (fração ≥ 0,30 ciclos/pixel), a régua de **IQR entre CTs reais**, sem IC por corte, e deixa as manchas no ar fora do veredito. A comparação certa é contra esse juiz. Ela está na primeira tabela; o resto do documento compara com o NPS do pulmão, que era o que existia nesta branch.

## Juiz da `main` × novo (só NPS; % dos cortes aprovados, entre parênteses % reprovados)

| teste | o certo seria | NPS do pulmão (antigo) | **juiz da main** | **novo (esta branch)** |
|---|---|---|---|---|
| cópia perfeita com outro ruído | aprovar | 49% | 62% (0%) | **86% (0%)** |
| vizinho real da mesma série | aprovar quase tudo | 51% | 29% (57%) | 63% (20%) |
| brilho +0,05 | aprovar | 95% | 100% | 100% |
| ruído 12% maior | apontar | 86% | **0%** | 14% |
| ruído 23% / 39% maior | apontar | 46% / 27% | 0% / 0% | 0% / 0% |
| ruído 16% menor | apontar | 89% | 92% | 92% |
| ruído 32% menor | apontar | 62% | 22% | **0%** |
| grão grosso, imagem borrada | apontar | 5–73% | 0% | 0% |
| padrões largos +60% do ruído | apontar | 95% | 100% | **41%** |
| Dsr / baseline / gpbo11 | — | 27 / 54 / 73% | 14 / 35 / 30% | 8 / 22 / 30% |

Nos defeitos, quanto **menor** a % aprovada, melhor.

- **Os dois pegam bem os defeitos de grão e borrado.** Nisso a `main` já estava boa.
- **A quantidade da `main` nunca aponta nada** (0% em todos os testes, mesmo com o ruído 39% maior), pelo motivo de sempre: o IQR entre CTs reais. O que ela pega de ruído a mais ou a menos vem do grão e do grão fino. No novo, a quantidade aponta mudanças a partir de ~30%.
- **A `main` dá mais falso alarme.** Aprova 62% das cópias perfeitas (o grão fino aponta 38% delas) e só 29% dos vizinhos reais, com 57% reprovados. O novo aprova 86% das cópias e 63% dos vizinhos, porque só conta uma diferença quando o IC 95% do corte exclui zero.
- **Padrões largos:** a `main` não mede essa faixa; o novo pega quando a energia larga dobra.
- **Nas sintéticas** os dois ficam parecidos (gpbo11 30% aprovado nos dois).
- Números por corte: `comparacao_main_por_corte.csv`.

---

## Comparação com o NPS do pulmão (o que existia nesta branch)

**Data:** 10/12/2026 · **Dados:** os 37 cortes do `Dsr`, os mesmos testes de [`resumo.md`](resumo.md) · **Código:** `frameworks/noise_signature/experimentos/comparar_criterios_ruido.py`

## Os dois critérios

| | **antigo** (`noise_evaluator`, até 10/12) | **novo** (`criterio_nps.py`) |
|---|---|---|
| onde mede | pulmão, ROIs de 32 px (mediana de 15 por corte) | tecido mole fora do pulmão, blocos de 64 px (mediana de 19 por corte) |
| como mede | NPS de cada ROI quadrada | NPS pela autocovariância com máscara (a região não precisa caber num quadrado) |
| leituras | quantidade, grão, padrões largos, grão fino | quantidade, grão, padrões largos |
| régua | IQR entre CTs reais | diferença entre cortes vizinhos da mesma série |
| manchas no ar | sim | sim (o mesmo teste, inalterado) |

A comparação abaixo é **só do NPS**: o teste do ar é igual nos dois e fica de fora.

## Resultado (% dos cortes aprovados; entre parênteses, % reprovados)

| teste | o certo seria | antigo | **novo** |
|---|---|---|---|
| cópia perfeita com outro ruído | aprovar | 49% (5%) | **86% (0%)** |
| brilho +0,05 | aprovar | 95% (0%) | **100% (0%)** |
| vizinho real da mesma série | aprovar quase tudo | 51% (26%) | 63% (20%) |
| ruído 12% maior | apontar | 86% | **14%** |
| ruído 23% maior | apontar | 46% | **0%** |
| ruído 39% maior | apontar | 27% | **0%** |
| ruído 32% menor | apontar | 62% | **0%** |
| grão grosso leve | apontar | 73% | **0%** |
| grão grosso forte | apontar | 41% | **0%** |
| imagem borrada 0,5 px | apontar | 35% | **0%** |
| imagem borrada 0,8 px | apontar | 5% | 0% |
| padrões largos +60% do ruído | apontar | 95% | **41%** |
| **Dsr** | — | 27% (3%) | 8% (59%) |
| **Dsr-baseline** | — | 54% (3%) | 22% (38%) |
| **Dsr-gpbo11** | — | 73% (5%) | 30% (24%) |

Nos defeitos, quanto **menor** a % aprovada, melhor o critério.

## O que muda, em poucas palavras

1. **O antigo reprovava cópias perfeitas.** Metade das cópias perfeitas não passava, quase todas pela leitura de grão fino (46% dos cortes). No pulmão, essa leitura muda só por trocar o ruído, sem defeito nenhum. O novo aprova 86% e não reprova nenhuma.
2. **A quantidade de ruído do antigo nunca apontou nada:** 0% dos cortes, mesmo com 39% a mais ou 32% a menos de ruído. É o problema da régua de IQR entre CTs reais (doses diferentes). O pouco que o antigo pegava vinha do grão fino, a mesma leitura que reprovava as cópias perfeitas.
3. **Defeitos de grão e borrado:** o antigo deixava passar de 35% a 73% dos cortes com defeito; o novo pega todos.
4. **O antigo ficava inconclusivo em 2 cortes** (pulmão pequeno demais para as ROIs); o novo mediu todos.
5. **Nas sintéticas, o novo é bem mais severo.** Antes, o NPS quase não reprovava nada (3% a 5%). Agora reprova 24% a 59%, principalmente pelo grão (e, no Dsr, pelos padrões largos). Pelos testes acima, a diferença não é excesso de rigor do novo: o antigo não enxergava esses defeitos.
6. **Ponto em que nenhum dos dois é bom:** padrões largos. O antigo não pegava nada; o novo pega 41% só quando a energia larga dobra.

Os números por corte estão em `comparacao_por_corte.csv` e por teste em `comparacao_condicoes.csv`.
