# Validação do critério de ruído (NPS pela autocovariância no tecido mole)

**Data:** 10/12/2026 · **Dados:** 37 cortes válidos do `Dsr` (reais) e as sintéticas `Dsr`, `Dsr-baseline`, `Dsr-gpbo11` · **Código:** `frameworks/noise_signature/criterio_nps.py` e `experimentos/validar_criterio_nps.py`

## A pergunta

Antes de fixar o NPS como terceiro critério do framework: com os limites de sempre (até 1 IQR aprovada, 1–2 revisão, acima de 2 reprovada), o critério aprova o que deve aprovar e aponta o que deve apontar?

## Resposta curta

1. **A régua "IQR entre CTs reais" (a de brilho e textura) não serve para o ruído.** As CTs reais têm doses diferentes, então o IQR da quantidade de ruído entre elas é enorme: a quantidade só seria apontada se o ruído mudasse mais de 2,5×. Com ruído 1,4× maior, 0% dos cortes foram apontados pela quantidade.
2. **A régua "cortes vizinhos da mesma série" funciona.** Ela mede quanto o ruído muda dentro da mesma máquina e do mesmo exame. Com ela, o critério aponta todos os defeitos de ruído de tamanho moderado (ruído ±30%, grão mais grosso, imagem borrada) e não reprova nenhuma cópia perfeita. O ponto fraco são os padrões largos: só são apontados quando a energia larga dobra.
3. **Ficou a régua dos vizinhos**, com os mesmos limites de 1 e 2 IQR do resto do framework.

## Como foi testado

O critério mede o NPS da real e da sintética nos mesmos pixels de tecido mole (ACF mascarada, L = 44) e dá três leituras: **quantidade** (σ na faixa ≥ 0,125 ciclos/pixel), **grão** (frequência média na mesma faixa) e **padrões largos** (energia em 0,047–0,125 ÷ energia ≥ 0,125). A pior decide; uma leitura só pesa se o IC 95% (bootstrap dos blocos) exclui zero.

- **Devem aprovar:** uma nova realização do ruído no mesmo corte (cópia perfeita com outro ruído), o brilho deslocado e o corte vizinho real da mesma série.
- **Devem ser apontados:** defeitos aplicados nas reais, com tamanho crescente.

## Resultados (% dos 37 cortes; "apontado" = revisão + reprovada)

| condição | tamanho medido | régua reais: aprovada / reprovada | **régua vizinhos: aprovada / reprovada** |
|---|---|---|---|
| nova realização do ruído (cópia perfeita) | ruído 98% | 100 / 0 | **86 / 0** |
| brilho +0,05 | — | 100 / 0 | **100 / 0** |
| vizinho real da mesma série (n = 35) | ruído 96% | 86 / 3 | 63 / 20 |
| ruído × 1,15 | ruído 112% | 89 / 0 | **14 / 0** |
| ruído × 1,3 | ruído 123% | 0 / 0 | **0 / 78** |
| ruído × 1,5 | ruído 139% | 3 / 81 | **0 / 97** |
| ruído × 0,8 | ruído 84% | 100 / 0 | 92 / 0 |
| ruído × 0,6 | ruído 68% | 49 / 0 | **0 / 27** |
| grão grosso leve (mesma quantidade) | f_avg 89% | 0 / 41 | **0 / 100** |
| grão grosso forte | f_avg 76% | 0 / 100 | **0 / 100** |
| imagem borrada 0,5 px | f_avg 92% | 0 / 3 | **0 / 100** |
| padrões largos +30% do ruído | energia larga 133% | 95 / 0 | 95 / 3 |
| padrões largos +60% do ruído | energia larga 209% | 73 / 0 | 41 / 3 |
| **Dsr** | ruído 88%, f_avg 93%, larga 232% | 24 / 16 | **8 / 59** |
| **Dsr-baseline** | ruído 78%, f_avg 102%, larga 125% | 54 / 16 | **22 / 38** |
| **Dsr-gpbo11** | ruído 99%, f_avg 103%, larga 102% | 70 / 16 | **30 / 24** |

