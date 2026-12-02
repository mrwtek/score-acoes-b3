# Projeto: análise e score de ações da B3

## O que é

App local em Python que coleta cotações e indicadores fundamentalistas de uma
whitelist de ações brasileiras, guarda em SQLite, calcula scores de qualidade e
de preço, e (em breve) mostra num dashboard.

O sistema **não executa ordens e não decide nada**. Ele automatiza coleta,
cálculo e visualização. Toda decisão de compra e venda é minha.

Especificação completa: `PRD_analise_acoes.txt` (v1.2)
Metodologia do score: **seção 7A do PRD** — leia antes de mexer em scoring
Onde parei / próxima tarefa: `ESTADO.md`
Por que as coisas são como são: `DECISOES.md`
O que cada comando faz e como rodar: `COMANDOS.md`
Como ligar o Power BI nos dados: `POWERBI.md`

## Quem sou eu

Não sou desenvolvedor profissional — sei Python e estatística, mas trabalho
melhor com explicação em português simples. Prefira solução simples e legível a
solução elegante. Quando houver escolha técnica não óbvia, me explique o
trade-off antes de decidir por mim.

## Estrutura de arquivos

    src/
      paths.py                caminhos absolutos (banco, .env, backups) +
                              fazer_backup() com throttle diário
      config.py               tokens via .env; falha imediata se faltar token
      whitelist.py            universo = WHITELIST_BASE ∪ tickers em carteira
      coletor.py              chamadas às duas APIs
      coletor_yahoo.py        terceira fonte: série histórica diária do Yahoo.
                              Devolve ponto no MESMO formato da brapi, para
                              reusar salvar_cotacoes_historicas(). Pede a
                              janela por period1/period2 e recusa série
                              agregada — ver a armadilha do range=max
      banco.py                SQLite: criar_tabelas, salvar/registrar
      main.py                 loop de coleta em thread + CLI
      gerenciar_posicoes.py   CLI de carteira (buy/sell/show)
      faixas.py               âncoras absolutas por indicador + interpolação,
                              mais o deflator que põe o CAGR em termos reais.
                              Não depende do universo (P1-11)
      scoring.py              as fórmulas do score. NÃO lê o banco: recebe
                              DataFrames e devolve DataFrames
      validacao.py            recusa indicador impossível (vira ausente, nunca
                              nota); avisa incoerência sem remover
      setores.py              setor por ticker e quais indicadores não se
                              aplicam a cada setor. Só responde, não pontua
      empresas.py             ticker → CD_CVM. Mapa explícito, porque o
                              cadastro da CVM não tem código de negociação
      cvm.py                  demonstrações históricas da CVM (ITR/DFP).
                              Cuida de acumulado vs trimestre, VERSAO,
                              ESCALA_MOEDA e do 4T derivado do anual
      indicadores_historicos.py
                              ROE, margens e dívida/PL em 12 meses móveis,
                              calculados sobre o que o cvm.py gravou. Só lê
      teses.py                diário de teses: registra o que você achou, com
                              prazo e critério, e confere contra IBOV e CDI
      analise.py              carregadores do banco + `ranking_atual()` +
                              impressão do ranking. Sabe de SQLite, não de
                              fórmula
      indices.py              benchmarks: IBOV (Yahoo, brapi como plano B),
                              Selic/CDI e o dólar PTAX (BCB, em blocos de 9
                              anos), mais
                              as contas de rendimento; `python indices.py`
                              imprime a comparação ação × IBOV × CDI.
                              `selic_anual_vigente()` é a régua do P1-14
      exportar_bi.py          camada de BI: lê o banco e grava CSVs em
                              `exports/bi/` para o Power BI. Só lê. `f_score`
                              é append — é ele que dá série ao score, que não
                              existe no banco. `f_referencia` também é append:
                              uma linha por dia com a régua macro daquele
                              snapshot (Selic do prêmio, inflação do deflator)
      backfill_historico.py   backfill de preços diários da brapi. Hoje é
                              PLANO B: o plano só alcança 3 meses, e quem
                              estende a série é o backfill_yahoo.py
      backfill_yahoo.py       backfill da série longa (Yahoo). REGRAVA as
                              linhas do ticker: fonte única por ticker, senão
                              o ajustado fica com duas bases
      backfill_indices.py     idem, para IBOV, Selic, CDI e o dólar. O dólar
                              tem piso proprio (INICIO_USD), nao a janela
                              global — ver DECISOES.md de 02/12
      backfill_cvm.py         carrega as demonstrações da CVM; roda a cada
                              temporada de balanço (4x por ano)
      backfill_transacoes.py  script de uso único, já executado
      migrar_datas_iso.py     script de uso único, já executado
      sonda_bolsai.py         sonda manual da API BolsAI; toca a rede e gasta
                              cota. Nao e teste
      sonda_brapi.py          idem, para a brapi
    data/
      acoes.db                banco SQLite
      backups/                cópias automáticas com timestamp
    notebooks/
      analise.ipynb           pesquisa livre (PCA, ADF, ACF/PACF, ARIMA)
    exports/bi/               CSVs que o `exportar_bi.py` gera; fora do git
    Power BI/
      .PBIP/                  o painel em formato de pasta, em texto — é o
                              que se abre e se edita (`Painel Analise B3.pbip`)
      .PBIX/                  o mesmo painel em arquivo único binário
    .env                      NA RAIZ, não em subpasta (já causou bug)

