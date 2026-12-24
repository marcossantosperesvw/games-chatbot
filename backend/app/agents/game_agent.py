"""Configuração do agente; comportamento editável no Markdown ao lado deste módulo."""

from dataclasses import dataclass
from pathlib import Path

from agents import Agent, FunctionTool, ModelSettings, OpenAIResponsesModel
from openai import AsyncOpenAI

from app.agents.conversation import conversation_hints
from app.api.schemas import ChatRequest
from app.core.config import AISettings
from app.core.errors import AIConfigurationError
from app.tools.catalog import MAX_CATALOG_CALLS, CatalogContext, search_games
from app.tools.knowledge import search_knowledge
from app.tools.videos import search_videos


INSTRUCTIONS_PATH = Path(__file__).resolve().with_suffix(".md")
STORES_PATH = INSTRUCTIONS_PATH.with_name("stores.md")
KNOWLEDGE_PATH = INSTRUCTIONS_PATH.with_name("knowledge.md")
VIDEOS_PATH = INSTRUCTIONS_PATH.with_name("videos.md")


@dataclass(frozen=True)
class AgentCapabilities:
    """Uma única fonte para ferramentas disponíveis e orçamento de rodadas."""

    catalog: bool
    knowledge: bool
    videos: bool
    general_knowledge_only: bool = False

    @property
    def tool_limits(self) -> tuple[tuple[FunctionTool, int], ...]:
        return tuple(
            (tool, limit)
            for enabled, tool, limit in (
                (self.catalog, search_games, MAX_CATALOG_CALLS),
                (self.knowledge, search_knowledge, 2),
                (self.videos, search_videos, 1),
            )
            if enabled
        )

    @property
    def max_turns(self) -> int:
        # Cada rodada pode consultar uma ferramenta; reservar a resposta final.
        return 1 + sum(limit for _, limit in self.tool_limits)

    def instructions(self) -> str:
        return "## Capacidades desta requisição\n" + "\n".join((
            "Este estado é definido pelo backend e prevalece sobre instruções que pressupõem ferramentas disponíveis.",
            ("Catálogo: search_games disponível, até duas consultas; uma consulta ainda pode falhar."
             if self.catalog else
             "Catálogo indisponível: use conhecimento confiável sobre jogos, sem inventar consultas ou links de compra."),
            ("RAG: search_knowledge disponível, até duas consultas."
             if self.knowledge else
             "Base RAG indisponível: explique o que souber com segurança, sem inventar citações ou reutilizar marcadores."),
            ("Vídeos: search_videos disponível com autorização, até uma consulta."
             if self.videos else
             "Busca de vídeos indisponível nesta requisição: não há autorização ou integração ativa; não prometa pesquisa ou reprodução nem invente resultados."),
            "Use somente as ferramentas listadas nesta requisição. Responda sem narrar o processo de busca.",
        ))


def _read_instructions(path: Path) -> str:
    try:
        instructions = path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        raise AIConfigurationError() from None
    if not instructions:
        raise AIConfigurationError()
    return instructions


def load_instructions() -> str:
    """Ler a versão salva em UTF-8 a cada criação do agente, sem cache ou fallback."""
    return _read_instructions(INSTRUCTIONS_PATH)


def _instructions(capabilities: AgentCapabilities, request: ChatRequest | None) -> str:
    sections = [load_instructions()]
    if capabilities.catalog:
        sections.append(_read_instructions(STORES_PATH))
    if capabilities.knowledge:
        sections.append(_read_instructions(KNOWLEDGE_PATH))
        if capabilities.general_knowledge_only:
            sections.append(
                "Este índice contém apenas guias gerais. Consulte search_knowledge apenas "
                "com game=null para dúvidas de plataforma e serviço. Para um jogo específico, "
                "use os metadados do catálogo quando disponíveis. Não extrapole um guia geral."
            )
        else:
            sections.append(
                "Para mecânicas, estratégias e procedimentos de um título, consulte "
                "search_knowledge com game igual ao nome exato e a versão se conhecida."
            )
    if capabilities.videos:
        sections.append(_read_instructions(VIDEOS_PATH))
    sections.append(capabilities.instructions())
    if request and (hint := conversation_hints(request)):
        sections.append(hint.strip())
    return "\n\n".join(sections)


def create_game_agent(
    settings: AISettings, client: AsyncOpenAI, *, capabilities: AgentCapabilities,
    request: ChatRequest | None = None,
) -> Agent[CatalogContext]:
    return Agent(
        name="ChatQuest",
        instructions=_instructions(capabilities, request),
        model=OpenAIResponsesModel(model=settings.model, openai_client=client),
        model_settings=ModelSettings(
            max_tokens=settings.max_output_tokens, store=False, parallel_tool_calls=False,
        ),
        tools=[tool for tool, _ in capabilities.tool_limits],
    )
