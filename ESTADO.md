# Estado do projeto

Atualizado em: 02/12/2026
Referência de prioridade: seção 10 do PRD v1.2

Atualize este arquivo ao fim de cada tarefa e commite junto. Ele é o que te
orienta quando você voltar ao projeto depois de um tempo parado.

---

## Concluído

### Base (antes do backlog)
- [x] `config.py` — tokens das duas APIs carregados via `.env`
- [x] `coletor.py` — brapi (cotações) e BolsAI (fundamentos) funcionando
- [x] `banco.py` — SQLite com `cotacoes`, `fundamentos`, `posicoes`
- [x] Dedupe diário de fundamentos (`ja_tem_fundamento_hoje`)
- [x] Join entre as duas fontes por `ticker`
- [x] `whitelist.py` — universo dinâmico (base ∪ tickers em carteira)
- [x] `main.py` — loop de coleta em thread + CLI
- [x] `gerenciar_posicoes.py` — CLI de carteira com preço médio ponderado
- [x] `analise.py` — score fundamentalista, score de preço, score geral
- [x] `analise.ipynb` — descritiva, correlação, PCA, ADF, ACF/PACF, ARIMA

### Setup do fluxo de trabalho
- [x] `git init` + primeiro commit
- [x] `.gitignore` (`.env`, `*.db`, `__pycache__/`, `.ipynb_checkpoints/`,
      `exports/`)
- [x] `CLAUDE.md`, `ESTADO.md`, `DECISOES.md` e PRD na raiz

### Backlog
- [x] **P0-2** caminho absoluto do banco (`src/paths.py`) — commit c54ab82
- [x] **P0-6** backup automático do `.db` (throttle diário) — em `paths.py`
- [x] **P0-1** tabela `transacoes` + backfill das posições
- [x] **P0-3** coluna `data_hora_iso` nas três tabelas + script de migração
- [x] **P0-4** valuation via earnings yield e book-to-market — commit a253fbe
- [x] **P0-5** coleta automática restrita ao pregão (dias úteis, 10h–18h,
      horário de Brasília) — `esta_no_horario_de_pregao()` em `main.py`;
      feriados nacionais ficaram fora de propósito, ver §Restrições
- [x] `config.py` com caminho explícito do `.env` + falha imediata se faltar
      token
- [x] Limpeza da posição de teste TESTE3
- [x] Revisão da metodologia de score (PRD v1.2, seção 7A + DECISOES.md)
- [x] **P3-4** backfill de preços históricos — tabela `cotacoes_historicas`,
      `buscar_historico()` em `coletor.py` e `backfill_historico.py`, com
      `test_historico.py` (15 testes). Primeira carga: 819 linhas, 63 pregões
      por ticker, 28/07 a 23/10/2026. **Puxado fora da ordem do backlog**, a
      pedido, antes do P1-1.
- [x] **Benchmarks** (tarefa não prevista no PRD) — tabela `indices` com IBOV
      (brapi) e Selic/CDI (BCB, API aberta), `indices.py`,
      `backfill_indices.py` e `test_indices.py` (18 testes). 62 linhas por
      série, mesmo período da série de preços. `python indices.py` imprime a
      comparação de rendimento ação × IBOV × CDI.
- [x] **P1-1** lógica de score extraída de `analise.py` para `src/scoring.py`.
      `scoring.py` não lê o banco: recebe DataFrames e devolve DataFrames, para
      o bloco P1-11→P1-2 poder ser testado com dados sintéticos. `analise.py`
      ficou com os carregadores e ganhou `ranking_atual()`. Ranking conferido
      byte a byte contra o baseline: **idêntico**.
- [x] **Sanidade dos indicadores** (tarefa nova, fora do PRD) — `validacao.py`
      recusa o impossível (margem acima de 100%, CAGR abaixo de −100%) e avisa
      sobre incoerência entre indicadores, sem remover. Único descarte nos
      dados atuais: margem líquida de 212% da ITSA4. Efeito grande, porque com
      min-max esse valor ancorava a escala de rentabilidade de todo mundo.
- [x] **P1-12** `setores.py` com setor por ticker; financeiras não pontuam ROA,
      margens nem dívida/PL. **BBAS3 deixou de tirar 0.0 em segurança** (aceite
      cumprido) e ITUB4 deixou de tirar 100.0 pela mesma razão invertida.
- [x] **P1-13** `score_geral` removido, `fillna(median)` removido, cobertura
      exposta (`indicadores_usados` de `indicadores_aplicaveis`). Categoria sem
      indicador sai do cálculo com o peso redistribuído, em vez de virar 0.
      Divergi da 7A.6 em um ponto: inaplicável é tratado como ausente, não com
      nota neutra. Justificado no DECISOES.md e fácil de reverter.
- [x] **P1-11** faixas absolutas em `src/faixas.py`, **interpoladas** entre as
      âncoras. Margens viraram categoria própria, `margem_bruta` saiu do score,
      cap de 30% no CAGR de lucro. Aceite cumprido: o teste entra seis tickers
      novos e a nota da PETR4 não se move.
      **A coluna segurança voltou a ser utilizável** — era 0,0 / 100,0 puro
      artefato, agora FIQE3 67,0, ISAE4 70,0, PETR4 72,0, VALE3 86,7.
      Peso das 5 categorias: 20% cada, número meu e não do PRD (DECISOES.md).
