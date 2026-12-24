"""Catálogo fixo para comparar versões do agente com as mesmas evidências."""

from datetime import UTC, datetime

from app.catalog.errors import CatalogProviderError
from app.catalog.schemas import CatalogDiscoveryQuery, CatalogGame, CatalogSearchResult, StoreLink


def game(
    id: int,
    name: str,
    summary: str,
    platforms: list[str],
    genres: list[str],
    modes: list[str],
    steam_id: int | None = None,
) -> CatalogGame:
    return CatalogGame(
        id=id, name=name, summary=summary, platforms=platforms, genres=genres,
        game_modes=modes, store_links=(
            [StoreLink(store="Steam", url=f"https://store.steampowered.com/app/{steam_id}/")]
            if steam_id is not None else []
        ),
    )


# IDs são locais ao benchmark. Resumos são recortes de evidência para a avaliação.
GAMES = (
    game(
        1, "Portal 2",
        "First-person puzzle rooms solved with paired portals. The separate two-player campaign "
        "is playable online on PC. Both players coordinate portals and switches.",
        ["PC (Microsoft Windows)"], ["Puzzle", "Adventure"], ["Single player", "Co-operative"], 620,
    ),
    game(
        2, "It Takes Two",
        "Two-player adventure with online or local co-op. It alternates platforming, "
        "puzzles and timing-based team tasks, with mechanics changing across levels.",
        ["PC (Microsoft Windows)", "Nintendo Switch", "PlayStation 5", "Xbox Series X|S"],
        ["Platform", "Puzzle", "Adventure"], ["Co-operative"], 1426210,
    ),
    game(
        3, "Unravel Two",
        "Two yarn characters help each other through puzzles and platforming. "
        "Two players can share one Nintendo Switch in local co-op. Native online co-op is absent.",
        ["Nintendo Switch", "PC (Microsoft Windows)"],
        ["Puzzle", "Platform"], ["Single player", "Co-operative"], 1225570,
    ),
    game(
        4, "Stardew Valley",
        "Farm at your own pace with crops, animals and fishing. Combat exists in the mines "
        "but is not the focus of farming; solo play is available.",
        ["PC (Microsoft Windows)", "Nintendo Switch"], ["Simulator", "Role-playing (RPG)"],
        ["Single player", "Co-operative"], 413150,
    ),
    game(
        5, "Into the Breach",
        "Single-player turn-based tactical puzzles. Enemy moves are telegraphed in advance "
        "and individual missions are short. Single-player offline play is available on Switch.",
        ["PC (Microsoft Windows)", "Nintendo Switch"], ["Strategy", "Turn-based strategy (TBS)"],
        ["Single player"], 590380,
    ),
    game(
        6, "Hades",
        "Real-time action roguelike about fighting through the underworld. "
        "Runs consist of rooms and require quick movement and dodges.",
        ["PC (Microsoft Windows)", "Nintendo Switch"], ["Hack and slash/Beat 'em up", "Adventure"],
        ["Single player"], 1145360,
    ),
    game(
        7, "Baldur's Gate 3",
        "A role-playing game with turn-based combat. Available for Xbox Series X|S; "
        "this fixture has no regional price, promotion or store link.",
        ["PC (Microsoft Windows)", "PlayStation 5", "Xbox Series X|S"], ["Role-playing (RPG)"],
        ["Single player", "Co-operative"],
    ),
)

PLATFORMS = {
    "pc": "pc (microsoft windows)",
    "switch": "nintendo switch",
    "ps5": "playstation 5",
    "xbox": "xbox series x|s",
}


class BenchmarkCatalog:
    def __init__(self, *, unavailable: bool = False):
        self.unavailable = unavailable

    async def search(self, params: CatalogDiscoveryQuery) -> CatalogSearchResult:
        if self.unavailable:
            raise CatalogProviderError("Indisponibilidade simulada para a avaliação")
        query = (params.query or "").casefold()
        platform = (params.platform or "").casefold()
        platform = PLATFORMS.get(platform, platform)
        games = [
            game for game in GAMES
            if query in game.name.casefold()
            and self._matches(platform, game.platforms)
            and self._matches(params.genre, game.genres)
            and self._matches(params.game_mode, game.game_modes)
        ]
        return CatalogSearchResult(
            query=params.query or "", games=games[:params.limit],
            retrieved_at=datetime(2026, 1, 1, tzinfo=UTC),
        )

    @staticmethod
    def _matches(filter_name: str | None, values: list[str]) -> bool:
        return not filter_name or filter_name.casefold() in {value.casefold() for value in values}
