"""Read the burn lesson and Dire Hit advice through the field and Bag menus."""

import argparse
from pathlib import Path

from adventure_checkpoints import advance_text_until
from cartridge_smoke import Game
from cgb_compatibility import start_menu_row
from field_shortcuts import A, B, RIGHT, START, face, shows


def read_page(game, *words):
    advance_text_until(game, lambda: all(word in game.visible_text() for word in words))


def burn_lesson(game):
    game.enter_map(0x2B, 4, 3, 1)  # Face the Viridian school blackboard.
    face(game, 4)
    game.press(A)
    read_page(game, "heading", "FRZ")
    game.tick(22)
    game.press(RIGHT)  # BRN is to the right of SLP.
    game.tick(22)
    game.press(A)
    read_page(game, "A burn reduces", "ATTACK power")
    read_page(game, "ongoing damage")
    read_page(game, "Burns remain", "after battles")
    read_page(game, "BURN HEAL", "cure a burn")


def dire_hit_sign(game, minimal):
    game.enter_map(6, 25, 27, 16)  # The Trainer Tips sign outside the Celadon store.
    face(game, 4)
    game.press(A)
    read_page(game, "X ACCURACY boosts")
    if minimal:
        read_page(game, "SILPH designed", "DIRE HIT to boost")
        read_page(game, "critical hit odds")
        read_page(game, "One small problem", "It lowers them")
    else:
        read_page(game, "DIRE HIT jacks up", "the likelihood of")
        read_page(game, "critical hits")
    read_page(game, "Get your items at", "CELADON DEPT")


def dire_hit_bag(game, minimal):
    bag = bytes((1, 0x3A, 1, 0xFF))  # One Dire Hit.
    game.put("wNumBagItems", bag)
    start_menu_row(game, 1)
    shows(game, "DIRE HIT", "START INFO")
    game.press(START)
    shows(game, "Lowers critical" if minimal else "Raises critical", "hit odds", "B BACK")
    game.press(B)
    shows(game, "DIRE HIT", "START INFO")
    assert game.get_bytes("wNumBagItems", len(bag)) == bag


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--sameboy", type=Path, required=True)
    parser.add_argument("--boot", type=Path, required=True)
    args = parser.parse_args()
    minimal = args.directory.name == "minimal"
    for color in ("red", "blue", "green"):
        rom = args.directory / f"poke{color}.gbc"
        for check, parameters in ((burn_lesson, ()), (dire_hit_sign, (minimal,)),
                                  (dire_hit_bag, (minimal,))):
            with Game(args.sameboy, args.boot, rom) as game:
                game.new_game()
                game.put("wOptions", (0xC1,))  # Use fast text.
                check(game, *parameters)
        print(f"{args.directory.name} {color} passed the blackboard, sign and Bag checks.", flush=True)


if __name__ == "__main__":
    main()
