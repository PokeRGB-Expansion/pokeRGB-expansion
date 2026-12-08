"""Trade a voucher or doll at the counter and in Copycat's room."""

import argparse
from pathlib import Path

from adventure_checkpoints import event
from battle_pace import restore, snapshot
from cartridge_smoke import Game
from celadon_roof_transactions import assert_bag, finish, setup_bag
from field_shortcuts import A, face

VOUCHER, BICYCLE = 0x2D, 0x06
DOLL, TM31 = 0x33, 0xE7
FILLERS = [(item, 1) for item in range(0x0A, 0x1D)]


def meet(game, copycat):
    game.new_game()
    game.put("wOptions", (1,))
    if copycat:
        game.enter_map(0xB0, 4, 4, 4, last_map=8)
        # Keep Copycat on her starting tile while setting up repeated visits.
        game.put("wSprite01StateData2MapY", (7, 8))
        game.put("wSprite01StateData1YPixels", (44, 0, 64))
        game.put("wSprite01StateData2MovementByte1", (0xFF,))
        game.put("wSprite01StateData2MovementDelay", (255,))
        game.put("wSprite01StateData1MovementStatus", (2, 0, 0))
        game.tick(6)
    else:
        game.enter_map(0x42, 4, 6, 4, last_map=3)
    face(game, 4)


def check_exchange(game, core, copycat):
    payment, reward, claimed = (DOLL, TM31, 0x340) if copycat else (VOUCHER, BICYCLE, 0xC0)
    received = ("received", "TM31") if copycat else ("for a BICYCLE",)
    refused = ("Your BAG is full",) if copycat else ("room for this",)
    repeat = ("Thanks for TM31",) if copycat else ("your new BICYCLE",)
    meet(game, copycat)
    initial = snapshot(game)
    cases = [
        ([(payment, 1)] + FILLERS[:-1], FILLERS[:-1] + [(reward, 1)]),
        (FILLERS + [(payment, 1)], FILLERS + [(reward, 1)] if core else None),
    ]
    if copycat:
        # Two dolls keep their slot. An existing reward stack may still fit.
        cases.extend([
            ([(DOLL, 2)] + FILLERS, None),
            ([(TM31, 98), (DOLL, 2)] + FILLERS[:-1],
             [(TM31, 99), (DOLL, 1)] + FILLERS[:-1]),
            ([(TM31, 99), (DOLL, 1)] + FILLERS[:-1],
             [(TM31, 99)] + FILLERS[:-1] + [(TM31, 1)] if core else None),
        ])
    for before, after in cases:
        restore(game, initial)
        setup_bag(game, before)
        money = game.get_bytes("wPlayerMoney", 3)
        game.press(A)
        if after is None:
            finish(game, refused)
            assert_bag(game, before)
            assert not event(game, claimed)
            # Make room, then claim the same reward from the same NPC.
            setup_bag(game, [(payment, 1)])
            after = [(reward, 1)]
            game.press(A)
        finish(game, received)
        assert_bag(game, after)
        assert event(game, claimed)
        game.press(A)
        finish(game, repeat)
        assert_bag(game, after)
        assert game.get_bytes("wPlayerMoney", 3) == money


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--sameboy", type=Path, required=True)
    parser.add_argument("--boot", type=Path, required=True)
    args = parser.parse_args()
    for color in ("red", "blue", "green"):
        for copycat in (False, True):
            with Game(args.sameboy, args.boot, args.directory / f"poke{color}.gbc") as game:
                check_exchange(game, args.directory.name == "core", copycat)
        print(f"{args.directory.name} {color} passed the voucher and doll exchanges.", flush=True)


if __name__ == "__main__":
    main()
