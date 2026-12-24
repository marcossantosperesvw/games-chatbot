"""Orientações para continuações claras no histórico da conversa ativa."""

from app.api.schemas import ChatRequest


_HEADER = "\n\n## Continuidade deste turno\n"
_CONFIRMATIONS = {"sim", "aceito", "pode ser", "combinado", "tudo bem"}
_REFUSALS = {"não", "prefiro que não"}
_ALTERNATIVES = {
    "outro", "outra", "mais um", "mais uma", "outra opção", "mais opções",
    "outro nesse estilo", "outra nesse estilo", "tem outro", "tem outra opção",
}
_CHOICES = {"qual deles", "qual delas", "qual dos dois", "qual das duas"}
_REFERENCES = {
    "e esse", "e essa", "esse vale a pena", "essa vale a pena",
    "vale a pena", "onde compro", "onde encontro",
}


def conversation_hints(request: ChatRequest) -> str:
    """Orienta referências claras sem adicionar o texto do histórico às instruções."""
    if not request.history:
        return ""

    message = " ".join(request.message.casefold().split())
    previous = request.history[-1]
    if previous.role == "assistant" and previous.content.endswith("?"):
        answer = message.rstrip(".!")
        if answer in _CONFIRMATIONS:
            return _HEADER + (
                "Interprete a confirmação pela pergunta imediatamente anterior. Se a pessoa "
                "aceitou flexibilizar um requisito, altere só esse requisito e mantenha os demais. "
                "Se havia várias propostas e não estiver claro qual foi aceita, confirme esse ponto."
            )
        if answer in _REFUSALS:
            return _HEADER + (
                "Interprete a recusa pela pergunta imediatamente anterior. Preserve os requisitos "
                "que a pessoa não mudou. Esclareça a referência se havia várias propostas."
            )

    follow_up = message.rstrip(".!?")
    if follow_up in _ALTERNATIVES:
        return _HEADER + (
            "Se a pessoa está pedindo outra recomendação para a busca em andamento, preserve "
            "os requisitos ativos e evite repetir os títulos que já sugeriu para essa busca."
        )
    if follow_up in _CHOICES:
        return _HEADER + (
            "Compare as opções referidas usando os critérios que a pessoa já informou. Se as opções "
            "estiverem claras, indique a mais adequada ou explique quando cada uma convém. "
            "Pergunte só se não for possível identificar as opções ou faltar um critério decisivo."
        )
    if follow_up in _REFERENCES:
        return _HEADER + (
            "Recupere no histórico o jogo ou as opções a que a mensagem pode se referir. "
            "Se mais de um referente puder mudar a resposta, pergunte qual deles a pessoa quis dizer."
        )
    return ""
