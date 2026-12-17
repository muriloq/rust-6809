"""Narrow corrections to the pinned OS-9 script, preserving its CRT and format."""
def corrected_script(source):
    replacements={
        '__data_image_end = .;':'. = MAX(., __data_image_start + 2); /* keep empty constructor bounds in a real data region */\n        __data_image_end = .;',
        '*(.bss .bss.*)':'*(.bss .bss.*)\n        *(.noinit .noinit.*)',
        '__data_start    = ALIGN(__dp_end, 2);':'__data_start    = ALIGN(__dp_end, ALIGNOF(.data));',
        '__bss_start     = __data_start + __data_size;':'__bss_start     = ALIGN(__data_start + __data_size, ALIGNOF(.bss));',
        '__heap_start    = __bss_start + __bss_size;':'__heap_start    = ALIGN(__bss_start + __bss_size, ALIGNOF(.heap));',
    }
    for old,new in replacements.items():
        if source.count(old)!=1:raise ValueError('pinned OS-9 linker script changed: '+old)
        source=source.replace(old,new)
    return source