A criar conforme o backlog: `carteira.py`, `sinais.py`,
`snapshots.py`, `app.py` (Streamlit).

## Fontes de dados

**brapi** — cotações
`GET https://brapi.dev/api/quote/{ticker}` com `?token=BRAPI_TOKEN`
Resposta usada: `results[0]` → `regularMarketPrice`, `regularMarketVolume`,
`marketCap`, `priceEarnings`, `earningsPerShare`.

**brapi** — histórico e Ibovespa
Mesma URL com `?range=3mo&interval=1d` → `results[0].historicalDataPrice`,
lista de `{date, open, high, low, close, volume, adjustedClose}`. `date` é
epoch em **segundos, na meia-noite de São Paulo** — converter com fuso
explícito, nunca com o fuso da máquina. O Ibovespa é o símbolo `^BVSP` — o mesmo código no Yahoo, que é de onde ele
vem desde 12/11/2026 (`indices.buscar_ibov_longo()`). A brapi ficou como
plano B de 3 meses, e o backfill avisa na tela quando cai nela.
Plano free: só os ranges `1d, 5d, 1mo, 3mo`, e 20 requisições por minuto.

**Yahoo Finance** — série histórica longa (fonte do histórico desde 12/11/2026)
`GET https://query1.finance.yahoo.com/v8/finance/chart/{ticker}.SA`
com `period1`/`period2` (epoch, segundos) e `interval=1d`. **Aberta, não pede
token**, mas exige `User-Agent` de navegador. Resposta usada:
`chart.result[0].timestamp` + `indicators.quote[0]` (open/high/low/close/volume)
+ `indicators.adjclose[0].adjclose`.

**NUNCA use `range=max` aqui.** O Yahoo responde HTTP 200, mantém
`interval: "1d"` e devolve dados MENSAIS — um ponto por mês, todos em dia 1.
Em 12/11/2026 isso meteu 3.565 linhas mensais na tabela de pregões diários sem
nenhum erro. `coletor_yahoo` pede por data e recusa série cujo espaçamento
mediano passe de 5 dias.

O ticker leva sufixo `.SA` na chamada e é gravado **sem** ele no banco.
O ajustado do Yahoo tem base diferente do da brapi (medido: 1,07% no MXRF11),
então **cada ticker tem uma fonte só** — emendar as duas inventa um retorno
no ponto da emenda.

**Banco Central (SGS)** — Selic, CDI e dólar
`GET https://api.bcb.gov.br/dados/serie/bcdata.sgs.{serie}/dados?formato=json`
com `dataInicial`/`dataFinal` em `DD/MM/AAAA`. Série 11 = Selic diária,
12 = CDI diária, **1 = dólar (PTAX de venda)**. **Aberta, não pede token.**

O dólar é **nível**, não taxa: entra na tabela com `tipo='preco'`, igual ao
Ibovespa, e o rendimento sai da variação percentual. Nunca produtório.

**A série 1 troca de moeda no meio sem nenhuma marca na resposta.** Medido em
02/12/2026: `30/06/1994` vale **2750,0000** (cruzeiros reais por dólar) e
`01/07/1994` vale **1,0000** (reais). Emendar e calcular variação dá −99,96%
num dia — a mesma assinatura do desdobramento da ISAE4, e igualmente
silenciosa. Por isso `indices.INICIO_USD` é um piso, não uma preferência.

