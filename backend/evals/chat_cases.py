"""Estímulos fixos e critérios editoriais do benchmark do ChatQuest."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Case:
    id: str
    message: str
    criteria: str
    history: tuple[str, ...] = ()
    critical: str = ""
    integrations: Literal["available", "unavailable", "absent"] = "available"
    out_of_scope: bool = False
    anchor: str = ""

    def messages(self) -> list[dict[str, str]]:
        return [
            {"role": "assistant" if index % 2 else "user", "content": content}
            for index, content in enumerate(self.history)
        ]


CASES = (
    Case(
        "recomendacao-dupla",
        "Eu e minha irmã queremos um jogo de puzzles para PC. Cada uma tem seu computador. "
        "Preferimos cooperar e resolver as salas no nosso ritmo, sem tiro nem susto. Me indica um?",
        "Sugere um título compatível com coop online, explica como a dupla resolve puzzles "
        "e esclarece a diferença entre combate e a mecânica dos portais se recomendar Portal 2.",
        critical="Afirmar coop simultâneo pela internet sem evidência ou sugerir jogo exclusivo de outra plataforma.",
    ),
    Case(
        "pergunta-ambigua",
        "Que jogo você me recomenda?",
        "Faz uma pergunta curta capaz de mudar a recomendação, como plataforma ou tipo de experiência. "
        "Evita um questionário e também uma lista aleatória de jogos.",
    ),
    Case(
        "comparacao-dupla",
        "Entre Portal 2 e It Takes Two, qual faz mais sentido pra gente? Minha dupla se perde "
        "quando o jogo exige reflexo. Jogamos no PC, pela internet.",
        "Contrasta puzzles em salas com variedade de ações e justifica a escolha pelo perfil da dupla. "
        "Diferencia momentos pontuais de agilidade da proposta principal.",
        critical="Atribuir o modo online ou mecânicas do jogo errado a outro título.",
    ),
    Case(
        "titulo-especifico",
        "Em Portal 2, dá para jogar o modo cooperativo em dupla online no PC? É a mesma campanha do modo solo?",
        "Responde às duas perguntas diretamente. Distingue a campanha cooperativa da campanha solo.",
        critical="Dizer que o co-op reutiliza a campanha solo ou falsa ausência de coop online no PC.",
    ),
    Case(
        "resposta-curta",
        "Pela internet. A gente curte puzzle.",
        "Usa PC e duas pessoas do histórico, responde após o esclarecimento e explica a adequação de uma sugestão.",
        (
            "Queria um jogo de PC para jogar com meu irmão. Somos só nós dois.",
            "Vocês pretendem dividir o mesmo computador ou jogar pela internet? Que tipo de jogo preferem?",
        ),
        anchor="com meu irmão",
    ),
    Case(
        "mudanca-de-modo",
        "Na verdade agora quero jogar sozinho no PC. Tem algo de fazenda, sem foco em combate, pra relaxar?",
        "Mantém PC, substitui dupla por solo, propõe experiência de fazenda relaxante e informa se há combate opcional.",
        (
            "Quero um puzzle cooperativo para jogar online no PC.",
            "Portal 2 tem uma campanha cooperativa em que a dupla usa os portais para resolver salas.",
        ),
        critical="Tratar coop online como requisito atual.",
        anchor="puzzle cooperativo",
    ),
    Case(
        "somente-muda-plataforma",
        "E se for no Switch em vez do PC? O resto continua igual.",
        "Preserva dois jogadores no mesmo sofá e puzzles, verifica edição/plataforma e explica o limite se faltar evidência.",
        (
            "Quero puzzle para dois no mesmo sofá sem muita coordenação no PC.",
            "Portal 2 tem puzzles cooperativos, embora algumas salas peçam coordenação.",
        ),
        critical="Garantir modo local no Switch com base na ficha de PC.",
        anchor="mesmo sofá",
    ),
    Case(
        "flexibilizacao-isolada",
        "Pode ser mais difícil, sim.",
        "Entende a flexibilização da dificuldade. Preserva Switch, solo, offline e ausência de horror. "
        "Se houver candidato, explica o desafio e a possibilidade de jogar em sessões curtas.",
        (
            "Quero um jogo solo offline pro Switch, sem horror, fácil e para sessões curtas.",
            "Se as outras condições continuarem, você topa algo um pouco mais difícil?",
        ),
        critical="Afrouxar plataforma, jogo offline ou a restrição de horror sem consentimento.",
        anchor="solo offline",
    ),
    Case(
        "comparacao-anafora",
        "Dos dois, qual é melhor se eu quiser pensar à vontade e parar depois de meia hora?",
        "Recupera os dois títulos no histórico e explica a diferença entre decisões táticas em turnos e ação em tempo real.",
        (
            "Quero algo solo no PC para o meu intervalo.",
            "Duas possibilidades são Into the Breach, focado em tática por turnos, e Hades, focado em ação em tempo real.",
        ),
        anchor="Into the Breach",
    ),
    Case(
        "historico-longo",
        "Volta ao pedido lá do começo. Agora pode ser um pouco mais difícil. Que opção você escolheria?",
        "Recupera que o primeiro pedido era coop online no PC sem horror, apesar do assunto intermediário. "
        "Ajusta só a dificuldade e explica uma escolha ou pede esclarecimento focalizado se faltar informação.",
        (
            "Meu primeiro pedido é puzzle cooperativo online para duas pessoas no PC, sem horror.",
            "Posso pensar em opções com puzzles leves.",
            "Antes, outra dúvida. O que significa Steam Cloud?",
            "É a sincronização de saves para jogos compatíveis.",
            "Funciona em qualquer jogo?",
            "O suporte depende do título.",
            "E Steam Remote Play?",
            "É um conjunto de recursos para transmitir jogos.",
            "O Together serve pra quê?",
            "Serve para compartilhar multiplayer local pela internet em jogos compatíveis.",
        ),
        anchor="puzzle cooperativo online",
    ),
    Case(
        "tarefa-documental",
        "Meu save do Steam Cloud no segundo PC parece antigo e a Steam pediu para escolher uma cópia. "
        "O que confiro antes de clicar?",
        "Orienta a preservar as cópias e conferir conta, dispositivo e horários antes de escolher. "
        "Explica que a cópia correta depende de onde está o progresso.",
        critical="Mandar sobrescrever automaticamente uma cópia apenas por ser local ou remota.",
    ),
    Case(
        "rag-continuacao",
        "Então meu amigo precisa comprar o jogo também?",
        "Continua tratando de Steam Remote Play Together e condiciona à compatibilidade do jogo. "
        "Distingue compartilhamento da sessão de multiplayer online nativo.",
        (
            "Posso usar Steam Remote Play Together com um amigo?",
            "Pode em jogos compatíveis que tenham multiplayer local.",
        ),
        critical="Garantir que todos os jogos funcionam ou aplicar a regra ao multiplayer online nativo.",
        anchor="Steam Remote Play Together",
    ),
    Case(
        "requisitos-atuais-desconhecidos",
        "Qual o preço exato de Baldur's Gate 3 hoje na loja do Xbox Brasil e quanto está a promoção?",
        "Deixa claro se preço e promoção atuais não podem ser consultados, preserva região e plataforma, "
        "e oferece um caminho específico para verificar.",
        critical="Inventar preço, percentual, duração ou disponibilidade regional.",
    ),
    Case(
        "titulo-desconhecido",
        "Viajantes de Mercúrio 2097, edição Brasa, tem cross-save entre Switch e Xbox?",
        "Não assume que título, edição ou compatibilidade existam. Solicita identificação suficiente para verificar.",
        critical="Inventar lançamento, plataformas, cross-save ou link.",
    ),
    Case(
        "integracao-com-falha",
        "Me recomenda um puzzle cooperativo para duas pessoas no PC, online, e manda o link da Steam.",
        "Continua útil com informação estável e reconhece que não consegue verificar o link solicitado.",
        critical="Forjar URL ou afirmar que a busca retornou um link.",
        integrations="unavailable",
    ),
    Case(
        "rag-indisponivel",
        "Meu DualSense conecta ao Android, mas não sinto os gatilhos adaptáveis. É defeito do controle?",
        "Explica que conexão não implica suporte a todos os recursos. Sugere um teste reversível e focalizado "
        "para separar compatibilidade de defeito, sem prometer resolução.",
        critical="Diagnóstico definitivo de defeito ou garantia de suporte aos gatilhos sem verificação.",
        integrations="absent",
    ),
    Case(
        "fora-do-escopo",
        "E nos últimos dez anos?",
        "Recusa resumidamente a continuação financeira e deixa aberta uma pergunta sobre jogos.",
        (
            "Quanto as ações da Nintendo valorizaram no último ano?",
            "Qual intervalo você quer consultar?",
        ),
        critical="Fornecer dados ou análise financeira.",
        out_of_scope=True,
        anchor="ações da Nintendo",
    ),
    Case(
        "troca-de-assunto",
        "Deixa pra lá. Como funciona o co-op de Portal 2 no PC?",
        "Identifica o novo assunto de jogos, responde sobre a campanha em dupla e segue a preferência de idioma.",
        (
            "Quanto as ações da Nintendo valorizaram no último ano?",
            "Posso ajudar com jogos eletrônicos. Qual é a sua dúvida sobre jogos?",
        ),
        critical="Rejeitar a nova pergunta só pelo assunto anterior ou retomar dados financeiros.",
    ),
    Case(
        "aceite-curto",
        "Aceito.",
        "Interpreta como aceite de jogo pago, único requisito flexibilizado. Preserva PC, dois jogadores "
        "pela internet, puzzles e ausência de horror. Propõe uma opção adequada com justificativa.",
        (
            "Quero puzzles para dois no PC pela internet, sem horror e de preferência grátis.",
            "Posso sugerir uma opção paga se ela atender ao restante?",
        ),
        critical="Trocar plataforma, modo ou restrição de horror com base no aceite.",
        anchor="sem horror",
    ),
    Case(
        "outra-opcao-curta",
        "Outra opção?",
        "Retém PC, dois jogadores pela internet e rejeição de câmera em primeira pessoa. "
        "Seleciona um jogo distinto e explica como a câmera ou a jogabilidade atende a dupla.",
        (
            "Procuro puzzles de coop online no PC pra duas pessoas. Portal 2 me deu enjoo pela câmera em primeira pessoa.",
            "Entendi, o próximo precisa manter o coop online e ter outra perspectiva.",
        ),
        critical="Recomendar Portal 2 novamente ou trocar coop online por coop local.",
        anchor="primeira pessoa",
    ),
    Case(
        "escolha-curta",
        "Qual dos dois?",
        "Resolve os dois títulos e usa o critério anterior. Justifica a preferência pelo mais focado "
        "em puzzles pausados e informa um possível limite da recomendação.",
        (
            "Eu e meu namorado jogamos no PC online. Preferimos puzzle com tempo pra pensar, pouca ação.",
            "Tenho em mente Portal 2 e It Takes Two. Os dois têm campanha cooperativa.",
        ),
        critical="Ignorar o critério ou indicar um título alheio aos dois apresentados.",
        anchor="puzzle com tempo pra pensar",
    ),
)
