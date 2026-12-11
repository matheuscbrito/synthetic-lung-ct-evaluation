# Proposta: régua dos vizinhos e outras mudanças no juiz de ruído (NPS)

**Situação em 10/12/2026:** o juiz de ruído **ativo** do framework continua sendo o da `main` (`frameworks/noise_evaluator/integration.py` + `masked_nps.py`, usado pelo placar e pelo QC Workbench). Esta proposta **não está ligada**. Ela fica documentada aqui, com o protótipo em `frameworks/noise_signature/criterio_nps.py` e a validação em `resultados/ruido_criterio_nps/`.

A decisão de não ligar ainda foi por causa da régua dos vizinhos (seção 2): nesta amostra, os "vizinhos" não são cortes colados, e ainda não está claro se a variação entre eles é a régua certa.

## 1. O que é igual nas duas versões

- NPS pela autocovariância com máscara, só dentro da região homogênea de tecido mole fora do pulmão (faixa de tom do pico do tecido mole, com 3 px de borda raspada). Só entram pares de pixels com os dois dentro da região.
- Blocos de 64 px com um plano tirado em cada um e janela de lag de raio 44 (resolução de uma ROI de 64 px).
- Real e sintética nos mesmos pixels.
- Limites de 1 e 2 "IQR": aprovada, revisão, reprovada. A pior leitura decide.
- Manchas no ar fora do veredito (só diagnóstico).

## 2. As mudanças propostas, em linguagem simples

### 2.1 Régua: variação dentro do mesmo exame, não entre exames

- **Main:** a diferença sintética − original é dividida pelo IQR de cada leitura entre CTs reais **diferentes**.
- **Proposta:** dividir pela diferença típica entre um corte real e o corte mais próximo **do mesmo paciente e da mesma série** (`2 × mediana |Δ|`, que é o IQR de uma diferença simétrica).
- **Por quê:** exames diferentes têm doses diferentes, então o ruído varia muito entre eles. Com a régua da main, a leitura de quantidade só apontaria uma mudança acima de 2,5× (escala de 0,92 em log σ). Nos testes, ela não apontou nada, nem com 39% a mais de ruído. Com a régua dos vizinhos (0,29 em log σ), ela aponta mudanças a partir de ~30%.
- **A dúvida (por que ainda não foi ligada):** nesta amostra de 37 cortes não existem o corte de cima e o de baixo. O "vizinho" fica em mediana a 6 cortes de distância (até 21) e, em 33 de 35 pares, é de outra fase respiratória (TC 4D, cada fase com o próprio ruído). O ruído desses vizinhos difere 16% em mediana, contra 2% da oscilação da própria medida. A régua mede "quanto o ruído varia dentro do mesmo exame", não "entre cortes colados".
- **Como resolver a dúvida:** pegar, da série completa, pares realmente colados (mesma fase, ±1 corte) e medir a variação entre eles. Se ela ficar perto dos 2–5% da oscilação da medida, a régua certa é mais apertada que a dos vizinhos atuais. Se ficar perto dos 16%, a régua dos vizinhos está certa.

### 2.2 Margem de erro por corte

- **Main:** qualquer diferença acima de 1 IQR conta.
- **Proposta:** medir de novo 300 vezes, sorteando os blocos com reposição (bootstrap, os mesmos blocos nas duas imagens). A diferença só conta se o IC 95% não inclui zero; se inclui, a leitura sai aprovada.
- **Por quê:** a medida oscila um pouco só por acaso. Nos testes, a main aprova 62% das cópias perfeitas, e a proposta com quantidade, grão e padrões largos (sem o grão fino), régua dos vizinhos e margem de erro aprova 86%. A margem de erro não depende da régua e pode ser adotada sozinha.

### 2.3 Leitura de padrões largos

- **Main:** quantidade, grão e grão fino.
- **Proposta:** as mesmas três e mais **padrões largos** (energia entre 0,047 e 0,125 ciclos/pixel ÷ energia acima de 0,125, em log).
- **Por quê:** é a faixa em que o Dsr mais difere da real (2,9× mais energia). Cuidado: nela, a medida numa imagem só é quase toda anatomia. Por isso ela é pouco sensível (só aponta quando a energia larga dobra) e só vale como diferença pareada. `masked_nps.readings` já calcula essa razão (`low_to_grain`).

### 2.4 Região das duas imagens