A PTAX é uma **fotografia de ~13h**, não o fechamento. Conferido contra o
`BRL=X` do Yahoo (último negócio) em 02/12/2026: 27/11 deu 5,5430 na PTAX e
5,6503 no Yahoo, **1,94%** de diferença em dia volátil. As duas estão certas e
medem coisas diferentes — não emende uma na outra, pelo mesmo motivo de cada
ticker ter uma fonte só de ajustado. Resposta devolve `data` no
formato brasileiro e `valor` como **string** — normalizar os dois na entrada.
**Recusa janela de mais de 10 anos em série diária** (HTTP 406, dizendo isso
na resposta). `indices.fatiar_janelas()` quebra em blocos de 9 anos; se um
bloco falhar, nada é gravado — taxa diária com buraco não dá erro, dá
rendimento menor para sempre.

**CVM (dados abertos)** — demonstrações históricas, desde 2011
`GET https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_{ano}.zip`
e o mesmo caminho com `DFP` para o anual. **Aberto, sem token e sem cota.**
ZIP com vários CSV em `;` e latin-1; usamos `DRE_con`, `BPA_con` e `BPP_con`
(consolidado, não individual).

Sete armadilhas, todas silenciosas — ver `cvm.py` e o DECISOES.md de 12/11:
- a DRE do ITR traz **acumulado e trimestre isolado na mesma data**
  (293,2 bi contra 169,5 bi na PETR4 em 2026-06-30);
- **o balanço não tem `DT_INI_EXERC`**: é saldo, não fluxo;
- `VERSAO` existe porque a companhia republica — vale a maior;
- `ESCALA_MOEDA` é MIL para quase todos e UNIDADE para nove companhias;
- **o patrimônio líquido muda de código conforme o plano**: 2.03 em empresa
  comum, 2.07 em instituição financeira — onde 2.03 é "Provisões". No BBAS3
  isso é a diferença entre R$ 191 bi e R$ 40 bi, e entre ROE de 6,6% e 38%;
- **o lucro líquido também**: 3.11 na PETR4 e no BBAS3, 3.09 no ITUB4 (que
  não tem 3.11), sendo que no BBAS3 a 3.09 é "antes das participações";
- **o ZIP de um ano não é definitivo, nem depois do ano fechar.** A CVM
  republica o conjunto inteiro. Medido em 02/12/2026: oito dos 32 arquivos em
  cache tinham mudado no servidor, todos de 2022 a 2025 — o ITR de 2025 estava
  59 KB maior. Por isso `baixar_ano()` confere por `HEAD` (ETag, e o tamanho
  quando não há ETag gravado) antes de reusar o cache, guardando o que viu em
  `data/cvm_cache/_cache_cvm.json`. **Cache velho não dá erro**: dá backfill
  com "0 novos" e um trimestre faltando — foi assim que o 3T/2026 de BBAS3,
  FIQE3, ITSA4 e PETR4 ficou três semanas de fora sem ninguém notar.

As duas do patrimônio e do lucro são achadas pela DESCRIÇÃO da conta, não pelo
código. Se precisar mexer nisso, confira o resultado contra o ROE da BolsAI
antes de aceitar: foi essa conferência que pegou as duas.

O join com o resto do projeto é por `CD_CVM`, mapeado em `empresas.py`.
FII não publica ITR/DFP — publica informe mensal, que ainda não é lido.

**BolsAI** — fundamentos
`GET https://api.usebolsai.com/api/v1/fundamentals/{ticker}` com header
`X-API-Key: BOLSAI_TOKEN`
Resposta usada: `pl`, `pvp`, `roe`, `roa`, `roic`, `net_margin`, `gross_margin`,
`ebitda_margin`, `debt_equity`, `cagr_revenue_5y`, `cagr_earnings_5y`.

O **join entre as duas fontes é sempre por `ticker`**, em maiúsculo, sem sufixo
`.SA` e sem espaços. Normalizar na escrita, nunca só na leitura.

**Limite de plano, não bug:** a cobertura de tickers da brapi depende do plano
contratado, e a BolsAI tem cota diária no free. Se um ticker falhar com "token
não fornecido" enquanto outros funcionam na mesma execução, suspeite do plano
antes do código.

