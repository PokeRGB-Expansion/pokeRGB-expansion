"""Play Lance's battle with a Psychic-weak lead and observe Dragonair's choices."""

import argparse
from pathlib import Path

from adventure_checkpoints import A, DOWN, advance_text_until
from battle_pace import restore, snapshot
from battle_stats_return import battle_ready
from cartridge_smoke import Game, seed_party
from move_swap_smoke import wait_row
from pc_browsing import name_bytes

LANCES_ROOM, LANCE = 0x71, 0x2f
NIDOKING, GYARADOS, DRAGONAIR = 0x07, 0x16, 0x59
THUNDERBOLT, LEER, AGILITY = 0x55, 0x2b, 0x61
DRAGONAIR_MOVES = {AGILITY: "AGILITY", 0x15: "SLAM", 0x52: "DRAGON RAGE", 0x3f: "HYPER BEAM"}
TACKLE, THUNDER_WAVE, CONFUSION, NIGHT_SHADE = 0x21, 0x56, 0x5d, 0x65
NORMAL, POISON, GROUND, GHOST = 0, 3, 4, 8


def face_dragonair(game):
    game.new_game()
    seed_party(game)
    game.put("wOptions", (0xc1,))  # Set style, no animations, fast text.
    game.put("wPartyCount", (1, NIDOKING, 0xff))
    game.put("wPartyMon1Species", (NIDOKING,))
    game.put("wPartyMon1Nick", name_bytes("NIDOKING"))
    game.put("wPartyMon1OTID", game.get_bytes("wPlayerID", 2))
    game.put("wPartyMon1Type1", (3, 4))  # Poison/Ground
    game.put("wPartyMon1Level", (100,))
    game.put("wPartyMon1BoxLevel", (100,))
    game.put("wPartyMon1Moves", (THUNDERBOLT, LEER, 0, 0))
    game.put("wPartyMon1PP", (15, 30, 0, 0))
    for field, value in (("HP", 310), ("MaxHP", 310), ("Speed", 230), ("Special", 240)):
        game.put("wPartyMon1" + field, value.to_bytes(2, "big"))

    game.enter_map(LANCES_ROOM, 13, 6, 2)
    advance_text_until(game, lambda: battle_ready(game))
    assert game.get("wTrainerClass") == LANCE and game.get("wEnemyMonSpecies2") == GYARADOS
    game.tick(20)
    game.press(A)
    wait_row(game, 1)
    game.press(A)  # Knock out Gyarados with Thunderbolt.
    advance_text_until(game, lambda: battle_ready(game) and game.get("wEnemyMonSpecies2") == DRAGONAIR)
    assert game.get_bytes("wEnemyMonMoves", 4) == bytes(DRAGONAIR_MOVES)
    assert game.get_bytes("wBattleMonType1", 2) == bytes((3, 4))
    game.tick(20)
    game.press(A)
    wait_row(game, 1)
    game.press(DOWN)
    wait_row(game, 2)  # Leer lets Dragonair act at full health.


def choose_leer(game):
    game.press(A)
    advance_text_until(game, lambda: "Enemy DRAGONAIR" in game.visible_text()
                       and "used " in game.visible_text())
    move = game.get("wEnemySelectedMove")
    assert move in DRAGONAIR_MOVES, game.visible_text()
    game.wait(lambda: DRAGONAIR_MOVES[move] in game.visible_text())
    return move


def check_battle(game, minimal):
    face_dragonair(game)
    if minimal:
        # Three uses reach the Speed cap. Dragonair still selects Agility again.
        for turn in range(4):
            if turn:
                advance_text_until(game, lambda: battle_ready(game))
                game.tick(18)
                game.press(A)
                wait_row(game, 2)
            assert choose_leer(game) == AGILITY
        assert game.get("wEnemyMonSpeedMod") == 13
        return ["AGILITY on four consecutive turns"]

    turn = snapshot(game)
    observed = set()
    # Replay the same decision with different controller timing. The game runs its
    # own single-player RNG. No trainer moves, scores or random rolls are injected.
    for delay in range(32):
        restore(game, turn)
        game.tick(delay)
        observed.add(choose_leer(game))
        if AGILITY in observed and len(observed) > 1:
            break
    assert AGILITY in observed and len(observed) > 1, observed
    return [DRAGONAIR_MOVES[move] for move in sorted(observed)]


def check_move_scores(game, minimal):
    # These direct scoring probes cover cases that Lance's moveset cannot.
    # A lower score is better. Tackle is the comparison move in each case.
    for move, target, setup_turn, expected in (
        (AGILITY, POISON, 0, (9 if minimal else 10, 10)),
        (AGILITY, POISON, 1, (8 if minimal else 9, 10)),
        (AGILITY, NORMAL, 0, (10, 10)),
        (CONFUSION, POISON, 0, (9, 10)),
        (NIGHT_SHADE, GHOST, 0, (9 if minimal else 10, 11)),  # Fixed damage, zero listed power.
        (THUNDER_WAVE, GROUND, 0, (11, 10)),  # Immunity still discourages use.
    ):
        game.put("wEnemyMonMoves", (move, TACKLE, 0, 0))
        game.put("wBattleMonType", (target, target))
        game.put("wAILayer2Encouragement", (setup_turn,))
        game.put("wBuffer", (10,) * 4)
        for label in ("AIMoveChoiceModification2", "AIMoveChoiceModification3"):
            game.invoke(label)
            game.return_to_stub()
        actual = tuple(game.get_bytes("wBuffer", 2))
        assert actual == expected, (move, target, setup_turn, expected, actual)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--sameboy", type=Path, required=True)
    parser.add_argument("--boot", type=Path, required=True)
    args = parser.parse_args()
    minimal = args.directory.name == "minimal"
    for color in ("red", "blue", "green"):
        with Game(args.sameboy, args.boot, args.directory / f"poke{color}.gbc") as game:
            moves = check_battle(game, minimal)
            check_move_scores(game, minimal)
        print(f"{args.directory.name} {color}: Lance's Dragonair used {', '.join(moves)}.", flush=True)


if __name__ == "__main__":
    main()
