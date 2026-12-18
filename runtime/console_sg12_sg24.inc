* PT: Extensao opt-in CoVDG, ABI 2. EN: Opt-in CoVDG extension, ABI 2.
* GetStat $CC: X=$4354, Y=2. SetStat X: SG=2/4/6, PMODE=$B003/$C004/$D005.
* CSS may set bit 3 of the high byte. Driver retains its existing 6K allocation.
* Exclusive screen ownership; no cross-terminal switching while active.
ConsoleABI          ldd       #$4354
                    std       R$X,x
                    ldd       #2
                    std       R$Y,x
                    clrb
                    rts
ConsoleSG           ldx       PD.RGS,y
                    ldd       R$X,x
                    cmpd      #2
                    beq       ConsoleReady
                    cmpd      #4
                    beq       ConsoleReady
                    cmpd      #6
                    beq       ConsoleReady
                    pshs      a
                    anda      #$F7
                    cmpd      #$B003
                    beq       ConsoleBitmap
                    cmpd      #$C004
                    beq       ConsoleBitmap
                    cmpd      #$D005
                    beq       ConsoleBitmap
                    puls      a
                    bra       ConsoleBad
ConsoleBitmap       puls      a
ConsoleReady        pshs      d,y
                    lda       <V.Rdy,u
                    beq       ConsoleNoScreen
                    lda       >PIA1Base+2
                    anda      #7
                    ora       ,s
                    sta       >PIA1Base+2
                    sta       <V.PIA1,u
                    ldb       1,s
                    ldx       #$FFC0
                    ldy       #3
ConsoleSAM          lsrb
                    bcc       ConsoleClear
                    sta       1,x
                    bra       ConsoleNext
ConsoleClear        sta       ,x
ConsoleNext         leax      2,x
                    leay      -1,y
                    bne       ConsoleSAM
                    leas      2,s
                    puls      y
                    clrb
                    rts
ConsoleNoScreen     leas      2,s
                    puls      y
ConsoleBad          comb
                    ldb       #E$BMode
                    rts
