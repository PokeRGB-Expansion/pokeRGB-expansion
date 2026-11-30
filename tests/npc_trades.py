"""Choose between two Abra at the Route 2 trade and confirm the individual."""

import argparse
from pathlib import Path

from adventure_checkpoints import advance_text_until
from cartridge_smoke import Game, seed_party
from field_shortcuts import face
from pc_browsing import A, B, DOWN, UP, name_bytes, rosters, shows
from tm_party_info import press

ABRA, MR_MIME = 0x94, 0x2a
ROUTE_2_TRADE_HOUSE = 0x30


def check_trade(game):
    game.new_game()
    seed_party(game)
    game.put("wOptions", (0xc1,))
    game.put("wPartySpecies", (ABRA, ABRA, 0xff))
    # A full-length nickname must still fit in the final question.
    for slot, nickname in enumerate(("PIP", "NOVAQUASAR"), 1):
        game.put(f"wPartyMon{slot}Species", (ABRA,))
        game.put(f"wPartyMon{slot}Nick", name_bytes(nickname))
    game.enter_map(ROUTE_2_TRADE_HOUSE, 4, 4, 2)
    face(game, 4)
    before = rosters(game)
    flags = game.get_bytes("wCompletedInGameTradeFlags", 2)

    def offer():
        press(game, A)
        advance_text_until(game, lambda: "trade one for" in game.visible_text() and "MR MIME" in game.visible_text())
        game.tick(24)

    def unchanged():
        assert rosters(game) == before
        assert game.get_bytes("wCompletedInGameTradeFlags", 2) == flags

    def select():
        press(game, A)
        shows(game, "Trade which", "ABRA", "PIP", "NOVAQUASAR")

    def confirm():
        press(game, A)
        shows(game, "Trade NOVAQUASAR", "for MR MIME", "YES", "NO")
        assert game.get("wCurrentMenuItem") == 1
        unchanged()

    # B declines at the original offer. Nothing has been selected yet.
    offer()
    press(game, B)
    shows(game, "Awww")
    press(game, B)
    game.tick(40)
    unchanged()

    offer()
    select()
    press(game, DOWN)
    game.wait(lambda: game.get("wCurrentMenuItem") == 1)
    confirm()
    press(game, A)  # NO is the default.
    shows(game, "Trade which", "NOVAQUASAR")
    assert game.get("wCurrentMenuItem") == 1
    unchanged()
    confirm()
    press(game, UP)
    press(game, B)  # B also backs out with YES highlighted.
    shows(game, "Trade which", "NOVAQUASAR")
    assert game.get("wCurrentMenuItem") == 1
    unchanged()
    press(game, B)
    shows(game, "Awww")
    press(game, B)
    game.tick(40)
    unchanged()

    offer()
    select()
    if game.get("wCurrentMenuItem") == 0:
        press(game, DOWN)
    confirm()
    press(game, UP)
    press(game, A)
    advance_text_until(game, lambda: game.get_bytes("wPartySpecies", 3) == bytes((ABRA, MR_MIME, 0xff))
                       and game.get_bytes("wPartyMon2Nick", 11) == name_bytes("MARCEL"))
    assert game.get_bytes("wPartyMon1Nick", 11) == name_bytes("PIP")
    assert game.get_bytes("wCompletedInGameTradeFlags", 2) == bytes((flags[0] | 2, flags[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--sameboy", type=Path, required=True)
    parser.add_argument("--boot", type=Path, required=True)
    args = parser.parse_args()
    for color in ("red", "blue", "green"):
        with Game(args.sameboy, args.boot, args.directory / f"poke{color}.gbc") as game:
            check_trade(game)
        print(f"{args.directory.name} {color}: named NPC trade, cancellation and exchange passed", flush=True)


if __name__ == "__main__":
    main()
