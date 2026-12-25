; Disk BASIC 1.1 enters at $2602 after checking the signature.
; Feed the command to Color BASIC's direct-mode parser as if entered
; at the prompt. $02DC points one byte before the text in LINBUF.
        org   $2600
        fcc   /OS/
        ldx   #command
        ldu   #$02dd
copy    lda   ,x+
        sta   ,u+
        bne   copy
        ; DOS may have overwritten the zero byte immediately before
        ; BASIC's program text. Restore it before loading the launcher.
        ldx   >$0019
        clr   -1,x
        clr   >$0070
        ldx   #$02dc
        andcc #$fe
        jmp   $ac7f
command fcc   /DRIVE 0:RUN"GOBLIN"/
        fcb   0
