"""Check hidden pickup edits, old saves, and a missing collection flag in the game."""

import argparse
from pathlib import Path
from shutil import copyfile
import sys
from tempfile import TemporaryDirectory

from adventure_event_states import load_save
from cartridge_smoke import Game, seed_party
from field_shortcuts import face

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_game_data import check_hidden_pickups
from check_reference_colors import Cartridge


POTION, COIN_CASE = 0x14, 0x45
FOREST, GAME_CORNER = 0x33, 0x87
# The first pickup of each kind has bit 0 in its own saved flag array.
PICKUPS = (
    ("VIRIDIAN_FOREST", FOREST, 17, 1, 18, "HiddenItemCoords"),
    ("GAME_CORNER", GAME_CORNER, 10, 0, 8, "HiddenCoinCoords"),
)


def pickup_offsets(rom, name, x, y, table):
    event = rom.offset("HiddenEventsFor_" + name)
    while rom.data[event:event + 2] != bytes((y, x)):
        assert rom.data[event] != 0xff, name
        event += 6
    flag = rom.offset(table)
    assert rom.data[flag + 1:flag + 3] == bytes((y, x)), table
    return event, flag


def expect_error(rom, message):
    try:
        check_hidden_pickups(rom)
    except ValueError as error:
        assert message in str(error), error
    else:
        raise AssertionError(f"Expected the build to reject {message}")


def check_edits(rom, moved, stale):
    stock = rom.data
    paired, unpaired = bytearray(stock), bytearray(stock)
    for name, _, _, x, y, table in PICKUPS:
        event, flag = pickup_offsets(rom, name, x, y, table)
        paired[event + 1] = unpaired[event + 1] = paired[flag + 2] = x + 1

        rom.data = bytearray(stock)
        rom.data[event + 1] += 1
        expect_error(rom, f"{name} ({x + 1}, {y}): hidden pickup needs a matching row in {table}")

        rom.data = bytearray(stock)
        rom.data[event + 3:event + 6] = bytes(3)  # Replace the pickup handler.
        expect_error(rom, f"{name} ({x}, {y}): {table} row needs a matching hidden pickup")

        rom.data = bytearray(stock)
        rom.data[flag + 3:flag + 6] = stock[flag:flag + 3]
        expect_error(rom, f"{name} ({x}, {y}): duplicate saved flag")

        rom.data = bytearray(stock)
        rom.data[event + 6:event + 8] = stock[event:event + 2]
        expect_error(rom, f"{name} ({x}, {y}): two hidden pickups")
        rom.data = stock

    rom.data = paired
    check_hidden_pickups(rom)
    moved.write_bytes(paired)
    stale.write_bytes(unpaired)  # Exercise the runtime guard even if a patch skips the build check.


def interact(game, index, shift):
    _, map_id, width, x, y, _ = PICKUPS[index]
    game.enter_map(map_id, width, x + shift, y + 1)
    face(game, 4)  # Up
    game.press(4)  # A
    game.tick(90)


def check_play(library, boot, path, *, shift, enabled, save=None):
    with Game(library, boot, path) as game:
        if save is None:
            game.new_game()
            seed_party(game)
            game.put("wNumBagItems", (1, COIN_CASE, 1, 0xff))
            game.put("wPlayerCoins", (0, 0))
            game.put("wObtainedHiddenItemsFlags", bytes([0x44]) * 14)
            game.put("wObtainedHiddenCoinsFlags", (0x44, 0x44))
        else:
            load_save(game, save)
            game.wait(lambda: game.get("wCurMap") == GAME_CORNER)
            game.tick(90)

        flags = bytearray([0x44]) * 16
        if save is not None:
            flags[0] = flags[14] = 0x45
        assert game.get_bytes("wObtainedHiddenItemsFlags", 16) == flags
        for index, label in enumerate(("wObtainedHiddenItemsFlags", "wObtainedHiddenCoinsFlags")):
            # A failed search used to address bit 7 of the byte at offset 31.
            outside = game.get(label, 31)
            assert outside < 128
            interact(game, index, shift)
            if enabled:
                game.wait(lambda: game.get(label) & 1, accept=True)
                game.wait(lambda: "found" not in game.visible_text(), accept=True)
                game.tick(60)
                flags[(0, 14)[index]] |= 1
            assert game.get_bytes("wObtainedHiddenItemsFlags", 16) == flags
            assert game.get(label, 31) == outside
            collected = enabled or save is not None
            expect_bag = (2, COIN_CASE, 1, POTION, 1, 0xff) if collected else (1, COIN_CASE, 1, 0xff)
            assert game.get_bytes("wNumBagItems", len(expect_bag)) == bytes(expect_bag)
            expected_coins = 0x10 if save is not None or (enabled and index == 1) else 0
            assert game.get_bytes("wPlayerCoins", 2) == bytes((0, expected_coins))
        if enabled:
            game.invoke("SaveGameData")
            game.return_to_stub()
            return bytes(game.battery())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--sameboy", type=Path, required=True)
    parser.add_argument("--boot", type=Path, required=True)
    args = parser.parse_args()
    stock = args.directory / "pokegreen.gbc"
    with TemporaryDirectory() as temp:
        moved, stale = (Path(temp) / f"{name}.gbc" for name in ("moved", "stale"))
        for path in (moved, stale):
            copyfile(stock.with_suffix(".sym"), path.with_suffix(".sym"))
        check_edits(Cartridge(stock), moved, stale)
        emulator = args.sameboy, args.boot
        saved = check_play(*emulator, stock, shift=0, enabled=True)
        check_play(*emulator, moved, shift=1, enabled=False, save=saved)
        check_play(*emulator, moved, shift=1, enabled=True)
        check_play(*emulator, stale, shift=1, enabled=False)


if __name__ == "__main__":
    main()