- [x] **P1-3** `score_reversao` (antigo `score_preco`) agora lê
      `cotacoes_historicas` pelo fechamento ajustado, janela de 252 pregões,
      mínimo de 60. Aceite cumprido: abaixo de 60 devolve 50 com flag.
      **O sistema passou a enxergar a queda de 26/10** — antes mostrava BBAS3
      a R$ 22,20 (preço de 14/09) com nota 30,8; agora R$ 17,47 e nota 100,0.
      Ressalva: com 63 de 252 pregões a nota ainda é frágil; o ranking mostra
      a razão `63/252` para isso ficar visível.
- [x] **Diário de teses** (tarefa nova, fora do PRD) — tabela `teses` e
      `src/teses.py`. Registra premissa, prazo e critério ANTES, e confere
      contra IBOV e CDI depois. Primeiras duas teses abertas em 26/10/2026
      (BBAS3 e BBDC4, queda pós-eleição), vencimento em 24/01/2027.
      Relacionado ao P1-4, mas não é a mesma coisa: o P1-4 fotografa o score,
      este guarda o raciocínio.
- [x] **BUG-01** `carregar_fundamentos_mais_recentes()` ordenava por `MAX(data)`
      textual (`dd/mm/aaaa`), então `31/08/2026` saía maior que `14/09/2026` e
      o ranking rodava sobre o fundamento mais antigo do banco. Trocado por
      `data_hora_iso`. Efeito medido: só a categoria valuation mudou (P/L e
      P/VP se movem com o preço; ROE, margens e CAGR vêm de balanço trimestral
      e eram iguais nas duas datas), com no máximo 0,9 ponto de diferença no
      `score_geral` e **ordem do ranking inalterada**. `test_analise.py` cobre
      a armadilha com 6 testes.
- [x] **Correção:** o pregão do dia corrente deixou de ser gravado no
      histórico. A barra em formação vinha inconsistente da brapi e o
      `INSERT OR IGNORE` a congelaria errada para sempre — 13 linhas do dia
      26/10 foram removidas do banco. Ver DECISOES.md.

- [x] **Camada de BI para Power BI** (tarefa nova, fora do PRD) —
      `src/exportar_bi.py` gera oito CSVs em `exports/bi/`, mais
      `meta_exportacao.csv`. Escolhido exportar em vez de ligar o Power BI
      direto no `.db`: o conector de SQLite depende de driver ODBC de
      terceiros instalado com admin, e o Power BI aqui é o da Microsoft Store,
      que roda em sandbox. A razão melhor é que as regras do schema ficam em
      Python testado, não espalhadas em DAX — preço sempre de
      `cotacoes_historicas`, data sempre ISO na saída, e `f_indice` com a
      coluna `fator_diario` pronta para o CDI ser composto e não somado.
      `test_exportar_bi.py` com 22 testes. Primeira exportação: 819 linhas de
      preço, 188 de índice, 70 de fundamento, 10 de score.
      **`f_score.csv` é append e não substitui o P1-4.** O score não existe no
      banco, só é calculado na hora; cada execução congela o snapshot do dia
      no CSV, o que dá a série de evolução sem antecipar o `snapshots.py`.
      Quando o P1-4 existir, a fonte do `f_score` passa a ser a tabela.
      Ressalva conhecida: os três FIIs (MXRF11, GARE11, BTCI11) não aparecem
      no `f_score` porque `calcular_ranking()` parte dos fundamentos e eles
      não têm. Ficam contados em `meta_exportacao.csv` em vez de entrar com
      nota inventada.
      `POWERBI.md` na raiz tem o passo a passo da primeira conexão, os
      relacionamentos e as medidas DAX prontas — inclusive as três que não se
      deve relacionar ao calendário (`f_posicao` e `f_tese` são estado, não
      período) e o que ainda não dá para montar (evolução de score só a
      partir do primeiro snapshot; resultado realizado não é calculável, o
      preço médio antigo não é guardado em nenhuma transação).

