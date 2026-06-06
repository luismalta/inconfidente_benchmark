# Critérios para gerar o dataset de finetuning do qwen3 (raciocínio) — pipeline DIN-SQL

## Contexto

O objetivo é finetunar um **qwen3 com capacidade de raciocínio** (`<think>...</think>`)
para atuar como o modelo do **pipeline DIN-SQL** do `inconfidente_agent`, melhorando a
acurácia EM/EX no benchmark `transparencia`. O finetuning será feito com **unsloth**.

Decisões de escopo:

- **Alvo:** replicar o pipeline DIN-SQL — o modelo é treinado para executar **cada etapa**
  do DIN (schema linking → classificação → geração por rota → self-correction →
  error-correction), não uma geração single-shot.
- **Origem do raciocínio:** **destilação por modelo professor** (Claude Code), usando como
  referência os exemplos de raciocínio já embutidos nos prompts do DIN
  (`schema_linking.py`, `query_classification_prompt.py`, `non_nested_route_prompt.py`,
  `nested_route_prompt.py`, `self_correction_prompt.py`), e ancorando cada traço no
  `gold_sql` verificado por execução.

Este documento é a **especificação dos critérios** — o contrato que qualquer pipeline de
geração (ou trabalho manual do professor) deve cumprir. Não é o dataset nem código.

---

## 0. Decisão de bloqueio: fixar UMA convenção de schema

Há duas convenções no repositório e o dataset **não pode misturá-las**:

| Convenção | Tabelas | Onde aparece |
|-----------|---------|--------------|
| `transparencia` (star schema) | `fato_despesa`, `fato_receita`, `fato_licitacao`, `dim_empenho_subempenho`, `dim_unidade_gestora`, `dim_item_*`... | benchmark `benchmark_transparencia_v1.json`, prompts DIN, `dataset_curation_guide.md`, `transparencia_schema_profile.md` |
| `inconfidente_llm` | `detalhes_despesa`, `item_despesa`, `fatura_despesa`, `receita` | CLAUDE.md raiz, `ReactAgent` system prompt |

**Critério:** o dataset DEVE usar o **schema `transparencia`**, porque é o schema do
benchmark (a métrica) e dos exemplos de raciocínio do DIN. Todo `gold_sql`, traço de
raciocínio e bloco de schema injetado nos exemplos referenciam apenas tabelas/colunas
desse schema. Qualquer exemplo que cite `detalhes_despesa`/`item_despesa`/`fatura_despesa`
é inválido.

---

## 1. Estrutura multi-tarefa: um exemplo por etapa do DIN

Como o alvo é replicar o pipeline, o dataset é **multi-tarefa**: cada questão-fonte gera
**vários exemplos de treino**, um por nó do grafo DIN. Cada exemplo é uma conversa
independente (`system` + `user` → `assistant` com `<think>` + saída estruturada).

Etapas (nós) que devem ser cobertas, com o formato de entrada/saída de cada uma —
espelhando os prompts em `inconfidente_agent/src/inconfidente_agent/prompts/`:

| Etapa | Input (user) | Output (assistant) | Marcador de saída |
|-------|--------------|--------------------|-------------------|
| `schema_linking` | schema + pergunta | `<think>` mapeando frase→coluna, FKs, cell values → `Schema_links: [...]` | `Schema_links:` |
| `question_classification` | schema_links + pergunta | `<think>` checando JOIN/nested → `Label: "EASY"\|"NON-NESTED"\|"NESTED"` | `Label:` |
| `easy_route` | schema_links + pergunta | `<think>` curto → `SQL: <query>` | `SQL:` |
| `non_nested_route` | schema_links + pergunta | `<think>` + `Intermediate_representation:` (pseudo-SQL) → `SQL:` | `SQL:` |
| `nested_route` | schema_links + pergunta | `<think>` decompondo em sub-pergunta + `Intermediate_representation:` → `SQL:` | `SQL:` |
| `self_correction` | schema + pergunta + SQL candidato | `<think>` aplicando as 6 regras → `Fixed SQL QUERY: <query>` | `Fixed SQL QUERY:` |
| `error_correction` | schema + SQL + mensagem de erro do Postgres | `<think>` diagnosticando o erro → SQL corrigido | (SQL puro) |

**Critérios de formato por etapa:**

