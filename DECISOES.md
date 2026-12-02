# Registro de decisões

Append-only, mais recente no topo. Registra **por que** algo foi escolhido,
não o que foi feito (isso está no ESTADO.md e no histórico do git).

Regra: se você levou mais de cinco minutos pesando uma escolha, ela merece
uma entrada aqui. Daqui a três meses você não vai lembrar do raciocínio, só
do resultado — e vai ficar tentado a "consertar" o que já estava certo.

---

## 02/12/2026 — o dólar entra como nível, com 5 anos e fora dos benchmarks

**Decisão:** o dólar vem da **série 1 do SGS** (PTAX de venda), grava na tabela
`indices` com `tipo='preco'`, começa em **2021-12-01** e **não** entra em
`CODIGOS_BENCHMARK`. Três escolhas, três razões diferentes.

**Por que o SGS e não outra fonte.** Testei as três que existem. A Olinda
(`olinda.bcb.gov.br/.../CotacaoDolarPeriodo`) traz compra e venda separadas
mais o horário, e responde bem — mas só vale a pena se alguém quiser o spread,
e o custo é sintaxe OData com datas em `MM-DD-AAAA`. O Yahoo (`BRL=X`) tem
cotação contínua e o projeto já sabe falar com ele, mas começa em dez/2003 e
não é PTAX. O SGS ganhou por um motivo chato e decisivo: **é o mesmo endpoint
da Selic e do CDI**, então `fatiar_janelas()`, `_converter_pontos_bcb()` e o
tratamento de HTTP 406 já existem e já estão testados. Código novo: um número
num dicionário. A PTAX também é a referência usada em contrato, o que importa
mais que 0,02% de precisão.

**Por que 'preco' e não 'taxa_diaria'.** Pedido seu, decisão óbvia, registrada
porque o erro é fácil e silencioso: tratar 5,5686 como "5,5686% ao dia" dá
+11,4% em dois dias. Está fixado no `teste_16`, que compara as duas contas
lado a lado.

**Por que 5 anos, e por que data fixa.** Cinco anos foi escolha sua, e o piso
protege de uma armadilha que eu não esperava: a série 1 existe desde
28/11/1984 e **atravessa as trocas de moeda sem nenhuma marca na resposta**.
Medido:

| data | valor | moeda |
|---|---|---|
| 30/06/1994 | 2750,0000 | cruzeiros reais por dólar |
| 01/07/1994 | 1,0000 | reais por dólar |

São −99,96% num dia, e a resposta da API não diz nada. É a mesma assinatura do
desdobramento não ajustado da ISAE4. `INICIO_USD` é data **fixa** e não "hoje
menos 5 anos" para o backfill ser determinístico: rodar duas vezes no mesmo mês
pede a mesma janela, e a série só cresce. O `teste_17` usa os valores reais de
1994, para ninguém remover o piso "para ter mais histórico".

**Por que fora de CODIGOS_BENCHMARK — e esta é a parte que quase passou.**
`janela_comparavel()` calcula o início com `max(MIN de cada série)` sobre a
tabela `indices` inteira. Hoje tudo começa em 2000-01-03. Um dólar de 5 anos
teria mudado a janela do projeto inteiro para **2021-12-01**: o `python
indices.py` passaria a comparar 5 anos, o `meta_exportacao.csv` gravaria a
janela curta, e a tela de saúde dos dados concordaria com tudo. **Nenhum erro,
nenhum aviso** — só números 21 anos menores parecendo verdade.

Considerei duas alternativas. Puxar o dólar desde 2000 resolveria por acidente,
mas contraria o que você pediu e deixa a armadilha armada para o próximo índice
curto. Fazer `janela_comparavel()` usar o **menor** MIN em vez do maior estaria
errado de outro jeito: ela existe justamente para não comparar períodos
diferentes. O filtro explícito foi o único que diz o que quer dizer — câmbio
não é retorno de aplicação, e a tupla documenta isso onde dói.

Fica a regra geral, no CLAUDE.md: **índice novo que não seja benchmark de
rendimento não entra em `CODIGOS_BENCHMARK`.** O `teste_08` garante que o
filtro não virou "ignore o MIN de todo mundo" — um IBOV começando em 2010
ainda encurta a janela, porque ele *é* benchmark.

**O que isto não faz.** O dólar não entra no score, em categoria nenhuma, e
não vira flag. A metodologia é toda de empresa (seção 7A do PRD) e o primeiro
indicador macro a entrar nela merece decisão própria, não carona numa tarefa
de coleta. Usar câmbio contra exportadoras como VALE3 e PETR4 é conversa de
outro dia.

---

## 02/12/2026 — o cache da CVM se confere por HEAD, em todos os anos

**Decisão:** `baixar_ano()` não trata mais o ZIP em cache como definitivo. Antes
de reusar um arquivo, um `HEAD` compara o ETag do servidor com o que foi gravado
quando o arquivo desceu; batendo, reusa, e só rebaixa o que mudou. O que o
servidor respondeu fica em `data/cvm_cache/_cache_cvm.json`.

**O problema:** o `cvm.py` nasceu com o comentário "arquivo publicado não muda",
e isso parecia óbvio — demonstração entregue é documento histórico. Está errado
de duas maneiras, e as duas são silenciosas.

A primeira apareceu numa rodada de manutenção: o backfill do ano corrente deu
"0 novos" e quatro companhias (BBAS3, FIQE3, ITSA4, PETR4) continuaram paradas
no 2T/2026, três semanas depois de publicarem o 3T. O ZIP de 2026 em cache era
de 12/11, de antes dessas entregas. Nada reclamou: um cache velho não produz
erro, produz ausência — e ausência, neste projeto, é tratada como "não dá para
saber", que é exatamente o que mascara o problema.

A segunda foi achada ao conferir se valia a pena limitar o conserto ao ano
corrente. **Não valia.** Dos 32 arquivos em cache, oito tinham mudado no
servidor, e nenhum deles era de 2026:

| arquivo | em disco (12/11) | no servidor (02/12) | diferença |
|---|---|---|---|
| itr_2022 | 32.329.025 | 32.329.024 | −1 byte |
| itr_2023 | 32.355.974 | 32.356.016 | +42 |
| itr_2024 | 32.725.967 | 32.726.012 | +45 |
| itr_2025 | 31.684.923 | 31.744.354 | **+59.431** |
| dfp_2022 | 13.449.824 | 13.449.823 | −1 byte |
| dfp_2023 | 13.563.493 | 13.563.254 | −239 |
| dfp_2024 | 13.397.599 | 13.397.608 | +9 |
| dfp_2025 | 12.863.166 | 12.906.854 | **+43.688** |

2011 a 2021 estão congelados; 2022 em diante continuam vivos. Faz sentido: é a
mesma razão de a coluna `VERSAO` existir no CSV — a companhia republica
demonstração, e a CVM reempacota o ano inteiro quando isso acontece. A `VERSAO`
já protegia o projeto da republicação **dentro** de um arquivo; o que faltava
era perceber que o **arquivo** também é republicado.

**Por que HEAD, e não `If-Modified-Since`:** porque não funciona. Medido em
02/12/2026, o servidor da CVM devolve HTTP 200 mesmo com uma data posterior ao
próprio `Last-Modified` dele — ignora o cabeçalho condicional. Então a
comparação tem que ser feita do lado de cá, com o que o `HEAD` devolve.

**Por que ETag com queda para tamanho:** no dia da mudança nenhum ZIP tinha ETag
gravado, porque a meta não existia. Confiar só no ETag faria a primeira execução
rebaixar os 32 arquivos — uns 400 MB — para descobrir que 24 deles estavam
iguais. Comparar `Content-Length` com o tamanho em disco resolve esse primeiro
dia e grava a meta de passagem. Tamanho é mais fraco que ETag (dois arquivos
diferentes podem ter o mesmo tamanho), mas só é usado quando não há ETag
gravado, e errar aqui custa um trimestre atrasado, não um número errado.

**As três alternativas descartadas:**

| opção | por que não |
|---|---|
| validade por idade (rebaixar se o cache passar de 24h) | rebaixa 22 MB sem motivo quando a CVM não mexeu em nada, e mesmo assim não pega republicação de ano fechado, que é a metade do problema |
| nunca cachear o ano corrente | resolve só o caso que já tinha aparecido, e paga o download completo em toda execução — inclusive nas duas seguidas de hoje |
| `forcar=True` quando der problema | é o que já existia, e depende de desconfiar primeiro. O erro é silencioso: não há de que desconfiar |

