"""Win three Gym battles and check the badge tune, victory music and TM rewards."""

import argparse
from pathlib import Path

from adventure_checkpoints import A, UP, advance_text_until, checkpoint, set_event
from battle_pace import restore, snapshot
from battle_stats_return import battle_ready
from cartridge_smoke import Game, seed_party


# Trainer class, name, Gym map, width, player's square, city, badge bit and TM.
GYMS = (
    (0x23, "Misty", 0x41, 5, (4, 3), 0x03, 1, 11),
    (0x28, "Sabrina", 0xb2, 10, (9, 9), 0x0a, 5, 46),
    (0x27, "Blaine", 0xa6, 10, (3, 4), 0x08, 6, 38),
)


def sound_id(game, label, headers):
    return (game.addresses[label][1] - game.addresses[headers][1]) // 3


def check_ball_sound(game):
    # The badge request uses the number just after the two-channel Poké Ball sound.
    bank, header = game.addresses["SFX_Ball_Poof"]
    ball = sound_id(game, "SFX_Ball_Poof", "SFX_Headers_2")
    game.put("wAudioROMBank", (bank,))
    for sound in (0xff, ball):  # Silence the field music, then play the Ball sound.
        game.cpu.af = sound << 8
        game.invoke("PlaySound")
        game.return_to_stub()
    assert game.get_bytes("wSfxHeaderPointer", 2) == header.to_bytes(2, "big")
    assert game.get_bytes("wChannelSoundIDs", 8)[4:] == bytes((ball, 0, 0, ball))


def check_gym(game, trainer_class, leader, map_id, width, square, city, badge_bit, tm):
    checkpoint(game, map_id, width, *square, last_map=city)
    game.press(UP)
    game.press(A)
    advance_text_until(game, lambda: battle_ready(game))
    assert game.get("wTrainerClass") == trainer_class, leader

    cue = sound_id(game, "SFX_Get_Key_Item_1", "SFX_Headers_1")
    victory = sound_id(game, "Music_DefeatedGymLeader", "SFX_Headers_2")
    battle_bank = game.addresses["Music_DefeatedGymLeader"][0]
    heard = resumed = False
    for _ in range(1000):
        game.press(A)  # Choose FIGHT and the first move, or advance the dialogue.
        game.tick(4)
        bank = game.get("wAudioROMBank")
        ids = game.get_bytes("wChannelSoundIDs", 8)
        if bank == battle_bank and cue in ids[4:]:
            assert ids[7] != cue, (leader, "badge used the Poké Ball noise channel")
            if not heard:
                assert ids[4:7] == bytes([cue] * 3)
                assert "BADGE" in game.visible_text(), game.visible_text()
                assert ids[:3] == bytes([victory] * 3)
                heard = True
            assert not resumed, (leader, "badge tune played twice")
        elif heard and bank == battle_bank and ids[:3] == bytes([victory] * 3):
            resumed = True
        if game.get("wObtainedBadges") == 1 << badge_bit and game.get("wCurMapScript") == 0:
            break
    else:
        raise AssertionError(f"{leader}'s battle did not finish.\n{game.visible_text()}")
    assert heard and resumed, (leader, "badge tune or victory music missing")
    assert game.get("wBeatGymFlags") & (1 << badge_bit)
    assert game.get_bytes("wNumBagItems", 4) == bytes((1, 0xc8 + tm, 1, 0xff))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--sameboy", type=Path, required=True)
    parser.add_argument("--boot", type=Path, required=True)
    args = parser.parse_args()
    # All three colors use the same Gym scripts and battle sound bank.
    with Game(args.sameboy, args.boot, args.directory / "pokegreen.gbc") as game:
        game.new_game()
        seed_party(game)
        game.put("wOptions", (0xc1,))
        game.put("wPartyMon1OTID", game.get_bytes("wPlayerID", 2))
        game.put("wPartyMon1Level", (100,))
        game.put("wPartyMon1BoxLevel", (100,))
        game.put("wPartyMon1Exp", (1_250_000).to_bytes(3, "big"))
        game.put("wPartyMon1Moves", (0x46, 0, 0, 0))  # Strength
        for stat in ("Attack", "Speed"):
            game.put("wPartyMon1" + stat, (1, 200))
        set_event(game, 0xba)  # The trainer beside Misty has already battled.
        start = snapshot(game)
        check_ball_sound(game)
        for gym in GYMS:
            restore(game, start)
            check_gym(game, *gym)
            print(f"{args.directory.name} Green passed {gym[1]}'s badge and TM handoff.", flush=True)


if __name__ == "__main__":
    main()