- [x] **Painel do Power BI** — `Power BI/.PBIP/Painel Analise B3.pbip`, com
      as **6 telas**: Carteira, Desempenho contra benchmark, Ranking, Saúde
      dos dados, Ficha do ativo e Diário de teses. 26 visuais, 32 medidas, 11
      relacionamentos, `dim_calendario` como tabela de data, cultura pt-BR.
      Como ligar, o que cada tela tem e as armadilhas: `POWERBI.md`.
      Por que CSV e não ODBC, por que só o `.PBIP` no git e por que campo
      vazio vira nulo: `DECISOES.md` de 26/10.

      As três últimas telas, o layout das três primeiras e as duas correções
      de modelo foram feitos **editando o `.PBIP` direto**, com o Power BI
      fechado, clonando estruturas que já existiam no relatório. O formato é
      texto, então `git checkout` desfaz — e foi preciso uma vez.

      **Três pendências, todas decisão sua, nenhuma é defeito:**
      1. A Ficha do ativo usa slicer de ticker, não drill-through
         (`POWERBI.md` §3.4 diz como converter no Desktop).
      2. O slicer de ticker do benchmark tem seleção salva em `ITUB4`.
      3. Eixo e legenda ficaram no tamanho padrão de fonte — os nomes desses
         objetos não aparecem em nenhum visual, não havia o que clonar.

      **Falta conferir com dado real:** nenhuma tese tem medição, então as
      colunas de conferência de `f_tese` seguem vazias. O que está provado é
      que o modelo abre, não que o número entra certo — em especial
      `vencida`, declarada `type logical`. `f_transacao[taxas]` tem o mesmo
      defeito de tipo e ficou como texto de propósito.

- [x] **AFINAR-FAIXAS** as âncoras de crescimento viraram **termos reais**.
      Os dois CAGR chegam nominais da BolsAI e `faixas.nota()` deflaciona
      antes de interpolar; as âncoras não mudaram de número, mudaram de
      significado — 15% ali agora quer dizer 15% acima da inflação.
      `INFLACAO_REFERENCIA` foi de 4,5 (chutado, e não usado em conta nenhuma)
      para **5,30%**, que é o IPCA médio de 5 anos medido na série 433 do
      SGS/BCB (29,47% acumulado entre out/2021 e set/2026).

      **O caso que motivou:** empresa crescendo 5,30% ao ano — exatamente a
      inflação, portanto parada em termos reais — tirava **56,5**. A 7A.2
      chama isso de encolhimento. Agora tira 25.

      Efeito medido: notas de categoria em 100,0 caíram de 22% para 15%; a
      amplitude de crescimento subiu de 83,3 para 91,9; uma troca no ranking
      (ISAE4 passou a ITUB4). Escolhido deflacionar o indicador em vez de subir
      as âncoras — as duas contas dão o mesmo número, a diferença é de onde a
      inflação entra. Ver DECISOES.md.

      **Deflator fixo de propósito**, não puxado do BCB a cada rodada: medido,
      variar o deflator de 4,50% a 7,05% (a faixa inteira dos últimos 17 anos)
      move o score em no máximo 4,3 pontos e não mexe na ordem entre 4,50% e
      5,89%. Um deflator dinâmico custaria notas se mexendo todo mês sem a
      empresa ter mudado — o ruído que o P1-11 acabou de tirar.

- [x] **P1-2** `normalizar()` (min-max) virou `nota_relativa()`:
      winsorização em p5/p95, z-score sobre o winsorizado e CDF normal para
      voltar a 0–100. Vale só no valuation, que é a única categoria relativa.
      A CDF sai do `math.erf` da biblioteca padrão — sem dependência nova.

      **Aceite cumprido.** Nas pontas, antes e depois:

          earnings_yield    VALE3    0,00 -> 4,35     PETR4  100,00 -> 96,03
          book_to_market    WEGE3    0,00 -> 6,65     BBAS3  100,00 -> 96,12

      A ordem do ranking não mudou; as notas de valuation de todos os 10
      mudaram. A nota agora se lê como percentil.

      **Escolhida a CDF em vez de corte linear em ±2 desvios.** Com 10 tickers
      ninguém passa de 2 desvios e as duas opções cumprem o aceite igual; com
      30 (P1-8) o corte linear voltaria a amarrar as pontas em 0 e 100 exatos.

      **Limitação medida, e importante:** a winsorização p5/p95 quase não faz
      efeito com 10 tickers — p95 cai entre o 9º valor e o 10º, então um
      outlier de 900 é puxado só até 503. Com 30 tickers vai até 37,6. Hoje
      quem segura outlier no valuation é o `LIMITE_YIELD` /
      `LIMITE_BOOK_TO_MARKET`, que cortam antes; a winsorização é a segunda
      linha e só passa a valer com a whitelist maior. Está no `teste_35`, que
      falha se um dia ela começar a morder (sinal de que o comentário
      envelheceu).