**O que fica pior:** cada execução do backfill passou a fazer ~32 requisições
`HEAD`. São poucos segundos, sem corpo de resposta, e o backfill já é um comando
de quatro vezes por ano. Em troca, o modo de falha deixou de ser "trimestre
faltando que ninguém vê" e virou "alguns segundos a mais".

**Sem rede, o cache vale.** `HEAD` que falha ou responde erro devolve "está
atual" de propósito, e o backfill segue com o que tem. `GET` que falha depois de
o `HEAD` ter dito que mudou devolve o arquivo velho em vez de `None` — dado
desatualizado atrapalha menos que backfill que não roda.

**O que a republicação de 2022-2025 mudou nesta carteira: nada.** Reprocessar
os oito ZIPs rebaixados deixou os 514 trimestres das dez companhias
**idênticos** aos de antes — nenhum valor, nenhuma linha nova. Vale registrar
para não superestimar o conserto depois: o que ele recuperou de concreto foi o
3T/2026 das quatro companhias, pelo ZIP do ano corrente. As mudanças de 2022 a
2025 eram de outras companhias, que esta whitelist não acompanha — e seriam
invisíveis de qualquer jeito se o cache continuasse eterno. O custo de
descobrir isso é um `HEAD`.

Coberto pelo `test_cvm_cache.py` (13 casos, sem rede).

---

## 12/11/2026 — histórico fundamentalista direto da CVM

**Decisão:** a série trimestral de fundamento passa a vir dos arquivos ITR e
DFP da CVM (`cvm.py`, `backfill_cvm.py`), com os números brutos gravados em
`fundamentos_trimestrais` e os indicadores derivados em
`indicadores_historicos.py`. A BolsAI continua alimentando o snapshot diário.

**O problema:** a BolsAI entrega o indicador do último balanço e nada mais.
São 90 registros de fundamento no banco descrevendo **um** trimestre — o P/L
muda porque o preço muda, e o ROE se mexeu uma única vez em dois meses. Sem
série não dá para perguntar se margem caindo antecipa preço caindo, nem para
medir CAGR sobre número próprio.

**As quatro opções, medidas em 12/11/2026:**

| opção | alcance | custo | cobre FII |
|---|---|---|---|
| CVM ITR/DFP | 2011→hoje, toda companhia aberta | zero | sim (informe próprio) |
| brapi Pro | 63 trimestres prontos | R$ 139,99/mês | não |
| Yahoo timeseries | 5 trimestres, 4 anos | zero | não |
| esperar a BolsAI acumular | 4 pontos por ano | zero | não |

A brapi entrega 63 trimestres já normalizados — mas só para PETR4, VALE3 e
ITUB4 neste plano; os outros dez dão HTTP 403 nos módulos financeiros. O
Yahoo é raso demais para série. A CVM é a fonte primária de onde as outras
tiram, cobre as 2.680 companhias do cadastro e ainda resolve de quebra o
P1-8: cross-section fundamentalista deixa de ter n = 10.

**O preço é a complexidade dos arquivos, e ela é real.** Quatro armadilhas,
todas silenciosas — o número sai plausível e ninguém percebe:

1. **A DRE do ITR traz dois períodos na mesma data de referência**: o
   acumulado do exercício (01/01→30/06) e o trimestre isolado (01/04→30/06).
   Medido na PETR4: 293,2 bi contra 169,5 bi. Pegar a primeira linha infla a
   receita em 73%. Daí `_periodo_em_meses()`, e daí ele ser testado.
2. **O balanço não tem `DT_INI_EXERC`** — é saldo numa data, não fluxo. Tratar
   igual à DRE dá KeyError, o que pelo menos é barulhento; tratar igual na
   soma de 12 meses daria patrimônio líquido quadruplicado, que não é.
3. **`VERSAO`**: a companhia republica demonstração. Vale a maior versão de
   cada (companhia, data). Por isso a gravação é UPSERT e não INSERT OR
   IGNORE — ao contrário do preço, aqui o passado muda.
4. **`ESCALA_MOEDA`** é MIL para quase todos e UNIDADE para nove companhias.
   Ignorar erra por mil vezes, e um número mil vezes maior ainda parece um
   número.

**O 4º trimestre não existe no ITR** — a companhia entrega o DFP anual no
lugar. É derivado: ano cheio menos os nove meses acumulados do 3T. Quando
falta uma das pontas, `trimestre_do_quarto()` devolve None em vez de
improvisar, e a linha fica marcada como `DFP-4T` no banco.

**O mapa ticker→CD_CVM é explícito** (`empresas.py`), pela mesma razão do
`setores.py`: o cadastro da CVM não tem código de negociação, e casar por
nome parecido funciona até o dia em que "BRADESCO" casa com a Bradesco
Leasing em vez do banco.

**A aferição contra a BolsAI encontrou dois erros meus, e é por isso que ela
existe.** Rodar o ROE dos dez tickers lado a lado com o snapshot mostrou sete
acordos na primeira casa decimal e três discordâncias gritantes — todas em
financeira:

**1. O patrimônio líquido não tem código fixo.** Em empresa não-financeira é
a conta 2.03; em instituição financeira, 2.03 é **"Provisões"** e o PL é a
2.07. Medido no BBAS3 em 2026-06-30: 2.03 = R$ 40 bi, 2.07 = R$ 191 bi. Eu
estava dividindo o lucro pelas provisões, e o ROE saía 38% onde a BolsAI
dizia 6,6%. O número não parecia absurdo — era só um banco muito rentável.

**2. O lucro líquido também não tem código fixo.** PETR4 e BBAS3 usam a 3.11;
o ITUB4 usa a **3.09** e não tem 3.11. Pior: no BBAS3 a 3.09 existe e é outra
coisa ("antes das Participações e Contribuições Estatutárias"). Casar por
código errava dos dois lados — o Itaú ficava com lucro nulo em todos os 60
trimestres, e o BB pegaria o lucro antes das participações.

As duas contas passaram a ser achadas pela **descrição**, que é estável entre
os planos, com o código servindo só de desempate. Depois disso a diferença
mediana de ROE contra a BolsAI caiu de 0,84 p.p. para **0,25 p.p.**, com
PETR4 em 0,03 e BBDC4 em 0,05.

**O que sobrou de diferença não é erro.** O BBSE3 aparentava 16 p.p. de
distância até eu reparar que estava comparando datas diferentes: na mesma
data (2026-06-30) o cálculo dá 84,38% e a BolsAI diz 84,38%. A BB Seguridade
distribui quase todo o lucro a cada semestre, então o PL oscila entre 10,4 e
13,5 bi de um trimestre para o outro — e com o lucro estável em 9,2 bi, o ROE
balança entre 68% e 87% conforme o trimestre que se olha. Nenhum dos dois
números está errado; eles respondem perguntas em datas diferentes.

**A lição que fica para o resto do projeto:** aferir contra uma segunda fonte
não é burocracia de qualidade. Os dois erros produziam números plausíveis,
não davam exceção, e nenhum teste de dado sintético os pegaria — eu escrevi
os sintéticos com o plano de contas que eu achava que existia.

**Fica de fora, por ora:** os três FIIs. Fundo imobiliário não publica
ITR/DFP de companhia e sim informe mensal, que é outro conjunto de dados
(`dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/`, 1,3 MB por ano, já verificado
que existe). É a próxima etapa natural.

---

## 12/11/2026 — benchmarks na mesma janela dos preços, e o que isso revelou

**Decisão:** o Ibovespa passa a vir do Yahoo (`^BVSP`) junto com os preços, e
`buscar_serie_bcb()` fatia sozinha a janela quando ela passa de 9 anos. IBOV,
Selic e CDI agora cobrem 2000–2026, como a série de preços.

**Por que não dava para deixar como estava.** Preço de dois anos contra CDI de
três meses não é comparação ruim, é comparação inexistente — e o gráfico sai
bonito do mesmo jeito. Enquanto os benchmarks eram curtos, o notebook da
carteira precisava recortar tudo na sub-janela, e o painel de variáveis caía
de 6.000 para 567 linhas por causa de uma coluna.