Escalas calibradas nas 37 reais (`calibracao.json`): quantidade 0,92 (reais) contra 0,29 (vizinhos), em log σ; grão 0,0136 contra 0,0087 ciclos/pixel; padrões largos 0,89 contra 0,67, em log.

## O que isso quer dizer

- **Quantidade:** com a régua dos vizinhos, a leitura de quantidade sozinha aponta mudanças de ~30–40% (ruído 68%: 92% dos cortes; 139%: 95%); abaixo disso ela não pega (123%: 0%). O critério inteiro aponta ruído 123% em todos os cortes porque o ruído branco somado também afina o grão, e o grão pega. Com a régua das reais, a quantidade sozinha não apontaria nada abaixo de ~2,5×.
- **Grão:** é a leitura mais sensível. Qualquer grão mais grosso (ou imagem borrada) é apontado em 100% dos cortes.
- **Padrões largos:** pouco sensível. Precisa dobrar a energia larga para ser apontado na maioria dos cortes. Nessa faixa a medida numa imagem só é quase toda anatomia, então a régua fica larga. Ela entra, mas raramente decide sozinha.
- **Cópia perfeita:** 86% aprovada, 14% revisão, 0% reprovada. O custo da régua mais sensível é mandar para revisão 1 em cada 7 cópias perfeitas; nenhuma é reprovada.
- **Vizinhos reais:** só 63% aprovados. Não é falso alarme puro: esses vizinhos são fases cardíacas diferentes da mesma série (Gated 0% × 90%), e TC com gating modula a dose por fase. Parte da diferença é ruído de verdade. Por isso o controle de referência para "deve aprovar" é a cópia perfeita, não o vizinho.
- **Alternativa mais branda:** multiplicar a régua dos vizinhos por 1,25 leva a cópia perfeita a 95% aprovada, mas deixa de apontar ruído × 0,8 e × 1,15. A tabela completa está em `resumo_condicoes.csv`; a varredura de k pode ser refeita a partir de `por_corte.csv`.

## O que entrou no framework

- O veredito de ruído do painel é a pior das **três leituras do NPS** no tecido mole (régua dos vizinhos, limites 1 e 2 IQR). Só conta o que se mede na região homogênea onde a autocovariância é calculada. As manchas no ar do `noise_evaluator` são medidas como diagnóstico, mas não entram no veredito.
- O NPS antigo no pulmão (ROIs de 32 px) saiu do veredito. O estudo de viabilidade (`resultados/ruido_pulmao_viabilidade`) mostrou que o ruído no pulmão não se separa da textura.
- Sem tecido mole suficiente (menos de 3 blocos de 64 px), o NPS fica inconclusivo e o corte não aprova.
- No placar atual (`outputs/placar`), veredito de ruído: Dsr com 3 aprovados, 12 em revisão e 22 reprovados; gpbo-11-full com 11, 17 e 9. No veredito final, o gpbo-11-full fica com 9 aprovados (antes do ruído eram 30).

## Limitações

- Os defeitos são simulados sobre as reais; o ruído real do gerador pode ter formas que não testamos.
- A régua dos vizinhos vem de 35 pares de 3 pacientes, de um tomógrafo só.
- No veredito final (`final_status`), ruído em revisão ou reprovado manda para revisão, nunca rejeição direta (a mesma regra da textura).

Para refazer:

```bash
.venv/bin/python -W ignore -m frameworks.noise_signature.experimentos.validar_criterio_nps --output-dir resultados/ruido_criterio_nps
```

## Atualização (10/12/2026): vizinhos, grão fino e região

### Quem são os "vizinhos" da régua

Neste conjunto **não existe o corte de cima e o de baixo**. Os 37 cortes são uma amostra espalhada de 3 pacientes. O "vizinho" de um corte é o corte mais próximo do mesmo paciente e da mesma série (S300 etc.):