- [x] **P1-14** flag `premio_negativo` (7A.7). O valuation é relativo, então
      ele só sabe dizer quem é o menos caro **do grupo** — se o grupo inteiro
      estiver caro, continua distribuindo notas de 5 a 95 como se houvesse
      barganha. O prêmio sobre a Selic é o teste absoluto que faltava.

      **O resultado que justifica a tarefa:** 7 dos 10 tickers pagam menos
      que título público. O caso mais claro é a **BBAS3 com valuation 78,3**
      — o segundo mais "barato" do grupo pelo z-score — **e prêmio de
      −1,33 pp**. As duas afirmações são verdadeiras ao mesmo tempo, e só a
      segunda é sobre o mundo.

          PETR4  +6,0    WEGE3  -10,4 !   FIQE3  -2,5 !   BBDC4  +1,2
          ITUB4  -3,1 !  ISAE4   +2,0     BBSE3  -2,6 !   BBAS3  -1,3 !
          ITSA4  -1,5 !  VALE3   -9,9 !

      **É flag, não nota.** Não entra em peso, categoria, ordenação nem
      cobertura — `teste_09` calcula o ranking com Selic de 2% e de 40% e
      exige score idêntico nos dois. Misturar no score recriaria o
      `score_geral` que o P1-13 removeu.

      **A régua é a Selic viva**, não a constante de `faixas.py`: série 11 do
      SGS lida do banco e anualizada em 252 pregões, em
      `indices.selic_anual_vigente()`. Escolha sua, e o porquê de ela não
      contradizer o deflator fixo está no DECISOES.md de 28/10.
      Medido: a Selic viva deu **13,649989%** contra **13,65** da constante —
      as duas réguas coincidem hoje, então a troca não cria degrau na série.

      **`f_referencia.csv` é o preço dessa escolha**, e é arquivo novo: uma
      linha por dia, append idempotente, com a Selic usada, a taxa diária
      crua, a data do ponto, a defasagem e a fonte, mais a
      `inflacao_referencia`. Sem ele, uma flag que vira no tempo não deixa
      separar "a ação ficou cara" de "a Selic subiu". Só é gravado junto com
      um snapshot de score — linha de régua em dia sem nota ficaria pendurada.

      **Armadilha que o teste trava primeiro:** `earnings_yield` é fração
      (0,1961) e a Selic vem em ponto percentual (13,65). Comparar cru marca
      10 de 10 como prêmio negativo, inclusive a PETR4, que paga 6 pontos
      ACIMA — e a tela fica plausível, porque erro de escala não parece erro,
      parece mercado caro. `test_premio.py`, 15 testes.

      **Pendência, e é sua:** o `f_score.csv` ganhou duas colunas e o
      `f_referencia.csv` nasceu. **O Power BI não enxerga coluna nova
      sozinha** — o `.PBIP` não foi tocado. O DECISOES.md de 26/10 já avisava
      que coluna nova pede conferência de tipo na consulta antes de virar
      medida.

- [x] **P2-1** robustez das chamadas às APIs — `coletor.py` ganhou `_buscar()`
      com **timeout de 30s, 3 tentativas, backoff 2s→4s e checagem de status**,
      e as três funções de coleta viraram casca em volta dele. `main.py` ganhou
      `ciclo_de_coleta()` extraído e `rodar_ciclo_protegido()`, que engole
      exceção inesperada **imprimindo o traceback** em vez de matar a thread.

      **O retry distingue o que adianta repetir.** Erro de rede e 5xx repetem;
      **400, 401, 403 e 404 não repetem**, porque a resposta é a mesma na
      segunda vez e insistir esconde o diagnóstico — "token não fornecido" num
      ticker enquanto outros passam é limite de plano, não falha de rede. O
      **429 espera 60s**, porque a janela da brapi é por minuto e tentar em 2s
      só queima tentativa.

      **O vazamento de token foi fechado na origem.** `esconder_tokens()` troca
      qualquer token por `<TOKEN>`, e nada sai do coletor nem da guarda da
      thread sem passar por ele — nem a mensagem do `requests` (que traz a URL
      inteira), nem o traceback. A URL nunca entra no log: a chamada é
      identificada por descrição ("cotação de PETR4"). Isso **não** desfaz o
      vazamento de 28/10 — o token antigo continua tendo que ser trocado.

      **Testado contra as APIs reais depois do conserto:** 13 de 13 cotações na
      brapi, BolsAI respondendo. `test_coletor.py`, 21 testes, nenhum toca a
      rede.

      **Efeito colateral medido:** `test_pregao.py` quebrou numa asserção que
      lia o código-fonte de `loop_automatico()` procurando a checagem de
      janela, que desceu para `ciclo_de_coleta()`. Comportamento intacto — os
      dois testes que de fato rodam o loop continuaram passando. A asserção foi
      atualizada e ganhou uma segunda, que exige o loop passar pela guarda.

      **Custo aceito:** com rede ruim, o pior caso de um ciclo é ~2,5 min (13
      tickers × 2 APIs × 3 tentativas). O ciclo roda de hora em hora, então
      cabe.

- [x] **ACP alinhada ao material do prof. Victor Coscrato** (12/11/2026) — o
      notebook de componentes principais foi reescrito seguindo o capítulo de
      ACP de *Métodos Estatísticos Multivariados*
      (vcoscrato.com/mem/src/02_tec_mult/01_acp): notação CP/λ/e/T, cálculo
      por `eigh` sobre a matriz de correlação com conferência contra a SVD
      (Prop. 4.4), escores T = XE (Def. 4.3), cargas E correlações
      variável-componente (Prop. 4.2), análise paralela como quarto critério,
      círculo de correlações com qualidade de representação, e as
      conferências numéricas das Prop. 4.1 e 4.3.
      **Corrigiu um erro de leitura:** a versão anterior dizia que o ângulo
      entre setas no biplot aproxima correlação. O material é explícito que
      não — no biplot as setas são autovetores ampliados e os pontos são
      escores, em escalas diferentes. Ângulo se lê no círculo de correlações.
      Ganho concreto da mudança: a qualidade de representação mostrou que
      `divida_patrimonio` está mal representada no plano CP1×CP2 (0,43), ou
      seja, o que o biplot dizia sobre ela valia pouco.