**O SGS recusa janela de mais de 10 anos em série diária** (HTTP 406, com a
mensagem explicando). `fatiar_janelas()` quebra em blocos de 9 anos, e
`_buscar_serie_bcb_fatiada()` devolve **None se qualquer bloco falhar**, em vez
de juntar o que deu certo. O motivo é o tipo de erro: taxa diária vira
rendimento por produtório, e um pedaço faltando no meio não aparece como erro
— aparece como rendimento menor, para sempre.

**Conferência:** o IBOV do Yahoo bate com o da brapi nos 71 dias em comum
(diferença máxima 0,0001%). Índice não tem ajuste de provento, então aqui
misturar fontes é inofensivo — ao contrário do que vale para ação.

### Dois defeitos que só a série longa revelou

**1. O `indices.py` comparava todo ativo com o CDI da janela global.** Com
todos os tickers em 64 pregões isso dava no mesmo. Com 26 anos de série, o
GARE11 — que estreou em 2024 — aparecia rendendo 22% "contra" um CDI de
2.084%, que é o acumulado desde 2000. O número estava certo; a comparação,
sem sentido. Agora `comparar_com_benchmarks()` calcula CDI e IBOV **na janela
do próprio ativo**, e a saída mostra as duas colunas lado a lado.

**2. A ISAE4 tem um desdobramento que a fonte não ajustou.** Em 09/05/2006 o
fechamento ajustado cai 99,98%, de 5.352,80 para 1,31 — fator de ~1.000 que o
Yahoo não aplicou para trás (o papel era TRPL4). Varri os 62 mil pregões: é o
único caso, e o IBOV está limpo (maior salto, 14,78% em 12/03/2020, é a
pandemia).

**Não apaguei nada, e isso é escolha.** O `banco.py` já carrega, na
`data_limite_para_historico()`, o registro de treze linhas boas apagadas em
26/10/2026 por parecerem implausíveis. Aqui a evidência é mais forte — um
fator redondo de 1.000, não um número estranho —, mas o remédio continua sendo
avisar, não remover: `saltos_suspeitos()` roda a cada backfill e imprime a
data. Quem for analisar a ISAE4 em série longa começa depois de 09/05/2006.

---

## 12/11/2026 — Yahoo Finance como fonte do histórico longo

**Decisão:** o histórico diário passa a vir do endpoint `chart` do Yahoo
(`coletor_yahoo.py` + `backfill_yahoo.py`). A brapi continua sendo a fonte da
coleta do dia a dia e dos fundamentos; só a série histórica mudou de mão.

**O problema era de plano, não de código.** Medido em 12/11/2026: com
`range=max`, a brapi devolve histórico longo para PETR4 (6.659 pregões),
VALE3 (6.653) e ITUB4 (4.335), e responde HTTP 400 para os outros dez —
"O range não está disponível no seu plano… plano Pro (R$ 139,99/mês)". Ou
seja, **nenhum papel da carteira** tinha como passar de 63 pregões. Com
63 observações não há correlação confiável, não há janela de 252 para o
`score_reversao` e não há estimativa de volatilidade que se sustente.

**As três opções e por que esta:**

| opção | alcance | custo | risco |
|---|---|---|---|
| brapi Pro | tudo, mesma fonte | R$ 139,99/mês | nenhum técnico |
| Yahoo chart | 26 anos | zero | endpoint sem contrato |
| COTAHIST B3 | desde 1986, oficial | zero | **sem preço ajustado** |

O COTAHIST caiu pelo ajuste: o projeto inteiro calcula retorno sobre
`fechamento_ajustado`, e o arquivo da B3 traz preço cru — seria preciso montar
a série de proventos para recompor, o que é um projeto em si. Entre pagar e
aceitar um endpoint sem contrato, ficou o segundo, com a brapi mantida como
fonte viva: se o Yahoo sair do ar, a coleta diária continua e só o backfill
para.

**Conferido antes de adotar, contra os 64 pregões que já estavam no banco:**
fechamento e volume batem exatamente (diferença mediana 0,000%; maior desvio
0,46% num pregão). O ajustado **não** bate — 1,07% constante no MXRF11. Não é
erro de nenhuma das duas: o fator de ajuste depende da data de referência e de
quais proventos cada fonte considera.

**Daí a regra que vale a partir de agora: uma fonte por ticker.** Emendar
série ajustada de duas fontes cria um degrau no ponto da emenda — um retorno
que não existiu no mercado. Por isso a coluna `fonte` na tabela e o
`sobrescrever=True` do backfill do Yahoo: ele não completa buracos, refaz a
série inteira do ticker.

**O erro que isso custou, registrado porque é fácil repetir.** A primeira
execução usou `range=max`, que foi o que funcionou no teste com a brapi. O
Yahoo aceita o parâmetro, responde HTTP 200, mantém `interval: "1d"` na
resposta — e devolve dados **mensais**: 323 pontos de 2000 a 2026, todos em
dia 1 do mês. 3.565 linhas mensais entraram na tabela de pregões diários sem
nenhum erro, e dois dos dias que já existiam foram sobrescritos por barras
mensais. Só apareceu na conferência do resultado. Restaurado do backup.

A correção tem duas partes, e a segunda é a que importa: a janela passou a ser
pedida por `period1`/`period2` (que respeitam o diário — 6.742 pregões na
mesma BBAS3), e `_recusar_se_agregado()` agora confere o espaçamento mediano
entre as datas antes de devolver qualquer coisa. **A lição não é "usar o
parâmetro certo", é que resposta plausível e bem formada não é resposta
correta.** Dado agregado entrando como dado diário não dá erro em lugar
nenhum: vira média temporal silenciosa em todo cálculo seguinte.

**Resultado:** de 832 para 61.997 linhas. Por ticker, de 64 pregões para 673
(GARE11, o FII mais novo) a 6.742 (os papéis que existem desde 2000). O
`score_reversao` saiu de `64/252` para `252/252` em todos — a armadilha da
janela parcial, que fazia a WEGE3 andar 16,6 pontos num dia, deixou de
existir.

---

## 28/10/2026 — P2-1: a thread de coleta engole exceção, de propósito

**Decisão:** `rodar_ciclo_protegido()` captura `Exception` em volta do ciclo
inteiro, imprime o traceback e devolve ao loop, que continua. Engolir exceção
é quase sempre errado; aqui é a escolha certa, e pelo mesmo motivo que a torna
perigosa — **o ciclo é repetido**. Perder um ciclo custa uma hora de série.
Perder a thread custou sete semanas.

**O modo de falha que isso ataca não é "o programa quebrou", é "o programa
parece vivo".** A thread é `daemon=True` e o prompt `>>` segue respondendo a
`help`, `whitelistshow`, `pause`. Nada na tela diz que a coleta morreu. Em
28/10 o `SSLEOFError` das 13:46 derrubou a thread e o programa ficou assim até
alguém conferir o banco.

**Engolido e invisível não são a mesma coisa.** O traceback inteiro vai para a
tela, e dois ciclos falhados seguidos trocam o tom da mensagem — duas horas de
silêncio já não é azar de rede. `except Exception` não pega `KeyboardInterrupt`
nem `SystemExit`, então Ctrl-C continua encerrando; o `teste_21` trava isso,
para ninguém trocar por um `except:` pelado.

**O retry distingue o que adianta repetir.** Rede e 5xx repetem; 400, 401, 403
e 404 não. Repetir 401 três vezes não conserta token e ainda atrasa o ciclo —
pior, esconde o diagnóstico: "token não fornecido" num ticker enquanto outros
passam é limite de plano, e isso está escrito nas Restrições do ESTADO.md
justamente porque já confundiu antes. O 429 é caso à parte: a brapi limita 20
requisições **por minuto**, então o único retry que pode dar certo é esperar o
minuto inteiro.

**O timeout é a parte mais importante e a que não aparece.** Retry trata o
crash, que pelo menos deixa rastro. Sem timeout o risco é pior: conexão
pendurada trava a thread para sempre, sem erro, sem traceback, sem nada para
investigar depois. 30s é folgado para duas APIs que respondem em menos de 1s —
o número não está calibrado para performance, está para garantir que a thread
sempre volta.

