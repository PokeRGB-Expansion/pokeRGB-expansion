"""Ask the designer for a diploma and have Oak rate the same Pokédex at a PC."""

import argparse
from pathlib import Path

from adventure_checkpoints import set_event
from battle_caught_marker import DEX_EVENT
from battle_pace import restore, snapshot
from cartridge_smoke import Game
from field_shortcuts import A, DOWN, face, shows
from sprite_storage import direct_access
from trainer_hints import read_page

KANTO = set(range(1, 151))
MEW = 151


def seed_collection(game, owned):
    flags = bytearray(19)
    for number in owned:
        byte, bit = divmod(number - 1, 8)
        flags[byte] |= 1 << bit
    game.put("wPokedexOwned", flags)
    game.put("wPokedexSeen", (0xFF,) * 18 + (0x7F,))  # All 151 seen.


def designer(game, complete):
    game.enter_map(0x82, 4, 2, 4)  # Celadon Mansion 3F, facing the game designer.
    face(game, 4)
    game.press(A)
    if complete:
        read_page(game, "Diploma", "GAME FREAK")
    else:
        read_page(game, "When you finish", "come tell me")


def oak(game, count, complete):
    game.enter_map(0x29, 7, 13, 4)  # Viridian Pokémon Center, in front of the PC.
    face(game, 4)
    game.press(A)
    shows(game, "OAK", "LOG OFF", accept=True)
    for row in (1, 2):
        game.press(DOWN)
        game.wait(lambda: game.get("wCurrentMenuItem") == row)
        game.tick(15)
    game.press(A)
    shows(game, "rated", "YES", "NO", accept=True)
    game.press(A)
    read_page(game, "151", "seen", "owned")
    rows = game.visible_text().splitlines()
    assert any(str(count) in row and "owned" in row for row in rows), rows
    if complete:
        read_page(game, "entirely complete")
        sound = "SFX_Get_Item2_1"
    elif count < 20:
        read_page(game, "right track")  # Mew still counts toward ordinary milestones.
        sound = "SFX_Pokedex_Rating_1"
    else:
        read_page(game, "authority now")
        sound = "SFX_Get_Key_Item_1"
    bank, address = game.addresses[sound]
    sound_id = (address - game.addresses["SFX_Headers_1"][1]) // 3
    game.wait(lambda: game.get("wChannelSoundIDs", 4) == sound_id
              and game.get("wAudioROMBank") == bank, accept=True)


def check(game, minimal, custom):
    game.new_game()
    set_event(game, DEX_EVENT)
    game.put("wOptions", (0xC1,))
    start = snapshot(game)
    cases = [(KANTO - {150}, False),
             ((KANTO - {150}) | {MEW}, minimal),
             ((KANTO - {1}) | {MEW}, minimal),
             (KANTO, True), (KANTO | {MEW}, True),
             (set(range(1, 10)) | {MEW}, False)]
    if custom:
        # A hack author makes #001 optional and requires Mew instead.
        rom = direct_access(game, 0)
        bank, address = game.addresses["RequiredPokedexSpecies"]
        offset = bank * 0x4000 + address % 0x4000
        rom[offset] &= 0xFE
        rom[offset + 18] |= 0x40
        cases = [(KANTO, False), ((KANTO - {1}) | {MEW}, True)]
    for owned, complete in cases:
        for check_screen, arguments in ((designer, (complete,)), (oak, (len(owned), complete))):
            restore(game, start)
            seed_collection(game, owned)
            before = game.get_bytes("wPokedexOwned", 19)
            check_screen(game, *arguments)
            assert game.get_bytes("wPokedexOwned", 19) == before
    if not custom:
        # The Hall of Fame copies Oak's rating to its own player summary.
        restore(game, start)
        seed_collection(game, (KANTO - {150}) | {MEW})
        game.invoke("HoFDisplayPlayerStats")
        read_page(game, "Seen", "151", "Owned", "150")
        read_page(game, "entirely complete" if minimal else "authority now")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--sameboy", type=Path, required=True)
    parser.add_argument("--boot", type=Path, required=True)
    args = parser.parse_args()
    minimal = args.directory.name == "minimal"
    for color in ("red", "blue", "green"):
        rom = args.directory / f"poke{color}.gbc"
        with Game(args.sameboy, args.boot, rom) as game:
            check(game, minimal, custom=False)
        if not minimal and color == "red":
            with Game(args.sameboy, args.boot, rom) as game:
                check(game, minimal, custom=True)
        print(f"{args.directory.name} {color} passed the diploma and Oak PC checks.", flush=True)


if __name__ == "__main__":
    main()