- [x] **`pca_fundamentalista.ipynb`** (12/11/2026) — componentes principais
      dos indicadores da CVM, com biplot por empresa (média histórica) e por
      ticker-trimestre, scree, loadings, trajetória no tempo, silhueta e
      estabilidade dos eixos (bootstrap de trimestres + leave-one-company-out).
      Dois conjuntos rodam lado a lado, porque banco não tem ROA/margens:
      **operacional** (8 indicadores, 5 empresas, 239 trimestres) e
      **universal** (4 indicadores, 9 empresas, 386). Nada é imputado.
      Achado: os fundamentos separam POUCO os ativos — silhueta por empresa
      ≈ 0, e **68% da variação de PC1 é a mesma empresa mudando no tempo**,
      contra 32% de diferença entre empresas. PC1 (52%) é rentabilidade e
      margem; PC2, crescimento contra margem bruta.

- [x] **Notebooks ligados nas tabelas longas** (12/11/2026) — a seção de
      fundamento dos dois notebooks lia a tabela `fundamentos` (snapshot da
      BolsAI, 10 tickers × 1 trimestre). Passou a ler `fundamentos_trimestrais`
      via `indicadores_historicos.py`: 510 ticker-trimestres no notebook da
      carteira (trajetória por indicador e percentil na própria história) e
      painel ticker-trimestre no de variáveis, cruzando fundamento com retorno
      do trimestre e do trimestre SEGUINTE.
      Resultado do teste de antecipação: **nenhum dos 8 indicadores antecipa o
      retorno do trimestre seguinte** de forma distinguível de zero (bootstrap
      reamostrando trimestres). Resultado esperado, e agora medido.
      O `analise.ipynb` (pesquisa livre) continua lendo `cotacoes`, que é a
      série de coleta — 543 linhas contra 62 mil em `cotacoes_historicas`.

- [x] **Histórico fundamentalista da CVM** (12/11/2026) — `cvm.py` lê os
      arquivos ITR e DFP (dados abertos, sem token e sem cota),
      `empresas.py` mapeia ticker→CD_CVM, `backfill_cvm.py` carrega e
      `indicadores_historicos.py` deriva ROE, margens e dívida/PL em 12 meses
      móveis. Tabela nova `fundamentos_trimestrais`, com `test_cvm.py`
      (24 testes). Aferido contra a BolsAI: ROE da PETR4 deu 27,76% pela CVM
      contra 27,73% do snapshot.
      Quatro armadilhas dos arquivos estão tratadas e testadas: acumulado vs
      trimestre isolado na mesma data, balanço sem período, `VERSAO`
      (republicação) e `ESCALA_MOEDA`. Detalhe no DECISOES.md de 12/11.
      **Os 3 FIIs ficaram de fora** — não publicam ITR/DFP; o informe mensal
      deles é a próxima etapa.

- [x] **Benchmarks na mesma janela** (12/11/2026) — IBOV passou a vir do
      Yahoo (`^BVSP`) e o SGS é consultado em blocos de 9 anos, porque recusa
      janela maior que 10 anos em série diária. IBOV 6.656 pontos, CDI 6.745,
      SELIC 6.746, todos desde 2000-01-03. Conferido contra a brapi nos 71
      dias em comum: diferença máxima de 0,0001%.
      Duas coisas quebradas apareceram só por causa da série longa:
      o `indices.py` comparava todo ativo com o CDI da janela GLOBAL (o
      GARE11, de 2024, disputava com o CDI acumulado desde 2000) — corrigido
      em `comparar_com_benchmarks()`; e a **ISAE4 tem desdobramento não
      ajustado pela fonte em 09/05/2006** (-99,98% num dia). Nada foi apagado:
      `saltos_suspeitos()` avisa a cada backfill. É o único caso em 62 mil
      pregões.

- [x] **Série histórica longa** (tarefa nova, fora do PRD) — 12/11/2026.
      `coletor_yahoo.py` + `backfill_yahoo.py` trocam a fonte do histórico
      para o endpoint `chart` do Yahoo, porque a brapi do plano atual só
      libera histórico longo para PETR4, VALE3 e ITUB4. Coluna `fonte` em
      `cotacoes_historicas`, gravação com `sobrescrever=True` (fonte única por
      ticker) e `test_coletor_yahoo.py` com 22 testes.
      **De 832 para 61.997 linhas**: de 673 pregões (GARE11) a 6.742 (papéis
      que existem desde 2000). Conferido contra os 64 pregões que já estavam
      no banco — fechamento e volume idênticos (diferença mediana 0,000%).
      **O `score_reversao` passou de `64/252` para `252/252` em todos**, o que
      fecha a armadilha da janela parcial.
      Houve um erro no caminho, documentado no DECISOES.md: `range=max`
      devolve série mensal sem avisar, 3.565 linhas mensais entraram na tabela
      de pregões diários e foram restauradas do backup. A defesa ficou no
      código (`_recusar_se_agregado()`), não só na documentação.

