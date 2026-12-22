.macro pcm_voice phase, increment, samples
        ldd \phase,x
        addd \increment,x
        bcc .Lpcm_active\@
        ldd #$ff00
        clr \increment,x
        clr \increment+1,x
.Lpcm_active\@:
        std \phase,x
        eora #$80
        ldy #\samples+128
        lda a,y
.endm
