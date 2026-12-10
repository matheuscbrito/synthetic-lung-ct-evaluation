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

- O veredito de ruído do painel é a pior de **quatro leituras**: as três do NPS no tecido mole (régua dos vizinhos, limites 1 e 2 IQR) e as **manchas no ar** do `noise_evaluator` (ar fora do corpo liso na real; inalterado).
- O NPS antigo no pulmão (ROIs de 32 px) saiu do veredito. O estudo de viabilidade (`resultados/ruido_pulmao_viabilidade`) mostrou que o ruído no pulmão não se separa da textura.
- Sem tecido mole suficiente (menos de 3 blocos de 64 px), o NPS fica inconclusivo e o corte não aprova.
- No placar atual (`outputs/placar`): Dsr com 3 aprovados, 12 em revisão e 22 reprovados; gpbo-11-full com 6, 14 e 17 (11 das reprovações vêm das manchas no ar).

## Limitações

- Os defeitos são simulados sobre as reais; o ruído real do gerador pode ter formas que não testamos.
- A régua dos vizinhos vem de 35 pares de 3 pacientes, de um tomógrafo só.
- No veredito final (`final_status`), ruído em revisão ou reprovado manda para revisão, nunca rejeição direta (a mesma regra da textura).

Para refazer:

```bash
.venv/bin/python -W ignore -m frameworks.noise_signature.experimentos.validar_criterio_nps --output-dir resultados/ruido_criterio_nps
```