### Limpeza de 26/10/2026 (ao retomar o projeto)
Três coisas estavam fora do lugar depois de ~7 semanas parado:
- `ESTADO.md` no disco tinha regredido para a versão de 02/09; restaurado da
  versão commitada.
- `transacoes` estava vazia apesar do P0-1 constar como feito — provável
  restore de backup anterior ao backfill. `backfill_transacoes.py` e
  `migrar_datas_iso.py` rodados; 9 transações criadas.
- `COMANDOS.MD` nunca tinha entrado no git (o commit 81c2e7d só alterou o
  `CLAUDE.md`); agora versionado.

---

## Em andamento

- [ ] nada começado. **Mas leia o bloco abaixo antes de escolher a próxima
      tarefa** — a coleta está parada e isso vale mais que o backlog.

---

## RESOLVIDO em 28/10/2026 — a coleta morria com qualquer falha de rede

> **Consertado pelo P2-1**, no mesmo dia do diagnóstico. O diagnóstico abaixo
> fica no arquivo porque descreve um modo de falha que vale conhecer: o
> programa *parecia* vivo. Testado contra as APIs reais depois do conserto —
> 13 de 13 cotações na brapi e a BolsAI respondendo.
>
> **Continua sendo sua:** gerar token novo da brapi e trocar no `.env`. O
> token antigo já vazou e nenhum código desfaz isso. O que o P2-1 garante é
> que não vaza de novo — `esconder_tokens()` filtra toda mensagem e todo
> traceback, com dois testes travando isso.
>
> **Rodados em 28/10/2026, depois do conserto:** `backfill_historico.py`
> (13 linhas novas, o pregão de 27/10) e `backfill_indices.py` (IBOV +1,
> SELIC +1, CDI +2). As três séries passaram a terminar junto, em **27/10**,
> e a janela comparável deixou de ser cortada pelo atraso do CDI. Nada se
> perdeu: a janela da brapi ainda começa em 28/07. Reexportado o BI em
> seguida.

**Estado em 28/10, 13:46 (histórico):** `python main.py` subia, imprimia o
menu, e a thread de coleta morria no primeiro ticker se a rede piscasse.

**O que aconteceu em 28/10, 13:46.** Um `SSLEOFError` na chamada da brapi
(handshake TLS interrompido) derrubou a thread inteira. Testado depois: a
brapi responde normal, 6 de 6 em ~0,9s — a falha foi passageira.

**Por que uma falha passageira para tudo:**

    coletor.py   buscar_dados_acao()   requests.get() sem timeout,
                                       sem retry, sem checar status
                    ↓ exceção sobe sem ninguém capturar
    main.py      coletar_whitelist() → checar_agora() → loop_automatico()
                    ↓
                 Thread-1 morre e ninguém reinicia

A thread é `daemon=True`. O prompt `>>` continua respondendo e os comandos
funcionam, então **o programa parece vivo sem estar coletando nada**.

**Dano conferido no banco:** 0 cotações e 0 fundamentos em 28/10. A última
coleta registrada é de **14/09/2026** — sete semanas sem série nova.

> **Correção de 28/10, 14:12.** O parágrafo acima era verdade quando foi
> escrito, e deixou de ser. O banco tem 13 cotações e 10 fundamentos
> carimbados **28/10 13:52:24**, seis minutos depois do crash das 13:46 —
> alguém subiu de novo e forçou um `checknow`. Então o ranking de hoje roda
> sobre fundamento de hoje, não de 14/09.
> **O diagnóstico do P2-1 continua de pé**: uma coleta manual ter dado certo
> não conserta a thread que morre na próxima falha de rede. O que mudou é só
> o tamanho do buraco na série, não a causa.
> A série de preços diários (`cotacoes_historicas`) continua parando em
> **26/10**, porque quem a estende é o `backfill_historico.py`, não a thread.

**Não veio das mudanças de score.** Os commits e95715a e 7f1c735 tocaram
`faixas.py`, `scoring.py`, testes e docs. Nenhum toca `coletor.py` ou
`main.py`.

**O conserto foi o P2-1**, que já estava nas armadilhas do CLAUDE.md e deixou
de ser teórico. O plano levantado, executado como escrito:

- `coletor.py`: um helper `_buscar()` com timeout, retry com backoff e
  checagem de status; as três funções passam a usar ele. `buscar_historico()`
  **já tem esse padrão** — serve de modelo, é só generalizar. O backoff tem
  que respeitar o limite da brapi (20 req/min) e tratar 429 à parte.
- `main.py`: guarda no corpo de `loop_automatico()`, para erro inesperado ser
  registrado sem matar a thread. Fica fora do arquivo do P2-1 de propósito;
  pode virar commit separado.
- `test_coletor.py` novo: o retry acontece, desiste depois de N, status != 200
  vira None, e o loop sobrevive a uma exceção.

