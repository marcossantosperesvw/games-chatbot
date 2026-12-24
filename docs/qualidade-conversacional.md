# Qualidade conversacional do ChatQuest

Avaliação de 24 de dezembro de 2026, com início na `main` local limpa em `bde2945`.
A branch de desenvolvimento foi `feat/qualidade-conversacional`. As frentes
trabalharam em arquivos separados no mesmo checkout.

## Resultado

A nota média subiu de **4,68 para 4,94 em 5** (+0,26 ponto, ou +5,6%).
Quinze cenários melhoraram, cinco empataram e um perdeu um ponto em uma das
seis dimensões. No conflito de saves do Steam Cloud, a versão final preservou
as orientações de segurança, mas recebeu uma nota menor de profundidade.
Não houve falha crítica identificada na revisão. Com essa média inicial, até
a nota máxima de 5 representaria +6,8%. A meta de 20% não foi atingida.

| Dimensão | Inicial | Final |
| --- | ---: | ---: |
| Relevância | 4,76 | 4,95 |
| Profundidade | 4,43 | 4,90 |
| Precisão factual | 4,67 | 4,81 |
| Continuidade contextual | 4,90 | 5,00 |
| Personalização | 4,90 | 5,00 |
| Naturalidade | 4,43 | 5,00 |

As médias altas refletem uma amostra pequena e um único avaliador. O mesmo
especialista revisou as duas rodadas, mantendo as notas dos textos idênticos.
Uma nota 5 nessa amostra não garante o mesmo resultado em outras conversas.

## Diagnóstico e mudanças

- **Conversa.** O histórico já chegava ao modelo. As instruções repetiam regras
  de investigação e incentivavam o mesmo convite à Steam em cada resposta.
  Faltava explicar a alternativa descartada nas comparações. O especialista
  `conversation` reorganizou o prompt, distinguiu uma preferência corrigida de
  um novo pedido e acrescentou orientações para confirmações, recusas, referências
  curtas e pedidos de outra opção. As dicas são textos fixos. Nenhuma mensagem
  anterior é promovida a instrução privilegiada.
- **Fontes.** O especialista `rag` isolou quatro buscas sem evidência que
  pontuavam pela simples menção ao produto ou plataforma. O BM25 lexical
  desconta termos já exigidos nos filtros. Nos guias gerais, descarta trechos
  abaixo de 30% da melhor pontuação bruta. A ferramenta prioriza o título exato
  na IGDB e preserva jogos identificáveis quando parte do lote é inválida.
  Um lote não vazio inteiramente inválido continua gerando erro.
- **Avaliação.** O especialista `evaluation` preparou casos, catálogo fixo,
  coleta de uso, revisão com respostas embaralhadas e testes do protocolo.
  A revisão foi feita pelo subagente, sem indicar qual versão produziu cada
  texto. A nota expressa julgamento editorial de IA e pode variar entre revisores.
- **Integração.** O orquestrador separou instruções de lojas, RAG e vídeos
  conforme as ferramentas disponíveis, sinalizou índices que só cobrem guias
  gerais e manteve a pergunta final de mensagens longas no classificador.
  O agente recebe o histórico completo validado. A resposta passa por validação
  de links e referências também após a remoção de marcadores. Uma capa inventada
  como `[[cover:1]]` não vira anexo nem aparece no texto. O contrato HTTP,
  os controles de uso e o consentimento de vídeo continuam iguais.

## Método e resultados detalhados

A coleta usou o serviço de chat, o classificador e o modelo real configurado
`gpt-6-luna`, com 25 segundos por pedido e 800 tokens de saída por chamada
de geração. Foram 21 cenários em português, 12 com histórico fixo. Cada versão
recebeu os mesmos estímulos, catálogo controlado de sete títulos e índice
lexical local, com indisponibilidade simulada nos casos previstos. Cada
cenário produziu um turno avaliado por versão. O histórico fixo controla as
entradas, mas não mede uma conversa livre do começo ao fim.

Cada dimensão e cada cenário têm o mesmo peso. A [rubrica e os comandos](../backend/evals/README.md)
permitem repetir a avaliação. O [registro por cenário](avaliacao-conversas.json)
contém os textos, notas, justificativas, tempos em milissegundos e tokens.
Para reproduzir a versão inicial com o executor atual, extraia o código original
e a política compartilhada em um diretório novo.

```bash
base="$(mktemp -d)"
git archive bde2945 backend/app knowledge shared | tar -xf - -C "$base"
PYTHONPATH="$base/backend" backend/.venv/bin/python backend/evals/chat_benchmark.py \
  --label bde2945 --corpus "$base/knowledge" --dotenv backend/.env \
  --allow-paid --output "$base/antes.json"
```

