/* Process-local signal deferral, original 6809. No IRQ/FIRQ mask changes.
 * Only the intercept touches pending flags asynchronously. It calls no Rust,
 * touches no DP scratch, allocates nothing and uses the kernel's RTI frame. */
.section .text.coco_os9_signals_install,"ax",@progbits
.globl coco_os9_signals_install
coco_os9_signals_install:
 pshs dp,y,u
 tst mc6809_os9_data(coco_signal_ready),u
 bne 2f
 leax coco_os9_signal_entry,pcr
 leau mc6809_os9_data(coco_signal_pending),u
 swi2
 .byte 0x09 /* F$Icpt: X=entry, U=private signal data */
 bcs 1f
 ldu 3,s
 lda #1
 sta mc6809_os9_data(coco_signal_ready),u
 ldx #0
 puls dp,y,u,pc
1:
 clra
 tfr d,x
 puls dp,y,u,pc
2:
 ldx #0x100 /* already installed */
 puls dp,y,u,pc

.section .text.coco_os9_signal_entry,"ax",@progbits
.globl coco_os9_signal_entry
coco_os9_signal_entry:
 clra                    /* B is the signal, U is our private flags base */
 leax d,u
 lda #1
 sta ,x                  /* one byte store: nesting only coalesces signals */
 rti

.section .text.coco_os9_atomic_enter,"ax",@progbits
.globl coco_os9_atomic_enter
coco_os9_atomic_enter:
 tst mc6809_os9_data(coco_signal_ready),u
 beq 1f
 ldb mc6809_os9_data(coco_signal_gate),u
 lda #1
 sta mc6809_os9_data(coco_signal_gate),u
 rts
1:
 ldb #0x80                /* Rust reports use before exclusive installation */
 rts
.section .text.coco_os9_atomic_restore,"ax",@progbits
.globl coco_os9_atomic_restore
coco_os9_atomic_restore:
 stb mc6809_os9_data(coco_signal_gate),u
 rts

/* X=index 2..255. Result: 0 absent, 1 consumed, $100 section active,
 * $101 not initialized, $102 invalid index. Signals before the CLR coalesce;
 * signals after it remain pending for a subsequent poll. */
.section .text.coco_os9_signal_take,"ax",@progbits
.globl coco_os9_signal_take
coco_os9_signal_take:
 pshs y
 tst mc6809_os9_data(coco_signal_ready),u
 beq 3f
 tst mc6809_os9_data(coco_signal_gate),u
 bne 2f
 cmpx #2
 blo 4f
 cmpx #255
 bhi 4f
 tfr x,d
 leay mc6809_os9_data(coco_signal_pending),u
 leay d,y
 ldb ,y
 beq 5f                  /* never erase an event that arrived after reading 0 */
 clr ,y
5:
 clra
 tfr d,x
 puls y,pc
2:
 ldx #0x100
 puls y,pc
3:
 ldx #0x101
 puls y,pc
4:
 ldx #0x102
 puls y,pc

/* X points to [pid,signal]. Signals are delivered by the kernel, not by
 * calling the intercept or Rust callback directly. */
.section .text.coco_os9_signal_send,"ax",@progbits
.globl coco_os9_signal_send
coco_os9_signal_send:
 pshs dp,y,u
 lda ,x
 ldb 1,x
 swi2
 .byte 0x08 /* F$Send */
 bcs 1f
 ldx #0
 puls dp,y,u,pc
1:
 clra
 tfr d,x
 puls dp,y,u,pc
.section .bss.coco_signal_state,"aw",@nobits
coco_signal_ready: .space 1
coco_signal_gate: .space 1
.globl coco_signal_pending
coco_signal_pending: .space 256
