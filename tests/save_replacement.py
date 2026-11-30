"""Protect the older adventure before each first save from a new game."""

import argparse
from pathlib import Path

from adventure_checkpoints import CHAMPIONS_ROOM, HALL_OF_FAME, advance_text_until, checkpoint
from box_preview import expect_picker, select_box_menu
from cartridge_smoke import Game, older_save, seed_party
from interrupted_save_smoke import battery_offset, booted_game
from link_cable_smoke import A, B, DOWN, START, UP, Cable, face_receptionist, has_text, open_reception_save, setup_player
from pc_browsing import shows


OLD_ID, NEW_ID = bytes((0x12, 0x34)), bytes((0x56, 0x78))


def new_on_old(game, player_id=NEW_ID):
    game.invoke("MainMenu")
    shows(game, "CONTINUE", "NEW GAME")
    game.enter_new_game(continue_present=True)
    seed_party(game)
    game.put("wOptions", (1,))
    game.put("wPlayerID", player_id)


def saved_records(game):
    # All bytes from the Hall of Fame onwards belong to persistent storage.
    return bytes(game.battery()[battery_offset(game, "sHallOfFame"):])


def confirm_overwrite(game):
    game.wait(lambda: "Replace the older" in game.visible_text() and "YES" in game.visible_text())
    game.tick(16)
    assert game.get("wCurrentMenuItem") == 1


def choose_yes(game):
    game.press(UP)
    game.tick(16)
    assert game.get("wCurrentMenuItem") == 0
    game.press(A)


def check_pause(library, boot, rom, old):
    # Deliberately give both adventures the same trainer ID.
    with booted_game(library, boot, rom, old) as game:
        before = saved_records(game)
        new_on_old(game, OLD_ID)
        game.enter_map(0x29, 7, 13, 4)
        for replace in (False, True):
            game.press(START)
            shows(game, "SAVE", "OPTION")
            while game.get("wCurrentMenuItem") != game.get("wMaxMenuItem") - 3:
                game.press(DOWN)
                game.tick(16)
            game.press(A)
            shows(game, "SAVE the game", "YES")
            game.press(A)
            confirm_overwrite(game)
            assert saved_records(game) == before
            if replace:
                choose_yes(game)
                shows(game, "saved", "game", accept=True)
                assert game.get("wSaveFileStatus") == 2 and saved_records(game) != before
            else:
                # A on the default NO also declines.
                game.press(A)
                game.tick(60)
                assert saved_records(game) == before


def check_box(library, boot, rom, old, box):
    with booted_game(library, boot, rom, old) as game:
        before = saved_records(game)
        new_on_old(game)
        select_box_menu(game)
        if box == 2:
            game.press(DOWN)
            expect_picker(game, 2)
        for replace in (False, True):
            game.press(A)
            prompt = "SAVE the game" if box == 1 else "Save and change to"
            shows(game, prompt, "YES", "NO", accept=True)
            assert game.get("wCurrentMenuItem") == 0
            game.press(A)
            confirm_overwrite(game)
            assert saved_records(game) == before
            if replace:
                choose_yes(game)
                shows(game, "CHANGE BOX", "DEPOSIT")
                assert game.get("wCurrentBoxNum") == 0x80 + box - 1
                game.invoke("TryLoadSaveFile")
                game.return_to_stub()
                assert game.get_bytes("wPlayerID", 2) == NEW_ID
                game.invoke("GetMonCountsForAllBoxes")
                game.return_to_stub()
                assert game.get_bytes("wBoxMonCounts", 12) == bytes(12)
            else:
                game.press(B)
                expect_picker(game, box)
                assert saved_records(game) == before


def check_reception(library, boot, rom, old, replace):
    with booted_game(library, boot, rom, old) as first, Game(library, boot, rom) as peer:
        before = saved_records(first)
        new_on_old(first)
        face_receptionist(first)
        setup_player(peer, "PEER", 0x1b, "STAR", (0xab, 0xcd), 0x37, 20)
        with Cable(first, peer) as cable:
            open_reception_save(cable)
            cable.press(A, first)  # Peer stays at its ordinary save question.
            cable.wait(lambda: has_text(first, "Replace the older") and has_text(first, "YES"),
                       "the overwrite warning")
            cable.tick(16)
            assert first.get("wCurrentMenuItem") == 1
            assert saved_records(first) == before
            if replace:
                cable.press(UP, first)
                cable.tick(16)
                cable.press(A, first, peer)
                cable.wait(lambda: all(has_text(g, "TRADE CENTER") for g in (first, peer)),
                           "room selection on both endpoints")
            else:
                cable.press(B, first, peer)
                cable.tick(100)
                assert saved_records(first) == before
        first.invoke("TryLoadSaveFile")
        first.return_to_stub()
        assert first.get_bytes("wPlayerID", 2) == (NEW_ID if replace else OLD_ID)


def check_ending(library, boot, rom, old, replace):
    with booted_game(library, boot, rom, old) as game:
        before = saved_records(game)
        new_on_old(game)
        checkpoint(game, HALL_OF_FAME, 5, 4, 7, last_map=CHAMPIONS_ROOM)
        advance_text_until(game, lambda: "skip saving" in game.visible_text() and "YES" in game.visible_text())
        game.tick(16)
        assert game.get("wCurrentMenuItem") == 1 and saved_records(game) == before
        if replace:
            choose_yes(game)
        else:
            game.press(B)
        end_tiles = bytes((0x60, 0x7f, 0x62, 0x7f, 0x64))
        advance_text_until(game, lambda: game.get_bytes("wTileMap", 360)[164:169] == end_tiles,
                           attempts=1200)
        game.tick(750)  # The full save is after the credits.
        if not replace:
            assert saved_records(game) == before
        else:
            assert game.battery()[battery_offset(game, "sHallOfFame")] == 0x69
        game.invoke("TryLoadSaveFile")
        game.return_to_stub()
        assert game.get_bytes("wPlayerID", 2) == (NEW_ID if replace else OLD_ID)
        assert game.get("wNumHoFTeams") == int(replace)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--sameboy", type=Path, required=True)
    parser.add_argument("--boot", type=Path, required=True)
    args = parser.parse_args()
    rom = args.directory / "pokegreen.gbc"
    params = (args.sameboy, args.boot, rom, older_save(args.sameboy, args.boot, rom))
    check_pause(*params)
    for box in (1, 2):
        check_box(*params, box)
    for replace in (False, True):
        check_reception(*params, replace)
        check_ending(*params, replace)
    print(f"{args.directory.name}: confirmed and declined overwrites through SAVE, Bill's PC, Cable Club and the ending")


if __name__ == "__main__":
    main()