**Token nunca entra em log, e a URL também não.** A brapi recebe o token na
query string, e mensagem de exceção do `requests` costuma trazer a URL
completa — foi exatamente assim que o token vazou. `esconder_tokens()` filtra
tudo que é impresso, no coletor e no traceback da guarda, e a chamada é
identificada no log por descrição ("cotação de PETR4"), nunca por URL. Não é
capricho de log bonito: o terminal vira print de tela, o print vira anexo, e o
anexo vira token público. **Isso não desfaz o vazamento de 28/10** — o token
antigo continua precisando ser trocado.

**Custo aceito:** com rede ruim, um ciclo pode levar ~2,5 min (13 tickers ×
2 APIs × 3 tentativas). O ciclo roda de hora em hora, então cabe. Se a
whitelist dobrar no P1-8, este número dobra e vale reconferir.

---

## 28/10/2026 — P1-14: a régua do prêmio é a Selic viva, e ela é gravada todo dia

**Decisão:** a flag `premio_negativo` compara o earnings yield contra a Selic
lida do banco (série 11 do SGS, anualizada em 252 pregões), e não contra a
constante `SELIC_REFERENCIA` de `faixas.py`. Em troca, toda exportação grava
num arquivo próprio — `f_referencia.csv`, append, uma linha por dia — qual
régua aquele snapshot usou.

**A alternativa recusada** era a constante fixa, e o argumento a favor dela era
forte: é exatamente o raciocínio do deflator de inflação (AFINAR-FAIXAS), onde
régua viva faria a nota se mexer todo mês sem a empresa ter mudado.

**Por que o caso é diferente.** O deflator entra numa NOTA, que é lida como
série e comparada consigo mesma ao longo do tempo. A flag não é nota — é uma
pergunta sobre o mundo de hoje: *esta ação paga mais que título público
agora?* Se o Copom sobe a Selic, a resposta muda de verdade, e uma régua
congelada daria a resposta errada com cara de certa. É o oposto do caso do
CAGR: lá o movimento era artefato da régua, aqui o movimento é o fato.

**O custo, e como foi pago.** Uma flag que muda sozinha mistura duas causas —
a ação ficou cara, ou a Selic subiu — e um gráfico de flags ao longo do tempo
não separa as duas depois. Por isso o `f_referencia.csv`: grava `selic_anual`,
a taxa diária crua, a data do ponto, a defasagem em dias e a fonte, mais a
`inflacao_referencia` do deflator. Sem isso a escolha seria irresponsável; com
isso o par (resultado, régua) fica guardado. É o mesmo problema que o
VERSAO-SCORE levanta para a metodologia, aplicado às constantes macro que a
metodologia usa.

**Defasagem não é motivo para recusar o ponto.** O BCB publica com dois ou três
dias de atraso e a coleta pode estar parada. Recusar por estar velha trocaria
uma régua de dois dias atrás por uma constante editada à mão semanas antes —
estritamente pior. A Selic é taxa de política: fica parada entre reuniões do
Copom, e os cinco últimos pontos do banco são o mesmo 0,050788. A defasagem
sai junto, em dias, para quem lê julgar.

**Medido:** a Selic viva de 26/10 deu **13,649989% a.a.** contra **13,65** da
constante — 0,00001 ponto de diferença, nenhuma flag mudou. Era o resultado
desejado: as duas réguas coincidem hoje, então dá para trocar sem que a série
futura pareça ter tido um degrau na troca.

**Anualização é composta:** `(1 + taxa_diária/100)^252 − 1`. Multiplicar por
252 daria 12,80% contra 13,65% — 0,85 ponto, suficiente para inverter a flag
de quem tem yield perto de 13%. Mesma aritmética do `acumular_taxa_diaria()`,
projetada para frente em vez de acumulada para trás.

**Fallback explícito:** sem série no banco, ou com taxa diária acima de 0,5% ao
dia (que seria Selic de 1.100% ao ano, portanto erro de dado), cai para
`faixas.SELIC_REFERENCIA` e grava isso em `selic_fonte`. Nunca devolve nulo —
sem régua a flag não existe, e apagar a coluna inteira é pior que usar a
constante.

**O `import indices` ficou dentro de `selic_para_premio()`, não no topo do
`analise.py`.** `indices.py` importa `coletor.py`, que importa `config.py`, que
levanta na hora se faltar token. No topo, isso faria o ranking inteiro — que só
lê o banco e não chama API nenhuma — parar de rodar durante uma troca de token,
que é justamente a pendência de segurança aberta no ESTADO.md. Import dentro de
função é feio; ranking que depende de token de API para ler o próprio banco é
pior.

**A flag não encosta no score.** Entra depois de o score estar calculado, não
mexe em peso, categoria nem ordenação, e não conta na cobertura. Misturá-la na
nota recriaria o `score_geral` que o P1-13 removeu. O `teste_09` trava isso:
calcula o mesmo ranking com Selic de 2% e de 40% e exige score idêntico.

**Pendência que isso cria:** `f_score.csv` ganhou `premio_selic_pp` e
`premio_negativo`, e o `f_referencia.csv` é arquivo novo. O Power BI não
enxerga coluna nova sozinha — a entrada logo abaixo, de 26/10, já avisava
exatamente disso. O `.PBIP` não foi tocado.

---

## 26/10/2026 — Campo vazio no CSV vira nulo, não string vazia

**Decisão:** a `fnLerBI` do Power BI troca `""` por `null` em todas as colunas,
logo depois de promover o cabeçalho, antes de qualquer conversão de tipo.

**Por quê:** descoberto do jeito caro. Depois de corrigir o tipo das colunas de
conferência de `f_tese`, o projeto parou de abrir, com
`PFE_XM_DATATYPE_CONVERSION_FAILED` nas 12 colunas. A mensagem dizia
`Valor: ''` — vazio. O `Csv.Document` devolve string vazia para célula vazia, e
string vazia não vira número nem data. Enquanto as colunas eram texto isso
passava despercebido.

Mas a razão de manter não é o erro: é que **campo vazio é ausência, não string
vazia**, e essa é a mesma regra que vale no `scoring.py` para indicador
faltante. Em DAX o nulo vira `BLANK()`, que `AVERAGE` ignora; a string vazia
seria um texto que nenhuma conta aceita.

**A segunda causa, que vale lembrar:** o `cache.abf` guardava os valores
antigos como texto, e ao abrir o engine tenta encaixá-los no schema novo em vez
de reimportar. Mudança de tipo em coluna que já tem dado pede o cache fora do
caminho. Roteiro no `POWERBI.md` §0.4.

**O que isso ensina para o futuro:** coluna que chega 100% vazia é tipada como
texto pela detecção automática, e **reimportar não re-detecta tipo de coluna
existente**. Ao acrescentar coluna ao `exportar_bi.py`, confira o tipo na
consulta antes de construir medida em cima. `f_transacao[taxas]` ainda está
assim.

---

## 26/10/2026 — Versiona-se o .PBIP; o .PBIX fica de fora

**Decisão:** o painel do Power BI entra no git no formato de pasta (`.PBIP`,
TMDL e JSON), e o arquivo único binário (`.PBIX`) fica no `.gitignore`, junto
com `cache.abf` e `localSettings.json`.

**Por quê:** os dois são o mesmo painel. Versionar ambos faz cada alteração
entrar duas vezes — uma legível, outra opaca — e deixa os formatos divergirem
em silêncio no dia em que só um for salvo. Com o `.PBIP`, uma mudança de medida
aparece no diff, que é o que permitiu fazer o resto desta sessão: editar o
painel por fora do Power BI e reverter com `git checkout` quando quebrou.

`cache.abf` é cache de dados que se regenera; `localSettings.json` guarda uma
assinatura presa a esta máquina e a este usuário, que em outro computador não
vale nada.

**O preço:** quem clonar o repositório abre o painel sem dados, porque
`exports/bi/` também é gerado e está fora do git. Rodar o `exportar_bi.py` e
apontar o parâmetro `PastaBI` resolve.

---

## 26/10/2026 — O Power BI lê CSVs exportados, não o banco direto

**Decisão:** o `exportar_bi.py` lê o SQLite e grava CSVs em `exports/bi/`, e o
Power BI lê a pasta. Nada de conector ODBC apontando para o `.db`.

