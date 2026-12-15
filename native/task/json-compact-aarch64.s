// clang version 23.1.5
// Rebuild with python3 native/task/json_spans.py.
op_TJSON_COMPACT:
    mov x0,x28
    add x28,x28,#80
    b .Ljc_kn_json_compact
.Ljc_kn_json_compact:
	ldp	x12, x9, [x0, #8]
	ldp	x10, x13, [x0, #24]
	orr	x11, x9, x12
	orr	x11, x11, x10
	subs	x10, x10, x9
	ccmp	x11, #0, #8, ge
	ccmp	x13, #0, #4, pl
	ccmp	x12, x10, #0, ne
	b.gt	.Ljc_BB0_2
	mov	x8, x0
	ldp	x14, x15, [x0, #40]
	ldp	x11, x10, [x0, #64]
	ldr	x0, [x0, #56]
	cmp	x14, #0
	orr	x16, x11, x0
	ccmp	x15, #0, #4, pl
	ccmp	x16, #0, #8, ne
	ccmp	x10, #0, #4, pl
	ccmp	x0, x11, #0, ne
	b.le	.Ljc_BB0_3
.Ljc_BB0_2:
	mov	x0, #-22
	ret
.Ljc_BB0_3:
	sub	sp, sp, #160
	ldr	w8, [x8]
	add	x1, x13, x9
	stp	x20, x19, [sp, #144]
	add	x9, x1, x12
	mov	w13, #22
	stp	x29, x30, [sp, #64]
	and	w20, w8, #0x1
	and	w8, w8, #0x2
	stp	x28, x27, [sp, #80]
	stp	x26, x25, [sp, #96]
	add	x29, sp, #64
	stp	x24, x23, [sp, #112]
	stp	x22, x21, [sp, #128]
	stp	x9, x10, [sp]
	stp	x0, x11, [sp, #16]
	stp	x15, x14, [sp, #32]
	str	x13, [sp, #48]
	stp	w20, w8, [sp, #56]
	cbnz	x12, .Ljc_BB0_5
	cbnz	w20, .Ljc_BB0_80
.Ljc_BB0_5:
	cmp	x12, #1
	b.lt	.Ljc_BB0_15
	cbnz	w20, .Ljc_BB0_11
	mov	x8, #9728
	mov	w21, #22
	movk	x8, #1, lsl #32
.Ljc_BB0_8:
	ldrb	w13, [x1]
	cmp	w13, #32
	b.hi	.Ljc_BB0_15
	lsr	x13, x8, x13
	tbz	w13, #0, .Ljc_BB0_15
	subs	x12, x12, #1
	add	x1, x1, #1
	b.ne	.Ljc_BB0_8
	b	.Ljc_BB0_79
.Ljc_BB0_11:
	mov	x8, #8704
	mov	w21, #22
	movk	x8, #1, lsl #32
.Ljc_BB0_12:
	ldrb	w13, [x1]
	cmp	w13, #32
	b.hi	.Ljc_BB0_15
	lsr	x13, x8, x13
	tbz	w13, #0, .Ljc_BB0_15
	subs	x12, x12, #1
	add	x1, x1, #1
	b.ne	.Ljc_BB0_12
	b	.Ljc_BB0_79
.Ljc_BB0_15:
	cmp	x1, x9
	b.eq	.Ljc_BB0_78
	mov	x22, #9728
	mov	x23, #8704
	mov	x25, #-72340172838076674
	mov	x26, #-2314885530818453537
	mov	x27, #2025524839466146844
	mov	x28, #36028797027352576
	movk	x22, #1, lsl #32
	movk	x23, #1, lsl #32
	mov	w24, #10
	movk	x25, #65279
	movk	x26, #57312
	orr	x27, x27, #0x4444444444444444
	mov	w21, #28
	movk	x28, #1
	b	.Ljc_BB0_19
.Ljc_BB0_17:
	mov	x1, x9
.Ljc_BB0_18:
	cmp	x1, x9
	b.eq	.Ljc_BB0_77
.Ljc_BB0_19:
	ldrb	w8, [x1]
	cmp	w8, #123
	b.eq	.Ljc_BB0_31
	cmp	w8, #91
	b.eq	.Ljc_BB0_31
	cmp	w8, #34
	b.ne	.Ljc_BB0_32
	add	x8, x1, #1
	sub	x12, x9, x8
	cmp	x12, #8
	b.lt	.Ljc_BB0_25
.Ljc_BB0_23:
	ldr	x13, [x8]
	eor	x15, x13, #0x2222222222222222
	eor	x16, x13, x27
	eor	x17, x13, #0x7f7f7f7f7f7f7f7f
	add	x14, x13, x26
	add	x15, x15, x25
	add	x16, x16, x25
	add	x17, x17, x25
	orr	x14, x14, x15
	orr	x15, x16, x17
	orr	x14, x14, x15
	orr	x13, x14, x13
	ands	x13, x13, #0x8080808080808080
	b.ne	.Ljc_BB0_44
	sub	x12, x12, #8
	add	x8, x8, #8
	cmp	x12, #7
	b.gt	.Ljc_BB0_23
.Ljc_BB0_25:
	cmp	x8, x9
	b.hs	.Ljc_BB0_45
.Ljc_BB0_26:
	ldrb	w12, [x8]
	sub	w13, w12, #127
	and	w13, w13, #0xff
	cmp	w13, #161
	b.lo	.Ljc_BB0_45
	cmp	w12, #34
	b.eq	.Ljc_BB0_45
	cmp	w12, #92
	b.eq	.Ljc_BB0_45
	add	x8, x8, #1
	cmp	x8, x9
	b.ne	.Ljc_BB0_26
	mov	x8, x9
	b	.Ljc_BB0_45
.Ljc_BB0_31:
	mov	x0, sp
	mov	w2, wzr
	mov	x3, xzr
	bl	.Ljc_compound
	b	.Ljc_BB0_54
.Ljc_BB0_32:
	sub	w10, w8, #48
	cmp	w10, #9
	b.hi	.Ljc_BB0_42
	cmp	w8, #48
	add	x19, x1, #1
	b.eq	.Ljc_BB0_38
	cmp	x19, x9
	b.hs	.Ljc_BB0_38
.Ljc_BB0_35:
	ldrb	w10, [x19]
	sub	w10, w10, #58
	cmn	w10, #10
	b.lo	.Ljc_BB0_38
	add	x19, x19, #1
	cmp	x19, x9
	b.ne	.Ljc_BB0_35
	mov	x19, x9
.Ljc_BB0_38:
	sub	x2, x19, x1
	cmp	x2, #19
	b.gt	.Ljc_BB0_42
	cmp	x19, x9
	b.eq	.Ljc_BB0_76
	ldrb	w9, [x19]
	sub	w9, w9, #46
	cmp	w9, #55
	b.hi	.Ljc_BB0_76
	lsr	x9, x28, x9
	tbz	w9, #0, .Ljc_BB0_76
.Ljc_BB0_42:
	cmp	w8, #10
	b.eq	.Ljc_BB0_77
	mov	x0, sp
	bl	.Ljc_other_scalar
	b	.Ljc_BB0_54
.Ljc_BB0_44:
	rbit	x12, x13
	clz	x12, x12
	add	x8, x8, x12, lsr #3
.Ljc_BB0_45:
	cmp	x8, x9
	b.eq	.Ljc_BB0_53
	ldrb	w9, [x8]
	cmp	w9, #34
	b.ne	.Ljc_BB0_53
	add	x19, x8, #1
	sub	x9, x11, x0
	sub	x8, x19, x1
	cmp	x8, x9
	b.hi	.Ljc_BB0_79
	add	x11, x0, x8
	cmp	x8, #8
	add	x9, x10, x0
	str	x11, [sp, #16]
	b.lo	.Ljc_BB0_50
.Ljc_BB0_49:
	ldr	x10, [x1], #8
	sub	x8, x8, #8
	cmp	x8, #7
	str	x10, [x9], #8
	b.hi	.Ljc_BB0_49
.Ljc_BB0_50:
	cmp	x8, #4
	b.hs	.Ljc_BB0_73
	tbnz	w8, #1, .Ljc_BB0_74
.Ljc_BB0_52:
	tbz	w8, #0, .Ljc_BB0_55
	b	.Ljc_BB0_75
.Ljc_BB0_53:
	mov	x0, sp
	bl	.Ljc_escaped
.Ljc_BB0_54:
	mov	x19, x0
	cbz	x0, .Ljc_BB0_77
.Ljc_BB0_55:
	ldr	x9, [sp]
	cmp	x19, x9
	b.hs	.Ljc_BB0_64
	cbnz	w20, .Ljc_BB0_60
.Ljc_BB0_57:
	ldrb	w8, [x19]
	cmp	w8, #32
	b.hi	.Ljc_BB0_64
	lsr	x8, x22, x8
	tbz	w8, #0, .Ljc_BB0_64
	add	x19, x19, #1
	cmp	x19, x9
	b.ne	.Ljc_BB0_57
	b	.Ljc_BB0_63
.Ljc_BB0_60:
	ldrb	w8, [x19]
	cmp	w8, #32
	b.hi	.Ljc_BB0_64
	lsr	x8, x23, x8
	tbz	w8, #0, .Ljc_BB0_64
	add	x19, x19, #1
	cmp	x19, x9
	b.ne	.Ljc_BB0_60
.Ljc_BB0_63:
	mov	x19, x9
.Ljc_BB0_64:
	cbz	w20, .Ljc_BB0_81
	ldp	x8, x11, [sp, #16]
	cmp	x8, x11
	b.eq	.Ljc_BB0_82
	ldr	x10, [sp, #8]
	add	x0, x8, #1
	cmp	x19, x9
	str	x0, [sp, #16]
	strb	w24, [x10, x8]
	b.eq	.Ljc_BB0_80
	ldrb	w8, [x19]
	cmp	w8, #10
	b.ne	.Ljc_BB0_83
	add	x1, x19, #1
	cmp	x1, x9
	b.eq	.Ljc_BB0_80
	b.hs	.Ljc_BB0_18
.Ljc_BB0_70:
	ldrb	w8, [x1]
	cmp	w8, #32
	b.hi	.Ljc_BB0_18
	lsr	x8, x23, x8
	tbz	w8, #0, .Ljc_BB0_18
	add	x1, x1, #1
	cmp	x1, x9
	b.ne	.Ljc_BB0_70
	b	.Ljc_BB0_17
.Ljc_BB0_73:
	ldr	w10, [x1], #4
	str	w10, [x9], #4
	tbz	w8, #1, .Ljc_BB0_52
.Ljc_BB0_74:
	ldrh	w10, [x1], #2
	strh	w10, [x9], #2
	tbz	w8, #0, .Ljc_BB0_55
.Ljc_BB0_75:
	ldrb	w8, [x1]
	strb	w8, [x9]
	b	.Ljc_BB0_55
.Ljc_BB0_76:
	mov	x0, sp
	bl	.Ljc_copy
	cbnz	w0, .Ljc_BB0_55
.Ljc_BB0_77:
	ldr	x21, [sp, #48]
	b	.Ljc_BB0_79
.Ljc_BB0_78:
	mov	w21, #22
.Ljc_BB0_79:
	neg	x0, x21
.Ljc_BB0_80:
	ldp	x20, x19, [sp, #144]
	ldp	x22, x21, [sp, #128]
	ldp	x24, x23, [sp, #112]
	ldp	x26, x25, [sp, #96]
	ldp	x28, x27, [sp, #80]
	ldp	x29, x30, [sp, #64]
	add	sp, sp, #160
	ret
.Ljc_BB0_81:
	ldr	x8, [sp, #16]
	cmp	x19, x9
	mov	x9, #-22
	csel	x0, x8, x9, eq
	b	.Ljc_BB0_80
.Ljc_BB0_82:
	mov	x0, #-28
	b	.Ljc_BB0_80
.Ljc_BB0_83:
	mov	x0, #-22
	b	.Ljc_BB0_80
.Ljc_func_end0:
.Ljc_compound:
	cmp	w2, #127
	b.ne	.Ljc_BB1_2
	mov	x0, xzr
	ret
.Ljc_BB1_2:
	sub	sp, sp, #144
	ldp	x8, x9, [x0, #16]
	stp	x20, x19, [sp, #128]
	mov	x19, x0
	stp	x29, x30, [sp, #48]
	add	x29, sp, #48
	stp	x28, x27, [sp, #64]
	cmp	x8, x9
	stp	x26, x25, [sp, #80]
	stp	x24, x23, [sp, #96]
	stp	x22, x21, [sp, #112]
	b.ne	.Ljc_BB1_4
.Ljc_BB1_3:
	mov	w8, #28
	mov	x0, xzr
	str	x8, [x19, #48]
	b	.Ljc_BB1_153
.Ljc_BB1_4:
	ldr	x9, [x19, #8]
	add	x10, x8, #1
	ldrb	w11, [x1]
	str	x10, [x19, #16]
	mov	x21, x3
	strb	w11, [x9, x8]
	mov	w8, #93
	mov	w9, #125
	ldrb	w23, [x1], #1
	ldr	x22, [x19]
	cmp	w23, #123
	csel	w24, w9, w8, eq
	cmp	x1, x22
	b.hs	.Ljc_BB1_15
	ldr	w8, [x19, #56]
	cbz	w8, .Ljc_BB1_10
	mov	x8, #8704
	movk	x8, #1, lsl #32
.Ljc_BB1_7:
	ldrb	w9, [x1]
	cmp	w9, #32
	b.hi	.Ljc_BB1_15
	lsr	x9, x8, x9
	tbz	w9, #0, .Ljc_BB1_15
	add	x1, x1, #1
	cmp	x1, x22
	b.ne	.Ljc_BB1_7
	b	.Ljc_BB1_14
.Ljc_BB1_10:
	mov	x8, #9728
	movk	x8, #1, lsl #32
.Ljc_BB1_11:
	ldrb	w9, [x1]
	cmp	w9, #32
	b.hi	.Ljc_BB1_15
	lsr	x9, x8, x9
	tbz	w9, #0, .Ljc_BB1_15
	add	x1, x1, #1
	cmp	x1, x22
	b.ne	.Ljc_BB1_11
.Ljc_BB1_14:
	mov	x1, x22
.Ljc_BB1_15:
	ldr	x8, [x19, #40]
	cmp	x1, x22
	str	x8, [sp, #8]
	b.hs	.Ljc_BB1_19
	ldrb	w8, [x1]
	cmp	w8, w24
	b.ne	.Ljc_BB1_19
	ldp	x8, x9, [x19, #16]
	cmp	x8, x9
	b.eq	.Ljc_BB1_3
	ldr	x9, [x19, #8]
	add	x10, x8, #1
	add	x0, x1, #1
	str	x10, [x19, #16]
	strb	w24, [x9, x8]
	b	.Ljc_BB1_153
.Ljc_BB1_19:
	mov	x27, #-72340172838076674
	mov	x26, #-2314885530818453537
	mov	x16, #2025524839466146844
	mov	x17, #9728
	mov	x28, #8704
	movk	x27, #65279
	movk	x26, #57312
	orr	x16, x16, #0x4444444444444444
	movk	x17, #1, lsl #32
	movk	x28, #1, lsl #32
	mov	x20, x21
	str	w2, [sp, #20]
	str	xzr, [sp, #24]
.Ljc_BB1_20:
	ldr	x8, [x19, #16]
	cmp	w23, #123
	stur	x8, [x29, #-8]
	b.ne	.Ljc_BB1_32
	cmp	x1, x22
	b.eq	.Ljc_BB1_152
	ldrb	w8, [x1]
	cmp	w8, #34
	b.ne	.Ljc_BB1_152
	ldr	x9, [x19]
	add	x8, x1, #1
	ldur	x4, [x29, #-8]
	sub	x10, x9, x8
	cmp	x10, #8
	b.lt	.Ljc_BB1_26
.Ljc_BB1_24:
	ldr	x11, [x8]
	eor	x13, x11, #0x2222222222222222
	eor	x14, x11, x16
	eor	x15, x11, #0x7f7f7f7f7f7f7f7f
	add	x12, x11, x26
	add	x13, x13, x27
	add	x14, x14, x27
	add	x15, x15, x27
	orr	x12, x12, x13
	orr	x13, x14, x15
	orr	x12, x12, x13
	orr	x11, x12, x11
	ands	x11, x11, #0x8080808080808080
	b.ne	.Ljc_BB1_33
	sub	x10, x10, #8
	add	x8, x8, #8
	cmp	x10, #7
	b.gt	.Ljc_BB1_24
.Ljc_BB1_26:
	cmp	x8, x9
	b.hs	.Ljc_BB1_34
.Ljc_BB1_27:
	ldrb	w10, [x8]
	sub	w11, w10, #127
	and	w11, w11, #0xff
	cmp	w11, #161
	b.lo	.Ljc_BB1_34
	cmp	w10, #34
	b.eq	.Ljc_BB1_34
	cmp	w10, #92
	b.eq	.Ljc_BB1_34
	add	x8, x8, #1
	cmp	x8, x9
	b.ne	.Ljc_BB1_27
	mov	x8, x9
	b	.Ljc_BB1_34
.Ljc_BB1_32:
	stur	x20, [x29, #-16]
	b	.Ljc_BB1_75
.Ljc_BB1_33:
	rbit	x10, x11
	clz	x10, x10
	add	x8, x8, x10, lsr #3
.Ljc_BB1_34:
	cmp	x8, x9
	b.eq	.Ljc_BB1_42
	ldrb	w9, [x8]
	cmp	w9, #34
	b.ne	.Ljc_BB1_42
	ldr	x9, [x19, #24]
	add	x26, x8, #1
	sub	x8, x26, x1
	sub	x9, x9, x4
	cmp	x8, x9
	b.hi	.Ljc_BB1_3
	ldr	x9, [x19, #8]
	add	x10, x8, x4
	cmp	x8, #8
	str	x10, [x19, #16]
	add	x9, x9, x4
	b.lo	.Ljc_BB1_39
.Ljc_BB1_38:
	ldr	x10, [x1], #8
	sub	x8, x8, #8
	cmp	x8, #7
	str	x10, [x9], #8
	b.hi	.Ljc_BB1_38
.Ljc_BB1_39:
	cmp	x8, #4
	b.hs	.Ljc_BB1_101
	tbnz	w8, #1, .Ljc_BB1_102
.Ljc_BB1_41:
	tbz	w8, #0, .Ljc_BB1_43
	b	.Ljc_BB1_103
.Ljc_BB1_42:
	mov	x0, x19
	bl	.Ljc_escaped
	ldur	x4, [x29, #-8]
	mov	x26, x0
	cbz	x0, .Ljc_BB1_153
.Ljc_BB1_43:
	ldr	x8, [x19, #16]
	sub	x9, x20, x21
	cmp	x9, #32
	sub	x5, x8, x4
	b.lt	.Ljc_BB1_46
	ldr	x3, [sp, #8]
	mov	x0, x19
	mov	x1, x21
	mov	x2, x20
	bl	.Ljc_lookup_wide
	tbnz	x0, #63, .Ljc_BB1_152
	cmp	x0, x20
	b.eq	.Ljc_BB1_49
	b	.Ljc_BB1_50
.Ljc_BB1_46:
	ldr	x9, [x19, #8]
	stur	w23, [x29, #-16]
	mov	w23, w24
	mov	x24, x21
	mov	x0, x20
	add	x8, x9, x8
	add	x10, x9, x4
	add	x9, x5, x5, lsl #16
	ldurb	w8, [x8, #-2]
	ldrb	w10, [x10, #1]
	add	x8, x9, x8
	mov	x9, #31765
	orr	x10, x10, x10, lsl #8
	movk	x9, #32586, lsl #16
	movk	x9, #31161, lsl #32
	add	x8, x8, x10
	movk	x9, #40503, lsl #48
	mul	x8, x8, x9
	lsr	x21, x8, #58
	ldr	x8, [sp, #24]
	lsr	x8, x8, x21
	tbz	w8, #0, .Ljc_BB1_48
	mov	x3, x4
	mov	x0, x19
	mov	x1, x24
	mov	x2, x20
	mov	x4, x5
	bl	.Ljc_lookup_small
.Ljc_BB1_48:
	mov	w8, #1
	ldr	x9, [sp, #24]
	lsl	x8, x8, x21
	mov	x21, x24
	mov	w24, w23
	ldur	w23, [x29, #-16]
	orr	x9, x8, x9
	str	x9, [sp, #24]
	cmp	x0, x20
	b.ne	.Ljc_BB1_50
.Ljc_BB1_49:
	ldr	x8, [x19, #40]
	sub	x8, x8, x20
	cmp	x8, #1
	b.le	.Ljc_BB1_3
.Ljc_BB1_50:
	cmp	x26, x22
	b.hs	.Ljc_BB1_59
	ldr	w8, [x19, #56]
	mov	x16, #2025524839466146844
	mov	x17, #9728
	orr	x16, x16, #0x4444444444444444
	movk	x17, #1, lsl #32
	cbz	w8, .Ljc_BB1_55
.Ljc_BB1_52:
	ldrb	w8, [x26]
	cmp	w8, #32
	b.hi	.Ljc_BB1_60
	lsr	x8, x28, x8
	tbz	w8, #0, .Ljc_BB1_60
	add	x26, x26, #1
	cmp	x26, x22
	b.ne	.Ljc_BB1_52
	b	.Ljc_BB1_58
.Ljc_BB1_55:
	ldrb	w8, [x26]
	cmp	w8, #32
	b.hi	.Ljc_BB1_60
	lsr	x8, x17, x8
	tbz	w8, #0, .Ljc_BB1_60
	add	x26, x26, #1
	cmp	x26, x22
	b.ne	.Ljc_BB1_55
.Ljc_BB1_58:
	mov	x26, x22
	b	.Ljc_BB1_60
.Ljc_BB1_59:
	mov	x16, #2025524839466146844
	mov	x17, #9728
	orr	x16, x16, #0x4444444444444444
	movk	x17, #1, lsl #32
.Ljc_BB1_60:
	cmp	x26, x22
	b.eq	.Ljc_BB1_152
	ldrb	w8, [x26]
	cmp	w8, #58
	b.ne	.Ljc_BB1_152
	ldp	x8, x9, [x19, #16]
	cmp	x8, x9
	b.eq	.Ljc_BB1_3
	ldr	x9, [x19, #8]
	add	x1, x26, #1
	add	x10, x8, #1
	cmp	x1, x22
	stur	x0, [x29, #-16]
	str	x10, [x19, #16]
	mov	w10, #58
	strb	w10, [x9, x8]
	b.hs	.Ljc_BB1_69
	ldr	w8, [x19, #56]
	cbz	w8, .Ljc_BB1_70
	mov	x26, #-2314885530818453537
	movk	x26, #57312
.Ljc_BB1_66:
	ldrb	w8, [x1]
	cmp	w8, #32
	b.hi	.Ljc_BB1_75
	lsr	x8, x28, x8
	tbz	w8, #0, .Ljc_BB1_75
	add	x1, x1, #1
	cmp	x1, x22
	b.ne	.Ljc_BB1_66
	b	.Ljc_BB1_74
.Ljc_BB1_69:
	mov	x26, #-2314885530818453537
	movk	x26, #57312
	b	.Ljc_BB1_75
.Ljc_BB1_70:
	mov	x26, #-2314885530818453537
	movk	x26, #57312
.Ljc_BB1_71:
	ldrb	w8, [x1]
	cmp	w8, #32
	b.hi	.Ljc_BB1_75
	lsr	x8, x17, x8
	tbz	w8, #0, .Ljc_BB1_75
	add	x1, x1, #1
	cmp	x1, x22
	b.ne	.Ljc_BB1_71
.Ljc_BB1_74:
	mov	x1, x22
.Ljc_BB1_75:
	ldr	x8, [x19]
	cmp	x1, x8
	b.eq	.Ljc_BB1_152
	ldrb	w10, [x1]
	ldr	x4, [x19, #16]
	cmp	w10, #123
	b.eq	.Ljc_BB1_88
	cmp	w10, #91
	b.eq	.Ljc_BB1_88
	cmp	w10, #34
	b.ne	.Ljc_BB1_89
	add	x9, x1, #1
	sub	x10, x8, x9
	cmp	x10, #8
	b.lt	.Ljc_BB1_82
.Ljc_BB1_80:
	ldr	x11, [x9]
	eor	x13, x11, #0x2222222222222222
	eor	x14, x11, x16
	eor	x15, x11, #0x7f7f7f7f7f7f7f7f
	add	x12, x11, x26
	add	x13, x13, x27
	add	x14, x14, x27
	add	x15, x15, x27
	orr	x12, x12, x13
	orr	x13, x14, x15
	orr	x12, x12, x13
	orr	x11, x12, x11
	ands	x11, x11, #0x8080808080808080
	b.ne	.Ljc_BB1_104
	sub	x10, x10, #8
	add	x9, x9, #8
	cmp	x10, #7
	b.gt	.Ljc_BB1_80
.Ljc_BB1_82:
	cmp	x9, x8
	b.hs	.Ljc_BB1_105
.Ljc_BB1_83:
	ldrb	w10, [x9]
	sub	w11, w10, #127
	and	w11, w11, #0xff
	cmp	w11, #161
	b.lo	.Ljc_BB1_105
	cmp	w10, #34
	b.eq	.Ljc_BB1_105
	cmp	w10, #92
	b.eq	.Ljc_BB1_105
	add	x9, x9, #1
	cmp	x9, x8
	b.ne	.Ljc_BB1_83
	mov	x9, x8
	b	.Ljc_BB1_105
.Ljc_BB1_88:
	ldr	w8, [sp, #20]
	mov	x0, x19
	mov	x3, x20
	mov	x25, x21
	mov	x21, x4
	add	w2, w8, #1
	bl	.Ljc_compound
	mov	x17, #9728
	mov	x4, x21
	mov	x21, x25
	movk	x17, #1, lsl #32
	cbnz	x0, .Ljc_BB1_118
	b	.Ljc_BB1_153
.Ljc_BB1_89:
	sub	w9, w10, #48
	cmp	w9, #9
	b.hi	.Ljc_BB1_99
	cmp	w10, #48
	add	x0, x1, #1
	b.eq	.Ljc_BB1_95
	cmp	x0, x8
	b.hs	.Ljc_BB1_95
.Ljc_BB1_92:
	ldrb	w9, [x0]
	sub	w9, w9, #58
	cmn	w9, #10
	b.lo	.Ljc_BB1_95
	add	x0, x0, #1
	cmp	x0, x8
	b.ne	.Ljc_BB1_92
	mov	x0, x8
.Ljc_BB1_95:
	sub	x9, x0, x1
	cmp	x9, #19
	b.gt	.Ljc_BB1_99
	cmp	x0, x8
	b.eq	.Ljc_BB1_111
	ldrb	w8, [x0]
	sub	w8, w8, #46
	cmp	w8, #55
	b.hi	.Ljc_BB1_111
	mov	x11, #36028797027352576
	movk	x11, #1
	lsr	x8, x11, x8
	tbz	w8, #0, .Ljc_BB1_111
.Ljc_BB1_99:
	cmp	w10, #10
	b.eq	.Ljc_BB1_152
	mov	x0, x19
	mov	x25, x21
	mov	x21, x4
	bl	.Ljc_other_scalar
	mov	x17, #9728
	mov	x4, x21
	mov	x21, x25
	movk	x17, #1, lsl #32
	cbnz	x0, .Ljc_BB1_118
	b	.Ljc_BB1_153
.Ljc_BB1_101:
	ldr	w10, [x1], #4
	str	w10, [x9], #4
	tbz	w8, #1, .Ljc_BB1_41
.Ljc_BB1_102:
	ldrh	w10, [x1], #2
	strh	w10, [x9], #2
	tbz	w8, #0, .Ljc_BB1_43
.Ljc_BB1_103:
	ldrb	w8, [x1]
	strb	w8, [x9]
	b	.Ljc_BB1_43
.Ljc_BB1_104:
	rbit	x10, x11
	clz	x10, x10
	add	x9, x9, x10, lsr #3
.Ljc_BB1_105:
	cmp	x9, x8
	b.eq	.Ljc_BB1_110
	ldrb	w8, [x9]
	cmp	w8, #34
	b.ne	.Ljc_BB1_110
	ldr	x8, [x19, #24]
	add	x0, x9, #1
	sub	x9, x0, x1
	sub	x8, x8, x4
	cmp	x9, x8
	b.hi	.Ljc_BB1_3
	ldr	x8, [x19, #8]
	add	x10, x9, x4
	cmp	x9, #8
	str	x10, [x19, #16]
	add	x8, x8, x4
	b.lo	.Ljc_BB1_114
.Ljc_BB1_109:
	ldr	x10, [x1], #8
	sub	x9, x9, #8
	cmp	x9, #7
	str	x10, [x8], #8
	b.hi	.Ljc_BB1_109
	b	.Ljc_BB1_114
.Ljc_BB1_110:
	mov	x0, x19
	mov	x25, x21
	mov	x21, x4
	bl	.Ljc_escaped
	mov	x17, #9728
	mov	x4, x21
	mov	x21, x25
	movk	x17, #1, lsl #32
	cbnz	x0, .Ljc_BB1_118
	b	.Ljc_BB1_153
.Ljc_BB1_111:
	ldr	x8, [x19, #24]
	sub	x8, x8, x4
	cmp	x9, x8
	b.hi	.Ljc_BB1_3
	ldr	x8, [x19, #8]
	add	x10, x9, x4
	cmp	x9, #8
	str	x10, [x19, #16]
	add	x8, x8, x4
	b.lo	.Ljc_BB1_114
.Ljc_BB1_113:
	ldr	x10, [x1], #8
	sub	x9, x9, #8
	cmp	x9, #7
	str	x10, [x8], #8
	b.hi	.Ljc_BB1_113
.Ljc_BB1_114:
	cmp	x9, #4
	b.hs	.Ljc_BB1_145
	tbnz	w9, #1, .Ljc_BB1_146
.Ljc_BB1_116:
	tbz	w9, #0, .Ljc_BB1_118
.Ljc_BB1_117:
	ldrb	w9, [x1]
	strb	w9, [x8]
.Ljc_BB1_118:
	cmp	w23, #123
	b.ne	.Ljc_BB1_121
	ldur	x1, [x29, #-16]
	cmp	x1, x20
	b.ne	.Ljc_BB1_130
	ldr	x8, [x19, #32]
	lsl	x9, x20, #3
	ldur	x10, [x29, #-8]
	add	x20, x20, #2
	str	x10, [x8, x9]
	ldr	x8, [x19, #32]
	add	x8, x8, x9
	str	x4, [x8, #8]
.Ljc_BB1_121:
	cmp	x0, x22
	b.hs	.Ljc_BB1_131
.Ljc_BB1_122:
	ldr	w8, [x19, #56]
	cbz	w8, .Ljc_BB1_126
.Ljc_BB1_123:
	ldrb	w8, [x0]
	cmp	w8, #32
	b.hi	.Ljc_BB1_131
	lsr	x8, x28, x8
	tbz	w8, #0, .Ljc_BB1_131
	add	x0, x0, #1
	cmp	x0, x22
	b.ne	.Ljc_BB1_123
	b	.Ljc_BB1_129
.Ljc_BB1_126:
	ldrb	w8, [x0]
	cmp	w8, #32
	b.hi	.Ljc_BB1_131
	lsr	x8, x17, x8
	tbz	w8, #0, .Ljc_BB1_131
	add	x0, x0, #1
	cmp	x0, x22
	b.ne	.Ljc_BB1_126
.Ljc_BB1_129:
	mov	x0, x22
	b	.Ljc_BB1_131
.Ljc_BB1_130:
	ldur	x3, [x29, #-8]
	mov	w26, w23
	mov	w23, w24
	mov	x24, x21
	mov	x21, x0
	mov	x0, x19
	mov	x2, x20
	bl	.Ljc_replace
	mov	x17, #9728
	mov	x0, x21
	mov	x21, x24
	mov	w24, w23
	mov	w23, w26
	mov	x26, #-2314885530818453537
	movk	x17, #1, lsl #32
	movk	x26, #57312
	cmp	x0, x22
	b.lo	.Ljc_BB1_122
.Ljc_BB1_131:
	cmp	x0, x22
	b.eq	.Ljc_BB1_152
	ldrb	w8, [x0]
	cmp	w8, w24
	b.eq	.Ljc_BB1_147
	cmp	w8, #44
	b.ne	.Ljc_BB1_152
	ldp	x8, x9, [x19, #16]
	cmp	x8, x9
	b.eq	.Ljc_BB1_3
	ldr	x9, [x19, #8]
	add	x1, x0, #1
	mov	x16, #2025524839466146844
	add	x10, x8, #1
	cmp	x1, x22
	orr	x16, x16, #0x4444444444444444
	str	x10, [x19, #16]
	mov	w10, #44
	strb	w10, [x9, x8]
	b.hs	.Ljc_BB1_20
	ldr	w8, [x19, #56]
	cbz	w8, .Ljc_BB1_141
.Ljc_BB1_137:
	ldrb	w8, [x1]
	cmp	w8, #32
	b.hi	.Ljc_BB1_20
	lsr	x8, x28, x8
	tbz	w8, #0, .Ljc_BB1_20
	add	x1, x1, #1
	cmp	x1, x22
	b.ne	.Ljc_BB1_137
	mov	x1, x22
	b	.Ljc_BB1_20
.Ljc_BB1_141:
	ldrb	w8, [x1]
	cmp	w8, #32
	b.hi	.Ljc_BB1_20
	lsr	x8, x17, x8
	tbz	w8, #0, .Ljc_BB1_20
	add	x1, x1, #1
	cmp	x1, x22
	b.ne	.Ljc_BB1_141
	mov	x1, x22
	b	.Ljc_BB1_20
.Ljc_BB1_145:
	ldr	w10, [x1], #4
	str	w10, [x8], #4
	tbz	w9, #1, .Ljc_BB1_116
.Ljc_BB1_146:
	ldrh	w10, [x1], #2
	strh	w10, [x8], #2
	tbz	w9, #0, .Ljc_BB1_118
	b	.Ljc_BB1_117
.Ljc_BB1_147:
	ldr	x8, [sp, #8]
	cmp	w23, #123
	str	x8, [x19, #40]
	b.ne	.Ljc_BB1_150
	ldr	w8, [x19, #60]
	cbz	w8, .Ljc_BB1_150
	mov	x2, x20
	mov	x20, x0
	mov	x0, x19
	mov	x1, x21
	bl	.Ljc_sorted
	mov	w8, w0
	mov	x0, x20
	cbz	w8, .Ljc_BB1_152
.Ljc_BB1_150:
	ldp	x8, x9, [x19, #16]
	cmp	x8, x9
	b.eq	.Ljc_BB1_3
	ldr	x9, [x19, #8]
	add	x10, x8, #1
	add	x0, x0, #1
	str	x10, [x19, #16]
	strb	w24, [x9, x8]
	b	.Ljc_BB1_153
.Ljc_BB1_152:
	mov	x0, xzr
.Ljc_BB1_153:
	ldp	x20, x19, [sp, #128]
	ldp	x22, x21, [sp, #112]
	ldp	x24, x23, [sp, #96]
	ldp	x26, x25, [sp, #80]
	ldp	x28, x27, [sp, #64]
	ldp	x29, x30, [sp, #48]
	add	sp, sp, #144
	ret
.Ljc_func_end1:
.Ljc_copy:
	ldp	x8, x9, [x0, #16]
	sub	x9, x9, x8
	cmp	x2, x9
	b.ls	.Ljc_BB2_2
	mov	w9, #28
	str	x9, [x0, #48]
	mov	w0, wzr
	ret
.Ljc_BB2_2:
	ldr	x9, [x0, #8]
	add	x10, x8, x2
	cmp	x2, #8
	str	x10, [x0, #16]
	add	x8, x9, x8
	b.lo	.Ljc_BB2_4
.Ljc_BB2_3:
	ldr	x9, [x1], #8
	sub	x2, x2, #8
	cmp	x2, #7
	str	x9, [x8], #8
	b.hi	.Ljc_BB2_3
.Ljc_BB2_4:
	cmp	x2, #4
	b.hs	.Ljc_BB2_8
	tbnz	w2, #1, .Ljc_BB2_9
.Ljc_BB2_6:
	tbnz	w2, #0, .Ljc_BB2_10
.Ljc_BB2_7:
	mov	w0, #1
	ret
.Ljc_BB2_8:
	ldr	w9, [x1], #4
	str	w9, [x8], #4
	tbz	w2, #1, .Ljc_BB2_6
.Ljc_BB2_9:
	ldrh	w9, [x1], #2
	strh	w9, [x8], #2
	tbz	w2, #0, .Ljc_BB2_7
.Ljc_BB2_10:
	ldrb	w9, [x1]
	mov	w0, #1
	strb	w9, [x8]
	ret
.Ljc_func_end2:
.Ljc_other_scalar:
	sub	sp, sp, #368
	ldr	x8, [x0]
	stp	x20, x19, [sp, #352]
	mov	x19, x1
	mov	x20, x0
	stp	x1, xzr, [sp, #8]
	add	x0, sp, #8
	sub	x8, x8, x1
	mov	w1, wzr
	stp	x29, x30, [sp, #320]
	str	x28, [sp, #336]
	add	x29, sp, #320
	stp	x8, xzr, [sp, #24]
	stp	xzr, xzr, [sp, #40]
	str	xzr, [sp, #56]
	bl	.Ljc_skip
	cbz	w0, .Ljc_BB3_2
	ldr	x8, [sp, #56]
	mov	x0, xzr
	str	x8, [x20, #48]
	ldp	x20, x19, [sp, #352]
	ldr	x28, [sp, #336]
	ldp	x29, x30, [sp, #320]
	add	sp, sp, #368
	ret
.Ljc_BB3_2:
	ldp	x9, x10, [x20, #16]
	ldr	x8, [sp, #16]
	sub	x10, x10, x9
	cmp	x8, x10
	b.ls	.Ljc_BB3_4
	mov	x0, xzr
	mov	w8, #28
	str	x8, [x20, #48]
	ldp	x20, x19, [sp, #352]
	ldr	x28, [sp, #336]
	ldp	x29, x30, [sp, #320]
	add	sp, sp, #368
	ret
.Ljc_BB3_4:
	ldr	x10, [x20, #8]
	add	x11, x9, x8
	cmp	x8, #8
	str	x11, [x20, #16]
	add	x9, x10, x9
	mov	x10, x19
	b.lo	.Ljc_BB3_6
.Ljc_BB3_5:
	ldr	x11, [x10], #8
	sub	x8, x8, #8
	cmp	x8, #7
	str	x11, [x9], #8
	b.hi	.Ljc_BB3_5
.Ljc_BB3_6:
	cmp	x8, #4
	b.hs	.Ljc_BB3_11
	tbnz	w8, #1, .Ljc_BB3_12
.Ljc_BB3_8:
	tbz	w8, #0, .Ljc_BB3_10
.Ljc_BB3_9:
	ldrb	w8, [x10]
	strb	w8, [x9]
.Ljc_BB3_10:
	ldr	x8, [sp, #16]
	add	x0, x19, x8
	ldp	x20, x19, [sp, #352]
	ldr	x28, [sp, #336]
	ldp	x29, x30, [sp, #320]
	add	sp, sp, #368
	ret
.Ljc_BB3_11:
	ldr	w11, [x10], #4
	str	w11, [x9], #4
	tbz	w8, #1, .Ljc_BB3_8
.Ljc_BB3_12:
	ldrh	w11, [x10], #2
	strh	w11, [x9], #2
	tbnz	w8, #0, .Ljc_BB3_9
	b	.Ljc_BB3_10
.Ljc_func_end3:
.Ljc_escaped:
	sub	sp, sp, #400
	ldr	x8, [x0]
	stp	x20, x19, [sp, #384]
	mov	x19, x0
	stp	x29, x30, [sp, #320]
	add	x29, sp, #320
	sub	x8, x8, x1
	str	x28, [sp, #336]
	stp	x8, xzr, [sp, #24]
	ldp	x8, x9, [x0, #16]
	stp	x24, x23, [sp, #352]
	stp	x22, x21, [sp, #368]
	cmp	x8, x9
	stp	x1, xzr, [sp, #8]
	stp	xzr, xzr, [sp, #40]
	str	xzr, [sp, #56]
	b.ne	.Ljc_BB4_2
.Ljc_BB4_1:
	mov	w8, #28
	b	.Ljc_BB4_4
.Ljc_BB4_2:
	ldr	x9, [x19, #8]
	add	x10, x8, #1
	mov	x24, x1
	str	x10, [x19, #16]
	mov	w10, #34
	add	x0, sp, #8
	strb	w10, [x9, x8]
	add	x3, x29, #24
	ldp	x22, x23, [x19, #8]
	ldr	x8, [x19, #24]
	sub	x20, x8, x23
	add	x1, x22, x23
	add	x21, x22, x23
	mov	x2, x20
	bl	.Ljc_string
	cbz	w0, .Ljc_BB4_6
	ldr	x8, [sp, #56]
.Ljc_BB4_4:
	mov	x0, xzr
	str	x8, [x19, #48]
.Ljc_BB4_5:
	ldp	x20, x19, [sp, #384]
	ldr	x28, [sp, #336]
	ldp	x22, x21, [sp, #368]
	ldp	x24, x23, [sp, #352]
	ldp	x29, x30, [sp, #320]
	add	sp, sp, #400
	ret
.Ljc_BB4_6:
	ldr	x8, [x29, #24]
	cbz	x8, .Ljc_BB4_19
	mov	w11, #14080
	add	x12, x22, x23
	mov	x13, x8
	mov	x10, x8
	mov	x9, x24
	b	.Ljc_BB4_9
.Ljc_BB4_8:
	subs	x13, x13, #1
	b.eq	.Ljc_BB4_20
.Ljc_BB4_9:
	ldrb	w14, [x12], #1
	cmp	w14, #32
	b.hs	.Ljc_BB4_12
	cmp	w14, #13
	b.hi	.Ljc_BB4_15
	lsr	w15, w11, w14
	mov	w14, #5
	tbnz	w15, #0, .Ljc_BB4_16
	b	.Ljc_BB4_17
.Ljc_BB4_12:
	cmp	w14, #34
	b.eq	.Ljc_BB4_16
	cmp	w14, #92
	b.eq	.Ljc_BB4_16
	cmp	w14, #127
	b.ne	.Ljc_BB4_8
.Ljc_BB4_15:
	mov	w14, #5
	sub	x15, x20, x10
	cmp	x14, x15
	b.ls	.Ljc_BB4_18
	b	.Ljc_BB4_1
.Ljc_BB4_16:
	mov	w14, #1
.Ljc_BB4_17:
	sub	x15, x20, x10
	cmp	x14, x15
	b.hi	.Ljc_BB4_1
.Ljc_BB4_18:
	add	x10, x14, x10
	b	.Ljc_BB4_8
.Ljc_BB4_19:
	mov	x10, xzr
	mov	x9, x24
.Ljc_BB4_20:
	cmp	x10, x20
	b.eq	.Ljc_BB4_1
	ldr	x11, [x19, #16]
	cmp	x10, x8
	add	x11, x10, x11
	add	x11, x11, #1
	str	x11, [x19, #16]
	mov	w11, #34
	strb	w11, [x21, x10]
	b.ls	.Ljc_BB4_43
	add	x11, x23, x22
	mov	w12, #48
	mov	w13, #12405
	sub	x11, x11, #1
	b	.Ljc_BB4_26
.Ljc_BB4_23:
	mov	w14, #98
.Ljc_BB4_24:
	add	x15, x21, x10
	sturb	w14, [x15, #-1]
	mov	w14, #92
	mov	x15, #-2
.Ljc_BB4_25:
	sub	x8, x8, #1
	add	x10, x10, x15
	cmp	x10, x8
	strb	w14, [x21, x10]
	b.ls	.Ljc_BB4_43
.Ljc_BB4_26:
	ldrb	w14, [x11, x8]
	cmp	w14, #11
	b.le	.Ljc_BB4_31
	cmp	w14, #33
	b.gt	.Ljc_BB4_35
	cmp	w14, #12
	b.eq	.Ljc_BB4_40
	cmp	w14, #13
	b.ne	.Ljc_BB4_37
	mov	w14, #114
	b	.Ljc_BB4_24
.Ljc_BB4_31:
	cmp	w14, #8
	b.eq	.Ljc_BB4_23
	cmp	w14, #9
	b.eq	.Ljc_BB4_41
	cmp	w14, #10
	b.ne	.Ljc_BB4_37
	mov	w14, #110
	b	.Ljc_BB4_24
.Ljc_BB4_35:
	cmp	w14, #34
	b.eq	.Ljc_BB4_24
	cmp	w14, #92
	b.eq	.Ljc_BB4_24
.Ljc_BB4_37:
	cmp	w14, #32
	b.lo	.Ljc_BB4_42
	cmp	w14, #127
	b.eq	.Ljc_BB4_42
	mov	x15, #-1
	b	.Ljc_BB4_25
.Ljc_BB4_40:
	mov	w14, #102
	b	.Ljc_BB4_24
.Ljc_BB4_41:
	mov	w14, #116
	b	.Ljc_BB4_24
.Ljc_BB4_42:
	mov	w16, #48
	and	w15, w14, #0xf
	lsr	w17, w14, #4
	bfxil	w16, w14, #0, #4
	add	w14, w15, #87
	cmp	w15, #10
	add	x18, x21, x10
	orr	w15, w17, #0x30
	csel	w14, w16, w14, lo
	sturb	w15, [x18, #-2]
	mov	x15, #-6
	sturb	w14, [x18, #-1]
	mov	w14, #92
	sturb	w12, [x18, #-3]
	sturh	w13, [x18, #-5]
	b	.Ljc_BB4_25
.Ljc_BB4_43:
	ldr	x8, [sp, #16]
	add	x0, x9, x8
	b	.Ljc_BB4_5
.Ljc_func_end4:
.Ljc_string:
	sub	sp, sp, #112
	ldp	x8, x12, [x0, #8]
	stp	x29, x30, [sp, #16]
	stp	x28, x27, [sp, #32]
	add	x29, sp, #16
	stp	x26, x25, [sp, #48]
	add	x8, x8, #1
	stp	x24, x23, [sp, #64]
	cmp	x8, x12
	stp	x22, x21, [sp, #80]
	stp	x20, x19, [sp, #96]
	str	x8, [x0, #8]
	b.hs	.Ljc_BB5_66
	mov	x21, #8193
	mov	x19, xzr
	mov	w14, #8
	movk	x21, #1024, lsl #48
	mov	w15, #12
	mov	w16, #10
	mov	w17, #13
	mov	w25, #9
	mov	w28, #128
	mov	w18, #160
	mov	w27, #191
	mov	w4, #159
	mov	w5, #144
	mov	w6, #143
	b	.Ljc_BB5_3
.Ljc_BB5_2:
	ldp	x8, x12, [x0, #8]
	add	x19, x19, x11
	cmp	x8, x12
	b.hs	.Ljc_BB5_66
.Ljc_BB5_3:
	ldr	x9, [x0]
	add	x9, x9, x8
	ldrb	w11, [x9]
	cmp	w11, #34
	b.eq	.Ljc_BB5_71
	cmp	w11, #31
	b.ls	.Ljc_BB5_66
	cmp	w11, #92
	b.ne	.Ljc_BB5_17
	sub	x10, x12, x8
	cmp	x10, #1
	b.ls	.Ljc_BB5_66
	ldrb	w9, [x9, #1]
	add	x8, x8, #2
	str	x8, [x0, #8]
	cmp	w9, #101
	b.le	.Ljc_BB5_19
	cmp	w9, #113
	b.le	.Ljc_BB5_25
	cmp	w9, #114
	b.eq	.Ljc_BB5_36
	cmp	w9, #116
	b.eq	.Ljc_BB5_35
	cmp	w9, #117
	b.ne	.Ljc_BB5_66
	mov	x23, x1
	add	x1, sp, #8
	mov	x26, x2
	mov	x24, x3
	mov	x22, x0
	bl	.Ljc_hex4
	cbnz	w0, .Ljc_BB5_69
	ldr	w20, [sp, #8]
	mov	w9, #55296
	and	w8, w20, #0xfffffc00
	cmp	w8, w9
	b.eq	.Ljc_BB5_54
	mov	w9, #56320
	mov	x0, x22
	cmp	w8, w9
	b.eq	.Ljc_BB5_76
	mov	x3, x24
	mov	x2, x26
	mov	x1, x23
	cmp	w20, #127
	b.hi	.Ljc_BB5_61
	mov	w11, #1
	sturb	w20, [x29, #-4]
	b	.Ljc_BB5_65
.Ljc_BB5_17:
	tbnz	w11, #7, .Ljc_BB5_22
	add	x8, x8, #1
	sturb	w11, [x29, #-4]
	str	x8, [x0, #8]
	b	.Ljc_BB5_38
.Ljc_BB5_19:
	sub	w8, w9, #34
	cmp	w8, #58
	b.hi	.Ljc_BB5_33
	lsr	x8, x21, x8
	tbz	w8, #0, .Ljc_BB5_33
	sturb	w9, [x29, #-4]
	b	.Ljc_BB5_38
.Ljc_BB5_22:
	sub	w10, w11, #194
	sub	x12, x12, x8
	cmp	w10, #29
	b.hi	.Ljc_BB5_28
	cmp	x12, #1
	b.ls	.Ljc_BB5_74
	mov	w12, wzr
	mov	w13, #1
	mov	w11, #2
	b	.Ljc_BB5_49
.Ljc_BB5_25:
	cmp	w9, #102
	b.eq	.Ljc_BB5_37
	cmp	w9, #110
	b.ne	.Ljc_BB5_66
	sturb	w16, [x29, #-4]
	b	.Ljc_BB5_38
.Ljc_BB5_28:
	and	w13, w11, #0xf0
	cmp	w13, #224
	b.ne	.Ljc_BB5_43
	cmp	x12, #3
	b.lo	.Ljc_BB5_74
	cmp	w11, #224
	ldrb	w12, [x9, #1]
	csel	w13, w18, w28, eq
	cmp	w11, #237
	csel	w11, w4, w27, eq
	cmp	w13, w12
	b.hi	.Ljc_BB5_74
	cmp	w11, w12
	b.lo	.Ljc_BB5_74
	mov	w12, #1
	mov	w13, #2
	mov	w11, #3
	b	.Ljc_BB5_49
.Ljc_BB5_33:
	cmp	w9, #98
	b.ne	.Ljc_BB5_66
	sturb	w14, [x29, #-4]
	b	.Ljc_BB5_38
.Ljc_BB5_35:
	sturb	w25, [x29, #-4]
	b	.Ljc_BB5_38
.Ljc_BB5_36:
	sturb	w17, [x29, #-4]
	b	.Ljc_BB5_38
.Ljc_BB5_37:
	sturb	w15, [x29, #-4]
.Ljc_BB5_38:
	mov	w11, #1
.Ljc_BB5_39:
	cbz	x1, .Ljc_BB5_2
	sub	x8, x2, x19
	cmp	x8, x11
	b.lo	.Ljc_BB5_72
	add	x8, x1, x19
	sub	x9, x29, #4
	mov	x10, x11
.Ljc_BB5_42:
	ldrb	w12, [x9], #1
	subs	x10, x10, #1
	strb	w12, [x8], #1
	b.ne	.Ljc_BB5_42
	b	.Ljc_BB5_2
.Ljc_BB5_43:
	cmp	x12, #4
	b.lo	.Ljc_BB5_74
	sub	w12, w11, #245
	cmn	w12, #5
	b.lo	.Ljc_BB5_74
	cmp	w11, #240
	ldrb	w12, [x9, #1]
	csel	w13, w5, w28, eq
	cmp	w11, #244
	csel	w11, w6, w27, eq
	cmp	w13, w12
	b.hi	.Ljc_BB5_74
	cmp	w11, w12
	b.lo	.Ljc_BB5_74
	ldrsb	w11, [x9, #2]
	cmn	w11, #65
	b.gt	.Ljc_BB5_74
	mov	w12, wzr
	mov	w13, #3
	mov	w11, #4
.Ljc_BB5_49:
	ldrsb	w13, [x9, x13]
	cmn	w13, #65
	b.gt	.Ljc_BB5_74
	ldrh	w13, [x9]
	cmp	w10, #30
	sturh	w13, [x29, #-4]
	b.lo	.Ljc_BB5_53
	ldrb	w10, [x9, #2]
	sturb	w10, [x29, #-2]
	tbnz	w12, #0, .Ljc_BB5_53
	ldrb	w9, [x9, #3]
	sturb	w9, [x29, #-1]
.Ljc_BB5_53:
	add	x8, x8, x11
	str	x8, [x0, #8]
	b	.Ljc_BB5_39
.Ljc_BB5_54:
	ldp	x8, x9, [x22, #8]
	mov	x0, x22
	sub	x9, x9, x8
	cmp	x9, #2
	b.lo	.Ljc_BB5_76
	ldr	x9, [x0]
	add	x9, x9, x8
	ldrb	w10, [x9]
	cmp	w10, #92
	b.ne	.Ljc_BB5_76
	ldrb	w9, [x9, #1]
	cmp	w9, #117
	b.ne	.Ljc_BB5_76
	add	x8, x8, #2
	add	x1, sp, #4
	str	x8, [x0, #8]
	bl	.Ljc_hex4
	cbnz	w0, .Ljc_BB5_69
	ldr	w8, [sp, #4]
	sub	w9, w8, #14, lsl #12
	cmn	w9, #1025
	b.ls	.Ljc_BB5_78
	add	w8, w8, w20, lsl #10
	mov	w9, #9216
	mov	x0, x22
	movk	w9, #64672, lsl #16
	mov	x3, x24
	mov	x2, x26
	add	w20, w8, w9
	mov	x1, x23
	str	w20, [sp, #8]
.Ljc_BB5_60:
	lsr	w8, w20, #18
	mov	w9, #128
	mov	w10, #128
	mov	w11, #128
	bfxil	w9, w20, #12, #6
	bfxil	w10, w20, #6, #6
	bfxil	w11, w20, #0, #6
	orr	w8, w8, #0xf0
	sturb	w8, [x29, #-4]
	sturb	w9, [x29, #-3]
	sturb	w10, [x29, #-2]
	sturb	w11, [x29, #-1]
	mov	w11, #4
	b	.Ljc_BB5_65
.Ljc_BB5_61:
	cmp	w20, #2047
	b.hi	.Ljc_BB5_63
	lsr	w8, w20, #6
	mov	w9, #128
	mov	w11, #2
	bfxil	w9, w20, #0, #6
	orr	w8, w8, #0xc0
	sturb	w8, [x29, #-4]
	sturb	w9, [x29, #-3]
	b	.Ljc_BB5_65
.Ljc_BB5_63:
	lsr	w8, w20, #16
	cbnz	w8, .Ljc_BB5_60
	lsr	w8, w20, #12
	mov	w9, #128
	mov	w10, #128
	bfxil	w9, w20, #6, #6
	bfxil	w10, w20, #0, #6
	mov	w11, #3
	orr	w8, w8, #0xe0
	sturb	w8, [x29, #-4]
	sturb	w9, [x29, #-3]
	sturb	w10, [x29, #-2]
.Ljc_BB5_65:
	mov	w14, #8
	mov	w15, #12
	mov	w16, #10
	mov	w17, #13
	mov	w18, #160
	mov	w4, #159
	mov	w5, #144
	mov	w6, #143
	b	.Ljc_BB5_39
.Ljc_BB5_66:
	ldr	x8, [x0, #48]
	cbnz	x8, .Ljc_BB5_69
	mov	w8, #22
.Ljc_BB5_68:
	str	x8, [x0, #48]
.Ljc_BB5_69:
	mov	w0, #1
.Ljc_BB5_70:
	ldp	x20, x19, [sp, #96]
	ldp	x22, x21, [sp, #80]
	ldp	x24, x23, [sp, #64]
	ldp	x26, x25, [sp, #48]
	ldp	x28, x27, [sp, #32]
	ldp	x29, x30, [sp, #16]
	add	sp, sp, #112
	ret
.Ljc_BB5_71:
	add	x8, x8, #1
	str	x8, [x0, #8]
	mov	w0, wzr
	str	x19, [x3]
	b	.Ljc_BB5_70
.Ljc_BB5_72:
	ldr	x8, [x0, #48]
	cbnz	x8, .Ljc_BB5_69
	mov	w8, #28
	b	.Ljc_BB5_68
.Ljc_BB5_74:
	ldr	x8, [x0, #48]
	cbnz	x8, .Ljc_BB5_69
	mov	w8, #84
	b	.Ljc_BB5_68
.Ljc_BB5_76:
	ldr	x8, [x0, #48]
	cbnz	x8, .Ljc_BB5_69
.Ljc_BB5_77:
	mov	w8, #22
	mov	w0, #1
	str	x8, [x22, #48]
	b	.Ljc_BB5_70
.Ljc_BB5_78:
	ldr	x8, [x22, #48]
	cbnz	x8, .Ljc_BB5_69
	b	.Ljc_BB5_77
.Ljc_func_end5:
.Ljc_hex4:
	ldp	x8, x9, [x0, #8]
	sub	x9, x9, x8
	cmp	x9, #4
	b.hs	.Ljc_BB6_3
.Ljc_BB6_1:
	ldr	x8, [x0, #48]
	cbz	x8, .Ljc_BB6_5
	mov	w0, #1
	ret
.Ljc_BB6_3:
	ldr	x9, [x0]
	add	x12, x9, x8
	ldrb	w9, [x12]
	sub	w10, w9, #48
	cmp	w10, #10
	b.hs	.Ljc_BB6_6
	mov	w10, #-48
	ldrb	w11, [x12, #1]
	sub	w13, w11, #48
	cmp	w13, #10
	b.lo	.Ljc_BB6_8
	b	.Ljc_BB6_11
.Ljc_BB6_5:
	mov	w8, #22
	str	x8, [x0, #48]
	mov	w0, #1
	ret
.Ljc_BB6_6:
	sub	w10, w9, #97
	cmp	w10, #6
	b.hs	.Ljc_BB6_9
	mov	w10, #-87
	ldrb	w11, [x12, #1]
	sub	w13, w11, #48
	cmp	w13, #10
	b.hs	.Ljc_BB6_11
.Ljc_BB6_8:
	mov	w13, #-48
	ldrb	w14, [x12, #2]
	sub	w15, w14, #48
	cmp	w15, #10
	b.lo	.Ljc_BB6_13
	b	.Ljc_BB6_16
.Ljc_BB6_9:
	sub	w10, w9, #65
	cmp	w10, #6
	b.hs	.Ljc_BB6_1
	mov	w10, #-55
	ldrb	w11, [x12, #1]
	sub	w13, w11, #48
	cmp	w13, #10
	b.lo	.Ljc_BB6_8
.Ljc_BB6_11:
	sub	w13, w11, #97
	cmp	w13, #6
	b.hs	.Ljc_BB6_14
	mov	w13, #-87
	ldrb	w14, [x12, #2]
	sub	w15, w14, #48
	cmp	w15, #10
	b.hs	.Ljc_BB6_16
.Ljc_BB6_13:
	mov	w15, #-48
	ldrb	w12, [x12, #3]
	sub	w16, w12, #48
	cmp	w16, #10
	b.lo	.Ljc_BB6_18
	b	.Ljc_BB6_21
.Ljc_BB6_14:
	sub	w13, w11, #65
	cmp	w13, #5
	b.hi	.Ljc_BB6_1
	mov	w13, #-55
	ldrb	w14, [x12, #2]
	sub	w15, w14, #48
	cmp	w15, #10
	b.lo	.Ljc_BB6_13
.Ljc_BB6_16:
	sub	w15, w14, #97
	cmp	w15, #6
	b.hs	.Ljc_BB6_19
	mov	w15, #-87
	ldrb	w12, [x12, #3]
	sub	w16, w12, #48
	cmp	w16, #10
	b.hs	.Ljc_BB6_21
.Ljc_BB6_18:
	mov	w16, #-48
	b	.Ljc_BB6_25
.Ljc_BB6_19:
	sub	w15, w14, #65
	cmp	w15, #5
	b.hi	.Ljc_BB6_1
	mov	w15, #-55
	ldrb	w12, [x12, #3]
	sub	w16, w12, #48
	cmp	w16, #10
	b.lo	.Ljc_BB6_18
.Ljc_BB6_21:
	sub	w16, w12, #97
	cmp	w16, #6
	b.hs	.Ljc_BB6_23
	mov	w16, #-87
	b	.Ljc_BB6_25
.Ljc_BB6_23:
	sub	w16, w12, #65
	cmp	w16, #5
	b.hi	.Ljc_BB6_1
	mov	w16, #-55
.Ljc_BB6_25:
	add	w9, w10, w9
	add	w10, w13, w11
	add	x8, x8, #4
	lsl	w9, w9, #8
	str	x8, [x0, #8]
	mov	w0, wzr
	add	w9, w9, w10, lsl #4
	add	w10, w15, w14
	add	w9, w10, w9
	add	w10, w16, w12
	add	w9, w10, w9, lsl #4
	str	w9, [x1]
	ret
.Ljc_func_end6:
.Ljc_lookup_wide:
	ldr	x8, [x0, #40]
	sub	x11, x2, x1
	sub	x8, x3, x8
	cmp	x11, x8
	b.ge	.Ljc_BB7_15
.Ljc_BB7_1:
	ldp	x10, x9, [x0, #32]
	cmp	x5, #3
	ldr	x11, [x0, #8]
	mov	x15, x5
	add	x9, x10, x9, lsl #3
	b.lo	.Ljc_BB7_4
	mov	x12, #31765
	add	x13, x4, x11
	sub	x14, x5, #2
	movk	x12, #32586, lsl #16
	add	x13, x13, #1
	mov	x15, x5
	movk	x12, #31161, lsl #32
	movk	x12, #40503, lsl #48
.Ljc_BB7_3:
	ldrb	w16, [x13], #1
	subs	x14, x14, #1
	eor	x15, x15, x16
	mul	x15, x15, x12
	b.ne	.Ljc_BB7_3
.Ljc_BB7_4:
	eor	x13, x15, x15, lsr #32
	sub	x12, x8, #1
	and	x8, x13, x12
	ldr	x0, [x9, x8, lsl #3]
	cmn	x0, #1
	b.eq	.Ljc_BB7_17
	add	x13, x5, #1
	cbz	x5, .Ljc_BB7_8
	add	x14, x11, x4
	b	.Ljc_BB7_11
.Ljc_BB7_7:
	add	x8, x8, #1
	and	x8, x8, x12
	ldr	x0, [x9, x8, lsl #3]
	cmn	x0, #1
	b.eq	.Ljc_BB7_17
.Ljc_BB7_8:
	add	x11, x10, x0, lsl #3
	ldp	x14, x11, [x11]
	sub	x11, x11, x14
	cmp	x11, x13
	b.ne	.Ljc_BB7_7
.Ljc_BB7_9:
	ret
.Ljc_BB7_10:
	add	x8, x8, #1
	and	x8, x8, x12
	ldr	x0, [x9, x8, lsl #3]
	cmn	x0, #1
	b.eq	.Ljc_BB7_17
.Ljc_BB7_11:
	add	x16, x10, x0, lsl #3
	ldp	x15, x16, [x16]
	sub	x16, x16, x15
	cmp	x16, x13
	b.ne	.Ljc_BB7_10
	add	x15, x11, x15
	mov	x16, x14
	mov	x17, x5
.Ljc_BB7_13:
	ldrb	w18, [x16], #1
	ldrb	w1, [x15], #1
	cmp	w18, w1
	b.ne	.Ljc_BB7_10
	subs	x17, x17, #1
	b.ne	.Ljc_BB7_13
	b	.Ljc_BB7_9
.Ljc_BB7_15:
	lsl	x8, x11, #1
	sub	x9, x3, x2
	sub	x9, x9, #2
	cmp	x8, x9
	b.le	.Ljc_BB7_18
	mov	w8, #28
	str	x8, [x0, #48]
	mov	x0, #-1
	ret
.Ljc_BB7_17:
	mov	x0, x2
	str	x2, [x9, x8, lsl #3]
	ret
.Ljc_BB7_18:
	ldr	x10, [x0, #32]
	sub	x9, x3, x8
	cmp	x11, #1
	str	x9, [x0, #40]
	b.lt	.Ljc_BB7_21
	lsl	x11, x1, #1
	add	x12, x10, x3, lsl #3
	mov	x13, #-1
	sub	x11, x11, x2, lsl #1
.Ljc_BB7_20:
	str	x13, [x12, x11, lsl #3]
	adds	x11, x11, #1
	b.lo	.Ljc_BB7_20
.Ljc_BB7_21:
	cmp	x2, x1
	b.le	.Ljc_BB7_1
	add	x9, x10, x9, lsl #3
	mov	x10, #31765
	sub	x11, x8, #1
	movk	x10, #32586, lsl #16
	movk	x10, #31161, lsl #32
	movk	x10, #40503, lsl #48
.Ljc_BB7_23:
	ldr	x12, [x0, #32]
	add	x12, x12, x1, lsl #3
	ldp	x13, x14, [x12]
	mvn	x12, x13
	add	x12, x14, x12
	cmp	x12, #3
	b.lo	.Ljc_BB7_26
	ldr	x15, [x0, #8]
	sub	x14, x14, x13
	sub	x14, x14, #3
	add	x15, x15, x13
	add	x13, x15, #1
.Ljc_BB7_25:
	ldrb	w15, [x13], #1
	subs	x14, x14, #1
	eor	x12, x12, x15
	mul	x12, x12, x10
	b.ne	.Ljc_BB7_25
.Ljc_BB7_26:
	eor	x13, x12, x12, lsr #32
.Ljc_BB7_27:
	and	x12, x13, x11
	ldr	x13, [x9, x12, lsl #3]
	cmn	x13, #1
	add	x13, x12, #1
	b.ne	.Ljc_BB7_27
	str	x1, [x9, x12, lsl #3]
	add	x1, x1, #2
	cmp	x1, x2
	b.lt	.Ljc_BB7_23
	b	.Ljc_BB7_1
.Ljc_func_end7:
.Ljc_lookup_small:
	cmp	x1, x2
	b.ge	.Ljc_BB8_11
	ldr	x8, [x0, #32]
	add	x9, x4, #1
	cbnz	x4, .Ljc_BB8_6
	b	.Ljc_BB8_3
.Ljc_BB8_2:
	add	x1, x1, #2
	cmp	x1, x2
	b.ge	.Ljc_BB8_11
.Ljc_BB8_3:
	add	x10, x8, x1, lsl #3
	ldp	x11, x10, [x10]
	sub	x10, x10, x11
	cmp	x10, x9
	b.ne	.Ljc_BB8_2
	mov	x0, x1
	ret
.Ljc_BB8_5:
	add	x1, x1, #2
	cmp	x1, x2
	b.ge	.Ljc_BB8_11
.Ljc_BB8_6:
	add	x10, x8, x1, lsl #3
	ldp	x11, x10, [x10]
	sub	x10, x10, x11
	cmp	x10, x9
	b.ne	.Ljc_BB8_5
	ldr	x12, [x0, #8]
	add	x10, x12, x3
	add	x11, x12, x11
	mov	x12, x4
.Ljc_BB8_8:
	ldrb	w13, [x10], #1
	ldrb	w14, [x11], #1
	cmp	w13, w14
	b.ne	.Ljc_BB8_5
	subs	x12, x12, #1
	b.ne	.Ljc_BB8_8
	mov	x0, x1
	ret
.Ljc_BB8_11:
	mov	x0, x2
	ret
.Ljc_func_end8:
.Ljc_replace:
	ldr	x10, [x0, #32]
	add	x8, x1, #2
	cmp	x8, x2
	add	x9, x10, x1, lsl #3
	ldr	x9, [x9, #8]
	b.ne	.Ljc_BB9_2
	mov	x11, x0
	mov	x13, xzr
	mov	w14, #1
	ldr	x12, [x11, #16]!
	ldur	x10, [x11, #-8]
	subs	x12, x12, x4
	b.ne	.Ljc_BB9_7
	b	.Ljc_BB9_9
.Ljc_BB9_2:
	ldr	x15, [x10, x8, lsl #3]
	mov	x11, x0
	ldr	x12, [x11, #16]!
	ldur	x10, [x11, #-8]
	subs	x13, x3, x15
	b.ne	.Ljc_BB9_4
	mov	w14, #1
	mov	x3, x15
	subs	x12, x12, x4
	b.ne	.Ljc_BB9_7
	b	.Ljc_BB9_9
.Ljc_BB9_4:
	sub	x14, x10, #1
	mov	x16, x9
	mov	x17, x13
.Ljc_BB9_5:
	ldrb	w18, [x14, x15]
	subs	x17, x17, #1
	add	x14, x14, #1
	strb	w18, [x10, x16]
	add	x16, x16, #1
	b.ne	.Ljc_BB9_5
	mov	w14, wzr
	mov	x3, x15
	subs	x12, x12, x4
	b.eq	.Ljc_BB9_9
.Ljc_BB9_7:
	add	x16, x10, x9
	add	x15, x10, x4
	mov	x17, x12
	add	x16, x16, x13
.Ljc_BB9_8:
	ldrb	w18, [x15], #1
	subs	x17, x17, #1
	strb	w18, [x16], #1
	b.ne	.Ljc_BB9_8
.Ljc_BB9_9:
	add	x15, x13, x9
	add	x16, x15, x12
	str	x16, [x11]
	tbnz	w14, #0, .Ljc_BB9_22
	add	x14, x10, x9
	add	x16, x15, x10
	add	x17, x10, x9
	add	x13, x14, x13
	sub	x16, x16, #1
.Ljc_BB9_11:
	ldrb	w18, [x16]
	ldrb	w1, [x17]
	strb	w18, [x17], #1
	cmp	x17, x16
	strb	w1, [x16], #-1
	b.lo	.Ljc_BB9_11
	ldr	x16, [x11]
	cmp	x15, x16
	b.hs	.Ljc_BB9_16
	add	x15, x16, x10
	sub	x15, x15, #1
.Ljc_BB9_14:
	ldrb	w16, [x15]
	ldrb	w17, [x13]
	strb	w16, [x13], #1
	cmp	x13, x15
	strb	w17, [x15], #-1
	b.lo	.Ljc_BB9_14
	ldr	x16, [x11]
.Ljc_BB9_16:
	cmp	x9, x16
	b.hs	.Ljc_BB9_19
	add	x10, x16, x10
	sub	x10, x10, #1
.Ljc_BB9_18:
	ldrb	w11, [x10]
	ldrb	w13, [x14]
	strb	w11, [x14], #1
	cmp	x14, x10
	strb	w13, [x10], #-1
	b.lo	.Ljc_BB9_18
.Ljc_BB9_19:
	cmp	x8, x2
	b.ge	.Ljc_BB9_22
	sub	x9, x9, x3
	add	x9, x9, x12
	add	x9, x9, #1
.Ljc_BB9_21:
	ldr	x10, [x0, #32]
	ldr	x11, [x10, x8, lsl #3]
	add	x11, x9, x11
	str	x11, [x10, x8, lsl #3]
	add	x8, x8, #1
	cmp	x2, x8
	b.ne	.Ljc_BB9_21
.Ljc_BB9_22:
	ret
.Ljc_func_end9:
.Ljc_sorted:
	sub	x10, x2, x1
	cmp	x10, #4
	b.ge	.Ljc_BB10_2
	mov	w0, #1
	ret
.Ljc_BB10_2:
	stp	x26, x25, [sp, #-64]!
	add	x8, x10, x10, lsr #63
	ldr	x11, [x0, #40]
	stp	x24, x23, [sp, #16]
	stp	x22, x21, [sp, #32]
	asr	x8, x8, #1
	sub	x11, x11, x2
	stp	x20, x19, [sp, #48]
	lsl	x9, x8, #1
	cmp	x11, x9
	b.lt	.Ljc_BB10_109
	ldr	x11, [x0, #32]
	mov	x13, xzr
	mov	x14, x1
	add	x12, x11, x2, lsl #3
	add	x11, x12, x8, lsl #3
.Ljc_BB10_4:
	str	x14, [x12, x13, lsl #3]
	add	x13, x13, #1
	add	x14, x14, #2
	cmp	x8, x13
	b.ne	.Ljc_BB10_4
	cmp	x10, #34
	b.hs	.Ljc_BB10_54
	cmp	x8, #2
	mov	w10, #2
	mov	w11, #1
	csel	x10, x8, x10, gt
	mov	w13, #-87
	mov	w14, #-48
	b	.Ljc_BB10_8
.Ljc_BB10_7:
	add	x11, x11, #1
	str	x15, [x12, x16, lsl #3]
	cmp	x11, x10
	b.eq	.Ljc_BB10_107
.Ljc_BB10_8:
	ldr	x15, [x12, x11, lsl #3]
	mov	x16, x11
.Ljc_BB10_9:
	add	x17, x12, x16, lsl #3
	ldr	x3, [x0, #32]
	ldur	x18, [x17, #-8]
	ldr	x4, [x3, x15, lsl #3]
	ldr	x5, [x3, x18, lsl #3]
	ldr	x3, [x0, #16]
	add	x20, x4, #1
	add	x4, x5, #1
.Ljc_BB10_10:
	cmp	x20, x3
	b.hs	.Ljc_BB10_7
	cmp	x4, x3
	b.hs	.Ljc_BB10_7
	ldr	x7, [x0, #8]
	add	x19, x7, x20
	ldrb	w5, [x19]
	cmp	w5, #92
	b.ne	.Ljc_BB10_18
	ldrb	w5, [x19, #1]
	add	x6, x20, #2
	cmp	w5, #113
	b.gt	.Ljc_BB10_34
	cmp	w5, #98
	b.eq	.Ljc_BB10_42
	cmp	w5, #102
	b.eq	.Ljc_BB10_44
	cmp	w5, #110
	b.ne	.Ljc_BB10_23
	mov	w5, #10
	b	.Ljc_BB10_23
.Ljc_BB10_18:
	cmp	w5, #34
	b.eq	.Ljc_BB10_22
	ldrb	w6, [x7, x4]
	cmp	w5, w6
	b.eq	.Ljc_BB10_22
	cmp	w6, #92
	b.eq	.Ljc_BB10_22
	cmp	w6, #34
	b.ne	.Ljc_BB10_52
.Ljc_BB10_22:
	cmp	w5, #34
	add	x6, x20, #1
	csinv	w5, w5, wzr, ne
.Ljc_BB10_23:
	add	x20, x7, x4
	add	x21, x4, #1
	ldrb	w19, [x20]
	cmp	w19, #34
	b.eq	.Ljc_BB10_30
	cmp	w19, #92
	b.ne	.Ljc_BB10_31
	ldrb	w19, [x7, x21]
	add	x7, x4, #2
	cmp	w19, #113
	b.gt	.Ljc_BB10_38
	cmp	w19, #98
	b.eq	.Ljc_BB10_46
	cmp	w19, #102
	b.eq	.Ljc_BB10_49
	cmp	w19, #110
	b.ne	.Ljc_BB10_48
	mov	w19, #10
	mov	x4, x7
	b	.Ljc_BB10_32
.Ljc_BB10_30:
	mov	w19, #-1
.Ljc_BB10_31:
	mov	x4, x21
.Ljc_BB10_32:
	tbnz	w5, #31, .Ljc_BB10_51
	cmp	w5, w19
	mov	x20, x6
	b.eq	.Ljc_BB10_10
	b	.Ljc_BB10_51
.Ljc_BB10_34:
	cmp	w5, #114
	b.eq	.Ljc_BB10_43
	cmp	w5, #116
	b.eq	.Ljc_BB10_45
	cmp	w5, #117
	b.ne	.Ljc_BB10_23
	ldrb	w5, [x19, #4]
	ldrb	w6, [x19, #5]
	cmp	w6, #58
	add	w5, w6, w5, lsl #4
	csel	w6, w14, w13, lo
	add	w5, w5, w6
	add	x6, x20, #6
	sub	w5, w5, #768
	b	.Ljc_BB10_23
.Ljc_BB10_38:
	cmp	w19, #114
	b.eq	.Ljc_BB10_47
	cmp	w19, #117
	b.eq	.Ljc_BB10_50
	cmp	w19, #116
	b.ne	.Ljc_BB10_48
	mov	w19, #9
	mov	x4, x7
	b	.Ljc_BB10_32
.Ljc_BB10_42:
	mov	w5, #8
	b	.Ljc_BB10_23
.Ljc_BB10_43:
	mov	w5, #13
	b	.Ljc_BB10_23
.Ljc_BB10_44:
	mov	w5, #12
	b	.Ljc_BB10_23
.Ljc_BB10_45:
	mov	w5, #9
	b	.Ljc_BB10_23
.Ljc_BB10_46:
	mov	w19, #8
	mov	x4, x7
	b	.Ljc_BB10_32
.Ljc_BB10_47:
	mov	w19, #13
	mov	x4, x7
	b	.Ljc_BB10_32
.Ljc_BB10_48:
	mov	x4, x7
	b	.Ljc_BB10_32
.Ljc_BB10_49:
	mov	w19, #12
	mov	x4, x7
	b	.Ljc_BB10_32
.Ljc_BB10_50:
	ldrb	w7, [x20, #4]
	ldrb	w19, [x20, #5]
	add	x4, x4, #6
	cmp	w19, #58
	add	w7, w19, w7, lsl #4
	csel	w19, w14, w13, lo
	add	w7, w7, w19
	sub	w19, w7, #768
	b	.Ljc_BB10_32
.Ljc_BB10_51:
	cmp	w5, w19
	b.lt	.Ljc_BB10_53
	b	.Ljc_BB10_7
.Ljc_BB10_52:
	cmp	w5, w6
	b.hs	.Ljc_BB10_7
.Ljc_BB10_53:
	subs	x16, x16, #1
	str	x18, [x17]
	b.ne	.Ljc_BB10_9
	b	.Ljc_BB10_7
.Ljc_BB10_54:
	mov	w15, #1
	mov	w13, #-87
	mov	w14, #-48
	b	.Ljc_BB10_56
.Ljc_BB10_55:
	cmp	x16, x8
	mov	x12, x10
	mov	x15, x16
	b.ge	.Ljc_BB10_108
.Ljc_BB10_56:
	lsl	x16, x15, #1
	mov	x17, xzr
	mov	x10, x11
	mov	x11, x12
	mov	x12, x16
	b	.Ljc_BB10_58
.Ljc_BB10_57:
	cmp	x18, x8
	add	x12, x12, x16
	mov	x17, x18
	b.ge	.Ljc_BB10_55
.Ljc_BB10_58:
	cmp	x8, x12
	add	x4, x17, x15
	add	x18, x17, x16
	csel	x3, x8, x12, lt
	cmp	x4, x8
	csel	x4, x4, x8, lt
	cmp	x18, x8
	csel	x5, x18, x8, lt
	cmp	x17, x5
	b.ge	.Ljc_BB10_57
	mov	x6, x17
	mov	x7, x4
	b	.Ljc_BB10_61
.Ljc_BB10_60:
	add	x20, x17, #1
	mov	x19, x7
	mov	x7, x17
	mov	x17, x20
	ldr	x7, [x11, x7, lsl #3]
	str	x7, [x10, x6, lsl #3]
	add	x6, x6, #1
	mov	x7, x19
	cmp	x6, x3
	b.eq	.Ljc_BB10_57
.Ljc_BB10_61:
	cmp	x7, x5
	b.eq	.Ljc_BB10_60
	cmp	x17, x4
	b.ge	.Ljc_BB10_106
	ldr	x19, [x11, x17, lsl #3]
	ldr	x20, [x11, x7, lsl #3]
	ldr	x21, [x0, #32]
	ldr	x22, [x21, x19, lsl #3]
	ldr	x20, [x21, x20, lsl #3]
	ldr	x19, [x0, #16]
	add	x25, x22, #1
	add	x22, x20, #1
.Ljc_BB10_64:
	cmp	x25, x19
	b.hs	.Ljc_BB10_106
	cmp	x22, x19
	b.hs	.Ljc_BB10_106
	ldr	x23, [x0, #8]
	add	x24, x23, x25
	ldrb	w21, [x24]
	cmp	w21, #92
	b.ne	.Ljc_BB10_72
	ldrb	w21, [x24, #1]
	add	x20, x25, #2
	cmp	w21, #113
	b.gt	.Ljc_BB10_88
	cmp	w21, #98
	b.eq	.Ljc_BB10_96
	cmp	w21, #102
	b.eq	.Ljc_BB10_98
	cmp	w21, #110
	b.ne	.Ljc_BB10_77
	mov	w21, #10
	b	.Ljc_BB10_77
.Ljc_BB10_72:
	cmp	w21, #34
	b.eq	.Ljc_BB10_76
	ldrb	w20, [x23, x22]
	cmp	w21, w20
	b.eq	.Ljc_BB10_76
	cmp	w20, #92
	b.eq	.Ljc_BB10_76
	cmp	w20, #34
	b.ne	.Ljc_BB10_105
.Ljc_BB10_76:
	cmp	w21, #34
	add	x20, x25, #1
	csinv	w21, w21, wzr, ne
.Ljc_BB10_77:
	add	x25, x23, x22
	add	x26, x22, #1
	ldrb	w24, [x25]
	cmp	w24, #34
	b.eq	.Ljc_BB10_84
	cmp	w24, #92
	b.ne	.Ljc_BB10_85
	ldrb	w24, [x23, x26]
	add	x23, x22, #2
	cmp	w24, #113
	b.gt	.Ljc_BB10_92
	cmp	w24, #98
	b.eq	.Ljc_BB10_100
	cmp	w24, #102
	b.eq	.Ljc_BB10_102
	cmp	w24, #110
	b.ne	.Ljc_BB10_86
	mov	w24, #10
	b	.Ljc_BB10_86
.Ljc_BB10_84:
	mov	w24, #-1
.Ljc_BB10_85:
	mov	x23, x26
.Ljc_BB10_86:
	tbnz	w21, #31, .Ljc_BB10_104
	cmp	w21, w24
	mov	x25, x20
	mov	x22, x23
	b.eq	.Ljc_BB10_64
	b	.Ljc_BB10_104
.Ljc_BB10_88:
	cmp	w21, #114
	b.eq	.Ljc_BB10_97
	cmp	w21, #116
	b.eq	.Ljc_BB10_99
	cmp	w21, #117
	b.ne	.Ljc_BB10_77
	ldrb	w20, [x24, #4]
	ldrb	w21, [x24, #5]
	cmp	w21, #58
	add	w20, w21, w20, lsl #4
	csel	w21, w14, w13, lo
	add	w21, w20, w21
	add	x20, x25, #6
	sub	w21, w21, #768
	b	.Ljc_BB10_77
.Ljc_BB10_92:
	cmp	w24, #114
	b.eq	.Ljc_BB10_101
	cmp	w24, #116
	b.eq	.Ljc_BB10_103
	cmp	w24, #117
	b.ne	.Ljc_BB10_86
	ldrb	w23, [x25, #4]
	ldrb	w24, [x25, #5]
	cmp	w24, #58
	add	w23, w24, w23, lsl #4
	csel	w24, w14, w13, lo
	add	w24, w23, w24
	add	x23, x22, #6
	sub	w24, w24, #768
	b	.Ljc_BB10_86
.Ljc_BB10_96:
	mov	w21, #8
	b	.Ljc_BB10_77
.Ljc_BB10_97:
	mov	w21, #13
	b	.Ljc_BB10_77
.Ljc_BB10_98:
	mov	w21, #12
	b	.Ljc_BB10_77
.Ljc_BB10_99:
	mov	w21, #9
	b	.Ljc_BB10_77
.Ljc_BB10_100:
	mov	w24, #8
	b	.Ljc_BB10_86
.Ljc_BB10_101:
	mov	w24, #13
	b	.Ljc_BB10_86
.Ljc_BB10_102:
	mov	w24, #12
	b	.Ljc_BB10_86
.Ljc_BB10_103:
	mov	w24, #9
	b	.Ljc_BB10_86
.Ljc_BB10_104:
	cmp	w21, w24
	b.lt	.Ljc_BB10_60
	b	.Ljc_BB10_106
.Ljc_BB10_105:
	cmp	w21, w20
	b.lo	.Ljc_BB10_60
.Ljc_BB10_106:
	add	x19, x7, #1
	ldr	x7, [x11, x7, lsl #3]
	str	x7, [x10, x6, lsl #3]
	add	x6, x6, #1
	mov	x7, x19
	cmp	x6, x3
	b.ne	.Ljc_BB10_61
	b	.Ljc_BB10_57
.Ljc_BB10_107:
	mov	x10, x12
.Ljc_BB10_108:
	ldp	x14, x15, [x0, #32]
	add	x16, x9, x2
	ldr	x12, [x0, #16]
	ldr	x11, [x14, x1, lsl #3]
	sub	x15, x15, x16
	sub	x13, x12, x11
	add	x17, x13, #7
	cmp	x15, x17, lsr #3
	b.hs	.Ljc_BB10_110
.Ljc_BB10_109:
	mov	w8, wzr
	mov	w9, #28
	str	x9, [x0, #48]
	ldp	x20, x19, [sp, #48]
	ldp	x22, x21, [sp, #32]
	ldp	x24, x23, [sp, #16]
	ldp	x26, x25, [sp], #64
	mov	w0, w8
	ret
.Ljc_BB10_110:
	add	x14, x14, x2, lsl #3
	ldr	x15, [x0, #8]
	cmp	x13, #8
	add	x9, x14, x9, lsl #3
	add	x14, x15, x11
	mov	x15, x9
	b.lo	.Ljc_BB10_112
.Ljc_BB10_111:
	ldr	x16, [x14], #8
	sub	x13, x13, #8
	cmp	x13, #7
	str	x16, [x15], #8
	b.hi	.Ljc_BB10_111
.Ljc_BB10_112:
	cmp	x13, #4
	b.hs	.Ljc_BB10_132
	tbnz	w13, #1, .Ljc_BB10_133
.Ljc_BB10_114:
	tbz	w13, #0, .Ljc_BB10_116
.Ljc_BB10_115:
	ldrb	w13, [x14]
	strb	w13, [x15]
.Ljc_BB10_116:
	cmp	x8, #1
	mov	x13, xzr
	mov	w14, #44
	csinc	x8, x8, xzr, gt
	str	x11, [x0, #16]
	b	.Ljc_BB10_118
.Ljc_BB10_117:
	add	x13, x13, #1
	cmp	x13, x8
	b.eq	.Ljc_BB10_134
.Ljc_BB10_118:
	ldr	x16, [x10, x13, lsl #3]
	ldr	x17, [x0, #32]
	mov	x15, x12
	add	x18, x16, #2
	cmp	x18, x2
	b.eq	.Ljc_BB10_120
	ldr	x15, [x17, x18, lsl #3]
	sub	x15, x15, #1
.Ljc_BB10_120:
	ldr	x16, [x17, x16, lsl #3]
	ldp	x17, x18, [x0, #16]
	cbz	x13, .Ljc_BB10_123
	cmp	x17, x18
	b.eq	.Ljc_BB10_109
	ldr	x18, [x0, #8]
	add	x1, x17, #1
	str	x1, [x0, #16]
	strb	w14, [x18, x17]
	ldp	x17, x18, [x0, #16]
.Ljc_BB10_123:
	sub	x15, x15, x16
	sub	x18, x18, x17
	cmp	x15, x18
	b.hi	.Ljc_BB10_109
	ldr	x18, [x0, #8]
	sub	x16, x16, x11
	add	x1, x17, x15
	cmp	x15, #8
	add	x16, x9, x16
	str	x1, [x0, #16]
	add	x17, x18, x17
	b.lo	.Ljc_BB10_126
.Ljc_BB10_125:
	ldr	x18, [x16], #8
	sub	x15, x15, #8
	cmp	x15, #7
	str	x18, [x17], #8
	b.hi	.Ljc_BB10_125
.Ljc_BB10_126:
	cmp	x15, #4
	b.hs	.Ljc_BB10_129
	tbnz	w15, #1, .Ljc_BB10_130
.Ljc_BB10_128:
	tbz	w15, #0, .Ljc_BB10_117
	b	.Ljc_BB10_131
.Ljc_BB10_129:
	ldr	w18, [x16], #4
	str	w18, [x17], #4
	tbz	w15, #1, .Ljc_BB10_128
.Ljc_BB10_130:
	ldrh	w18, [x16], #2
	strh	w18, [x17], #2
	tbz	w15, #0, .Ljc_BB10_117
.Ljc_BB10_131:
	ldrb	w15, [x16]
	strb	w15, [x17]
	b	.Ljc_BB10_117
.Ljc_BB10_132:
	ldr	w16, [x14], #4
	str	w16, [x15], #4
	tbz	w13, #1, .Ljc_BB10_114
.Ljc_BB10_133:
	ldrh	w16, [x14], #2
	strh	w16, [x15], #2
	tbnz	w13, #0, .Ljc_BB10_115
	b	.Ljc_BB10_116
.Ljc_BB10_134:
	mov	w8, #1
	ldp	x20, x19, [sp, #48]
	ldp	x22, x21, [sp, #32]
	ldp	x24, x23, [sp, #16]
	ldp	x26, x25, [sp], #64
	mov	w0, w8
	ret
.Ljc_func_end10:
.Ljc_skip:
	stp	x29, x30, [sp, #-64]!
	ldp	x9, x8, [x0, #8]
	mov	x29, sp
	str	x23, [sp, #16]
	stp	x22, x21, [sp, #32]
	cmp	x9, x8
	stp	x20, x19, [sp, #48]
	b.hs	.Ljc_BB11_5
	ldr	x10, [x0]
	mov	x11, #9728
	movk	x11, #1, lsl #32
.Ljc_BB11_2:
	ldrb	w12, [x10, x9]
	cmp	w12, #32
	b.hi	.Ljc_BB11_5
	lsr	x12, x11, x12
	tbz	w12, #0, .Ljc_BB11_5
	add	x9, x9, #1
	cmp	x8, x9
	str	x9, [x0, #8]
	b.ne	.Ljc_BB11_2
	b	.Ljc_BB11_123
.Ljc_BB11_5:
	subs	x12, x8, x9
	b.ls	.Ljc_BB11_123
	ldr	x10, [x0]
	add	x11, x10, x9
	ldrb	w19, [x11]
	cmp	w19, #90
	b.gt	.Ljc_BB11_10
	cmp	w19, #34
	b.eq	.Ljc_BB11_23
	cmp	w19, #45
	b.ne	.Ljc_BB11_19
	add	x13, x9, #1
	mov	w12, #1
	str	x13, [x0, #8]
	cmp	x13, x8
	b.lo	.Ljc_BB11_21
	b	.Ljc_BB11_123
.Ljc_BB11_10:
	cmp	w19, #123
	b.eq	.Ljc_BB11_12
	cmp	w19, #91
	b.ne	.Ljc_BB11_19
.Ljc_BB11_12:
	cmp	w19, #123
	mov	w11, #93
	mov	w12, #125
	csel	w20, w12, w11, eq
	cmp	w1, #127
	b.ge	.Ljc_BB11_123
	add	x9, x9, #1
	cmp	x9, x8
	str	x9, [x0, #8]
	b.hs	.Ljc_BB11_24
	mov	x11, #9728
	movk	x11, #1, lsl #32
.Ljc_BB11_15:
	ldrb	w12, [x10, x9]
	cmp	w12, #32
	b.hi	.Ljc_BB11_24
	lsr	x12, x11, x12
	tbz	w12, #0, .Ljc_BB11_24
	add	x9, x9, #1
	cmp	x8, x9
	str	x9, [x0, #8]
	b.ne	.Ljc_BB11_15
	mov	x9, x8
	b	.Ljc_BB11_28
.Ljc_BB11_19:
	sub	w13, w19, #48
	cmp	w13, #10
	b.hs	.Ljc_BB11_56
	mov	w12, wzr
	mov	x13, x9
	cmp	x9, x8
	b.hs	.Ljc_BB11_123
.Ljc_BB11_21:
	ldrb	w14, [x10, x13]
	cmp	w14, #48
	b.ne	.Ljc_BB11_63
	add	x13, x13, #1
	mov	w14, #1
	mov	w15, #1
	str	x13, [x0, #8]
	cmp	x13, x8
	b.lo	.Ljc_BB11_69
	b	.Ljc_BB11_74
.Ljc_BB11_23:
	add	x3, x29, #24
	mov	x1, xzr
	mov	x2, xzr
	bl	.Ljc_string
	ldp	x20, x19, [sp, #48]
	ldr	x23, [sp, #16]
	ldp	x22, x21, [sp, #32]
	ldp	x29, x30, [sp], #64
	ret
.Ljc_BB11_24:
	cmp	x9, x8
	b.hs	.Ljc_BB11_28
	ldrb	w11, [x10, x9]
	cmp	w20, w11
	b.ne	.Ljc_BB11_28
	add	x9, x9, #1
.Ljc_BB11_27:
	str	x9, [x0, #8]
	mov	w0, wzr
	ldp	x20, x19, [sp, #48]
	ldr	x23, [sp, #16]
	ldp	x22, x21, [sp, #32]
	ldp	x29, x30, [sp], #64
	ret
.Ljc_BB11_28:
	mov	x21, #9728
	mov	x22, x0
	movk	x21, #1, lsl #32
.Ljc_BB11_29:
	cmp	w19, #123
	b.ne	.Ljc_BB11_46
	cmp	x9, x8
	b.hs	.Ljc_BB11_34
.Ljc_BB11_31:
	ldrb	w11, [x10, x9]
	cmp	w11, #32
	b.hi	.Ljc_BB11_34
	lsr	x11, x21, x11
	tbz	w11, #0, .Ljc_BB11_34
	add	x9, x9, #1
	cmp	x8, x9
	str	x9, [x0, #8]
	b.ne	.Ljc_BB11_31
	b	.Ljc_BB11_123
.Ljc_BB11_34:
	cmp	x9, x8
	b.hs	.Ljc_BB11_123
	ldrb	w8, [x10, x9]
	cmp	w8, #34
	b.ne	.Ljc_BB11_123
	mov	w23, w1
	add	x3, x29, #24
	mov	x1, xzr
	mov	x2, xzr
	bl	.Ljc_string
	cbnz	w0, .Ljc_BB11_124
	ldp	x8, x9, [x22, #8]
	mov	x0, x22
	cmp	x8, x9
	b.hs	.Ljc_BB11_42
	ldr	x10, [x0]
	mov	w1, w23
.Ljc_BB11_39:
	ldrb	w11, [x10, x8]
	cmp	w11, #32
	b.hi	.Ljc_BB11_43
	lsr	x11, x21, x11
	tbz	w11, #0, .Ljc_BB11_43
	add	x8, x8, #1
	cmp	x9, x8
	str	x8, [x0, #8]
	b.ne	.Ljc_BB11_39
	b	.Ljc_BB11_123
.Ljc_BB11_42:
	mov	w1, w23
.Ljc_BB11_43:
	cmp	x8, x9
	b.hs	.Ljc_BB11_123
	ldr	x9, [x0]
	ldrb	w9, [x9, x8]
	cmp	w9, #58
	b.ne	.Ljc_BB11_123
	add	x8, x8, #1
	str	x8, [x0, #8]
.Ljc_BB11_46:
	mov	w23, w1
	add	w1, w1, #1
	bl	.Ljc_skip
	cbnz	w0, .Ljc_BB11_124
	ldp	x9, x8, [x22, #8]
	mov	x0, x22
	cmp	x9, x8
	b.hs	.Ljc_BB11_52
	ldr	x10, [x0]
	mov	w1, w23
.Ljc_BB11_49:
	ldrb	w11, [x10, x9]
	cmp	w11, #32
	b.hi	.Ljc_BB11_53
	lsr	x11, x21, x11
	tbz	w11, #0, .Ljc_BB11_53
	add	x9, x9, #1
	cmp	x8, x9
	str	x9, [x0, #8]
	b.ne	.Ljc_BB11_49
	b	.Ljc_BB11_122
.Ljc_BB11_52:
	mov	w1, w23
.Ljc_BB11_53:
	cmp	x9, x8
	b.hs	.Ljc_BB11_121
	ldr	x10, [x0]
	ldrb	w11, [x10, x9]
	add	x9, x9, #1
	str	x9, [x0, #8]
	cmp	w20, w11
	b.eq	.Ljc_BB11_143
	cmp	w11, #44
	b.eq	.Ljc_BB11_29
	b	.Ljc_BB11_123
.Ljc_BB11_56:
	cmp	w19, #102
	b.eq	.Ljc_BB11_90
	cmp	w19, #110
	b.eq	.Ljc_BB11_85
	cmp	w19, #116
	b.ne	.Ljc_BB11_123
	cmp	x12, #3
	b.ls	.Ljc_BB11_123
	ldrb	w8, [x11, #1]
	cmp	w8, #114
	b.ne	.Ljc_BB11_123
	ldrb	w8, [x11, #2]
	cmp	w8, #117
	b.ne	.Ljc_BB11_123
	ldrb	w8, [x11, #3]
	cmp	w8, #101
	b.eq	.Ljc_BB11_89
	b	.Ljc_BB11_123
.Ljc_BB11_63:
	sub	w14, w14, #49
	cmp	w14, #8
	b.hi	.Ljc_BB11_123
	mov	x16, #-3689348814741910324
	mov	w14, wzr
	mov	x15, xzr
	movk	x16, #52429
	mov	w17, #10
.Ljc_BB11_65:
	ldrb	w18, [x10, x13]
	sub	w18, w18, #48
	cmp	w18, #9
	b.hi	.Ljc_BB11_68
	mvn	x1, x18
	madd	x18, x15, x17, x18
	add	x13, x13, #1
	str	x13, [x0, #8]
	umulh	x1, x1, x16
	cmp	x15, x1, lsr #3
	csel	x15, x15, x18, hi
	csinc	w14, w14, wzr, ls
	cmp	x8, x13
	b.ne	.Ljc_BB11_65
	mov	x13, x8
.Ljc_BB11_68:
	sub	x15, x15, #1
	cmp	w14, #0
	lsr	x14, x15, #63
	cset	w15, eq
	cmp	x13, x8
	b.hs	.Ljc_BB11_74
.Ljc_BB11_69:
	ldrb	w16, [x10, x13]
	cmp	w16, #46
	b.ne	.Ljc_BB11_74
	add	x13, x13, #1
	cmp	x13, x8
	str	x13, [x0, #8]
	b.hs	.Ljc_BB11_123
	ldrb	w16, [x10, x13]
	sub	w16, w16, #48
	cmp	w16, #9
	b.hi	.Ljc_BB11_123
.Ljc_BB11_72:
	ldrb	w16, [x10, x13]
	sub	w16, w16, #48
	cmp	w16, #9
	b.hi	.Ljc_BB11_96
	add	x13, x13, #1
	cmp	x8, x13
	str	x13, [x0, #8]
	b.ne	.Ljc_BB11_72
	b	.Ljc_BB11_84
.Ljc_BB11_74:
	mov	w17, #1
	cmp	x13, x8
	b.hs	.Ljc_BB11_97
.Ljc_BB11_75:
	ldrb	w16, [x10, x13]
	and	w16, w16, #0xffffffdf
	cmp	w16, #69
	b.ne	.Ljc_BB11_97
	add	x16, x13, #1
	cmp	x16, x8
	str	x16, [x0, #8]
	b.hs	.Ljc_BB11_80
	ldrb	w17, [x10, x16]
	cmp	w17, #45
	b.eq	.Ljc_BB11_79
	cmp	w17, #43
	b.ne	.Ljc_BB11_80
.Ljc_BB11_79:
	add	x16, x13, #2
	str	x16, [x0, #8]
.Ljc_BB11_80:
	cmp	x16, x8
	b.hs	.Ljc_BB11_123
	ldrb	w13, [x10, x16]
	sub	w13, w13, #48
	cmp	w13, #9
	b.hi	.Ljc_BB11_123
.Ljc_BB11_82:
	ldrb	w13, [x10, x16]
	sub	w13, w13, #48
	cmp	w13, #9
	b.hi	.Ljc_BB11_147
	add	x16, x16, #1
	cmp	x8, x16
	str	x16, [x0, #8]
	b.ne	.Ljc_BB11_82
.Ljc_BB11_84:
	mov	w17, wzr
	cbnz	w15, .Ljc_BB11_98
	b	.Ljc_BB11_99
.Ljc_BB11_85:
	cmp	x12, #3
	b.ls	.Ljc_BB11_123
	ldrb	w8, [x11, #1]
	cmp	w8, #117
	b.ne	.Ljc_BB11_123
	ldrb	w8, [x11, #2]
	cmp	w8, #108
	b.ne	.Ljc_BB11_123
	ldrb	w8, [x11, #3]
	cmp	w8, #108
	b.ne	.Ljc_BB11_123
.Ljc_BB11_89:
	add	x9, x9, #4
	b	.Ljc_BB11_27
.Ljc_BB11_90:
	cmp	x12, #4
	b.ls	.Ljc_BB11_123
	ldrb	w8, [x11, #1]
	cmp	w8, #97
	b.ne	.Ljc_BB11_123
	ldrb	w8, [x11, #2]
	cmp	w8, #108
	b.ne	.Ljc_BB11_123
	ldrb	w8, [x11, #3]
	cmp	w8, #115
	b.ne	.Ljc_BB11_123
	ldrb	w8, [x11, #4]
	cmp	w8, #101
	b.ne	.Ljc_BB11_123
	add	x9, x9, #5
	b	.Ljc_BB11_27
.Ljc_BB11_96:
	mov	w17, wzr
	cmp	x13, x8
	b.lo	.Ljc_BB11_75
.Ljc_BB11_97:
	mov	x8, x13
	cbz	w15, .Ljc_BB11_99
.Ljc_BB11_98:
	and	w12, w12, w14
	bic	w12, w17, w12
	tbnz	w12, #0, .Ljc_BB11_143
.Ljc_BB11_99:
	ldrb	w11, [x11]
	sub	x13, x8, x9
	cmp	w11, #45
	cset	w11, eq
	cmp	x13, x11
	b.ls	.Ljc_BB11_143
	add	x14, x9, x11
	sub	x16, x9, x8
	mov	w2, wzr
	mov	w17, wzr
	mov	x12, xzr
	add	x14, x10, x14
	neg	x15, x11
	add	x16, x16, #1
	mov	x18, x11
	b	.Ljc_BB11_104
.Ljc_BB11_101:
	cmp	w2, #0
	mov	w17, wzr
	cset	w2, ne
	cmp	x16, x15
	b.eq	.Ljc_BB11_120
	sub	x12, x12, x2
	add	x18, x18, #1
.Ljc_BB11_103:
	add	x14, x14, #1
	sub	x15, x15, #1
	mov	w2, w1
.Ljc_BB11_104:
	ldrb	w3, [x14]
	sub	w1, w3, #58
	cmn	w1, #11
	b.hi	.Ljc_BB11_108
	cmp	w3, #46
	b.ne	.Ljc_BB11_112
	cmp	x16, x15
	b.eq	.Ljc_BB11_118
	add	x18, x18, #1
	mov	w1, #1
	b	.Ljc_BB11_103
.Ljc_BB11_108:
	cmp	w2, #0
	cset	w1, ne
	cbnz	w17, .Ljc_BB11_110
	cmp	w3, #48
	b.eq	.Ljc_BB11_101
.Ljc_BB11_110:
	eor	w17, w2, #0x1
	cmp	x16, x15
	add	x12, x12, x17
	b.eq	.Ljc_BB11_119
	add	x18, x18, #1
	mov	w17, #1
	b	.Ljc_BB11_103
.Ljc_BB11_112:
	cbz	w17, .Ljc_BB11_143
	ldrb	w16, [x14, #1]
	mov	w17, #45
	cmp	w16, #43
	ccmp	w16, w17, #4, ne
	mov	w17, #1
	cinc	x18, x17, eq
	sub	x17, x18, x15
	cmp	x17, x13
	b.hs	.Ljc_BB11_127
	add	x14, x14, x18
	mov	w18, #51711
	mov	x15, xzr
	movk	w18, #15258, lsl #16
	mov	w1, #10
	b	.Ljc_BB11_116
.Ljc_BB11_115:
	add	x17, x17, #1
	add	x14, x14, #1
	cmp	x17, x13
	b.hs	.Ljc_BB11_128
.Ljc_BB11_116:
	cmp	x15, x18
	b.gt	.Ljc_BB11_115
	ldrb	w2, [x14]
	madd	x15, x15, x1, x2
	sub	x15, x15, #48
	b	.Ljc_BB11_115
.Ljc_BB11_118:
	cbz	w17, .Ljc_BB11_143
.Ljc_BB11_119:
	mov	x13, xzr
	b	.Ljc_BB11_129
.Ljc_BB11_120:
	mov	w0, w17
	ldp	x20, x19, [sp, #48]
	ldr	x23, [sp, #16]
	ldp	x22, x21, [sp, #32]
	ldp	x29, x30, [sp], #64
	ret
.Ljc_BB11_121:
	mov	x8, x9
.Ljc_BB11_122:
	add	x8, x8, #1
	str	x8, [x0, #8]
.Ljc_BB11_123:
	ldr	x8, [x0, #48]
	cbz	x8, .Ljc_BB11_125
.Ljc_BB11_124:
	mov	w0, #1
	ldp	x20, x19, [sp, #48]
	ldr	x23, [sp, #16]
	ldp	x22, x21, [sp, #32]
	ldp	x29, x30, [sp], #64
	ret
.Ljc_BB11_125:
	mov	w8, #22
.Ljc_BB11_126:
	str	x8, [x0, #48]
	mov	w0, #1
	ldp	x20, x19, [sp, #48]
	ldr	x23, [sp, #16]
	ldp	x22, x21, [sp, #32]
	ldp	x29, x30, [sp], #64
	ret
.Ljc_BB11_127:
	mov	x15, xzr
.Ljc_BB11_128:
	cmp	w16, #45
	cneg	x13, x15, eq
.Ljc_BB11_129:
	add	x12, x13, x12
	cmp	x12, #309
	b.ne	.Ljc_BB11_142
	add	x11, x9, x11
	mov	x12, xzr
	mov	w13, wzr
	sub	x9, x11, x8
	add	x10, x10, x11
	adr	x8, .Ljc_LIMIT
	b	.Ljc_BB11_133
.Ljc_BB11_131:
	cmp	w11, #46
	b.ne	.Ljc_BB11_144
.Ljc_BB11_132:
	adds	x9, x9, #1
	b.hs	.Ljc_BB11_144
.Ljc_BB11_133:
	ldrb	w11, [x10], #1
	sub	w14, w11, #58
	cmn	w14, #11
	b.ls	.Ljc_BB11_131
	cbnz	w13, .Ljc_BB11_137
	cmp	w11, #48
	b.ne	.Ljc_BB11_137
	mov	w13, wzr
	b	.Ljc_BB11_132
.Ljc_BB11_137:
	cmp	x12, #308
	b.hi	.Ljc_BB11_139
	ldrb	w13, [x8, x12]
	b	.Ljc_BB11_140
.Ljc_BB11_139:
	mov	w13, #48
.Ljc_BB11_140:
	cmp	w13, w11
	b.ne	.Ljc_BB11_148
	add	x12, x12, #1
	mov	w13, #1
	b	.Ljc_BB11_132
.Ljc_BB11_142:
	b.gt	.Ljc_BB11_149
.Ljc_BB11_143:
	mov	w0, wzr
	ldp	x20, x19, [sp, #48]
	ldr	x23, [sp, #16]
	ldp	x22, x21, [sp, #32]
	ldp	x29, x30, [sp], #64
	ret
.Ljc_BB11_144:
	cmp	x12, #308
	b.hi	.Ljc_BB11_149
.Ljc_BB11_145:
	ldrb	w9, [x8, x12]
	cmp	w9, #48
	b.ne	.Ljc_BB11_143
	add	x12, x12, #1
	cmp	x12, #309
	b.ne	.Ljc_BB11_145
	b	.Ljc_BB11_149
.Ljc_BB11_147:
	mov	w17, wzr
	mov	x8, x16
	cbnz	w15, .Ljc_BB11_98
	b	.Ljc_BB11_99
.Ljc_BB11_148:
	b.hs	.Ljc_BB11_143
.Ljc_BB11_149:
	ldr	x8, [x0, #48]
	cbnz	x8, .Ljc_BB11_124
	mov	w8, #34
	b	.Ljc_BB11_126
.Ljc_func_end11:
.Ljc_LIMIT:
	.asciz	"179769313486231580793728971405303415079934132710037826936173778980444968292764750946649017977587207096330286416692887910946555547851940402630657488671505820681908902000708383676273854845817711531764475730270069855571366959622842914819860834936475292719074168444365510704342711559699508093042880177904174497792"
.balign 4