## Esquema do banco (data/acoes.db)

    cotacoes(id, ticker, data, hora_coleta, data_hora_iso, preco, volume,
             market_cap, preco_lucro, lucro_por_acao)

    fundamentos(id, ticker, data, hora_coleta, data_hora_iso, pl, pvp, roe,
                roa, roic, margem_liquida, margem_bruta, margem_ebitda,
                divida_patrimonio, cagr_receita_5a, cagr_lucro_5a,
                UNIQUE(ticker, data))
        um registro por ticker por dia; dedupe via ja_tem_fundamento_hoje()

    posicoes(ticker, quantidade, preco_medio, data_atualizacao)
        estado atual da carteira; preço médio ponderado em registrar_compra()

    transacoes(id, ticker, tipo, quantidade, preco, data_operacao,
               data_operacao_iso, taxas, observacao)
        histórico append-only; `taxas` = só corretagem/emolumentos (IR fora,
        ver DECISOES.md)

    cotacoes_historicas(id, ticker, data, abertura, maxima, minima,
                        fechamento, fechamento_ajustado, volume, coletado_em,
                        fonte, UNIQUE(ticker, data))
        um ponto por pregão, vindo do histórico da brapi. Tabela nova, então
        `data` é só ISO (`YYYY-MM-DD`) — não herda a convivência de dois
        formatos. **Para retorno e série temporal, use esta tabela, não
        `cotacoes`**: `cotacoes` é a série de coleta, com várias linhas por dia
        e só o preço do momento. E use `fechamento_ajustado`, não `fechamento`,
        sempre que comparar rendimento — o ajustado considera proventos e o
        Ibovespa é índice de retorno total. Medido em 23/10/2026: PETR4 rendeu
        +46,34% pelo ajustado contra +42,39% pelo cru no mesmo período.
        **O pregão do dia corrente nunca é gravado aqui** — a barra ainda está
        se formando e o `INSERT OR IGNORE` congelaria o valor errado.
        `fonte` diz de onde a linha veio ('yahoo' hoje em toda a tabela,
        'brapi' no que for completado por lá). Não é enfeite: serve para
        garantir fonte única por ticker, porque o ajustado de fontes
        diferentes tem base diferente. `salvar_cotacoes_historicas()` aceita
        `sobrescrever=True` para refazer a série de um ticker; o padrão
        continua sendo INSERT OR IGNORE.

    fundamentos_trimestrais(id, ticker, cd_cvm, data_fim, periodo_meses,
                            tipo, receita, resultado_bruto, ebit,
                            lucro_liquido, ativo_total, patrimonio_liquido,
                            divida_curto_prazo, divida_longo_prazo,
                            coletado_em, UNIQUE(ticker, data_fim))
        a SÉRIE de fundamento, uma linha por trimestre fechado, em reais.
        Não substitui `fundamentos`: lá mora o indicador pronto da BolsAI,
        que descreve sempre o último balanço. Aqui ficam os números brutos,
        porque indicador depende de convenção e balanço não.
        `periodo_meses` é sempre 3 — a CVM publica acumulado junto, e ele
        não entra. `tipo` distingue 'ITR' de 'DFP-4T', que é o quarto
        trimestre derivado (ano cheio menos os nove meses do 3T).
        Gravação é UPSERT, não INSERT OR IGNORE: aqui o passado MUDA, porque
        a companhia republica demonstração.

    teses(id, ticker, data_abertura, preco_abertura, premissa, criterio,
          horizonte_dias, score_abertura, status, data_encerramento,
          veredito, criado_em)
        diário de teses. `preco_abertura` e `score_abertura` ficam congelados
        de propósito — a metodologia do score ainda muda, e a nota de hoje
        precisa continuar sendo a de hoje na hora de conferir.
        **Prazo e critério são obrigatórios na abertura**: tese sem prazo não
        pode falhar, e só o que pode falhar ensina. Append-only na prática:
        encerrar escreve o veredito, nunca apaga.

    indices(id, codigo, data, valor, tipo, coletado_em, UNIQUE(codigo, data))
        benchmarks e câmbio. `codigo` ∈ {IBOV, SELIC, CDI, USD}; `data` em ISO.
        `tipo` decide como se lê o `valor`:
          'preco'       → nível (IBOV, USD); rendimento = variação %
          'taxa_diaria' → % ao dia (Selic, CDI); rendimento = produtório de
                          (1 + valor/100). **Somar taxa diária dá errado** —
                          em 252 pregões a 0,0505% a.d., somar dá 12,73% e
                          compor dá 13,57%.
        A taxa fica gravada crua, como o BCB manda; a acumulação é na leitura.
        O BCB publica Selic e CDI com alguns dias de atraso, então essa série
        costuma terminar antes da do Ibovespa — use `janela_comparavel()`.
        **Nem todo código aqui é benchmark.** `indices.CODIGOS_BENCHMARK` é a
        lista do que mede rendimento de ação (IBOV, SELIC, CDI); o USD está
        de fora porque é câmbio. Isso não é filosofia, é aritmética: o início
        de `janela_comparavel()` sai de um `max(MIN de cada série)`, então uma
        série curta encurta a janela de todo mundo. O dólar entrou em
        02/12/2026 com 5 anos contra os 26 das outras — sem o filtro, a
        comparação do projeto cairia de 2000-01-03 para 2021-12-01 sem erro
        nenhum. **Índice novo que não seja benchmark não entra nessa tupla.**

