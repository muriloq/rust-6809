/* Test-only observer marker, matching the existing resource profiler port.
 * C ABI X=phase. No masking, PIAs, kernel state or guest results are changed.
 * The real input/readiness operations still execute OS-9 kernel services.
 */
.section .text.coco_test_input_phase,"ax",@progbits
.globl coco_test_input_phase
coco_test_input_phase:
 tfr x,d
 tfr b,a
 sta >0xff7d
 rts
