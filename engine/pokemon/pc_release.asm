; Carry means the player explicitly confirmed the Pokémon in wWhichPokemon.
ChooseBoxMonToRelease::
	farcall ResetItemListPosition
.loop
	call LoadScreenTilesFromBuffer2DisableBGTransfer
	ld hl, .question
	call PrintText
	farcall RestoreReleaseListPosition
	ld a, [wCurrentMenuItem]
	ld [wPartyAndBillsPCSavedMenuItem], a
	farcall DisplayReleaseMonListMenu
	jr c, .cancel
	farcall SaveItemListPosition
	ld a, [wMenuExitMethod]
	cp INSPECT_MENU_ITEM
	jr z, .viewStats
	ld a, [wWhichPokemon]
	push af
	ld a, [wCurPartySpecies]
	ld [wNamedObjectIndex], a
	call GetMonName
	ld hl, .identity
	call PrintText
	farcall YesNoChoiceDefaultNo
	pop af
	ld [wWhichPokemon], a
	ld a, [wCurrentMenuItem]
	and a
	jr nz, .loop
	scf
	ret
.cancel
	and a
	ret
.viewStats
	ld a, BOX_DATA
	ld [wMonDataLocation], a
	farcall ViewPCMonStats
	ld a, [wActionListPreviousScroll]
	ld [wListScrollOffset], a
	farcall RestoreStatsPCSelection
	ld a, [wPartyAndBillsPCSavedMenuItem]
	ld [wCurrentMenuItem], a
	farcall SaveItemListPosition
	jp .loop

.question
	text_far _ReleaseWhichMonText
	text_end

.identity
	text "Release @"
	text_ram wStringBuffer
	text_low
	text "Species @"
	text_ram wNameBuffer
	text_end
