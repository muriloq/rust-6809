* Original optional CoVDG Level 1 extension for coco-runtime.
* SS $CC is a private, probed extension; stock drivers remain unchanged.
* GetStat: X=$4354 ('CT'), Y=1. SetStat: X=4 (SG12) or 6 (SG24).
* The caller must first allocate/select the ordinary 6K graphics screen.
* No application pointer is trusted and the existing driver owns all memory.
ConsoleABI          ldd       #$4354
                    std       R$X,x
                    ldd       #1
                    std       R$Y,x
                    clrb
                    rts
ConsoleSG           ldx       PD.RGS,y
                    ldd       R$X,x
                    cmpd      #4
                    beq       ConsoleSGReady
                    cmpd      #6
                    bne       ConsoleSGBad
ConsoleSGReady      lda       <V.Rdy,u
                    beq       ConsoleSGBad
                    lda       >PIA1Base+2
                    anda      #$0F
                    sta       >PIA1Base+2
                    sta       <V.PIA1,u
                    sta       >$FFC0
                    sta       >$FFC5
                    cmpb      #4
                    bne       ConsoleSG24
                    sta       >$FFC2
                    bra       ConsoleSGDone
ConsoleSG24         sta       >$FFC3
ConsoleSGDone       clrb
                    rts
ConsoleSGBad        comb
                    ldb       #E$BMode
                    rts