- A saída do `<think>` deve **reproduzir a estrutura de raciocínio do exemplo few-shot
  correspondente** do DIN (ex.: schema linking faz "frase → coluna", a classificação
  segue a árvore JOIN/nested, a rota nested expõe a sub-pergunta). O professor usa esses
  exemplos como template, mas escreve raciocínio **novo e específico** da questão.
- Depois do `</think>`, vem **somente** o marcador estruturado da etapa (`Schema_links:`,
  `Label:`, `SQL:`, `Fixed SQL QUERY:`) — sem texto solto, para o parser do agente
  (`ClassificationResponseParser` etc.) continuar funcionando.
- A classificação deve ser **consistente** com o `difficulty` da questão-fonte:
  `easy→EASY`, `medium→NON-NESTED`, `hard→NESTED`. Divergências são exemplos inválidos.
- A rota gerada para a questão deve ser a rota coerente com a classificação (uma questão
  `medium` gera exemplo de `non_nested_route`, não de `easy_route`).

---

## 2. Formato unsloth / qwen3

- **Arquivo:** JSONL conversacional, um objeto por linha:
  `{"messages": [{"role":"system",...},{"role":"user",...},{"role":"assistant",...}]}`.
- **Chat template:** usar o template oficial do qwen3 (via `tokenizer.apply_chat_template`
  / `unsloth.get_chat_template`). O conteúdo do `assistant` carrega o bloco
  `<think>...</think>` seguido da saída — **não** inventar tags próprias; usar as nativas
  do qwen3 para o modo de raciocínio.
- **Train on responses only:** mascarar tudo que não seja o turno do `assistant` (system
  + user não entram na loss). Critério obrigatório — evita o modelo decorar o schema.
- **EOS:** garantir que cada `assistant` termine com o EOS do template; sem isso o modelo
  não aprende a parar.
- **system prompt:** padronizar por etapa (o mesmo system usado pelo nó DIN). O system é
  parte do exemplo para o modelo aprender o "papel" de cada etapa.
- **Comprimento:** definir `max_seq_length` cobrindo o pior caso (schema completo +
  raciocínio nested + SQL com CTE). Exemplos que estourarem devem ser truncados no schema
  (resumir tabelas irrelevantes), nunca no raciocínio/SQL.

---

## 3. Destilação pelo professor (Claude Code) — procedimento e critérios

Para cada questão-fonte (pergunta + `gold_sql` + metadados):

1. O professor recebe a pergunta, o schema `transparencia` e o **`gold_sql` como
   referência da resposta correta**, e os exemplos few-shot do DIN da etapa-alvo.
2. Gera o `<think>` que conduz **logicamente** ao `gold_sql` (ou ao artefato da etapa:
   schema_links, label, etc.). O raciocínio deve parecer derivado da pergunta, **não**
   uma justificativa pós-hoc copiando o SQL.
3. **Verificação por execução (gate obrigatório):** o SQL final do traço (rotas e
   self/error-correction) é executado no banco real; só entra no dataset se rodar sem erro
   e bater com o resultado do `gold_sql` segundo as regras do `answer_spec`
   (`numeric_tolerance`, `row_order`). Traço cujo SQL diverge do gold é descartado ou
   regenerado.
4. **Anti-vazamento:** o raciocínio não pode citar literalmente "o gold é X"; deve
   reconstruir o caminho. O `gold_sql` é andaime do professor, não conteúdo do `<think>`.

Para `error_correction`, gerar pares (SQL quebrado → erro real do Postgres → correção)
**injetando erros realistas** (ex.: `ano` comparado como int, JOIN sem as 3 chaves
compostas, `funcao` com igualdade exata, `GROUP BY` faltando coluna). O erro deve ser a
mensagem real retornada pelo banco, não inventada.

---

## 4. Critérios de qualidade do conteúdo (o que cada exemplo deve respeitar)

Derivados de `dataset_curation_guide.md` — o raciocínio destilado **deve demonstrar** estes
padrões, senão o modelo aprende SQL silenciosamente errado:

1. **Traps de qualidade de dados aparecem no `<think>` e no SQL:**
   - `funcao` com variantes acentuadas → usar `ILIKE '... %'` ou `SUBSTRING(funcao FROM 1 FOR 2/4)`; **nunca igualdade exata** em saúde/educação. O raciocínio deve mencionar a duplicação SAÚDE/SAUDE.
   - `credor` com CPF/CNPJ embutido → `SPLIT_PART(credor,'CPF/CNPJ:',2)` quando relevante.
   - `dim_empenho_subempenho`: escolher explicitamente `valor_empenhado` vs `valor_liquidado` vs `valor_pago`; nunca somar os três. "Quanto foi gasto/pago" → `valor_pago`.
   - JOIN com `dim_unidade_gestora` usa a **chave composta** (`municipio`, `exercicio`, `id`).
   - `ano`/`exercicio`: respeitar o tipo real da coluna no schema `transparencia` (não aplicar a regra `VARCHAR` do schema `inconfidente_llm`).