**Por quê:** o motivo fraco é de instalação — o conector de SQLite não é nativo,
depende de driver de terceiros instalado com admin, e o Power BI desta máquina
é o da Microsoft Store, que roda em sandbox e costuma não enxergar o DSN.

O motivo forte é **onde as decisões ficam**. As regras do schema que já custaram
caro neste projeto moram em Python testado, não espalhadas em M e DAX dentro de
um .pbix: preço sai de `cotacoes_historicas` e nunca de `cotacoes`, data sai
sempre em ISO, e `f_indice` leva o `fator_diario` pronto para o CDI ser composto
com `PRODUCTX` em vez de somado com `SUM`.

**O `f_score.csv` é append, e isso é de propósito.** O score não existe no
banco, só é calculado na hora; cada execução congela o snapshot do dia. É o que
vai dar série ao score sem antecipar o `snapshots.py` do P1-4 — e quando o P1-4
existir, a fonte passa a ser a tabela. Rodar duas vezes no mesmo dia reescreve o
dia, não duplica, pela mesma lógica do `ja_tem_fundamento_hoje()`.

**O que isso cobra:** a exportação roda **depois** da coleta, e de novo sempre
que a metodologia do score mudar — senão o snapshot do dia fica numa régua que
não é mais a vigente. Aconteceu duas vezes em 26/10/2026.

---

## 26/10/2026 — Faixas absolutas interpoladas, não em degraus

**Decisão (P1-11):** as faixas da 7A viram **âncoras** e o meio é interpolado
em linha reta. As notas nas âncoras são exatamente as do PRD; o que muda é que
entre elas a nota varia de forma contínua. ROE 17,5 vira 90 em vez de 80.

**Por quê:** implementada ao pé da letra, a tabela cria penhascos. ROE 14,9
vale 55 e ROE 15,0 vale 80 — 25 pontos por 0,1 ponto de ROE, enquanto a mesma
variação no meio da faixa vale zero. Medido na carteira real, a ITUB4 estava a
2,38 p.p. de uma borda que valia 10 pontos de score.

Isso é ruim justamente para o O1. Acompanhando a empresa no tempo você não
conseguiria separar "a empresa mudou" de "a empresa cruzou uma linha
arbitrária" — e é para responder essa pergunta que os snapshots existem.

**O que isso não muda:** continua absoluto. A nota segue dependendo só do
valor do indicador, nunca de quem está na whitelist. O teste de aceite entra
seis tickers novos, incluindo extremos nos dois sentidos, e confere que a nota
da PETR4 não se move um décimo.

**Único ponto em que fui além da 7A:** onde o PRD diz "<X = 0" sem dizer onde
a reta encosta no zero, escolhi a âncora de baixo para a curva ficar contínua
em vez de criar um degrau novo. Vale para roe, roa, margem_liquida e os dois
CAGR, e está comentado no `faixas.py`.

---

## 26/10/2026 — Peso das categorias: 20% cada, e isso é provisório

**Decisão:** com margens virando categoria própria são cinco, e o PRD não diz
quanto cada uma vale nesse desenho. Adotei 20% para todas.

**Por quê:** é o default honesto quando não há base para preferir. Mas tem um
efeito que precisa ficar registrado: antes margens estava **dentro** de
rentabilidade, e as duas juntas valiam 25%. Com 20% cada, qualidade
(rentabilidade + margens) passa a valer **40%** do score — o oposto do motivo
da separação, que era tirar a dominância dessa categoria.

Agora a dominância é por decisão explícita e não por contagem de indicadores,
o que já é um ganho. Mas o número em si é meu, não do PRD.

**Medido:** a sensibilidade é menor do que eu esperava. Em quatro cenários de
peso (iguais, qualidade 25%, valor pesado, qualidade pesada), PETR4 fica em 1º
nos quatro e VALE3 em 10º nos quatro. O que muda é o meio da tabela — ISAE4 vai
de 6º para 2º no cenário "valor pesado". Então a escolha importa para decidir
entre papéis parecidos, não para o topo e o fundo.

---

## 26/10/2026 — Score de reversão: janela de 252, mínimo de 60, fechamento ajustado

**Decisão (P1-3):** o score de reversão passa a ler `cotacoes_historicas` em
vez de `cotacoes`, com janela fixa de 252 pregões, mínimo de 60 observações e
cálculo sobre o **fechamento ajustado**.

**Por que a troca de tabela era urgente:** `cotacoes` é a série de COLETA —
várias linhas por dia, só o preço do momento, e só nos dias em que o loop
rodou. Eram **7 observações** contra os 63 pregões reais que já existiam ao
lado. Na prática o sistema não enxergou a queda de 26/10: mostrava BBAS3 com
preço de R$ 22,20 (de 14/09) e nota de reversão 30,8, quando o papel estava a
R$ 17,47 na mínima de três meses.

**Por que o ajustado:** no dia do provento o preço cai sem a empresa ter
piorado. Com o fechamento cru, todo ex-dividendo entraria na conta como queda
— e o score de reversão existe justamente para medir queda.

**Por que 252 e 60:** 252 pregões é um ano de bolsa, a mesma janela da "máxima
e mínima de 52 semanas" que o mercado usa. Abaixo de 60 observações o range
não descreve distribuição nenhuma: com 20 pregões o último preço é quase
sempre a máxima ou a mínima, e a nota vira interruptor de 0 ou 100.

**Duas flags, não uma.** `dados_insuficientes` dispara abaixo de 60;
`janela_completa` só é verdadeira com 252. Hoje temos 63 pregões — passa do
mínimo e **falha a janela completa**, que é exatamente a situação que merece
aviso. Sem a segunda flag, 25% da janela passaria por série de um ano.

**Limitação que fica:** com 63 pregões a nota ainda é frágil. BBAS3 tira 100,0
porque está na mínima literal da janela. Não é erro de cálculo — é o que uma
janela curta permite dizer. O `63/252` no ranking existe para você não ler
esse 100 como se fosse de uma série anual.

---

## 26/10/2026 — Inaplicável é tratado como ausente, não como nota neutra

**Decisão:** no P1-12/P1-13, indicador que não se aplica ao setor sai do
cálculo e tem o peso redistribuído — o mesmo tratamento do dado faltante.
**Isto diverge da 7A.6 do PRD**, que pede "nota NEUTRA + flag `nao_aplicavel`".

**Por quê:** nota neutra continua sendo número inventado. Com 50 em segurança,
todo banco é puxado para o meio da escala por uma medida que ninguém fez — e
20% do score passa a ser preenchimento. A 7A.8 já define o mecanismo certo
("não pontuar, recalcular o peso sobre os disponíveis") para o dado ausente;
usar dois mecanismos para o mesmo problema só dobra o que precisa ser mantido.

A decisão original de 03/09 (nota neutra, nunca 0) nasceu do BBAS3 tirando 0,0
em segurança contra ITUB4 com 100. Excluir resolve isso igualmente bem — e sem
inventar o 50.

**O que preserva a comparabilidade:** as colunas `indicadores_usados`,
`indicadores_aplicaveis` e `categorias_usadas`. O score de um banco é média de
3 categorias e o da PETR4 de 5; isso agora está escrito na tabela em vez de
escondido. Se o número incomodar, é porque a informação por trás dele é mesmo
mais fina — e era isso que a nota neutra mascarava.

**Fácil de reverter** se preferir a letra do PRD: basta `_mascarar_nao_aplicaveis`
gravar 50 em vez de NaN.

---

## 26/10/2026 — Efeito colateral de ordenar P1-12/P1-13 antes do P1-11

**Registro, não decisão.** Tirar as financeiras do cálculo de dívida/PL deixou
a categoria segurança com **um indicador e cinco papéis**. Com min-max, isso
piorou o artefato que o P1-2 existe para corrigir: FIQE3 tira exatamente 0,0 e
WEGE3 exatamente 100,0, e a PETR4 desabou de 85,2 para 16,9 sem a empresa ter
mudado nada.

O número anterior era ruído (as financeiras alongavam a escala e faziam todo
mundo parecer seguro). O novo é artefato de amostra pequena. Nenhum dos dois é
medida.

**Isso é transitório e esperado:** o P1-11 troca min-max por faixa absoluta e
o problema desaparece — dívida/PL de 0,76 vira nota pela régua, não pela
companhia. Mas enquanto o P1-11 não chegar, **não use a coluna segurança para
decidir nada.**

