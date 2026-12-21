; Play packed 4-bit PCM from BASIC before the banked Rust game loads.
        org     $3400
        include "pcm4_wobble.asm"
caption_data
        includebin "goblin-caption.sg24"
speech_data
        includebin "goblin-voice.pcm"
speech_end