2. **Determinismo:** todo SQL com `ORDER BY`/`LIMIT` ou window function tem **tiebreaker**
   estável (`municipio ASC`, `id ASC`); o raciocínio deve justificar o tiebreaker.
3. **`tables` só com tabelas reais** (sem alias de CTE) — quando o exemplo lista tabelas.
4. **Sem colunas extras** além das pedidas (regra do `ReactAgent`/curation).
5. **Diversidade obrigatória** nas dimensões de metadado do benchmark:
   - `difficulty`: easy/medium/hard equilibrados (espelhar ~1/3 cada).
   - `persona`: cidadao/jornalista/auditor/gestor.
   - `phrasing_style`: imperativo/interrogativo/indireto.
   - `sql_features`: cobrir o leque (`sum,count,avg,group_by,having,inner_join,left_join,cte,row_number,rank,lag,ilike,split_part,substring,extract,except,distinct`).
   - tabelas-fonte variadas (não só `fato_despesa`).
6. **Português idiomático** nas perguntas, sem jargão SQL (mesmo padrão do campo `input`).

---

## 5. Composição, splits e anti-contaminação

- **Held-out do benchmark (crítico):** as **100 questões de `benchmark_transparencia_v1.json`
  NÃO podem entrar no treino** — são o conjunto de avaliação. Treinar nelas invalida EM/EX.
  As questões-fonte do treino são **geradas novas** (mesma distribuição/personas), ou no
  máximo derivadas estruturalmente sem reusar pergunta+gold idênticos.
- **Multiplicador por etapa:** cada questão-fonte rende ~4–6 exemplos (um por nó aplicável).
  Definir um alvo (ex.: 300–600 questões-fonte → ~1.5k–3k exemplos de treino) e justificar
  pelo tamanho do qwen3 escolhido.
- **Split treino/validação:** ~90/10, **estratificado** por etapa e por `difficulty`, sem
  vazamento (uma questão-fonte fica inteira em um único split, com todos os seus
  exemplos-de-etapa juntos).
- **Balanceamento por etapa:** evitar que `schema_linking` domine; cada etapa deve ter
  representação suficiente, com atenção extra a `nested_route` e `error_correction` (mais
  difíceis e geralmente sub-representadas).
- **Deduplicação:** remover exemplos com pergunta+saída quase idênticas.

---

## Arquivos de referência

- Prompts DIN (estrutura do raciocínio por etapa): `inconfidente_agent/src/inconfidente_agent/prompts/{schema_linking,query_classification_prompt,plan_easy_sql_prompt,non_nested_route_prompt,nested_route_prompt,self_correction_prompt,error_correction_prompt}.py`
- Grafo do pipeline: `inconfidente_agent/src/inconfidente_agent/agents/din_agent.py`
- Benchmark (formato e held-out): `inconfidente_benchmark/data/benchmark_transparencia_v1.json`
- Schema/validação: `inconfidente_benchmark/src/text_to_sql_benchmark/dataset/schema.py`
- Traps + personas + difficulty: `inconfidente_benchmark/docs/dataset_curation_guide.md`
- Schema real do banco: `inconfidente_benchmark/docs/transparencia_schema_profile.md`

## Verificação (de que o dataset cumpre o spec)

1. **Schema:** grep garante que nenhum exemplo cita `detalhes_despesa`/`item_despesa`/`fatura_despesa`.
2. **Execução:** 100% dos SQLs finais dos traços rodam no banco e batem com o gold pelo `answer_spec`.
3. **Held-out:** interseção pergunta-de-treino × benchmark = vazia.
4. **Parsers:** saída de cada etapa contém o marcador esperado e é parseável pelos parsers do agente.
5. **Distribuição:** relatório de contagem por etapa/difficulty/persona/sql_features dentro das metas.
6. **Formato unsloth:** `apply_chat_template` roda sem erro; máscara de loss cobre só o `assistant`; todos terminam com EOS.
