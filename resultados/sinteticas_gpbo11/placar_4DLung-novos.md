# Placar por versão

89 cortes avaliados em todas as versões. Réguas calibradas nas originais de `gpbo11`.
Valor = mediana entre os cortes (ou % dos cortes); entre colchetes, intervalo de 95% (bootstrap).

## Versões

| Versão | Pasta | Modo | Pares suspeitos | Adicionada em | Cortes válidos |
|---|---|---|---|---|---|
| gpbo11 | /Users/ltodaro/dev/UPenn/synthetic-lung-ct-evaluation/data/sinteticas/4DLung-novos | mesma anatomia | 0 | 2026-12-11 11:46:16 | 89 |

## Veredito final

| Técnica | O que mede | Unidade | Ideal | gpbo11 |
|---|---|---|---|---|
| Veredito final | cortes aprovados (sem sinal de brilho nem de textura) | % dos cortes | 100% | 25% [16%, 34%] |

| Contagem de cortes | gpbo11 |
|---|---|
| aprovada | 22 |
| rejeitar: brilho | 10 |
| revisar: só brilho | 39 |
| revisar: borrou | 6 |
| revisar: NEx alto | 6 |
| revisar: ruído | 5 |
| revisar: ganhou contraste | 1 |

## Brilho

| Técnica | O que mede | Unidade | Ideal | gpbo11 |
|---|---|---|---|---|
| Filtro de brilho: Δμ | diferença da média de todos os pixels do pulmão | \|sintética − original\| | 0.000 | 0.052 [0.040, 0.059] |
| Filtro de brilho + densidade | cortes com brilho fora do aceitável (Δμ, saturação ou pixels fora da faixa real) | % dos cortes | 0% | 61% [51%, 71%] |
| Wavelet LL (média local, 4×4 px) | diferença do brilho médio vista pela wavelet, em fração da régua | \|sintética − original\| | 0.000 | 0.022 [0.017, 0.025] |
| Mapa: brilho por bloco (16 px) | área do pulmão em que o bloco clareou ou escureceu além da tolerância | % do pulmão | 0% | 5% [2%, 6%] |

| Contagem de cortes | gpbo11 |
|---|---|
| densidade: ok | 83 |
| densidade: escuro demais | 3 |
| densidade: escureceu | 2 |
| densidade: claro demais | 1 |
| filtro: revisão | 43 |
| filtro: aprovado | 36 |
| filtro: rejeição | 10 |

## Textura

| Técnica | O que mede | Unidade | Ideal | gpbo11 |
|---|---|---|---|---|
| NEx na ROI pulmonar | excesso de energia perto de Nyquist nas janelas internas do pulmão; mais de 1 IQR longe da própria original pede revisão | % dos cortes | 0% | 7% [2%, 12%] |
| Wavelet 2 px (textura fina) | detalhe entre pixels a ~2 px: bordas finas, ruído, pequenos vasos | % da original | 100% | 99% [96%, 102%] |
| Wavelet 4 px (textura grossa) | detalhe em estruturas de ~4 px: vasos médios, septos | % da original | 100% | 97% [95%, 99%] |
| Wavelet 2 px ÷ 4 px (tipo de perda) | abaixo de 1: perdeu mais o fino (borrou); acima de 1: sobrou fino demais (ruído) | razão | 1.00 | 1.03 [1.01, 1.05] |
| GLCM contraste (vizinhos a 1 px) | quanto o tom muda de um pixel para o vizinho | % da original | 100% | 100% [97%, 102%] |
| GLCM energia (uniformidade) | quanto os pares de tons vizinhos se repetem; sobe quando a imagem fica lisa | % da original | 100% | 113% [104%, 118%] |
| Veredito Wavelet | cortes com textura alterada (borrou, ruído, perdeu ou ganhou contraste, estourou) | % dos cortes | 0% | 17% [10%, 26%] |
| Mapa: textura por bloco (16 px) | área do pulmão em que o bloco tem textura alterada | % do pulmão | 0% | 70% [67%, 73%] |
| Mapa: correlação espacial | a textura está nos mesmos lugares da original? (1 = sim) | correlação | 1.00 | 0.88 [0.87, 0.90] |

| Contagem de cortes | gpbo11 |
|---|---|
| NEx: ok | 61 |
| NEx: inconclusivo | 22 |
| NEx: alto | 6 |
| borrou | 6 |
| ganhou contraste | 1 |
| ruído | 8 |
| textura preservada | 74 |

## Ruído

| Técnica | O que mede | Unidade | Ideal | gpbo11 |
|---|---|---|---|---|
| NPS · quantidade | quanto a intensidade das flutuações locais se afastou da original | \|diferença\| em IQR | 0.00 | 2.67 [2.26, 3.09] |
| NPS · tamanho do grão | se as flutuações ficaram mais largas ou mais finas | \|diferença\| em IQR | 0.00 | 0.84 [0.62, 0.93] |
| NPS · grão fino | parcela do ruído concentrada em variações rápidas e pequenas | \|diferença\| em IQR | 0.00 | 0.83 [0.71, 0.99] |
| NPS · cortes aprovados | cortes em que o ruído do tecido mole ficou dentro de ±1 IQR | % dos cortes | 100% | 10% [4%, 17%] |

| Contagem de cortes | gpbo11 |
|---|---|
| NPS: reprovada | 61 |
| NPS: revisão | 19 |
| NPS: aprovada | 9 |
