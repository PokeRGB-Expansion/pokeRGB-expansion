; Core requires every species except Mew. Set a species' bit to 0 to make it optional.
RequiredPokedexSpecies::
	bit_array
	FOR dex_number, 1, NUM_POKEMON + 1
		dbit dex_number != DEX_MEW
	ENDR
	end_bit_array NUM_POKEMON
