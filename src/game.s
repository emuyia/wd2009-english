@ Addresses of the game's functions
    .syntax unified
    .macro game name, at
    .global \name
    .type \name, %function
    .thumb_set \name, \at + 1
    .endm
    game game_colour, 0x448c
    game game_blit, 0x4598
    game game_draw, 0x48c4
    game game_frame, 0x1dcda
    game game_fill, 0x1deec