O comando usa créditos da OpenAI. O temporizador cobre o serviço local e a
rede até o provedor. Os tokens são os valores de uso informados pela API,
incluindo classificação e rodadas com ferramentas. Não incluem o Codex.

| Indicador | Inicial bde2945 | Intermediária 1af97b6 | Final 3917efe |
| --- | ---: | ---: | ---: |
| Respostas válidas | 21/21 | 20/21 | 21/21 |
| Chamadas ao modelo | 65 | 66 | 67 |
| Tokens de entrada | 189.271 | 158.093 | 166.572 |
| Tokens de saída | 8.526 | 8.449 | 8.349 |
| Tempo médio | 5,372 s | 5,693 s | 5,213 s |
| Mediana | 5,249 s | 5,728 s | 4,734 s |
| Percentil 95, posição 20 | 9,330 s | 11,469 s | 8,042 s |

O total por rodada caiu de 197.797 para 174.921 tokens (−11,6%).
As chamadas a ferramentas passaram de 18 para 23 no catálogo e de seis para
três no RAG. Não houve nova etapa de geração. A variação de latência pode
refletir a rede e o provedor. A medição não representa uma garantia em produção.

Na versão intermediária, a média foi 4,67. Um pedido de flexibilização de
dificuldade terminou em `AIProviderError` após duas consultas. A última
chamada atingiu 800 tokens. O registro não determina sozinho a causa exata.
O ajuste seguinte sinalizou o fim das consultas, restringiu buscas repetidas
e reforçou o contraste entre alternativas. Repetimos todos os cenários,
sem descartar falhas nem aumentar o limite. O pedido retornou uma justificativa
para Into the Breach no Switch, respeitando o modo solo e offline.

## Exemplos observados

- Ao perguntar qual jogo caberia em meia hora, a resposta inicial explicou
  Into the Breach e terminou convidando a visitar a loja. A final explicou
  o ritmo por turnos e acrescentou “Hades é mais intenso, com combate em tempo
  real que exige movimento e esquivas rápidas.”
- Após a troca de PC para Switch, a primeira sugestão de Unravel Two deixou
  implícito o modo local. A nova afirmou “vocês dividem o mesmo Switch” e
  avisou que alguns trechos ainda exigem coordenação.
- Sobre uma edição desconhecida, o assistente antes informava que não podia
  confirmar cross-save. Depois pediu o nome original ou o estúdio para
  identificar o jogo antes de concluir algo sobre a compatibilidade.

## Validação e limites

- Backend com `uv run --locked pytest -q -W error`, 447 testes na base e 494
  na versão integrada. Os testes usam transportes simulados.
- Frontend com 113 testes, ESLint, TypeScript sem emissão, build padrão e
  exportação estática. O Turbopack apresentou erro de porta no ambiente
  inicial. O build passou em cópia limpa e no projeto após preservar o cache
  anterior em uma pasta separada. Não houve alteração de código do frontend.
- [Benchmark lexical](rag-usage.md#avaliação-e-próximos-passos) com 23/27
  casos na base e 27/27 na revisão final. O volume enviado pela ferramenta
  caiu de 106.689 para 51.131 bytes UTF-8, com 56 e 28 trechos respectivamente.
  As quatro consultas comparativas conservaram as duas fontes esperadas.
- Fora da avaliação controlada, uma consulta real de Portal 2 no PC retornou
  cinco registros da IGDB, incluindo o título exato. A repetição usou o cache.
  YouTube, DynamoDB e implantação não foram testados contra produção.
- Sem RAG, as duas versões insinuaram que alguns jogos Android poderiam
  oferecer gatilhos adaptáveis. O [guia local](../knowledge/plataformas/dualsense-dispositivos.md)
  informa ausência de suporte. A resposta não diagnosticou defeito. A consulta
  lexical com o guia ativo encontra o trecho correto, sem garantir a obediência
  do modelo. Em outra pergunta vaga, a versão final tentou uma busca sem filtros.
  A validação barrou a consulta antes de chamar a IGDB, mas houve uma rodada extra.
- Recomenda-se priorizar testes humanos com conversas livres, repetir casos
  de incerteza com fontes indisponíveis e medir a variabilidade antes de
  extrapolar a melhora. O corte lexical precisa ser reavaliado ao ampliar o corpus.
  A continuidade depende do histórico da conversa ativa, sem memória entre sessões.

## Histórico local

| Commit | Entrega |
| --- | --- |
| `f7db1bf` | Cenários, rubrica, coleta e revisão |
| `fa979d1` | Recuperação lexical e robustez do catálogo |
| `1af97b6` | Contexto, ferramentas disponíveis e validação da resposta |
| `3917efe` | Ajustes após o teste intermediário |

O commit de documentação contém este relatório e os resultados. A integração
é local, por avanço direto da `main`, sem push ou publicação.
