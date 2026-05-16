# Transparencia Database — Schema Profile

**Database:** `transparencia`  
**Host:** localhost:5432  
**Generated:** 2026-05-16  
**Purpose:** Reference for Text-to-SQL benchmark dataset curation  

All tables belong to `exercicio = 2025` (single-year snapshot). The 27–28 municipalities are all in the Campos das Vertentes / São João del-Rei region of Minas Gerais, Brazil.

---

## Table of Contents

1. [fato_despesa](#fato_despesa)
2. [fato_receita](#fato_receita)
3. [fato_licitacao](#fato_licitacao)
4. [fato_lancamento](#fato_lancamento)
5. [fato_orcamento_despesa](#fato_orcamento_despesa)
6. [fato_orcamento_receita](#fato_orcamento_receita)
7. [dim_contrato](#dim_contrato)
8. [dim_empenho_subempenho](#dim_empenho_subempenho)
9. [dim_item_despesa](#dim_item_despesa)
10. [dim_item_licitacao](#dim_item_licitacao)
11. [dim_nota_fiscal](#dim_nota_fiscal)
12. [dim_unidade_gestora](#dim_unidade_gestora)
13. [Foreign Key Relationships](#foreign-key-relationships)
14. [Known Data Quality Issues](#known-data-quality-issues)

---

## fato_despesa

**Row count:** 166,793  
Central expense (empenho) fact table. One row per expense record per municipality.

### Columns

| Column | Type | Nullable | % Null |
|--------|------|----------|--------|
| id | bigint | NO | 0.0% |
| municipio | text | NO | 0.0% |
| exercicio | integer | NO | 0.0% |
| unidade_gestora_id | text | NO | 0.0% |
| empenho | text | YES | 0.0% |
| tipo | text | YES | 0.0% |
| data_do_empenho | date | YES | 0.0% |
| data_de_liquidacao | date | YES | 14.1% |
| data_de_pagamento | date | YES | 16.6% |
| unidade | text | YES | 0.0% |
| funcao | text | YES | 0.0% |
| subfuncao | text | YES | 0.0% |
| programa | text | YES | 0.0% |
| projeto_atividade | text | YES | 0.0% |
| categoria_economica | text | YES | 0.0% |
| fonte_de_recurso | text | YES | 0.0% |
| co_tce | text | YES | 0.0% |
| co_aux | text | YES | 0.0% |
| valor | numeric | YES | 0.0% |
| credor | text | YES | 0.0% |
| cargo | text | YES | 0.0% |
| historico | text | YES | 0.0% |
| licitacao | text | YES | 0.0% |
| modalidade | text | YES | 0.0% |
| requisicao_de_compra | text | YES | 0.0% |

### Low-cardinality TEXT columns (all distinct values)

**tipo** (4 distinct):
- `'EE - Empenho Estimativo'`
- `'EG - Empenho Global'`
- `'EO - Empenho Ordinário'`
- `'OP - Ordem de Pagamento'`

**co_tce** (12 distinct):
```
'0000  - SEM ACOMPANHAMENTO'
'1001  - ENSINO 25%'
'1002  - SAÚDE 15%'
'1070  - FUNDEB 70%'
'1111  - BEN. PREVID. EXECUTIVO-PLANO PREVIDENCIÁRIO'
'3101  - IDENTIFICAÇÃO DAS TRANSFERÊNCIAS DA UNIÃO PARA ENFRENTAMENTO À CALAMIDADE PÚBLICA'
'3110  - TRANSF. UNIÃO EMENDAS PARLAMENTARES INDIVIDUAIS'
'3120  - TRANSF. UNIÃO EMENDAS PARLAMENTARES DE BANCADA'
'3130  - IDENTIFICAÇÃO DAS TRANSFERÊNCIAS DA UNIÃO DECORRENTES DE EMENDAS PARLAMENTARES DE COMISSÃO'
'3210  - TRANSF.ESTADO EMENDAS PARLAMENTARES INDIVIDUAIS'
'3220  - TRANSF.ESTADO EMENDAS PARLAMENTARES BANCADA'
'7000  - TRANSF.UNIÃO EMENDAS PARLAMENTARES NÃO IMPOSITIVAS'
```

**municipio** (27 distinct):
```
Alfredo Vasconcelos, Antônio Carlos, Capela Nova, Caranaíba, Carandaí, Carrancas,
Conceição da Barra de Minas, Coronel Xavier Chaves, Desterro de Entre Rios,
Dores de Campos, Ijaci, Ingaí, Itumirim, Itutinga, Lagoa Dourada, Luminárias,
Madre de Deus de Minas, Nazareno, Piedade do Rio Grande, Prados, Resende Costa,
Ressaquinha, Ritápolis, Santa Cruz de Minas, São João del Rei, São Tiago, Tiradentes
```

### High-cardinality TEXT columns (top 5 by frequency)

**funcao** (45 distinct) — NOTE: accent variants exist (see Data Quality Issues):
```
'10 - SAÚDE'           26,820
'10 - SAUDE'           25,351
'12 - EDUCAÇÃO'        16,692
'04 - ADMINISTRAÇÃO'   15,940
'12 - EDUCACAO'        12,911
```

**subfuncao** (126 distinct) — top 5:
```
'122 - ADMINISTRACAO GERAL'    38,953
'301 - ATENCAO BASICA'         20,199
'361 - ENSINO FUNDAMENTAL'     12,507
'244 - ASSISTENCIA COMUNITARIA' 5,639
'365 - EDUCACAO INFANTIL'       5,304
```

**categoria_economica** (552 distinct) — top 5:
```
'3.3.90.30.00 - MATERIAL DE CONSUMO'                                29,744
'3.1.90.11.00 - VENCIMENTOS E VANTAGENS FIXAS - PESSOAL CIVIL'      23,373
'3.1.90.13.00 - OBRIGAÇÕES PATRONAIS'                               21,076
'3.3.90.39.00 - OUTROS SERVIÇOS DE TERCEIROS - PESSOA JURÍDIC'      19,868
'3.3.90.14.00 - DIÁRIAS - CIVIL'                                    13,438
```

**fonte_de_recurso** (121 distinct) — top 5:
```
'1.500.000 - RECURSOS NÃO VINCULADOS DE IMPOSTOS'         123,317
'1.869.000 - OUTROS RECURSOS EXTRAORÇAMENTÁRIOS'            6,046
'1.600.000 - TRANS.FUNDO A FUNDO SUS FEDERAL BLOCO MANUTEN' 5,193
'1.540.000 - FUNDEB IMPOSTOS E TRANSFERÊNCIAS DE IMPOSTOS'  4,730
'1.621.000 - TRANS.FUNDO A FUNDO SUS GOVERNO ESTADUAL'      3,804
```

**credor** (high cardinality) — top 5 (NOTE: format includes CPF/CNPJ, see Data Quality Issues):
```
'PREFEITURA M DE D DE ENTRE RIOS - CPF/CNPJ: 20.356.762/0001-32'          2,392
'I.N.S.S. - CPF/CNPJ: 29.979.036/0001-40'                                 2,385
'SERVIDORES PUBLICOS MUNICIPAIS - CPF/CNPJ: 17.749.912/0001-63'            2,196
'FOLHA DE PAGAMENTO - CPF/CNPJ: 17.749.896/0001-09'                        2,091
'FOLHA DE PAGAMENTO SERVIDORES MUNICIPAIS - CPF/CNPJ: 18.244.400/0001-08'  2,085
```

**unidade** (515 distinct) — top 5:
```
'04.001.000 - FUNDO MUNICIPAL DE SAUDE'    6,511
'02.005.002 - FUNDO MUNICIPAL DE SAÚDE'    5,592
'88.888.000 - EXTRA-ORCAMENTARIA'          4,679
'02.015.001 - SECRETARIA DE EDUCAÇÃO'      3,728
'02.007.001 - FUNDO MUNICIPAL DE SAUDE'    3,402
```

**modalidade** (1,059 distinct) — top 5 (free-text embedding licitacao reference):
```
'' (empty)                           111,599
'Pregão - 00012025'                    1,068
'Adesão a Registro de Preços - 00012025' 1,029
'Pregão - 00272024'                      940
'Pregão - 00022025'                      839
```

### Numeric columns

**valor:**
- Min: 0.01 | Max: 8,400,000.00 | Avg: 9,140.54
- P25: 300.00 | P75: 4,737.60

### Date columns

| Column | Min | Max | NULLs |
|--------|-----|-----|-------|
| data_do_empenho | 2025-01-01 | 2025-12-31 | 0 |
| data_de_liquidacao | 2024-12-20 | 2025-12-31 | 23,551 (14.1%) |
| data_de_pagamento | 2025-01-02 | 2025-12-31 | 27,632 (16.6%) |

---

## fato_receita

**Row count:** 2,502  
Revenue collection records per municipality.

### Columns

| Column | Type | Nullable | % Null |
|--------|------|----------|--------|
| id | bigint | NO | 0.0% |
| municipio | text | NO | 0.0% |
| exercicio | integer | NO | 0.0% |
| unidade_gestora_id | text | NO | 0.0% |
| data | date | YES | 0.0% |
| tipo_de_minuta | text | YES | 0.0% |
| id_receita | text | YES | 0.0% |
| nome | text | YES | 0.0% |
| fonte_de_recursos | text | YES | 0.0% |
| co_tce | text | YES | 0.0% |
| co_aux | text | YES | 0.0% |
| historico | text | YES | 0.0% |
| valor | numeric | YES | 0.0% |

### Low-cardinality TEXT columns

**tipo_de_minuta** (2 distinct):
- `'Arrecadação'`
- `'DE'`

**municipio** (28 distinct — note: includes Barroso which is absent from fato_despesa):
```
Alfredo Vasconcelos, Antônio Carlos, Barroso, Capela Nova, Caranaíba, Carandaí,
Carrancas, Conceição da Barra de Minas, Coronel Xavier Chaves, Desterro de Entre Rios,
Dores de Campos, Ijaci, Ingaí, Itumirim, Itutinga, Lagoa Dourada, Luminárias,
Madre de Deus de Minas, Nazareno, Piedade do Rio Grande, Prados, Resende Costa,
Ressaquinha, Ritápolis, Santa Cruz de Minas, São João del Rei, São Tiago, Tiradentes
```

### High-cardinality TEXT columns (top 5)

**nome** (744 distinct):
```
'IMPOSTO SOBRE A PROPRIEDADE PREDIAL E TERRITO'   119
'TRANSFERÊNCIAS DE RECURSOS DO BLOCO DE MANUTE'    98
'IMPOSTO SOBRE SERVIÇOS DE QUALQUER NATUREZA -'    92
'TAXA DE FISCALIZAÇÃO DE FUNCIONAMENTO - TFF -'    68
'COTA-PARTE DO IPI - MUNICÍPIOS - PRINCIPAL'       54
```

**fonte_de_recursos** (52 distinct):
```
'1.500.000 - RECURSOS NÃO VINCULADOS DE IMPOSTOS'   745
'1.869.000 - OUTROS RECURSOS EXTRAORÇAMENTÁRIOS'    535
'1.501.000 - OUTROS RECURSOS NÃO VINCULADOS'        387
'1.600.000 - TRANS.FUNDO A FUNDO SUS FEDERAL BLOCO MANUTEN'  98
'1.621.000 - TRANS.FUNDO A FUNDO SUS GOVERNO ESTADUAL'       57
```

### Numeric columns

**valor:**
- Min: -556,554.38 | Max: 3,666,901.65 | Avg: 54,704.59
- P25: 41.71 | P75: 7,851.84
- Note: negative values exist (reversals/adjustments)

### Date columns

| Column | Min | Max | NULLs |
|--------|-----|-----|-------|
| data | 2025-01-02 | 2025-12-31 | 0 |

---

## fato_licitacao

**Row count:** 5,888  
Public procurement (bidding) process records.

### Columns

| Column | Type | Nullable | % Null |
|--------|------|----------|--------|
| id | bigint | NO | 0.0% |
| municipio | text | NO | 0.0% |
| exercicio | integer | NO | 0.0% |
| unidade_gestora_id | text | NO | 0.0% |
| numero_do_processo | text | YES | 0.0% |
| modalidade | text | YES | 0.0% |
| tipo | text | YES | 0.0% |
| objeto | text | YES | 0.0% |
| valor | numeric | YES | 1.1% |
| situacao | text | YES | 0.0% |
| data_abertura | date | YES | 1.0% |
| data_edital | date | YES | 50.7% |
| data_homologacao | date | YES | 0.8% |
| data_julgamento | date | YES | 44.4% |
| data_adjudicacao | date | YES | 18.5% |
| data_publicacao | date | YES | 61.6% |
| data_aditivo | date | YES | 61.8% |
| prazo_de_execucao | text | YES | 0.0% |

### Low-cardinality TEXT columns

**modalidade** (9 distinct):
```
'Adesão a Registro de Preços'
'Carta Convite'
'Concorrência'
'Concurso'
'Dispensa'
'Inexigibilidade'
'Leilão'
'Pregão'
'Tomada de Preços'
```

**tipo** (5 distinct):
```
'' (empty)
'Maior Lance ou Oferta'
'Melhor Técnica'
'Menor Preço'
'Técnica e Preço'
```

**situacao** (28 distinct — free-text with structured prefixes): The two main normalized values are `'Em andamento'`, `'Finalizado'`, and `'Irá ocorrer'`; the remaining 25 values begin with `': '` followed by a descriptive reason (cancellation, annulment, desert, failed, etc.).

**prazo_de_execucao** (87 distinct) — top 5:
```
'12 Meses '   3,453
'3 Meses '      209
'' (empty)      197
'30 Dias'       168
'90 Dias'       164
```

### Numeric columns

**valor:**
- Min: -13,780.20 | Max: 99,898,938.19 | Avg: 704,497.87
- P25: 11,435.00 | P75: 216,000.00
- NULLs: 65 (1.1%)
- Note: negative values exist

### Date columns

| Column | Min | Max | NULLs |
|--------|-----|-----|-------|
| data_abertura | 0225-05-27* | 2026-04-16 | 60 (1.0%) |
| data_edital | 2017-07-08 | 2026-05-13 | 2,984 (50.7%) |
| data_homologacao | 2008-01-15 | 2026-04-23 | 50 (0.8%) |
| data_publicacao | 2017-07-08 | 2026-05-29 | 3,628 (61.6%) |
| data_julgamento | — | — | 2,613 (44.4%) |
| data_adjudicacao | — | — | 1,087 (18.5%) |
| data_aditivo | — | — | 3,636 (61.8%) |

*`0225-05-27` is a data entry error (year 225 instead of 2025).

---

## fato_lancamento

**Row count:** 827,483  
Bank statement ledger entries (cash book). Largest table by row count.

### Columns

| Column | Type | Nullable | % Null |
|--------|------|----------|--------|
| id | bigint | NO | 0.0% |
| municipio | text | NO | 0.0% |
| exercicio | integer | NO | 0.0% |
| unidade_gestora_id | text | NO | 0.0% |
| data | date | YES | 0.0% |
| numero | text | YES | 0.0% |
| cheque | text | YES | 0.0% |
| receita_ou_despesa | text | YES | 0.0% |
| descricao | text | YES | 0.0% |
| deposito | numeric | YES | 0.0% |
| retirada | numeric | YES | 0.0% |
| saldo | numeric | YES | 0.0% |

### Text columns

**receita_ou_despesa** (207 distinct): Stores a numeric account code (e.g., `'17199901'`, `'13110101'`) or empty string `''`. This is a revenue/expense classification code, not a simple binary flag.

**descricao** (high cardinality) — top 5:
```
'TRANSFERÊNCIA ENTRE FONTES DE UMA RETENÇÃO'  176,090
'REMUNERAÇÃO DE DEPÓSITOS BANCÁRIOS - PRINCIPA' 39,819
'IMPOSTO SOBRE A PROPRIEDADE PREDIAL E TERRITO' 28,465
'FOLHA DE PAGAMENTO'                            18,065
'TAXAS PELA PRESTAÇÃO DE SERVIÇOS EM GERAL - D' 13,615
```

### Numeric columns

**deposito:**
- Min: 0.00 | Max: 12,666,356.65 | Avg: 6,878.74
- P25: 0.00 | P75: 151.38

**retirada:**
- Min: 0.00 | Max: 12,666,356.65 | Avg: 6,682.33
- P25: 0.00 | P75: 844.90

**saldo:**
- Min: 362.90 | Max: 93,828,941.34

### Date columns

| Column | Min | Max | NULLs |
|--------|-----|-----|-------|
| data | 2025-01-02 | 2025-12-31 | 0 |

---

## fato_orcamento_despesa

**Row count:** 21,143  
Budget appropriation records for expenses (dotação orçamentária).

### Columns

| Column | Type | Nullable | % Null |
|--------|------|----------|--------|
| id | bigint | NO | 0.0% |
| municipio | text | NO | 0.0% |
| exercicio | integer | NO | 0.0% |
| ficha | text | YES | 0.0% |
| unidade_orcamentaria | text | YES | 0.0% |
| funcao | text | YES | 0.0% |
| subfuncao | text | YES | 0.0% |
| programa | text | YES | 0.0% |
| projeto | text | YES | 0.0% |
| conta | text | YES | 0.0% |
| valor_orcado | numeric | YES | 0.0% |
| valor_suplementado_ou_anulado | numeric | YES | 0.0% |
| valor_atualizado | numeric | YES | 0.0% |
| saldo_atual | numeric | YES | 0.0% |

### High-cardinality TEXT columns (top 5)

**funcao** (49 distinct) — NOTE: same accent variants as fato_despesa:
```
'10 - SAÚDE'         2,542
'04 - ADMINISTRAÇÃO' 2,240
'12 - EDUCAÇÃO'      1,931
'08 - ASSISTÊNCIA SOCIAL' 1,595
'10 - SAUDE'         1,482
```

**subfuncao** (141 distinct), **programa** (1,464 distinct), **projeto** (3,753 distinct) — high cardinality.

### Numeric columns

**valor_orcado:**
- Min: 0.00 | Max: 60,866,750.63 | Avg: 97,340.57
- P25: 1,000.00 | P75: 42,000.00

**valor_atualizado:**
- Min: 0.00 | Max: 57,707,704.22
- P25: 300.00 | P75: 45,295.86

**saldo_atual:**
- Min: -41,000.00 | Max: 6,775,790.88
- Note: negative saldo_atual indicates over-execution of budget line

---

## fato_orcamento_receita

**Row count:** 5,093  
Revenue budget forecast records.

### Columns

| Column | Type | Nullable | % Null |
|--------|------|----------|--------|
| id | bigint | NO | 0.0% |
| municipio | text | NO | 0.0% |
| exercicio | integer | NO | 0.0% |
| codigo_da_receita | text | YES | 0.0% |
| nome_receita | text | YES | 0.0% |
| tipo_de_conta | text | YES | 0.0% |
| valor | numeric | YES | 0.0% |

### Low-cardinality TEXT columns

**tipo_de_conta** (2 distinct):
- `'Analítica'` — leaf-level account, carries actual value
- `'Sintética'` — summary/aggregate account

### High-cardinality TEXT columns (top 5)

**nome_receita** (high cardinality):
```
'TRANSFERÊNCIAS DE RECURSOS DO BLOCO DE MANUTE'     230
'TRANSFERÊNCIAS DE RECURSOS DO SISTEMA ÚNICO D'     182
'TRANSFERÊNCIAS DE RECURSOS DO FUNDO NACIONAL'      133
'IMPOSTO SOBRE A PROPRIEDADE PREDIAL E TERRITO'     105
'TRANSFERÊNCIAS REFERENTES AO PROGRAMA NACIONA'     101
```

### Numeric columns

**valor:**
- Min: -35,660,000.00 | Max: 351,030,659.00 | Avg: 2,430,393.16
- P25: 20,000.00 | P75: 800,000.00
- Note: negative values indicate budget reductions/cancellations

---

## dim_contrato

**Row count:** 9,431  
Contract details linked to procurement processes.  
**Primary key:** (`fato_licitacao_id`, `seq`)

### Columns

| Column | Type | Nullable | % Null |
|--------|------|----------|--------|
| fato_licitacao_id | bigint | NO | 0.0% |
| seq | integer | NO | 0.0% |
| numero | text | YES | 0.0% |
| codigo | text | YES | 0.0% |
| objeto | text | YES | 0.0% |
| contratado | text | YES | 0.0% |
| cpf_ou_cnpj | text | YES | 0.0% |
| data_assinatura | date | YES | 0.0% |
| data_publicacao | date | YES | 0.0% |
| data_vigencia | date | YES | 0.1% |
| valor_global | numeric | YES | 0.0% |
| itens_do_contrato | jsonb | YES | 0.0% |

### High-cardinality TEXT columns (top 5)

**contratado** (high cardinality):
```
'COMERCIAL PRIME LTDA'                            80
'WSANTIAGO EMPREENDIMENTOS LTDA'                  58
'CONFIANCA DISTRIBUIDORA LTDA'                    50
'LOREDO CONSTRUÇÕES E EMPREENDIMENTOS LTDA'       44
'CASA 500 MATERIAIS DE CONSTRUÇÃO LTDA'           38
```

**cpf_ou_cnpj** (4,067 distinct): Stores raw CPF or CNPJ number string.

### Numeric columns

**valor_global:**
- Min: -13,780.20 | Max: 75,071,000.00 | Avg: 162,377.16
- P25: 5,902.30 | P75: 107,085.00
- Note: negative values exist (cancellations/corrections)

### Date columns

| Column | Min | Max | NULLs |
|--------|-----|-----|-------|
| data_assinatura | 0205-10-24* | 2026-05-12 | 0 |
| data_publicacao | 2021-12-30 | 2202-12-12* | 4 (0.0%) |
| data_vigencia | 2022-12-31 | 2202-08-11* | 5 (0.1%) |

*Years `205`, `2202` are data entry errors.

### JSONB column: itens_do_contrato

- 6,769 rows have `[]` (empty array)
- 2,662 rows have a non-empty object

The non-empty values are **JSON objects** (not arrays of items) representing **additive terms** (termos aditivos) linked to a previous contract. Structure:

```json
{
    "codigoOriginal": "00000002601",
    "numeroOriginal": "0002/2025",
    "termoDoAditivo": "07 - Alteração de prazo de vigência",
    "codigoDoAditivo": "00000003020",
    "numeroDoAditivo": "01",
    "tipoDeAlteracao": "3 - Não houve alteração de valor"
}
```

Keys:
- `codigoOriginal` / `numeroOriginal`: identifies the original contract being amended
- `termoDoAditivo`: amendment type (e.g., "06 - Outros", "13 - Alteração de prazo de vigência e de prazo execução")
- `codigoDoAditivo` / `numeroDoAditivo`: amendment identifier
- `tipoDeAlteracao`: value change classification (e.g., "1 - Acréscimo", "3 - Não houve alteração de valor")

---

## dim_empenho_subempenho

**Row count:** 289,961  
Sub-commitment records tracking the three financial stages of each expense.  
**Primary key:** (`fato_despesa_id`, `seq`)

### Columns

| Column | Type | Nullable | % Null |
|--------|------|----------|--------|
| fato_despesa_id | bigint | NO | 0.0% |
| seq | integer | NO | 0.0% |
| credor | text | YES | 0.0% |
| empenho_numero | text | YES | 0.0% |
| tipo | text | YES | 0.0% |
| data_empenho | date | YES | 35.0% |
| valor_empenhado | numeric | YES | 34.7% |
| data_liquidacao | date | YES | 17.5% |
| valor_liquidado | numeric | YES | 17.6% |
| data_pagamento | date | YES | 20.6% |
| valor_pago | numeric | YES | 20.6% |

### Low-cardinality TEXT columns

**tipo** (7 distinct) with counts:
```
'EO' (Empenho Ordinário)       144,126
'SE' (Sub-empenho)             100,493
'AN' (Anulação)                 14,355
'EE' (Empenho Estimativo)       10,746
'EG' (Empenho Global)           10,050
'EC' (Empenho Complementar)      9,800
'AS' (Anulação de Sub-empenho)     391
```

### Numeric columns (three financial stages)

**valor_empenhado** (34.7% NULL):
- Min: -3,130,000.00 | Max: 14,777,897.32 | Avg: 8,645.91
- P25: 194.27 | P75: 4,487.65

**valor_liquidado** (17.6% NULL):
- Min: -635,839.11 | Max: 3,331,598.76 | Avg: 6,384.15

**valor_pago** (20.6% NULL):
- Min: 0.00 | Max: 3,331,598.76 | Avg: 6,049.12
- P25: 263.00 | P75: 4,065.52

### Date columns

| Column | Min | Max | NULLs |
|--------|-----|-----|-------|
| data_empenho | 2025-01-01 | 2025-12-31 | 101,499 (35.0%) |
| data_liquidacao | 2025-01-01 | 2025-12-31 | 50,832 (17.5%) |
| data_pagamento | 2025-01-02 | 2025-12-31 | 59,734 (20.6%) |

---

## dim_item_despesa

**Row count:** 176,289  
Line-item details for each expense record.  
**Primary key:** (`fato_despesa_id`, `seq`)

### Columns

| Column | Type | Nullable | % Null |
|--------|------|----------|--------|
| fato_despesa_id | bigint | NO | 0.0% |
| seq | integer | NO | 0.0% |
| item | text | YES | 0.0% |
| especificacao | text | YES | 0.0% |
| complemento | text | YES | 0.0% |
| marca | text | YES | 0.0% |
| quantidade | numeric | YES | 0.0% |
| valor_unitario | numeric | YES | 0.0% |
| total | numeric | YES | 0.0% |

### Text columns

**item** (high cardinality, but mostly sequential integers): Top values are `'1'` (50,222), `'2'` (19,476), `'3'` (13,374), etc. — this is the item sequence number within the expense, not a meaningful category.

**especificacao**, **complemento**, **marca**: Free-text product description fields, high cardinality.

### Numeric columns

**quantidade:**
- Min: 0.00 | Max: 1,500,000.00 | Avg: 459.28
- P25: 2.00 | P75: 42.00

**valor_unitario:**
- Min: 0.0001 | Max: 8,400,000.00 | Avg: 2,300.69
- P25: 5.70 | P75: 115.00

**total:**
- Min: 0.00 | Max: 8,400,000.00 | Avg: 4,131.68
- P25: 79.00 | P75: 1,088.00

---

## dim_item_licitacao

**Row count:** 64,855  
Line items within each procurement process.  
**Primary key:** (`fato_licitacao_id`, `seq`)

### Columns

| Column | Type | Nullable | % Null |
|--------|------|----------|--------|
| fato_licitacao_id | bigint | NO | 0.0% |
| seq | integer | NO | 0.0% |
| codigo_do_produto | text | YES | 0.0% |
| produto | text | YES | 0.0% |
| complemento | text | YES | 0.0% |
| vencedor | text | YES | 5.6% |
| fonte_de_recursos | text | YES | 5.6% |
| valor_unitario | numeric | YES | 6.1% |
| quantidade | numeric | YES | 0.4% |
| unidade_de_medida | text | YES | 6.1% |
| valor_total | numeric | YES | 6.1% |
| porcentagem_de_desconto | text | YES | 99.6% |

### High-cardinality TEXT columns (top 5)

**produto** (high cardinality):
```
'LOCAÇÃO DE IMÓVEL'            66
'GASOLINA COMUM'               41
'FILTRO DE OLEO'               37
'REVISÃO'                      32
'CONTRATAÇÃO DE SHOW ARTISTICO' 31
```

**fonte_de_recursos** (170 distinct when non-NULL): NULLs = 3,652 (5.6%).

**porcentagem_de_desconto**: 99.6% NULL — effectively unused.

### Numeric columns

**valor_unitario** (6.1% NULL):
- Min: -13.51 | Max: 75,071,000.00 | Avg: 6,873.17
- P25: 6.00 | P75: 169.64

**quantidade** (0.4% NULL):
- Min: 0.00 | Max: 20,317,392.00 | Avg: 2,673.01

**valor_total** (6.1% NULL):
- Min: -13,780.20 | Max: 75,071,000.00 | Avg: 22,865.85
- P25: 450.00 | P75: 8,975.42

---

## dim_nota_fiscal

**Row count:** 43,523  
Invoice records associated with expenses.  
**Primary key:** (`fato_despesa_id`, `seq`)

### Columns

| Column | Type | Nullable | % Null |
|--------|------|----------|--------|
| fato_despesa_id | bigint | NO | 0.0% |
| seq | integer | NO | 0.0% |
| codigo | text | YES | 0.0% |
| nota_fiscal | text | YES | 0.0% |
| serie | text | YES | 0.0% |
| emissao | date | YES | 0.0% |
| vencimento | date | YES | 0.7% |
| autorizacao_para_impressao | text | YES | 0.0% |
| tipo | integer | YES | 0.0% |
| chave_de_acesso | text | YES | 0.0% |

### Low-cardinality columns

**tipo** (4 distinct integer values) with counts:
```
1  →  20,610  (likely NF-e — Nota Fiscal Eletrônica)
2  →  16,856  (likely NFS-e — Nota Fiscal de Serviço)
3  →   6,041
4  →      16
```

### Date columns

| Column | Min | Max | NULLs |
|--------|-----|-----|-------|
| emissao | 2024-01-02 | 2026-01-08 | 4 (0.0%) |
| vencimento | 2024-01-24 | 2026-12-30 | 289 (0.7%) |

---

## dim_unidade_gestora

**Row count:** 33  
Registry of governmental management units per municipality.

### Columns

| Column | Type | Nullable | % Null |
|--------|------|----------|--------|
| municipio | text | NO | 0.0% |
| exercicio | integer | NO | 0.0% |
| id | text | NO | 0.0% |
| nome | text | YES | 0.0% |

### All rows (complete listing)

```
municipio                        exercicio  id  nome
Alfredo Vasconcelos              2025       1   Prefeitura de Alfredo Vasconcelos
Antônio Carlos                   2025       1   Prefeitura Municipal de Antônio Carlos
Barroso                          2025       1   Prefeitura Municipal de Barroso
Capela Nova                      2025       1   Prefeitura Municipal de Capela Nova
Caranaíba                        2025       1   Prefeitura Municipal de Caranaíba
Carandaí                         2025       1   Prefeitura Municipal de Carandaí
Carrancas                        2025       1   Prefeitura Municipal de Carrancas
Conceição da Barra de Minas      2025       1   Camara Municipal de Conceição da Barra de Minas
Conceição da Barra de Minas      2025       3   Prefeitura Municipal de Conceição da Barra de Minas
Coronel Xavier Chaves            2025       1   Prefeitura Municipal de Coronel Xavier Chaves
Coronel Xavier Chaves            2025       3   Câmara Municipal de Coronel Xavier Chaves
Desterro de Entre Rios           2025       1   PREFEITURA DE DESTERRO DE ENTRE RIOS
Dores de Campos                  2025       1   Prefeitura Municipal de Dores de Campos
Ijaci                            2025       1   Prefeitura Municipal de Ijaci
Ingaí                            2025       1   Prefeitura Municipal de Ingai
Itumirim                         2025       1   Prefeitura Municipal de Itumirim
Itutinga                         2025       1   Prefeitura Municipal de Itutinga
Lagoa Dourada                    2025       1   Prefeitura Municipal de Lagoa Dourada
Luminárias                       2025       1   Prefeitura Municipal de Luminárias
Madre de Deus de Minas           2025       1   Prefeitura Municipal de Madre de Deus de Minas
Nazareno                         2025       1   Prefeitura Municipal de Nazareno
Piedade do Rio Grande            2025       1   Prefeitura Municipal de Piedade do Rio Grande
Prados                           2025       1   Prefeitura Municipal de Prados
Resende Costa                    2025       1   Prefeitura Municipal de Resende Costa
Resende Costa                    2025       2   Fundo Municipal de Saúde
Resende Costa                    2025       6   Fundo Municipal De Previdência
Ressaquinha                      2025       1   Prefeitura Municipal de Ressaquinha
Ritápolis                        2025       1   Prefeitura Municipal de Ritápolis
Santa Cruz de Minas              2025       1   Prefeitura Municipal de Santa Cruz de Minas
São João del Rei                 2025       1   Prefeitura Municipal de São João del-Rei
São João del Rei                 2025       2   Secretaria Municipal de Saúde
São Tiago                        2025       1   Prefeitura Municipal de São Tiago
Tiradentes                       2025       1   Prefeitura Municipal de Tiradentes
```

Notes:
- Most municipalities have a single unit (id=1, the Prefeitura).
- Resende Costa has 3 units: Prefeitura (1), Fundo de Saúde (2), Fundo de Previdência (6).
- São João del Rei has 2: Prefeitura (1) and Secretaria de Saúde (2).
- Conceição da Barra de Minas and Coronel Xavier Chaves each have a Câmara Municipal (id=3).
- The join key to other fato tables is `(municipio, exercicio, unidade_gestora_id = id)`.

---

## Foreign Key Relationships

All relationships are verified by full-match row counts (no orphan rows exist).

### Dimension tables → Fact tables

```
dim_contrato.fato_licitacao_id         → fato_licitacao.id         (9,431 / 9,431 rows match)
dim_item_licitacao.fato_licitacao_id   → fato_licitacao.id         (64,855 / 64,855 rows match)
dim_empenho_subempenho.fato_despesa_id → fato_despesa.id           (289,961 / 289,961 rows match)
dim_item_despesa.fato_despesa_id       → fato_despesa.id           (176,289 / 176,289 rows match)
dim_nota_fiscal.fato_despesa_id        → fato_despesa.id           (43,523 / 43,523 rows match)
```

### Fact tables → dim_unidade_gestora

All six fato tables join to `dim_unidade_gestora` on the composite key:

```sql
fato_*.municipio        = dim_unidade_gestora.municipio
fato_*.exercicio        = dim_unidade_gestora.exercicio
fato_*.unidade_gestora_id = dim_unidade_gestora.id
```

Verified: all 166,793 rows in `fato_despesa` match dim_unidade_gestora.

### Cross-fato relationships

Fact tables do **not** have explicit foreign keys to each other. They share the common grain `(municipio, exercicio, unidade_gestora_id)`. The `fato_despesa.licitacao` and `fato_despesa.modalidade` columns embed licitacao references as free text (not a FK to `fato_licitacao.id`).

### Composite primary keys for dimension tables

```
dim_contrato:            (fato_licitacao_id, seq)
dim_item_licitacao:      (fato_licitacao_id, seq)
dim_empenho_subempenho:  (fato_despesa_id, seq)
dim_item_despesa:        (fato_despesa_id, seq)
dim_nota_fiscal:         (fato_despesa_id, seq)
```

---

## Known Data Quality Issues

### 1. Accent variants in `funcao` and `subfuncao` (fato_despesa, fato_orcamento_despesa)

The `funcao` column contains both accented and unaccented versions of the same category, producing duplicate logical values. Example for health function:

```sql
SELECT funcao, COUNT(*)
FROM fato_despesa
WHERE funcao LIKE '10 -%'
GROUP BY funcao;
-- '10 - SAÚDE'  →  26,820 rows
-- '10 - SAUDE'  →  25,351 rows
```

**Impact:** Queries filtering on `funcao = '10 - SAÚDE'` will miss ~49% of health expenditures. Use `ILIKE` or `unaccent()` for robust filtering, or normalize with:

```sql
SELECT funcao, COUNT(*)
FROM fato_despesa
WHERE unaccent(funcao) ILIKE '10 - SAUDE'
GROUP BY funcao;
```

The same pattern appears in `fato_orcamento_despesa.funcao` (`'10 - SAÚDE'`: 2,542; `'10 - SAUDE'`: 1,482) and likely in `subfuncao` and `programa` fields.

### 2. CPF/CNPJ embedded in `credor` field (fato_despesa, dim_empenho_subempenho)

The `credor` column in `fato_despesa` (and `credor` in `dim_empenho_subempenho`) embeds the taxpayer identifier directly in the name string using the format:

```
'NAME - CPF/CNPJ: XX.XXX.XXX/XXXX-XX'
```

Examples:
```
'I.N.S.S. - CPF/CNPJ: 29.979.036/0137-14'
'CONSÓRCIO INTERMUNICIPAL DE GESTÃO E DESENVOL - CPF/CNPJ: 18.773.785/0001-09'
'FOLHA DE PAGAMENTO - CPF/CNPJ: 17.749.896/0001-09'
```

**Impact:** Grouping by creditor name is unreliable if the same entity appears with slightly different name prefixes. To match by CNPJ, use:

```sql
WHERE credor LIKE '%CPF/CNPJ: 29.979.036%'
```

Note: `dim_contrato` stores CPF/CNPJ separately in the `cpf_ou_cnpj` column.

### 3. Three distinct financial stages in `dim_empenho_subempenho`

The table tracks the Brazilian public expenditure lifecycle with three separate value columns representing distinct legal/accounting stages:

| Column | Stage | % NULL | Description |
|--------|-------|--------|-------------|
| `valor_empenhado` | Empenho | 34.7% | Budget commitment (reserved) |
| `valor_liquidado` | Liquidação | 17.6% | Goods/service delivery confirmed |
| `valor_pago` | Pagamento | 20.6% | Cash payment made |

These are **not** the same amount at different points in time — a single commitment (empenho) may be partially liquidated and partially paid. Do not sum them together; queries must be explicit about which stage is being analyzed.

### 4. Erroneous dates in fato_licitacao and dim_contrato

Several rows contain obviously incorrect years:
- `fato_licitacao.data_abertura`: minimum is `0225-05-27` (year 225)
- `dim_contrato.data_assinatura`: minimum is `0205-10-24` (year 205)
- `dim_contrato.data_publicacao` and `data_vigencia`: maximum values are in year 2202

Queries with date range filters should guard against these outliers.

### 5. `situacao` in fato_licitacao — mixed structured and free text

Three values (`'Em andamento'`, `'Finalizado'`, `'Irá ocorrer'`) are structured categories. The remaining 25 values all begin with `': '` followed by an administrative reason. Queries checking for active/completed processes should use `IN ('Em andamento', 'Finalizado', 'Irá ocorrer')` rather than NOT NULL.

### 6. `fato_lancamento.receita_ou_despesa` is a code, not a label

Despite the column name suggesting a binary (revenue/expense) flag, it stores a 8–11 digit numeric account code (e.g., `'17199901'`) or empty string. Do not filter `WHERE receita_ou_despesa = 'receita'`.

### 7. `dim_contrato.itens_do_contrato` is not truly an array of items

The column is typed as JSONB with an array wrapper, but 71.8% of rows are `[]`. The 28.2% non-empty rows contain a single JSON **object** (not an array of item objects) representing an additive term (termo aditivo). This field does not contain product line items — those are in `dim_item_licitacao`.

### 8. Name truncation in text fields

Several free-text columns are truncated at ~45 characters, visible in query results:
- `fato_receita.nome`: `'IMPOSTO SOBRE A PROPRIEDADE PREDIAL E TERRITO'`
- `fato_lancamento.descricao`: `'TAXAS PELA PRESTAÇÃO DE SERVIÇOS EM GERAL - D'`

This is a source-system extraction artifact. Queries using exact string matching on these fields may fail silently.