Foi o preço de inverter a ordem. Valeu, porque o P1-11 agora entra num terreno
que já sabe o que é inaplicável e o que é ausente — mas o preço existe e está
aqui registrado.

---

## 26/10/2026 — BUG-01: o ranking rodava sobre o fundamento mais antigo

**O que era:** `carregar_fundamentos_mais_recentes()` escolhia a linha com
`MAX(data)`. A coluna `data` é texto em `dd/mm/aaaa`, e SQLite compara texto
caractere a caractere — então `'31/08/2026' > '14/09/2026'`, porque `'3' > '1'`.
Os dez tickers vinham pegando o registro de 31/08 em vez do de 14/09.

**Por que não apareceu antes:** não dava erro, não faltava linha, não havia
`NULL`. A consulta devolvia exatamente dez linhas, uma por ticker, com números
plausíveis. Só eram os números errados. É a falha que o `data_hora_iso` do P0-3
foi criado para evitar, numa consulta escrita antes dele existir.

**Impacto medido, e ele é menor do que parece:** só a categoria valuation mudou.
P/L e P/VP se movem com o preço todo dia; ROE, margens, CAGR e dívida/PL vêm de
balanço trimestral e eram idênticos nas duas datas. Maior diferença no
`score_geral` foi 0,9 ponto (ISAE4), e a ordem do ranking não mudou.

Isso não torna o bug inofensivo — só mostra que ele estava sendo mascarado por
duas semanas de distância entre os registros. Com a coleta rodando meses, as
duas datas se afastam e o erro cresce junto.

**O que ficou como defesa:** `test_analise.py`, seis testes sobre os
carregadores. Antes não existia nenhum, porque "escolher qual linha ler" não
parece lógica de cálculo — mas é a entrada de todo o cálculo. Dois dos testes
cobrem a virada de mês e a de ano, que é onde a comparação textual erra mais.
Conferido que a consulta antiga reprova no teste novo.

---

## 26/10/2026 — `scoring.py` não lê o banco

**Decisão:** no P1-1, em vez de mover o código inteiro, separar em duas
camadas: `scoring.py` recebe DataFrames e devolve DataFrames; `analise.py`
carrega do SQLite e orquestra.

**Por quê:** o bloco seguinte (P1-11 a P1-2) reescreve o miolo do cálculo, e o
CLAUDE.md pede teste com dados sintéticos e casos de borda em toda mudança de
lógica. Com o cálculo amarrado ao banco, conferir "ROE de 18% vira nota 80"
exige montar um banco temporário — foi o que precisei fazer no
`test_historico.py`, onde valeu a pena porque o que estava sob teste *era* a
gravação. Para uma fórmula, é maquinário demais.

Há também a questão de determinismo: teste que lê o `acoes.db` real muda de
resultado quando entram dados novos. Falha sem bug é o pior tipo de falha —
custa meia hora procurando defeito onde não tem.

**Não é padrão novo no projeto:** nove dos dez testes do `test_valuation.py` já
montavam DataFrame na mão e chamavam `normalizar()` direto. O P1-1 só terminou
de levar o código para onde o teste já estava.

**Custo aceito:** as assinaturas mudaram, então foi mais que recortar e colar.
Mitigado com `ranking_atual()` no `analise.py`, que mantém a chamada sem
argumentos para quem só quer o ranking.

**Alternativa descartada:** recorte-e-cole puro, com `scoring.py` lendo o banco.
Menor risco imediato, mas empurraria o atrito para as quatro tarefas seguintes.

---

## 26/10/2026 — O pregão do dia corrente nunca entra no histórico

**Decisão:** `salvar_cotacoes_historicas()` e `salvar_indices()` ignoram
qualquer ponto cuja data seja hoje (fuso da B3).

**Por quê:** a barra do dia em andamento vem inconsistente da brapi, e o
`INSERT OR IGNORE` nunca corrige uma linha já gravada — então um valor parcial
ficaria congelado errado para sempre, dentro de uma série que parece confiável.

Sintoma concreto que motivou, medido em 26/10/2026 às 17h43 (13 linhas já
tinham sido gravadas e precisaram ser removidas): o `^BVSP` aparecia com
amplitude de 20,98% no dia, contra 1,1%–1,7% nos três pregões anteriores.
Entre as ações, BBAS3 caía 29,33% e BBDC4 21,70% enquanto VALE3 subia 4,01% e
WEGE3 4,21% — padrão que nenhum crash de mercado produz. Os três FIIs, que
quase não oscilam, marcavam 6% a 9% de amplitude.

**Não é perda de informação:** o preço de hoje já está em `cotacoes`, que é a
série de coleta e existe justamente para isso. O histórico só precisa de
pregão fechado.

**Alternativa descartada:** gravar com `UPSERT` e deixar o dia seguinte
corrigir. Funcionaria, mas faria toda reexecução do backfill reescrever linhas
antigas — perderia a garantia simples de "rodar de novo não muda nada" e
abriria espaço para um dado ruim da fonte sobrescrever um dado bom.

---

## 26/10/2026 — `tipo` separa nível de índice de taxa diária

**Decisão:** a tabela `indices` guarda IBOV, Selic e CDI juntos, com uma
coluna `tipo` (`'preco'` ou `'taxa_diaria'`) em vez de tabelas separadas.

**Por quê:** são o mesmo formato (código, data, valor) com a mesma chave, mas
não se acumulam do mesmo jeito. Nível de índice rende por variação percentual
entre as pontas; taxa diária rende por produtório de (1 + valor/100). O `tipo`
é o que impede alguém de somar taxa diária achando que está certo — erro que
não estoura, só devolve número menor. Em 252 pregões a 0,0505% ao dia, somar
dá 12,73% e compor dá 13,57%; a tabela do `test_indices.py` mostra o erro
crescendo com o prazo.

**A taxa fica crua no banco**, como o BCB manda. Gravar acumulado obrigaria a
recalcular tudo a cada data inicial diferente e perderia o dado de origem.

**Selic e CDI vieram idênticos** nos 62 dias coletados (ambos 3,237%
acumulados). Mantidos os dois assim mesmo: custa duas linhas por dia e
protege o dia em que divergirem.

---

## 26/10/2026 — Histórico fica em tabela própria, não dentro de `cotacoes`

**Decisão:** criar `cotacoes_historicas` separada, em vez de gravar o histórico
da brapi dentro de `cotacoes`.

**Por quê:** são duas coisas diferentes com o mesmo nome. `cotacoes` é a série
de coleta: várias linhas por dia, só o preço do momento, hora granular de
propósito (sazonalidade intradiária). O histórico é um ponto por pregão, com
OHLC e fechamento ajustado, e sem hora. Juntar as duas obrigaria metade das
colunas a ficar nula em metade das linhas, e qualquer `GROUP BY ticker, data`
passaria a misturar as duas naturezas sem avisar.

**Efeito colateral:** quem for calcular retorno tem que saber qual tabela usar.
Regra: retorno e série temporal vêm de `cotacoes_historicas`; "preço agora" vem
de `cotacoes`.

---

## 26/10/2026 — O backfill de histórico é rotina, não script de uso único

**Decisão:** `backfill_historico.py` nasce reexecutável (`UNIQUE(ticker, data)`
+ `INSERT OR IGNORE`) e entra nas notas de operação como tarefa mensal. Difere
de `backfill_transacoes.py` e `migrar_datas_iso.py`, que rodaram uma vez.

**Por quê:** o plano free da brapi só entrega 3 meses, mas essa janela desliza
todo dia. Rodando periodicamente, a série no banco cresce além dos 3 meses e
buracos de coleta se fecham sozinhos — desde que o buraco ainda esteja dentro
da janela. É o que transforma um limite de plano em algo aproveitável a longo
prazo, sem pagar R$ 139,99/mês pelo Pro.

**O que isso custa:** se o projeto ficar parado mais de 3 meses, o pedaço que
passou da janela some para sempre neste plano. Em 26/10 o buraco de coleta de
14/09 ainda era recuperável; por volta de meados de dezembro não seria mais.

**Alternativa descartada:** yfinance, que dá anos de histórico de graça.
Descartada por ser dependência nova e fonte não-oficial. Decisão do usuário,
não limitação técnica — se a série curta incomodar, é para reabrir.

---

