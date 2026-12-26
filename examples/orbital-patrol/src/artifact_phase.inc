/* Shared by the cover, the BASIC loader and the low-RAM title trampoline. */
.set ORBITAL_ARTIFACT_PHASE, 0x4c7f

.macro orbital_flip_artifact_phase
        lda ORBITAL_ARTIFACT_PHASE
        eora #1
        sta ORBITAL_ARTIFACT_PHASE
.endm
