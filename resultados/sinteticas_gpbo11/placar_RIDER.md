# Placar por versão

50 cortes avaliados em todas as versões. Réguas calibradas nas originais de `gpbo11`.
Valor = mediana entre os cortes (ou % dos cortes); entre colchetes, intervalo de 95% (bootstrap).

## Versões

| Versão | Pasta | Modo | Pares suspeitos | Adicionada em | Cortes válidos |
|---|---|---|---|---|---|
| gpbo11 | /Users/ltodaro/dev/UPenn/synthetic-lung-ct-evaluation/data/sinteticas/RIDER | mesma anatomia | 0 | 2026-12-11 11:46:26 | 50 |

## Veredito final

| Técnica | O que mede | Unidade | Ideal | gpbo11 |
|---|---|---|---|---|
| Veredito final | cortes aprovados (sem sinal de brilho nem de textura) | % dos cortes | 100% | 30% [18%, 42%] |

| Contagem de cortes | gpbo11 |
|---|---|
| aprovada | 15 |
| rejeitar: brilho | 10 |
| revisar: perdeu contraste | 10 |
| revisar: só brilho | 6 |
| revisar: estourou | 4 |
| revisar: borrou | 4 |
| revisar: NEx baixo | 1 |

## Brilho

| Técnica | O que mede | Unidade | Ideal | gpbo11 |
|---|---|---|---|---|
| Filtro de brilho: Δμ | diferença da média de todos os pixels do pulmão | \|sintética − original\| | 0.000 | 0.038 [0.025, 0.068] |
| Filtro de brilho + densidade | cortes com brilho fora do aceitável (Δμ, saturação ou pixels fora da faixa real) | % dos cortes | 0% | 46% [32%, 60%] |
| Wavelet LL (média local, 4×4 px) | diferença do brilho médio vista pela wavelet, em fração da régua | \|sintética − original\| | 0.000 | 0.024 [0.016, 0.049] |
| Mapa: brilho por bloco (16 px) | área do pulmão em que o bloco clareou ou escureceu além da tolerância | % do pulmão | 0% | 5% [2%, 26%] |

| Contagem de cortes | gpbo11 |
|---|---|
| densidade: ok | 35 |
| densidade: clareou | 12 |
| densidade: escuro demais | 1 |
| densidade: claro demais | 1 |
| densidade: escureceu | 1 |
| filtro: aprovado | 27 |
| filtro: revisão | 13 |
| filtro: rejeição | 10 |

## Textura

| Técnica | O que mede | Unidade | Ideal | gpbo11 |
|---|---|---|---|---|
| NEx na ROI pulmonar | excesso de energia perto de Nyquist nas janelas internas do pulmão; mais de 1 IQR longe da própria original pede revisão | % dos cortes | 0% | 6% [0%, 14%] |
| Wavelet 2 px (textura fina) | detalhe entre pixels a ~2 px: bordas finas, ruído, pequenos vasos | % da original | 100% | 81% [75%, 83%] |
| Wavelet 4 px (textura grossa) | detalhe em estruturas de ~4 px: vasos médios, septos | % da original | 100% | 83% [81%, 85%] |
| Wavelet 2 px ÷ 4 px (tipo de perda) | abaixo de 1: perdeu mais o fino (borrou); acima de 1: sobrou fino demais (ruído) | razão | 1.00 | 0.98 [0.96, 1.01] |
| GLCM contraste (vizinhos a 1 px) | quanto o tom muda de um pixel para o vizinho | % da original | 100% | 82% [76%, 86%] |
| GLCM energia (uniformidade) | quanto os pares de tons vizinhos se repetem; sobe quando a imagem fica lisa | % da original | 100% | 88% [83%, 97%] |
| Veredito Wavelet | cortes com textura alterada (borrou, ruído, perdeu ou ganhou contraste, estourou) | % dos cortes | 0% | 54% [40%, 66%] |
| Mapa: textura por bloco (16 px) | área do pulmão em que o bloco tem textura alterada | % do pulmão | 0% | 77% [74%, 81%] |
| Mapa: correlação espacial | a textura está nos mesmos lugares da original? (1 = sim) | correlação | 1.00 | 0.82 [0.80, 0.85] |

| Contagem de cortes | gpbo11 |
|---|---|
| NEx: ok | 37 |
| NEx: inconclusivo | 10 |
| NEx: baixo | 3 |
| borrou | 12 |
| estourou | 4 |
| perdeu contraste | 11 |
| textura preservada | 23 |

## Ruído

| Técnica | O que mede | Unidade | Ideal | gpbo11 |
|---|---|---|---|---|
| NPS · quantidade | quanto a intensidade das flutuações locais se afastou da original | \|diferença\| em IQR | 0.00 | 2.23 [1.61, 2.68] |
| NPS · tamanho do grão | se as flutuações ficaram mais largas ou mais finas | \|diferença\| em IQR | 0.00 | 0.98 [0.84, 1.46] |
| NPS · grão fino | parcela do ruído concentrada em variações rápidas e pequenas | \|diferença\| em IQR | 0.00 | 1.09 [0.76, 1.42] |
| NPS · cortes aprovados | cortes em que o ruído do tecido mole ficou dentro de ±1 IQR | % dos cortes | 100% | 8% [2%, 16%] |

| Contagem de cortes | gpbo11 |
|---|---|
| NPS: reprovada | 34 |
| NPS: revisão | 12 |
| NPS: aprovada | 4 |