## 26/10/2026 — Data do histórico convertida no fuso da B3, não no da máquina

**Decisão:** `_data_do_ponto()` converte o epoch da brapi com
`ZoneInfo("America/Sao_Paulo")` explícito, em vez de `datetime.fromtimestamp()`
puro.

**Por quê:** a brapi manda a meia-noite de São Paulo (03:00 UTC). Com o fuso da
máquina, dá o dia certo aqui e em UTC — mas erra por um dia em qualquer fuso a
oeste de UTC-3, onde 03:00 UTC ainda é a véspera. Como a data é parte do
`UNIQUE`, o erro não apareceria como exceção: apareceria como linha duplicada
e retorno calculado errado.

**Dívida aceita:** `FUSO_B3` agora existe em `main.py` e em `banco.py`. Não
centralizei para não refatorar `main.py` fora da tarefa. Se um terceiro arquivo
precisar, vale mover para `paths.py`.

---

## 26/10/2026 — `adjustedClose` ausente vira NULL, não cópia do fechamento

**Decisão:** quando a API não manda o fechamento ajustado, gravar NULL.

**Por quê:** copiar o fechamento cru pareceria razoável e seria errado em
silêncio — esconderia proventos não contabilizados dentro de um número que diz
contabilizá-los. NULL deixa o buraco visível para quem for calcular retorno.
Na primeira carga, 422 das 819 linhas tinham ajustado diferente do fechamento,
ou seja, o campo carrega informação de verdade e não é decorativo.

**Vale lembrar:** o Ibovespa é índice de retorno total. Comparar ação contra
IBOV usando `fechamento` em vez de `fechamento_ajustado` subestima a ação em
todo dividendo pago. Para os FIIs da carteira, onde quase todo o retorno é
provento, o erro seria grosseiro.

---

## 04/09/2026 — Teto no earnings yield para evitar outlier de P/L quase zero

Decisao: earnings_yield capado em 1.0 (equivalente a P/L=1). Acima disso,
o valor e clampeado, nao descartado.
Por que: P/L positivo proximo de zero (ex.: 0.05) gera yield gigante (20.0)
que e legitimo mas distorce a normalizacao min-max de todo o universo.
Nao aplicado ainda a book-to-market (pvp) - fica pendente, mesmo problema
pode ocorrer com PVP proximo de zero. Ver P1-2 (winsorizacao substitui isso
de forma mais geral).

## 03/09/2026 — Metodologia de score: absoluto vs relativo

**Decisão:** rentabilidade, margens, crescimento e segurança passam a usar
faixas absolutas. Só valuation permanece relativo ao universo.

**Por quê:** o score era 100% relativo (min-max contra os tickers da
whitelist). Isso torna a comparação histórica impossível — se PETR4 tira 76
hoje e 62 em dezembro, não dá para saber se a empresa piorou ou se entraram
papéis melhores na lista. Como o objetivo O1 do produto é justamente comparar
scores no tempo (snapshots), a régua não pode se mexer junto com o universo.

Efeito colateral importante: ao ampliar a whitelist de 10 para 30 tickers,
todo o histórico anterior viraria incomparável. Com faixas absolutas, não vira.

**Alternativa descartada:** manter tudo relativo e normalizar os snapshots
retroativamente a cada mudança de universo. Complexo, e ainda assim não
resolve — a nota passaria a depender de uma decisão de composição de lista.

---

## 03/09/2026 — P/L e P/VP viram earnings yield e book-to-market

**Decisão:** usar `1/pl` (E/P) e `1/pvp` (B/P), ambos "maior melhor", em vez
de tratar valores negativos como caso especial.

**Por quê:** ranquear P/L negativo coloca empresas com prejuízo abaixo do
menor P/L positivo — quando na verdade são as mais caras. O inverso ordena
corretamente em todo o domínio, sem nenhum `if` no código. Ganho extra:
permite comparar duas empresas com prejuízo entre si (yield levemente negativo
é diferente de yield muito negativo).

É a solução padrão do mercado para esse problema, não um workaround.

**Alternativa descartada:** clamp de negativos para o pior valor. Funciona,
mas perde a ordenação entre as empresas com prejuízo e exige caso especial.

---

## 03/09/2026 — score_geral removido

**Decisão:** parar de calcular `score_geral = 0.6*fundamentalista + 0.4*preco`.
Ficam duas colunas independentes.

**Por quê:** as regras de sinal (RF-07) já usavam os dois scores separadamente,
então o composto não era consumido por nada. Ele só misturava "empresa boa" com
"caiu recentemente" num número único que esconde qual dos dois está falando.

Descoberta ao revisar: 0.6×25% (valuation) + 40% (preço) = 55% do score final
era alguma forma de "está barato". Um viés de valor muito mais agressivo do que
o desenho aparentava.

---

## 03/09/2026 — score_preco renomeado para score_reversao

**Decisão:** trocar o nome e documentar a natureza da aposta.

**Por quê:** a métrica não mede se a ação está barata, mede se ela caiu. Uma
ação pode cair 40% e ficar mais cara, se o lucro caiu 60%. O nome antigo
sugeria valuation e induzia leitura errada — exatamente o tipo de erro que
gera decisão ruim olhando um dashboard bonito.

Vale saber: é uma aposta contrária deliberada. A literatura de fatores
(Asness, Moskowitz, Pedersen) aponta na direção oposta — valor combinado com
momentum positivo tende a funcionar melhor que comprar o que está caindo.
Mantido como fator informativo, com o trade-off explícito.

---

## 03/09/2026 — margem_bruta sai do score

**Decisão:** manter a coluna no banco, remover do cálculo.

**Por quê:** é o indicador mais dependente de setor do conjunto — 25% é ótimo
para varejo e péssimo para software. Sem ajuste setorial, não informa nada
comparável entre VALE3 e ITUB4. Só adiciona ruído.

---

## 03/09/2026 — margens separadas de rentabilidade

**Decisão:** virar categoria própria.

**Por quê:** estavam juntas, dando 6 dos 11 indicadores a uma única categoria.
Ela dominava o score fundamentalista por peso de contagem, não por decisão
deliberada.

---

## 03/09/2026 — financeiras não pontuam alavancagem, ROA e margens

**Decisão:** nota neutra + flag `nao_aplicavel`, nunca 0.

**Por quê:** alavancagem é o modelo de negócio de um banco, não um defeito.
ROA de banco é estruturalmente baixo (1–2% é normal). Banco não tem EBITDA no
sentido usual. O Piotroski F-Score explicitamente não se aplica a bancos,
seguradoras e REITs pelo mesmo motivo.

Sintoma concreto que motivou: BBAS3 tirou 0.0 em segurança no ranking, contra
ITUB4 com 100 — ruído puro entrando na ordenação, com metade da carteira sendo
financeira.

**Alternativa descartada:** z-score dentro do setor (como faz a MSCI). Correto
em princípio, mas com 10–30 papéis não há massa — 2 ou 3 ações por setor não
formam distribuição. Fica para quando o universo comportar.

---

## 03/09/2026 — CAGR de lucro com cap e descarte

**Decisão:** cap em 30%; descartar com flag se o lucro do ano-base for ≤ 0.

**Por quê:** se o ano-base teve lucro perto de zero, o CAGR explode (+800%) ou
fica indefinido. Empresa que saiu de R$1mi para R$50mi aparece como crescimento
espetacular quando só normalizou.

---

## 03/09/2026 — faixas ancoradas ao custo de capital brasileiro

**Decisão:** não copiar faixas de tabela americana. Guardar
`SELIC_REFERENCIA` e `INFLACAO_REFERENCIA` em `config_scoring`.

**Por quê:** ROE de 12% nos EUA é aceitável; no Brasil, com Selic de dois
dígitos, é uma empresa que rende menos que título público sem o risco de ação.
CAGR nominal de 4% com inflação de 4,5% é encolhimento real.

Pendência registrada como Q8 no PRD: definir gatilho de revisão das faixas.

---

## 03/09/2026 — taxas em transacoes; IR fora

**Decisão:** a coluna `taxas` guarda apenas corretagem e emolumentos (custo por
operação). IR não entra em `transacoes`.

**Por quê:** IR sobre ações no Brasil não incide por operação — incide sobre o
resultado consolidado do mês, com compensação de prejuízo anterior e isenção
até R$20 mil de vendas no mês. Não existe "o IR desta venda". Um campo de IR
por linha modelaria errado: criaria um número que não significa nada sozinho.