Sem timeout há um risco pior que o crash: conexão pendurada trava a thread
para sempre, sem erro nenhum.

**Pendência de segurança:** o traceback de 28/10 expôs o `BRAPI_TOKEN` — a
brapi põe o token na query string, então ele aparece inteiro em qualquer log
de erro. Gerar token novo no painel da brapi e trocar no `.env`.
*Ainda aberta — é ação sua, no painel da brapi.*

**Quando a coleta voltar:** rodar `backfill_historico.py` e
`backfill_indices.py`, que estendem a série e não dependem dessa thread.
*Feito em 28/10/2026 — ver o quadro no topo desta seção.*

---

## Próximas tarefas — ORDEM REPRIORIZADA (PRD v1.2 §10)

A ordem mudou depois da revisão de metodologia. **P1-8 (ampliar whitelist)
saiu da frente**: com faixas absolutas, ampliar a lista deixa de recalibrar o
score inteiro, então não precisa mais vir antes dos ajustes de fórmula.
Todo o bloco de score vem **antes** do P1-4, para não gravar snapshots numa
escala que será trocada.

### Bloco de score (o miolo da revisão)
**Fechado em 28/10/2026.** P1-11, P1-12, P1-13, P1-2 e P1-14 estão todos
implementados. A escala não muda mais por baixo dos snapshots, então o P1-4 e
o VERSAO-SCORE já podem ser feitos sem gravar nota em régua condenada.

### Universo
- [ ] **P1-8** ampliar whitelist para 20–30 tickers

      **Bloqueado parcialmente:** o plano free da brapi entrega 3 meses (63
      pregões), não 252. A janela cheia só existe depois de uns 9 meses
      rodando `backfill_historico.py` periodicamente. Dá para implementar a
      flag agora e deixar a janela de 252 valendo quando a série alcançar.

### Carteira, sinais e histórico
- [ ] **P1-5** `carteira.py` — lucro absoluto, relativo, peso, resultado
      realizado
- [ ] **P1-6** `sinais.py` — compra/manter/venda com justificativa
- [ ] **VERSAO-SCORE** gravar sob qual metodologia cada score foi calculado:
      coluna no `f_score.csv` do `exportar_bi.py` e, quando o P1-4 existir,
      também na tabela de snapshots. Irmão do P1-4 — faça os dois juntos.

      **Por que, medido em 26/10/2026:** o AFINAR-FAIXAS (commit e95715a)
      entrou com o snapshot do dia já gravado na escala anterior. Crescimento
      caiu em 9 dos 10 tickers, ITSA4 foi de 55,0 para 47,2, e a ordem do
      ranking mudou num par — ITUB4 era 5º e virou 6º, trocando com ISAE4.
      Resolvido reexportando (o append é idempotente por dia), mas só deu
      para resolver assim porque havia **um** snapshot.
      Com a série mais longa, notas de réguas diferentes vão conviver no
      mesmo gráfico de linha parecendo evolução do papel quando são troca de
      régua. É o mesmo risco que a nota do topo desta seção antecipa, só que
      do lado de fora do banco.
      *Aceite:* um gráfico de score ao longo do tempo consegue separar — ou
      ao menos marcar — o ponto em que a metodologia mudou.
- [ ] **P1-4** `snapshots_score` + job diário
- [ ] **P1-7** dashboard Streamlit (Visão geral, Ranking, Carteira)

Depois: P1-9, P1-10 e a faixa P2 (robustez).

---

## Travas e decisões

### Resolvidas (ver DECISOES.md)
- ~~**Q5**~~ — universo vs setor: resolvida parcialmente em 02/09. Sem massa
  para z-score setorial com 10–30 papéis; adotado marcar setor e não pontuar
  o inaplicável (P1-12).
- ~~**Q7**~~ — taxas e IR: resolvida em 02/09. `taxas` = só corretagem e
  emolumentos; IR é apuração mensal separada, fora de `transacoes`.
- ~~**Q2**~~ — janela do score de reversão: adotado 252 pregões, mínimo de 60
  observações (PRD §RF-05).

### Abertas
- **Q1** — tamanho alvo da whitelist. Afeta o P1-8 e a cota das APIs.
  Não bloqueia mais o bloco de score (faixas absolutas).
- **Q3** — PCA/ARIMA entram no score como terceiro componente ou ficam só no
  notebook?
- **Q4** — dividend yield: entra em rentabilidade ou vira categoria própria?
- **Q8** — com que frequência revisar as faixas absolutas conforme Selic e
  inflação? Qual o gatilho?
- **Q9** — vale adicionar momentum 6–12m, dado que o `score_reversao` aposta
  na direção oposta? **Deixou de estar bloqueada em 12/11/2026**: a série
  agora tem de 673 a 6.742 pregões por ticker, então dá para medir.

---

## Restrições conhecidas (não são bugs)

- **brapi**: o plano gratuito sem token cobre só PETR4, VALE3, MGLU3 e ITUB4.
  Com token, a cobertura depende do plano contratado. Se um ticker novo falhar
  com "token não fornecido", verificar o plano antes de suspeitar do código.
