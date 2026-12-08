import os
import sys

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from pokecli.display.common import METHOD_COLORS, TYPE_COLORS, get_chars, uses_unicode
from pokecli.models.pokemon import Pokemon, PokemonMoveEntry

STAT_BAR_MAX = 255


def _stat_bar(value: int, width: int = 20, *, unicode: bool = True) -> str:
    filled = round(value / STAT_BAR_MAX * width)
    if unicode:
        return "\u2588" * filled + "\u2591" * (width - filled)
    return "#" * filled + "." * (width - filled)


def render_pokemon(pokemon: Pokemon, console: Console) -> None:
    # Header info
    header = Text()
    header.append(f"#{pokemon.id}  ", style="dim")
    header.append(pokemon.name.capitalize(), style="bold white")
    header.append(
        f"   Height: {pokemon.height / 10:.1f}m   Weight: {pokemon.weight / 10:.1f}kg",
        style="dim",
    )
    if pokemon.base_experience is not None:
        header.append(f"   Base XP: {pokemon.base_experience}", style="dim")

    # Types
    type_badges = []
    for pt in sorted(pokemon.types, key=lambda t: t.slot):
        color = TYPE_COLORS.get(pt.type.name, "white")
        type_badges.append(f"[bold {color}] {pt.type.name.upper()} [/]")
    types_line = "  ".join(type_badges)

    _uses_unicode = uses_unicode(console)
    _supports_hyperlinks = console.is_terminal and (
        sys.platform != "win32" or bool(os.environ.get("WT_SESSION"))
    )

    # Stats table
    stats_table = Table(show_header=True, header_style="bold", box=None, padding=(0, 1))
    stats_table.add_column("Stat", style="dim", width=14)
    stats_table.add_column("Base", justify="right", width=4)
    stats_table.add_column("Bar", width=22)
    for ps in pokemon.stats:
        bar = _stat_bar(ps.base_stat, unicode=_uses_unicode)
        stats_table.add_row(ps.stat.name, str(ps.base_stat), f"[green]{bar}[/]")

    # Abilities
    ability_parts = []
    for pa in sorted(pokemon.abilities, key=lambda a: a.slot):
        label = pa.ability.name
        if pa.is_hidden:
            label += " [dim](hidden)[/dim]"
        ability_parts.append(label)
    abilities_line = f"  {get_chars(console).bullet}  ".join(ability_parts)

    # Sprites
    sprites = pokemon.sprites
    sprite_url = sprites.front_default or "(no sprite)"
    sprite_line = (
        f"[bold]Sprite:[/bold] [link={sprite_url}]{sprite_url}[/link]"
        if _supports_hyperlinks
        else f"[bold]Sprite:[/bold] {sprite_url}"
    )

    panel_content = (
        f"{types_line}\n\n[bold]Abilities:[/bold] {abilities_line}\n\n{sprite_line}\n\n"
    )

    console.print(Panel(header, expand=False))
    console.print(panel_content)
    console.print(stats_table)


def _render_move_summary(
    moves: list[PokemonMoveEntry], console: Console, chars
) -> None:
    """Render the method breakdown summary below the moves table."""
    from collections import Counter

    counts = Counter(m.learn_method for m in moves)
    total = sum(counts.values())
    separator = f"  {chars.bullet}  "
    parts = []
    for method in ("level-up", "machine", "egg", "tutor"):
        if method in counts:
            color = METHOD_COLORS.get(method, "white")
            parts.append(f"[{color}]{counts[method]} {method}[/]")
    console.print()
    console.print(
        f"  [bold]{total} moves[/bold]  {chars.dash}  " + separator.join(parts),
        highlight=False,
    )


def render_pokemon_moves(
    name: str,
    moves: list[PokemonMoveEntry],
    console: Console,
    *,
    move_filter: str | None = None,
    method_filter: str | None = None,
    game: str | None = None,
) -> None:
    chars = get_chars(console)

    if move_filter is not None and len(moves) == 1:
        m = moves[0]
        color = METHOD_COLORS.get(m.learn_method, "white")
        level_part = f" at level {m.level}" if m.learn_method == "level-up" else ""
        console.print(
            f"[bold white]{name.capitalize()}[/] can learn [bold]{m.name}[/] "
            f"via [{color}]{m.learn_method}[/]{level_part}."
        )
        return

    scope = f" in {game}" if game else ""
    if method_filter is not None:
        title = f"{name.capitalize()} {chars.dash} {method_filter} moves{scope} ({len(moves)})"
    else:
        title = (
            f"{name.capitalize()} {chars.dash} learnable moves{scope} ({len(moves)})"
        )

    table = Table(
        title=title,
        show_header=True,
        header_style="bold",
        box=None,
        padding=(0, 1),
    )
    table.add_column("Move", style="bold white", width=24)
    table.add_column("Method", width=12)
    table.add_column("Level", justify="right", width=6)

    for m in moves:
        color = METHOD_COLORS.get(m.learn_method, "white")
        level_str = str(m.level) if m.learn_method == "level-up" else chars.dash
        table.add_row(m.name, f"[{color}]{m.learn_method}[/]", level_str)

    console.print(table)

    if method_filter is None and moves:
        _render_move_summary(moves, console, chars)
