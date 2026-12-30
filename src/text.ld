/* Addresses of the game's variables */
g_hangul_count = 0x01001010;
g_hangul = 0x01001014;
g_buffer = 0x0100a574;
g_buffer_size = 0x0100a578;
g_after_break = 0x0100a57c;
g_line_height = 0x0100a580;
g_shown = 0x0100a5fc;
g_length = 0x0100a600;
g_right = 0x0100a604;
g_left = 0x0100a608;
g_countdown = 0x0100a60c;
g_letters = 0x0100a6a0;
g_screen_width = 0x0100e974;

SECTIONS
{
    .text TEXT_START : { *(.text*) *(.rodata*) . = ALIGN(4); }
    /DISCARD/ : { *(.comment) *(.ARM.*) *(.note*) }
}
ASSERT(SIZEOF(.data) == 0 && SIZEOF(.bss) == 0, "text.c can't have variables")