- **BolsAI**: cota diária limitada no plano free. Fundamentos são coletados uma
  vez por dia por ticker justamente por isso.
- **brapi, histórico**: o plano contratado só aceita `1d, 5d, 1mo, 3mo` para
  quase todo ticker. Exceção medida em 12/11/2026: PETR4, VALE3 e ITUB4
  aceitam `max` (6.659, 6.653 e 4.335 pregões); os outros dez da whitelist
  respondem HTTP 400 apontando o plano Pro (R$ 139,99/mês, valor informado
  pela própria API). **Resolvido em 12/11/2026 trocando a fonte do histórico
  para o Yahoo** (`backfill_yahoo.py`); a brapi segue como fonte da coleta
  diária e dos fundamentos.
- **Yahoo, histórico**: `range=max` devolve série MENSAL com `interval: "1d"`
  na resposta, sem erro nenhum. Use sempre `period1`/`period2` — é o que o
  `coletor_yahoo.py` faz, e ele recusa série cujo espaçamento mediano passe de
  5 dias. Ver DECISOES.md de 12/11.
- **ISAE4 antes de 09/05/2006 não serve**: desdobramento de ~1.000x que a
  fonte não ajustou para trás (o papel era TRPL4). A linha está no banco e o
  backfill avisa toda vez; quem analisar série longa desse papel começa depois
  dessa data. Único caso em 62 mil pregões.
- **BCB (SGS)**: recusa janela de mais de 10 anos em série diária, com HTTP
  406. O `indices.py` fatia em blocos de 9 anos e junta; se um bloco falhar,
  **nada** é gravado, para a série não ficar com buraco silencioso.
- **IFIX continua sem histórico** em nenhuma das fontes atuais, então metade
  da carteira (os 3 FIIs) segue sem benchmark próprio.
- **brapi, módulos financeiros**: `incomeStatementHistoryQuarterly` e
  `balanceSheetHistoryQuarterly` entregam 63 e 64 trimestres, mas só para
  PETR4, VALE3 e ITUB4 neste plano; os demais respondem HTTP 403. Mesma
  fronteira do histórico de preços. Por isso o fundamento histórico vem da
  CVM.
- **CVM, cobertura**: ITR/DFP só existem para companhia aberta. FII publica
  informe mensal em outro conjunto de dados, então BTCI11, GARE11 e MXRF11
  não têm fundamento histórico ainda.
- **brapi, limite de requisições**: 20 por minuto, concorrência 1 (headers
  `ratelimit-limit` e `x-brapi-concurrency-limit`). O backfill espaça as
  chamadas em 3,5s por causa disso.
- **IFIX não tem histórico**: `IFIX.SA` aparece em `/available`, mas com
  `range=3mo` devolve um único ponto (a cotação do dia). Como metade da
  carteira é FII, o benchmark deles fica provisoriamente torto — comparar FII
  contra Ibovespa não é comparação justa. Fica registrado para a tarefa dos
  índices.

---

## Notas de operação

- Rodar coleta: `python src/main.py` → `checknow` força uma coleta
- Registrar operações: `python src/gerenciar_posicoes.py`
- Ver ranking: `python src/analise.py`
- **Estender a série histórica: `cd src && python backfill_yahoo.py` e depois
  `python backfill_indices.py`.** Rodar uma vez por mês. O do Yahoo REGRAVA as
  linhas dos tickers pedidos (fonte única por ticker, ver DECISOES.md de
  12/11) e leva ~40s para a whitelist inteira.
  O `backfill_historico.py` (brapi) continua funcionando e não foi removido,
  mas hoje só alcança 3 meses: use-o apenas como plano B se o Yahoo sair do
  ar, e nunca no mesmo ticker que já veio do Yahoo.
- **Atualizar o fundamento trimestral: `cd src && python backfill_cvm.py`.**
  Quatro vezes por ano, a cada temporada de balanço. Desde 02/12/2026 ele
  confere o cache sozinho por `HEAD` e rebaixa o ZIP que a CVM republicou —
  antes disso o cache era eterno, e foi assim que o 3T/2026 de quatro
  companhias ficou três semanas de fora com o backfill dizendo "0 novos".
  Se aparecer `mudou no servidor desde o download, rebaixando`, é o conserto
  trabalhando, não erro. Ver DECISOES.md de 02/12.
- Ver o que rendeu mais até agora: `cd src && python indices.py`
- Backup manual antes de mexer em schema (o automático tem throttle diário e
  pode já ter sido "gasto" hoje):
  `copy data\acoes.db data\acoes_backup_AAAAMMDD.db`
- Consultar o banco sem SQL na mão: pedir um script curto que imprime o
  resultado, em vez de digitar SQL no terminal.
- **Feriados**: a janela de pregão olha só dia da semana e hora. Feriado
  nacional que cai em dia útil (Natal numa terça, Carnaval, 7 de setembro)
  ainda dispara coleta, e o preço repetido do último fechamento entra na
  série. São ~9 dias por ano. Fechar isso pede calendário da B3 e é tarefa
  futura, não bug do P0-5.