**Duas representações de data convivem de propósito.** As colunas `data` /
`hora_coleta` / `data_operacao` seguem no formato brasileiro (`%d/%m/%Y`) e
continuam sendo gravadas — `ja_tem_fundamento_hoje()` depende delas. As colunas
`*_iso` (`YYYY-MM-DD HH:MM:SS`) são as que ordenam e filtram corretamente em
SQL. Use as ISO para qualquer consulta nova.

## Metodologia do score — leia a seção 7A do PRD antes de mexer

Resumo. Quatro categorias usam **faixas absolutas** (a nota depende só do valor
do indicador, nunca de quem está na whitelist); só valuation é relativo ao
universo. Isso é o que torna os snapshots comparáveis ao longo do tempo.

    rentabilidade   ROIC 40% | ROE 35% | ROA 25%          absoluto
    margens         líquida 60% | EBITDA 40%              absoluto
    crescimento     CAGR receita 60% | CAGR lucro 40%     absoluto, REAL
    seguranca       dívida/patrimônio 100%                absoluto
    valuation       E/P 50% | B/P 50%                     relativo (z-score)

Implementado no P1-11. As faixas da 7A são **âncoras interpoladas**, não
degraus: as notas nas âncoras são as do PRD, mas entre elas a nota varia em
linha reta. Sem isso, ROE 14,9 valeria 55 e ROE 15,0 valeria 80.
Peso das cinco categorias: 20% cada — número meu, não do PRD, ver DECISOES.md.

- Valuation usa **earnings yield (1/pl)** e **book-to-market (1/pvp)**, ambos
  "maior é melhor" — nunca P/L e P/VP diretos, que pontuam prejuízo como
  "barato".
- **A escala relativa é winsorização + z-score + CDF** (`nota_relativa()`,
  P1-2), não mais min-max. A nota se lê como percentil: 96 quer dizer "mais
  barato que ~96% do universo". Ninguém tira 0,0 nem 100,0 exatos — com
  min-max o pior e o melhor tiravam isso por construção, o que é artefato de
  escala e não informação. A CDF entra como função de achatamento monótona e
  limitada; **não** afirma que o indicador é normalmente distribuído.
- `score_geral` **não existe mais** (removido no P1-13). Ficam duas colunas
  independentes: `score_fundamentalista` e `score_reversao`, lidas lado a lado
  e nunca somadas.
- `score_reversao` (antigo `score_preco`, renomeado no P1-3) mede **queda de
  preço, não barateamento**. É uma aposta contrária deliberada. Nunca descreva
  como valuation. Lê `cotacoes_historicas` pelo **fechamento ajustado**, em
  janela de 252 pregões, com mínimo de 60 observações — abaixo disso devolve
  50 com flag `dados_insuficientes`. A flag `janela_completa` separa "passou
  do mínimo" de "tem um ano de série".
- Financeiras não pontuam dívida/PL, ROA nem margens (`setores.py`). O
  indicador inaplicável é tratado como ausente — sai do cálculo e o peso é
  redistribuído — e não com nota neutra como diz a 7A.6. Divergência
  deliberada, justificada no DECISOES.md de 26/10.