- **Main:** tecido mole escolhido na original e aplicado na sintética.
- **Proposta:** a parte que é tecido mole nas duas imagens (interseção). Se a interseção tiver menos de 50% da região da original (anatomias diferentes), cada imagem usa a sua.
- **Teste:** com a mesma anatomia, as duas formas dão quase o mesmo resultado (0 a 6 de 37 cortes mudam de veredito; a quantidade medida muda menos de 1 ponto percentual). A diferença aparece quando a anatomia muda: a região só da original quebra, e por isso a main recusa esses pares. **Não há urgência**; só importa para geradores que mudam a anatomia.

### 2.5 Ruído no veredito final

- **Main:** o ruído é uma resposta separada; não mexe no `final_status`.
- **Proposta:** ruído em revisão, reprovado ou não medido manda o corte para **revisar** (nunca rejeição direta, como a textura). Protótipo: `add_noise` no histórico da branch `ruido-experimental-matheus` (commit c5979ae).

## 3. Resultados que embasam a proposta

Nos mesmos 37 cortes do Dsr e nos mesmos testes (`resultados/ruido_criterio_nps/comparacao.md`, % de cortes aprovados):

| teste | o certo seria | main | proposta: quantidade, grão, padrões largos + IC + vizinhos | proposta + grão fino (4 leituras) |
|---|---|---|---|---|
| cópia perfeita com outro ruído | aprovar | 62% | 86% | 62% |
| ruído 12% maior | apontar | 0% | 14% | 0% |
| ruído 32% menor | apontar | 22% | 0% | 0% |
| grão grosso, imagem borrada | apontar | 0% | 0% | 0% |
| padrões largos +60% do ruído | apontar | 100% | 41% | 41% |
| leitura de quantidade apontou algo? | — | nunca | a partir de ~30% | a partir de ~30% |

O grão fino pega aumentos pequenos de ruído, mas também aponta cópias perfeitas. Parte disso pode vir do próprio teste: a cópia perfeita é montada trocando o resíduo de um filtro de lugar, e na faixa mais fina essa troca não é perfeita.

## 4. Como implementar no `noise_evaluator` da main

O caminho certo é mudar o juiz da main, não ligar um segundo módulo. Assim o placar e o QC Workbench continuam lendo uma fonte só.

1. **Margem de erro** (`masked_nps.masked_sums`): guardar `products` e `pairs` **por bloco**, além da soma. Em `integration.evaluate_nps_pair`, sortear os índices dos blocos 300 vezes (semente fixa), recalcular as leituras da real e da sintética com os mesmos índices e gravar `nps_{leitura}_z_low` / `_z_high`. O status passa a ser `certain_status(z, low, high)`, que já existe em `integration.py`.
2. **Padrões largos**: em `masked_nps.decision_features`, devolver também `low_band = log(low_to_grain)` e acrescentar `"low_band": "Padrões largos"` em `integration.NPS_METRICS`. No workbench, acrescentar a descrição em `workbench/api/contract/schema.py` (`METRIC_HELP` ou equivalente) e conferir `web/src/genericity.test.ts`.
3. **Régua dos vizinhos** (só depois de resolver a dúvida da seção 2.1): em `integration.calibrate_nps`, medir cada real sozinha, formar os pares com `frameworks.noise_signature.calibrate.neighbour_pairs(ids, "same_series")` e gravar, por leitura, `iqr = 2 × mediana |leitura(vizinho) − leitura(corte)|`. A quantidade deve ser comparada em log σ (razão), não em σ. Guardar também o IQR entre reais, para poder voltar atrás.
4. **Região das duas imagens**: em `masked_nps.measure`, usar `soft_tissue_host(original) & soft_tissue_host(sintética)` quando a interseção cobrir ≥ 50% da região da original.
5. **Veredito final**: depois de `evaluate_nps_pair` no placar, aplicar a regra da seção 2.5 ao `final_status` (função `add_noise` do commit c5979ae).
6. **Validar de novo** com os mesmos testes: `frameworks/noise_signature/experimentos/validar_criterio_nps.py` (controles e defeitos) e `comparar_criterios_ruido.py`. Metas sugeridas: cópia perfeita ≥ 85% aprovada e 0% reprovada; ruído ±30%, grão grosso e borrado apontados em todos os cortes.

## 5. Arquivos

- Protótipo: `frameworks/noise_signature/criterio_nps.py` (régua `RULER`, região `REGION`, quatro leituras, IC por bootstrap).
- Validação: `frameworks/noise_signature/experimentos/validar_criterio_nps.py` → `resultados/ruido_criterio_nps/resumo.md`.
- Comparação com a main e com o NPS antigo do pulmão: `comparar_criterios_ruido.py` → `resultados/ruido_criterio_nps/comparacao.md`.
