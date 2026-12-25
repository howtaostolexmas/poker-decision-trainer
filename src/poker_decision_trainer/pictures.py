"""HTML pictures of cards and of villain's starting range."""

from .equity import villain_combos
from .villain import STARTING_RANGE

RANKS = "AKQJT98765432"
SUITS = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}
RED = "hd"

CARD = (
    "display:inline-block;min-width:44px;padding:8px 6px;margin-right:6px;"
    "text-align:center;font-size:26px;font-weight:700;line-height:1.1;"
    "background:#fff;border:1px solid #c3c2b7;border-radius:6px;"
)
CELL = "text-align:center;padding:3px 0;border-radius:3px;font-size:11px;line-height:1.3;"
COLOURS = {"pair": "#519ced", "suited": "#00b894", "offsuit": "#f47230"}
LABELS = {
    "pair": "คู่ (เลขเดียวกัน)",
    "suited": "สองใบดอกเดียวกัน",
    "offsuit": "สองใบคนละดอก",
}
OUTSIDE = "background:rgba(128,128,128,0.15);color:#898781;"


def cards_html(text: str) -> str:
    """Draw cards such as "Ah Td" as white tiles."""
    return "".join(
        f'<span style="{CARD}color:{"#c62828" if suit in RED else "#111"}">'
        f"{_rank(rank)}{SUITS[suit]}</span>"
        for rank, suit in text.split()
    )


def range_html() -> str:
    """Draw the starting range as a 13 x 13 grid with a legend.

    Pairs are on the diagonal, same-suit hands above it and the rest below.
    """
    included = starting_hands()
    cells = []
    for i, first in enumerate(RANKS):
        for j, second in enumerate(RANKS):
            kind = "pair" if i == j else "suited" if i < j else "offsuit"
            high, low = (first, second) if i <= j else (second, first)
            style = OUTSIDE
            if (high, low, kind) in included:
                style = f"background:{COLOURS[kind]};color:#111;font-weight:600;"
            gap = " " if "T" in (high, low) else ""  # "10 4", not "104"
            name = f"{_rank(high)}{gap}{_rank(low)}"
            cells.append(f'<div style="{CELL}{style}">{name}</div>')
    legend = "".join(
        '<span style="display:inline-block;margin-right:14px">'
        f'<span style="display:inline-block;width:12px;height:12px;margin-right:5px;'
        f'border-radius:3px;background:{COLOURS[kind]}"></span>{label}</span>'
        for kind, label in LABELS.items()
    )
    return (
        f'<div style="font-size:14px;margin-bottom:8px">{legend}'
        '<span style="display:inline-block">สีเทา = ไม่ได้อยู่ในช่วงไพ่ของเขา</span></div>'
        '<div role="img" aria-label="ตารางไพ่สองใบที่คู่แข่งอาจถือ" style="display:grid;'
        'grid-template-columns:repeat(13,minmax(0,1fr));gap:2px;max-width:520px">'
        f"{''.join(cells)}</div>"
    )


def starting_hands() -> set[tuple[str, str, str]]:
    """Starting range as (high rank, low rank, kind), read from the range itself."""
    hands = set()
    for combo in villain_combos(STARTING_RANGE, []):
        a, b = sorted((str(card) for card in combo), key=lambda c: RANKS.index(c[0]))
        kind = "pair" if a[0] == b[0] else "suited" if a[1] == b[1] else "offsuit"
        hands.add((a[0], b[0], kind))
    return hands


def _rank(rank: str) -> str:
    return "10" if rank == "T" else rank