- fica, em mediana, a **6 cortes de distância** (de 0 a 21);
- em **33 dos 35 pares** é de outra fase respiratória (a TC é 4D: cada fase é uma reconstrução separada, com o próprio ruído).

O ruído desses vizinhos difere **16%** em mediana (10% a 90% dos pares: de 0,65× a 1,28×). A medida sozinha oscila só 2% (P90 5%): é o que se vê ao trocar o ruído do mesmo corte. Então a diferença entre vizinhos é real: outra fase, outra altura do corpo (a espessura do paciente muda o ruído na TC) e outra região de tecido mole. Dois cortes realmente colados, na mesma fase, teriam ruído quase igual, mas eles não existem nesta amostra.

Consequência: a régua dos vizinhos quer dizer "quanto o ruído varia **dentro do mesmo exame**", não "quanto varia de um corte para o colado". É mais justa que a régua entre exames (que mistura doses), mas mais larga que a oscilação da medida.

### Grão fino como quarta leitura

Entrou a leitura de grão fino da `main` (parcela da energia acima de 0,30 ciclos/pixel), ao lado das outras três. Mesma régua dos vizinhos e mesmo IC.

| teste | 3 leituras | **4 leituras (com grão fino)** |
|---|---|---|
| cópia perfeita com outro ruído: aprovada / reprovada | 86% / 0% | **62% / 3%** |
| vizinho real: aprovada | 63% | 60% |
| ruído 12% maior: aprovada | 14% | **0%** |
| ruído 16% menor: aprovada | 92% | 89% |
| demais defeitos | 0% aprovada | 0% aprovada |
| Dsr / baseline / gpbo11: aprovada | 8 / 22 / 30% | 5 / 11 / 22% |

- O grão fino pega o ruído 12% maior, que as outras deixavam passar.
- Em troca, aponta 35% das cópias perfeitas (cai de 86% para 62% aprovadas). Parte disso pode ser do próprio controle: a cópia perfeita é montada trocando o resíduo de um filtro de lugar, e na faixa mais fina essa troca não é perfeita (o grão fino da cópia sai 9% acima da original, em mediana).
- No placar atual, o veredito de ruído fica: Dsr com 2 aprovados, 9 em revisão e 26 reprovados; gpbo-11-full com 8, 15 e 14. No veredito final, o gpbo-11-full fica com 7 aprovados.

### Região: só a da original (main) × a das duas imagens

| teste | duas imagens: aprovada / reprovada | só a original: aprovada / reprovada | cortes com veredito diferente |
|---|---|---|---|
| cópia perfeita | 62 / 3 | 65 / 0 | 3 de 37 |
| defeitos de ruído, grão e borrado | iguais | iguais | 0 a 1 de 37 |
| padrões largos +60% | 41 / 3 | 32 / 8 | 5 de 37 |
| Dsr | 5 / 70 | 3 / 76 | 5 de 37 |
| Dsr-baseline | 11 / 41 | 8 / 43 | 6 de 37 |
| Dsr-gpbo11 | 22 / 38 | 16 / 32 | 6 de 37 |
| vizinho real (outra anatomia) | 60 / 20 | 14 / 71 | 22 de 35 |

- **Com a mesma anatomia, as duas formas dão praticamente o mesmo resultado** (a quantidade medida muda menos de 1 ponto percentual). A região é definida pelo tom da imagem suavizada, não pelo ruído, então a escolha feita só na original quase não favorece a original.
- **Quando a anatomia muda**, usar só a região da original quebra: ela aplica o tecido mole de um corte em outro (no vizinho, a quantidade "muda" 100%). Por isso a `main` recusa pares sem a mesma anatomia. A região das duas imagens continua medindo.
- Ficou a região das duas imagens (`REGION = "duas"`), por ser a única que também serve quando a anatomia muda. Para refazer: `--region original`.