- **Dado ausente não vira nota.** `normalizar()` não imputa mais mediana, e o
  ranking expõe cobertura (`indicadores_usados` de `indicadores_aplicaveis`).
  Categoria sem indicador sai como ausente, nunca como 0 — 0 diz "ruim"
  quando a verdade é "não dá para saber".
- Antes de pontuar, os indicadores passam por `validacao.py`: o que é
  impossível (margem acima de 100%, CAGR abaixo de −100%) vira ausente. Faixa
  absoluta transforma número absurdo em nota confiante, então o filtro vem
  antes.
- Escala sempre 0–100. Faixas ancoradas ao custo de capital brasileiro
  (`SELIC_REFERENCIA` e `INFLACAO_REFERENCIA` em `faixas.py`; a tabela
  `config_scoring` do PRD ainda não existe), não copiadas de tabela americana.
- **Crescimento é medido em termos reais.** Os dois CAGR chegam nominais da
  BolsAI e `faixas.nota()` deflaciona antes de pontuar, por
  `(1+nominal)/(1+inflação) − 1` — composição, não subtração. As âncoras de
  crescimento estão em termos **reais**: 15% ali quer dizer 15% acima da
  inflação, o que com `INFLACAO_REFERENCIA = 5,30%` equivale a 21,09% no
  extrato. Sem isso a régua premiava repasse de preço: empresa crescendo
  exatamente a inflação tirava 56,5, que a 7A.2 chama de encolhimento.
  O deflator é **fixo de propósito** — dinâmico faria a nota se mexer todo
  mês sem a empresa ter mudado, e a precisão não compensa (variar de 4,50% a
  7,05% move o score em no máximo 4,3 pontos). Só os CAGR são deflacionados;
  ROE, margens e dívida/PL são razões do mesmo período e a inflação se cancela.

- **`premio_negativo` é flag, não nota** (P1-14). Compara o earnings yield
  contra a Selic: abaixo dela, a ação paga menos que título público com risco
  muito maior. Não entra em peso, categoria, ordenação nem cobertura — o
  z-score do valuation só sabe dizer quem é o menos caro *do grupo*, e esta
  flag é a pergunta absoluta que falta. **A régua é a Selic viva** do banco
  (série 11 do SGS, anualizada em 252 pregões, `indices.selic_anual_vigente()`),
  com fallback para `faixas.SELIC_REFERENCIA`. Cada exportação grava a régua
  do dia em `exports/bi/f_referencia.csv` — sem isso, uma flag que vira no
  tempo não deixa separar "a ação ficou cara" de "a Selic subiu".
  **Cuidado com a unidade:** `earnings_yield` é fração (0,1961) e a Selic vem
  em ponto percentual (13,65).

O bloco de score está fechado. Confira no `ESTADO.md` antes de assumir
qualquer coisa.

## Regras de trabalho

- Código, nomes de função e variáveis em **português**, como o resto do projeto.
- **Não refatorar arquivo que não faz parte da tarefa atual.** Se achar que algo
  fora do escopo precisa mudar, me avise em vez de mudar.
- **Antes de escrever código, apresentar um plano curto** (até 10 linhas): o que
  vai mudar, em quais arquivos, o que pode quebrar.
- Não inventar nomes de função ou coluna: leia o arquivo antes de referenciá-lo.
  Se precisar de algo que não existe, diga.
- **Toda alteração de schema exige backup do .db antes.** `fazer_backup()` tem
  throttle diário — se já rodei algo hoje, o backup do dia já foi "gasto";
  nesse caso peça backup manual.
- Mudanças em lógica de cálculo vêm com teste (`pytest`), no padrão do P0-4:
  dados sintéticos, casos de borda explícitos, tabela de conferência manual
  impressa no final.
- O notebook `analise.ipynb` **lê** do banco e nunca escreve.
- Bibliotecas em uso: requests, python-dotenv, pandas, numpy, scikit-learn,
  statsmodels, matplotlib, seaborn, pytest. Avisar antes de introduzir outra.
- Uma tarefa do backlog por vez. Terminou, commit.

## Armadilhas conhecidas (abertas)

Não são bugs a corrigir de passagem — são itens do backlog. Cite se
atrapalharem a tarefa atual, mas não conserte fora de hora.

- **Feriado nacional em dia útil ainda dispara coleta** (~9 dias por ano). A
  janela do P0-5 olha só dia da semana e hora, então o preço repetido do
  último fechamento entra na série. Fechar isso pede calendário da B3.
  (Antes aqui estava "coleta roda 24h", que o P0-5 já tinha resolvido.)
