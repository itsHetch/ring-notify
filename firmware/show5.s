@ show5: shows five characters on the ring's screen when the phone asks for it.
@ Replaces the empty handler of command 0x72 (bl 0x829f40 at 0x82c364, r0 = the 16-byte command).
@ Command: 72 a5 c0 c1 c2 c3 c4 T 00.. sum   c0-c4 = segments of the five cells, T = time on in 0.1 s (1-50).
@ Answers 72 (shown) or f2 (screen busy: charging). Anything without a5 is ignored, as before.
@ Uses only the stack: no RAM, no timer, no flash.
DISP_BLOCKED = 0x00828bd4
DISP_SEND    = 0x0083a70e
ACK          = 0x0082a746
DISP_REC     = 0x0020ca48
        .syntax unified
        .thumb
show5:
        push    {r4, lr}
        sub     sp, #16
        ldrb    r1, [r0, #1]
        cmp     r1, #0xa5
        bne     s_out
        mov     r4, r0
        bl      DISP_BLOCKED
        cmp     r0, #0
        bne     s_busy
        str     r0, [sp, #0]
        str     r0, [sp, #4]
        str     r0, [sp, #8]
        str     r0, [sp, #12]
        mov     r1, sp
        movs    r0, #3
        strb    r0, [r1, #0]
        movs    r0, #1
        strb    r0, [r1, #1]
        ldrb    r0, [r4, #2]
        strb    r0, [r1, #2]
        ldrb    r0, [r4, #3]
        strb    r0, [r1, #3]
        ldrb    r0, [r4, #4]
        strb    r0, [r1, #4]
        ldrb    r0, [r4, #5]
        strb    r0, [r1, #5]
        ldrb    r0, [r4, #6]
        strb    r0, [r1, #6]
        ldrb    r0, [r4, #7]
        cmp     r0, #50
        bls     s_time
        movs    r0, #50
s_time:
        cmp     r0, #0
        bne     s_send
        movs    r0, #1
s_send:
        strb    r0, [r1, #7]
        ldr     r2, =DISP_REC
        ldrb    r0, [r2, #3]
        strb    r0, [r1, #8]
        ldrb    r0, [r2, #4]
        strb    r0, [r1, #9]
        mov     r0, sp
        movs    r1, #16
        bl      DISP_SEND
        movs    r1, #0
        b       s_ack
s_busy:
        movs    r1, #1
s_ack:
        movs    r0, #0x72
        bl      ACK
s_out:
        add     sp, #16
        pop     {r4, pc}
        .pool
