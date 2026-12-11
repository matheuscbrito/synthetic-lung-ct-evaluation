# Placar por versão

99 cortes avaliados em todas as versões. Réguas calibradas nas originais de `gpbo11`.
Valor = mediana entre os cortes (ou % dos cortes); entre colchetes, intervalo de 95% (bootstrap).

## Versões

| Versão | Pasta | Modo | Pares suspeitos | Adicionada em | Cortes válidos |
|---|---|---|---|---|---|
| gpbo11 | /Users/ltodaro/dev/UPenn/synthetic-lung-ct-evaluation/dados/rider_dsr_gpbo11 | mesma anatomia | 0 | 2026-12-11 12:48:03 | 99 |

## Veredito final

| Técnica | O que mede | Unidade | Ideal | gpbo11 |
|---|---|---|---|---|
| Veredito final | cortes aprovados (sem sinal de brilho nem de textura) | % dos cortes | 100% | 0% [0%, 0%] |

| Contagem de cortes | gpbo11 |
|---|---|
| rejeitar: brilho | 93 |
| revisar: borrou | 4 |
| revisar: NEx baixo | 2 |

## Brilho

| Técnica | O que mede | Unidade | Ideal | gpbo11 |
|---|---|---|---|---|
| Filtro de brilho: Δμ | diferença da média de todos os pixels do pulmão | \|sintética − original\| | 0.000 | 0.159 [0.136, 0.182] |
| Filtro de brilho + densidade | cortes com brilho fora do aceitável (Δμ, saturação ou pixels fora da faixa real) | % dos cortes | 0% | 100% [100%, 100%] |
| Wavelet LL (média local, 4×4 px) | diferença do brilho médio vista pela wavelet, em fração da régua | \|sintética − original\| | 0.000 | 0.068 [0.053, 0.077] |
| Mapa: brilho por bloco (16 px) | área do pulmão em que o bloco clareou ou escureceu além da tolerância | % do pulmão | 0% | 90% [81%, 93%] |

| Contagem de cortes | gpbo11 |
|---|---|
| densidade: escuro demais | 84 |
| densidade: escureceu | 11 |
| densidade: ok | 4 |
| filtro: rejeição | 93 |
| filtro: revisão | 6 |

## Textura

| Técnica | O que mede | Unidade | Ideal | gpbo11 |
|---|---|---|---|---|
| NEx na ROI pulmonar | excesso de energia perto de Nyquist nas janelas internas do pulmão; mais de 1 IQR longe da própria original pede revisão | % dos cortes | 0% | 65% [56%, 74%] |
| Wavelet 2 px (textura fina) | detalhe entre pixels a ~2 px: bordas finas, ruído, pequenos vasos | % da original | 100% | 19% [19%, 21%] |
| Wavelet 4 px (textura grossa) | detalhe em estruturas de ~4 px: vasos médios, septos | % da original | 100% | 39% [38%, 40%] |
| Wavelet 2 px ÷ 4 px (tipo de perda) | abaixo de 1: perdeu mais o fino (borrou); acima de 1: sobrou fino demais (ruído) | razão | 1.00 | 0.51 [0.47, 0.54] |
| GLCM contraste (vizinhos a 1 px) | quanto o tom muda de um pixel para o vizinho | % da original | 100% | 22% [21%, 24%] |
| GLCM energia (uniformidade) | quanto os pares de tons vizinhos se repetem; sobe quando a imagem fica lisa | % da original | 100% | 792% [738%, 826%] |
| Veredito Wavelet | cortes com textura alterada (borrou, ruído, perdeu ou ganhou contraste, estourou) | % dos cortes | 0% | 100% [100%, 100%] |
| Mapa: textura por bloco (16 px) | área do pulmão em que o bloco tem textura alterada | % do pulmão | 0% | 100% [100%, 100%] |
| Mapa: correlação espacial | a textura está nos mesmos lugares da original? (1 = sim) | correlação | 1.00 | 0.69 [0.67, 0.71] |

| Contagem de cortes | gpbo11 |
|---|---|
| NEx: baixo | 64 |
| NEx: ok | 33 |
| NEx: inconclusivo | 2 |
| borrou | 99 |

## Ruído

| Técnica | O que mede | Unidade | Ideal | gpbo11 |
|---|---|---|---|---|
| NPS · quantidade | quanto a intensidade das flutuações locais se afastou da original | \|diferença\| em IQR | 0.00 | 18.64 [16.93, 19.84] |
| NPS · tamanho do grão | se as flutuações ficaram mais largas ou mais finas | \|diferença\| em IQR | 0.00 | 4.03 [3.45, 4.59] |
| NPS · grão fino | parcela do ruído concentrada em variações rápidas e pequenas | \|diferença\| em IQR | 0.00 | 4.15 [3.70, 4.88] |
| NPS · cortes aprovados | cortes em que o ruído do tecido mole ficou dentro de ±1 IQR | % dos cortes | 100% | 0% [0%, 0%] |

| Contagem de cortes | gpbo11 |
|---|---|
| NPS: reprovada | 99 |