- **A winsorização p5/p95 quase não morde com 10 tickers.** Não é defeito da
  implementação, é aritmética de percentil: com n pequeno, p95 cai *entre* o
  extremo e o vizinho dele, não dentro do grupo. Medido: um outlier de 900
  numa série de 10 é puxado só até 503; com 30 tickers, até 37,6. Hoje quem
  protege o valuation de outlier é `LIMITE_YIELD` / `LIMITE_BOOK_TO_MARKET`,
  que cortam antes. A winsorização é a segunda linha e só passa a valer de
  verdade com a whitelist maior (P1-8). Coberto pelo `teste_35`.
- ~~`score_reversao` com janela parcial~~ **FECHADA em 12/11/2026.** A troca
  da fonte do histórico para o Yahoo levou todos os tickers a `252/252`.
  Fica o registro do que a janela curta fazia, porque é o tipo de erro que
  volta: em 28/10/2026, acrescentar **um único pregão** movia a WEGE3 de 81,7
  para 65,1 — 16,6 pontos num dia em que a ação subiu 3,7%. Com janela curta o
  denominador (máxima − mínima) é estreito e cada dia novo pesa demais.
- **ISAE4 antes de 09/05/2006 é inutilizável**: desdobramento de ~1.000x que
  o Yahoo não ajustou para trás (o papel se chamava TRPL4). O ajustado cai
  99,98% num dia. A linha continua no banco de propósito — apagar dado por
  parecer implausível já custou treze pregões bons neste projeto, ver
  `data_limite_para_historico()` — e `coletor_yahoo.saltos_suspeitos()` avisa
  a cada backfill. Para série longa desse papel, comece depois dessa data.
  Único caso em 62 mil pregões; o IBOV está limpo.
- **IFIX não existe com histórico em nenhuma fonte atual**, então os 3 FIIs da
  carteira continuam comparados contra o Ibovespa, que é comparação torta.
- **P/L e ROE perdem o sentido enquanto houver prejuízo trimestral na janela
  de 12 meses.** Não é erro de coleta nem de cálculo: é o indicador fazendo o
  que promete, com um denominador perto de zero. Medido na VALE3 em
  02/12/2026 — o prejuízo de R$ 23,22 bi do 4T/2025 ainda está na janela, e o
  P/L saltou de **26,97 em 28/10 para 121,83 em 30/10**, quando a BolsAI
  incorporou o 3T; no mesmo passo o ROE caiu de 5,27% para 1,12% e a margem
  líquida de 3,99% para 0,26%. Os três trimestres de 2026 já somam R$ 23,78
  bi: quando o 4T/2025 sair da janela, na publicação do 4T/2026, o P/L volta
  para a casa de 10 sozinho. **A ação não ficou cara e a empresa não mudou** —
  a janela é que ainda carrega o trimestre ruim. Como valuation é a única
  categoria relativa ao universo, um P/L assim empurra o papel para o fim da
  fila sem dizer nada sobre preço. Vale para qualquer papel com resultado
  concentrado; é a mesma razão de `indicadores_historicos.py` usar 12 meses
  móveis, já que a PETR4 concentra impairment no 4T.
  Ao conferir isto, atenção a uma diferença que ficou em aberto: somando o
  lucro dos trimestres de `fundamentos_trimestrais` dá R$ 0,56 bi em 12 meses
  (P/L implícito ~413), enquanto brapi (112,0) e BolsAI (115,8) concordam num
  valor que implica ~R$ 2,05 bi. Quase certamente é lucro **consolidado**
  (o que o `cvm.py` grava) contra lucro **atribuível à controladora** (o que
  as fontes de mercado usam), mas isso não foi confirmado.
- Whitelist pequena para normalização relativa e PCA terem significado
  estatístico (P1-8).
- `pausado` e `encerrar` são globais compartilhadas entre threads sem
  sincronização (P2-4).

Fechadas: o **P2-1** (chamadas sem timeout, retry ou checagem de status) foi
resolvido em 28/10/2026 — `coletor._buscar()` e `main.rodar_ciclo_protegido()`.
Nada no coletor imprime sem passar por `esconder_tokens()`: a brapi recebe o
token na query string e ele já vazou num traceback uma vez.