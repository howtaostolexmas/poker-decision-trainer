from poker_decision_trainer.pictures import COLOURS, cards_html, range_html, starting_hands
from poker_decision_trainer.villain import STARTING_RANGE, villain_combos


def test_grid_colours_exactly_the_starting_range():
    hands = starting_hands()
    assert {("2", "2", "pair"), ("A", "2", "suited"), ("A", "T", "offsuit")} <= hands
    assert ("A", "9", "offsuit") not in hands
    assert ("5", "3", "suited") not in hands
    grid = range_html().split('role="img"')[1]
    for kind, colour in COLOURS.items():
        assert grid.count(colour) == sum(hand[2] == kind for hand in hands)
    # The picture covers the same number of two-card combinations as the range.
    sizes = {"pair": 6, "suited": 4, "offsuit": 12}
    assert sum(sizes[kind] for _, _, kind in hands) == len(
        villain_combos(STARTING_RANGE, [])
    )


def test_cards_show_ten_and_suits():
    html = cards_html("Th As")
    assert "10♥" in html and "A♠" in html