Quando for implementado, vira apuração mensal separada, derivada de
`transacoes` — nunca gravada na transação em si.

---

## 02/09/2026 — .env com caminho explícito via paths.py

**Decisão:** `load_dotenv(RAIZ_PROJETO / ".env")` + erro imediato se algum
token vier vazio.

**Por quê:** o `.env` foi parar em `exports/` durante manutenção de arquivos e
o dotenv não avisa quando não encontra — apenas retorna tokens `None`
silenciosamente. O `requests` então descarta o parâmetro `token=None` sem erro,
e a API responde como se a chamada fosse anônima. Resultado: horas depurando um
"erro de API" que era um arquivo fora do lugar.

A falha rápida transforma isso num erro claro no momento do import.

---

## 02/09/2026 — data_hora_iso como coluna nova, não substituição

**Decisão:** adicionar `data_hora_iso` (e `data_operacao_iso`) ao lado das
colunas existentes, mantendo o formato `%d/%m/%Y` intacto.

**Por quê:** trocar o formato quebraria `ja_tem_fundamento_hoje()`, que compara
string exata contra `hoje()`. Adicionar é reversível e não quebra nada.

Hora mantida granular de propósito: permite analisar sazonalidade intradiária
(preço de manhã vs tarde) no futuro.

---

## 01/09/2026 — fazer_backup() com throttle diário

**Decisão:** no máximo um backup por dia, não um por execução. Sem rotação ou
limite de quantidade ainda.

**Por quê:** `criar_tabelas()` roda a cada start de `main.py` e
`gerenciar_posicoes.py`. Sem throttle, seriam vários backups idênticos por dia.

**Efeito colateral a lembrar:** se você já rodou algo hoje, o backup do dia já
foi "gasto" — antes de mudança de schema, fazer backup manual explícito.

---

## 01/09/2026 — transacoes é append-only; posicoes segue derivada

**Decisão:** `transacoes` guarda o histórico imutável. `posicoes` continua
existindo como tabela materializada, em vez de ser calculada on-the-fly.

**Por quê:** simplicidade de leitura no dashboard. Recalcular preço médio a
partir de todo o histórico a cada consulta é desnecessário nesta escala.
---

## Crescimento é pontuado em termos reais, não nominais (26/10/2026)

**Decisão:** os dois CAGR são deflacionados pela inflação antes de pontuar.
`INFLACAO_REFERENCIA` passou de 4,5 (chutado, e sem uso em cálculo nenhum)
para **5,30%** — o IPCA médio anualizado de 5 anos, medido na série 433 do
SGS/BCB: 29,47% acumulado entre out/2021 e set/2026.

**Por quê:** a régua nominal premiava repasse de preço. Empresa cuja receita
subiu 5,30% ao ano — exatamente a inflação, portanto parada em termos reais —
tirava **56,5** de nota. A própria seção 7A.2 do PRD chama isso de
encolhimento. O sintoma visível era a categoria ter parado de discriminar:
6 de 9 tickers acima do teto de 15% no CAGR de receita, 5 de 9 no de lucro,
e 22% de todas as notas de categoria exatamente em 100,0.

**Por que deflacionar o indicador em vez de subir as âncoras.** As duas contas
dão o mesmo número — conferido, diferença abaixo de 0,1 ponto. A escolha é de
onde a inflação entra:

- deflacionando, a tabela de âncoras continua dizendo uma relação econômica
  ("15% real = 100"), e revisar a inflação mexe numa constante;
- inflando as âncoras, a tabela vira `(21.09, 100.0)`, que não diz nada
  sozinho, e toda revisão de inflação é uma edição do `FAIXAS` — justamente o
  arquivo que o P1-11 criou para ser estável.

O custo é que o CAGR usado no score deixa de bater com o que se lê no
Investidor10. O valor nominal continua no banco, intacto.

**Descartada:** esticar o teto para 25% sem âncora econômica. Medido, tira os
empates no topo mas deixa a amplitude igual à de antes (83,8 contra 83,3) —
comprime embaixo o que descomprime em cima. Troca um artefato por outro.

**Por que o deflator é fixo e não puxado do BCB a cada rodada.** Medido na
carteira real: variar o deflator de 4,50% a 7,05% — a faixa inteira que o IPCA
de 5 anos percorreu nos últimos 17 anos — move o `score_fundamentalista` em no
máximo **4,3 pontos**, e não muda a ordem do ranking entre 4,50% e 5,89%. Como
a precisão não compensa, vale a simplicidade: um deflator dinâmico faria a nota
se mexer todo mês sem a empresa ter mudado, que é exatamente o ruído que o
P1-11 acabou de remover. Pendência Q8 do PRD: revisar quando o IPCA de 5 anos
sair da faixa de 4,5% a 6,5%.

**Efeito medido:** notas de categoria em 100,0 caíram de 22% para 15%; a
amplitude de crescimento subiu de 83,3 para 91,9; uma troca de posição no
ranking (ISAE4 passou a ITUB4). Foi barato fazer agora porque o `snapshots.py`
ainda não existe — não há histórico de score para invalidar. Depois que existir
e acumular meses, trocar a régua passa a custar caro.

**Limitação conhecida:** não sabemos a janela exata que a BolsAI usa no CAGR de
5 anos, então o deflator é aproximado. Um erro de um ano na janela vale 1 a 2
pontos de nota — irrelevante, pela medição de sensibilidade acima.

---

## P1-2: a escala relativa virou z-score com CDF, não min-max (26/10/2026)

**Decisão:** `normalizar()` (min-max) foi substituída por `nota_relativa()`:
winsoriza em p5/p95, calcula o z-score sobre o já winsorizado e mapeia de
volta para 0–100 pela CDF da normal padrão. Vale só no valuation, a única
categoria relativa.

**Por quê:** o min-max tinha um defeito estrutural. O pior colocado tirava
**exatamente 0** e o melhor **exatamente 100**, sempre, fossem quais fossem os
números — então dois tickers quase empatados na ponta apareciam a 100 pontos
de distância, e um único outlier esticava a régua e espremia todos os outros
no meio. Isso é artefato de escala, não informação.

**Por que CDF e não corte linear em ±2 desvios.** O z-score não tem limite e a
escala precisa ter, então falta um mapeamento. Cortar em ±2 e esticar
linearmente é mais simples, e com os 10 tickers de hoje as duas opções dão o
mesmo resultado — ninguém passa de 2 desvios. Mas com a whitelist em 30 (P1-8)
todo mundo além de 2 desvios voltaria a empatar em 0 e 100 exatos, que é
exatamente o artefato que este item veio remover. A CDF nunca chega às pontas.

Usar a CDF **não** afirma que o indicador é normalmente distribuído. Ela entra
como função de achatamento monótona e limitada: preserva a ordem e devolve
algo que se lê como percentil. Nota 96 quer dizer "mais barato que ~96% do
universo", não "está a tantos desvios numa normal".

Veio do `math.erf` da biblioteca padrão, para não puxar o scipy por uma função
só.

**Limitação medida, e vale conhecer:** a winsorização p5/p95 quase não faz
efeito com 10 tickers. Não é defeito da implementação, é aritmética de
percentil — com n pequeno, p95 cai *entre* o extremo e o vizinho dele, não
dentro do grupo. Medido: um outlier de 900 numa série de 10 é puxado só até
503; numa de 30, até 37,6. Nenhum percentil resolve isso com 10 pontos.

Na prática o valuation está protegido por outra coisa: `LIMITE_YIELD` (1,0) e
`LIMITE_BOOK_TO_MARKET` (5,0) cortam a métrica em
`adicionar_metricas_valuation()`, antes de chegar na escala. A winsorização é
a segunda linha de defesa e só passa a valer de verdade quando a whitelist
crescer. Está registrado no `teste_35`, que **falha se ela começar a morder** —
aí o comentário é que estará desatualizado.

**Efeito medido nas pontas:**

    earnings_yield    VALE3    0,00 -> 4,35     PETR4  100,00 -> 96,03
    book_to_market    WEGE3    0,00 -> 6,65     BBAS3  100,00 -> 96,12

A ordem do ranking não mudou. As notas de valuation dos 10 mudaram.
