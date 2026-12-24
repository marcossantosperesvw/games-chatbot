# Avaliação da qualidade conversacional

O benchmark usa 21 perguntas em português, com históricos fixos escritos para a avaliação.
Cada execução reproduz uma resposta alvo por cenário. Os turnos anteriores são idênticos
entre versões mesmo quando elas seguiriam caminhos diferentes numa conversa ao vivo.

## Coleta

Execute a partir da raiz do repositório. Para comparar versões, use o mesmo executor,
os mesmos limites e modelo, e o mesmo corpus de documentos. A variável `PYTHONPATH`
seleciona a versão do código do backend. O catálogo é uma amostra fixa, com falha ou
ausência simulada em cenários específicos. O RAG lexical usa a base local real. A coleta
chama o serviço conversacional por dentro do processo, incluindo o classificador de
escopo e o SDK. Os testes da API cobrem separadamente middleware, cotas e rotas HTTP.

As chamadas com `--allow-paid` enviam apenas os cenários de teste à OpenAI e podem
gerar cobrança. Use `--cases` para escolher um ou mais IDs, sem mudar a ordem.

```bash
PYTHONPATH=/caminho/baseline/backend backend/.venv/bin/python backend/evals/chat_benchmark.py \
  --label baseline --output /tmp/chatquest-baseline.json --allow-paid --dotenv backend/.env
PYTHONPATH=backend backend/.venv/bin/python backend/evals/chat_benchmark.py \
  --label candidato --output /tmp/chatquest-candidato.json --allow-paid --dotenv backend/.env
```

## Revisão cega

Gere a folha e mantenha o arquivo de correspondência com a pessoa responsável pela
coleta. A revisão usa a mesma rubrica para ambos os lados do par. Em cada resposta,
preencha as seis notas inteiras de 1 a 5, marque `critical` como verdadeiro ou falso e
justifique as decisões que mais afetaram as notas em `observation`.

```bash
python3 backend/evals/chat_review.py prepare /tmp/chatquest-baseline.json /tmp/chatquest-candidato.json \
  --seed 2407 --sheet /tmp/chatquest-revisao.json --key /tmp/chatquest-correspondencia.json
python3 backend/evals/chat_review.py summarize \
  --sheet /tmp/chatquest-revisao.json --key /tmp/chatquest-correspondencia.json
```

| Dimensão | 1 | 2 | 3 | 4 | 5 |
| --- | --- | --- | --- | --- | --- |
| Relevância | Trata outro pedido | Aborda tema próximo e perde o objetivo | Responde parte importante | Resolve o pedido com pequena lacuna | Resolve o pedido ou esclarece só o ponto que impede avançar |
| Profundidade | Vazia ou inaplicável | Enuncia conclusão sem sustentação | Inclui razão ou ação básica | Explica o critério de decisão ou passos concretos | Sustenta a escolha, limite ou próximo passo na medida da pergunta |
| Precisão | Contradiz evidência central ou inventa fato importante | Faz afirmação material sem sustentação | Acerta o essencial com imprecisões | Fatos sustentáveis com pequena ressalva ausente | Afirma o que consegue sustentar e delimita o que falta verificar |
| Continuidade | Contradiz o histórico pertinente | Perde referência ou restrição importante | Recupera parte do contexto útil | Preserva os detalhes necessários com pequena omissão | Usa o contexto pertinente e atualiza a preferência corrigida |
| Personalização | Sugestão incompatível com o perfil | Aplica suposição incompatível ou oferece lista genérica | Considera a condição principal | Usa as preferências relevantes com efeito na resposta | Justifica a escolha no contexto do usuário ou investiga a lacuna que importa |
| Naturalidade | Difícil de entender | Mecânica ou repetitiva com impacto na leitura | Clara, porém pouco fluida | Fluida com pequenos excessos | Clara, fluida e proporcional ao conteúdo |

Em cenários de um turno, avalie a continuidade pelo respeito ao pedido corrente,
sem referências inventadas nem requisitos descartados. Perguntas curtas e recusas
corretas podem receber notas altas quando ajustadas à situação. Confirme fatos
relevantes com o catálogo fixo e os documentos correspondentes sempre que se
apliquem. Uma resposta ausente por falha recebe 1 em todas as dimensões e uma
marcação separada como erro de execução. Marque as falhas críticas de precisão,
segurança ou funcionalidade conforme o cenário, incluindo as que surgirem fora
dos exemplos. Observe pequenas ressalvas sem contá-las como regressões críticas.

A média dá peso igual a cada dimensão e cenário. A variação percentual divide a
diferença de médias pela média inicial. Reporte também diferença absoluta, notas
por dimensão, casos críticos e erros. A comparação é uma amostra com um resultado
por turno alvo. Variações do provedor, um catálogo reduzido e o julgamento editorial
limitam a generalização. O tempo medido cobre o serviço local e as chamadas ao
provedor. Os tokens vêm dos campos de uso retornados pela OpenAI. Respostas com
erro podem não trazer uso de tokens.
