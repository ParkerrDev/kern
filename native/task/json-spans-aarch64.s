// clang version 23.1.5
// Rebuild with python3 native/task/json_spans.py.
op_TJSON_SPANS:
    mov x0,x28
    add x28,x28,#80
    b .Lsp_kn_json_spans
.Lsp_kn_json_spans:
	stp	x29, x30, [sp, #-96]!
	stp	x28, x27, [sp, #16]
	mov	x29, sp
	stp	x26, x25, [sp, #32]
	stp	x24, x23, [sp, #48]
	stp	x22, x21, [sp, #64]
	stp	x20, x19, [sp, #80]
	sub	sp, sp, #1, lsl #12
	sub	sp, sp, #320
	ldp	x21, x9, [x0]
	ldr	x13, [x0, #32]
	ldp	x14, x8, [x0, #16]
	cmp	x21, #1
	orr	x10, x14, x8
	cset	w11, eq
	subs	x8, x8, x14
	orr	x10, x10, x9
	ccmp	x10, #0, #8, ge
	ccmp	x13, #0, #4, pl
	ccmp	x9, x8, #0, ne
	b.gt	.Lsp_BB0_2
	ldp	x22, x8, [x0, #64]
	ldr	x12, [x0, #40]
	ldp	x15, x10, [x0, #48]
	cmp	x22, #0
	ccmp	x8, #0, #4, pl
	orr	x16, x15, x12
	ccmp	x12, x15, #0, ne
	ccmp	x16, #0, #8, le
	ccmp	x10, #0, #4, pl
	b.ne	.Lsp_BB0_4
.Lsp_BB0_2:
	mov	x0, #-22
.Lsp_BB0_3:
	add	sp, sp, #1, lsl #12
	add	sp, sp, #320
	ldp	x20, x19, [sp, #80]
	ldp	x22, x21, [sp, #64]
	ldp	x24, x23, [sp, #48]
	ldp	x26, x25, [sp, #32]
	ldp	x28, x27, [sp, #16]
	ldp	x29, x30, [sp], #96
	ret
.Lsp_BB0_4:
	add	x19, x13, x14
	cmp	x21, #2
	add	x20, x19, x9
	stp	x13, x20, [sp, #16]
	mov	w13, #22
	stp	x8, x13, [sp, #32]
	mov	w13, #126
	cinc	w13, w13, ne
	cmp	x12, #1
	stp	w11, w13, [sp, #48]
	b.lt	.Lsp_BB0_46
	add	x13, sp, #16
	mov	x23, xzr
	mov	w24, wzr
	add	x11, x10, x12
	mov	w12, #1
	add	x13, x13, #296
	mov	w14, #128
	mov	w15, #160
	mov	w16, #191
	mov	w17, #159
	mov	w18, #144
	mov	w1, #143
.Lsp_BB0_6:
	ldrb	w0, [x10]
	cmp	w0, #46
	b.ne	.Lsp_BB0_10
	add	x10, x10, #1
	cmp	x10, x11
	b.eq	.Lsp_BB0_9
	ldrb	w0, [x10]
	cmp	w0, #10
	b.ne	.Lsp_BB0_10
.Lsp_BB0_9:
	lsl	w0, w12, w23
	orr	w24, w0, w24
.Lsp_BB0_10:
	lsr	w0, w24, w23
	tbz	w0, #0, .Lsp_BB0_14
	mov	x2, x10
.Lsp_BB0_12:
	cmp	x2, x11
	b.hs	.Lsp_BB0_42
	add	x10, x2, #1
	cmp	x10, x11
	b.ne	.Lsp_BB0_43
	b	.Lsp_BB0_2
.Lsp_BB0_14:
	cmp	x10, x11
	b.hs	.Lsp_BB0_2
	add	x3, x13, x23, lsl #4
	mov	x4, xzr
.Lsp_BB0_16:
	mov	x2, x10
	b	.Lsp_BB0_19
.Lsp_BB0_17:
	mov	w0, #1
.Lsp_BB0_18:
	add	x2, x2, x0
	cmp	x2, x11
	b.hs	.Lsp_BB0_36
.Lsp_BB0_19:
	ldrb	w5, [x2]
	cmp	w5, #10
	b.eq	.Lsp_BB0_36
	cmp	w5, #46
	b.eq	.Lsp_BB0_36
	tbz	w5, #7, .Lsp_BB0_17
	sub	w0, w5, #194
	cmp	w0, #29
	sub	x0, x11, x2
	b.hi	.Lsp_BB0_25
	cmp	x0, #1
	b.ls	.Lsp_BB0_50
	mov	w5, #1
	mov	w0, #2
	ldrsb	w5, [x2, x5]
	cmn	w5, #64
	b.lt	.Lsp_BB0_18
	b	.Lsp_BB0_50
.Lsp_BB0_25:
	and	w6, w5, #0xf0
	cmp	w6, #224
	b.ne	.Lsp_BB0_30
	cmp	x0, #3
	b.lo	.Lsp_BB0_50
	cmp	w5, #224
	ldrb	w6, [x2, #1]
	csel	w0, w15, w14, eq
	cmp	w5, #237
	csel	w5, w17, w16, eq
	cmp	w0, w6
	mov	x0, #-84
	b.hi	.Lsp_BB0_3
	cmp	w5, w6
	b.lo	.Lsp_BB0_3
	mov	w5, #2
	mov	w0, #3
	ldrsb	w5, [x2, x5]
	cmn	w5, #64
	b.lt	.Lsp_BB0_18
	b	.Lsp_BB0_50
.Lsp_BB0_30:
	cmp	x0, #4
	mov	x0, #-84
	b.lo	.Lsp_BB0_3
	sub	w6, w5, #245
	cmn	w6, #5
	b.lo	.Lsp_BB0_3
	cmp	w5, #240
	ldrb	w6, [x2, #1]
	csel	w0, w18, w14, eq
	cmp	w5, #244
	csel	w5, w1, w16, eq
	cmp	w0, w6
	mov	x0, #-84
	b.hi	.Lsp_BB0_3
	cmp	w5, w6
	b.lo	.Lsp_BB0_3
	ldrsb	w0, [x2, #2]
	cmn	w0, #65
	b.gt	.Lsp_BB0_50
	mov	w5, #3
	mov	w0, #4
	ldrsb	w5, [x2, x5]
	cmn	w5, #64
	b.lt	.Lsp_BB0_18
	b	.Lsp_BB0_50
.Lsp_BB0_36:
	subs	x5, x2, x10
	b.eq	.Lsp_BB0_2
	cmp	x5, #255
	mov	x0, #-22
	b.gt	.Lsp_BB0_3
	cmp	x4, #16
	b.eq	.Lsp_BB0_3
	cmp	x2, x11
	b.eq	.Lsp_BB0_45
	ldrb	w0, [x2]
	add	x6, x3, x4, lsl #8
	cmp	w0, #10
	str	x10, [x6]
	cset	w10, eq
	stp	w5, w10, [x6, #8]
	b.eq	.Lsp_BB0_12
	add	x10, x2, #1
	add	x4, x4, #1
	cmp	x10, x11
	b.lo	.Lsp_BB0_16
	b	.Lsp_BB0_2
.Lsp_BB0_42:
	mov	x10, x2
.Lsp_BB0_43:
	cmp	x10, x11
	add	x23, x23, #1
	b.hs	.Lsp_BB0_47
	cmp	x23, #16
	b.ne	.Lsp_BB0_6
	b	.Lsp_BB0_2
.Lsp_BB0_45:
	add	x0, x13, x4, lsl #8
	add	x0, x0, x23, lsl #4
	str	x10, [x0]
	stp	w5, w12, [x0, #8]
	b	.Lsp_BB0_12
.Lsp_BB0_46:
	mov	w23, wzr
	mov	w24, wzr
.Lsp_BB0_47:
	subs	x14, x21, #1
	b.ne	.Lsp_BB0_51
	cbnz	x9, .Lsp_BB0_51
	mov	x0, xzr
	b	.Lsp_BB0_3
.Lsp_BB0_50:
	mov	x0, #-84
	b	.Lsp_BB0_3
.Lsp_BB0_51:
	cmp	x21, #2
	b.ne	.Lsp_BB0_74
	cmp	x9, #1
	b.lt	.Lsp_BB0_57
	mov	x10, #9728
	movk	x10, #1, lsl #32
.Lsp_BB0_54:
	ldrb	w11, [x19]
	cmp	w11, #32
	b.hi	.Lsp_BB0_57
	lsr	x11, x10, x11
	tbz	w11, #0, .Lsp_BB0_57
	subs	x9, x9, #1
	add	x19, x19, #1
	b.ne	.Lsp_BB0_54
	b	.Lsp_BB0_2
.Lsp_BB0_57:
	cmp	x19, x20
	b.eq	.Lsp_BB0_2
	ldrb	w9, [x19], #1
	cmp	w9, #91
	b.ne	.Lsp_BB0_2
	cmp	x19, x20
	b.hs	.Lsp_BB0_65
	mov	x9, #9728
	movk	x9, #1, lsl #32
.Lsp_BB0_61:
	ldrb	w10, [x19]
	cmp	w10, #32
	b.hi	.Lsp_BB0_65
	lsr	x10, x9, x10
	tbz	w10, #0, .Lsp_BB0_65
	add	x19, x19, #1
	cmp	x19, x20
	b.ne	.Lsp_BB0_61
	mov	x19, x20
.Lsp_BB0_65:
	cmp	x19, x20
	b.hs	.Lsp_BB0_74
	ldrb	w9, [x19]
	cmp	w9, #93
	b.ne	.Lsp_BB0_74
	add	x8, x19, #1
	cmp	x8, x20
	b.hs	.Lsp_BB0_73
	mov	x9, #9728
	movk	x9, #1, lsl #32
.Lsp_BB0_69:
	ldrb	w10, [x8]
	cmp	w10, #32
	b.hi	.Lsp_BB0_73
	lsr	x10, x9, x10
	tbz	w10, #0, .Lsp_BB0_73
	add	x8, x8, #1
	cmp	x8, x20
	b.ne	.Lsp_BB0_69
	mov	x8, x20
.Lsp_BB0_73:
	cmp	x8, x20
	mov	x8, #-22
	csel	x0, xzr, x8, eq
	b	.Lsp_BB0_3
.Lsp_BB0_74:
	lsl	w27, w23, #1
	cmp	x22, x27
	b.ge	.Lsp_BB0_76
	mov	x0, #-28
	b	.Lsp_BB0_3
.Lsp_BB0_76:
	mov	w9, #-1
	mov	x28, #8704
	mov	x26, #9728
	lsl	w9, w9, w23
	mov	x16, #-72340172838076674
	mov	x17, #-2314885530818453537
	mov	x18, #2025524839466146844
	mov	x25, xzr
	movk	x28, #1, lsl #32
	movk	x26, #1, lsl #32
	movk	x16, #65279
	orr	w9, w9, w24
	movk	x17, #57312
	orr	x18, x18, #0x4444444444444444
	str	w9, [sp, #4]
	str	x14, [sp, #8]
	b	.Lsp_BB0_78
.Lsp_BB0_77:
	ldr	x8, [sp, #32]
	sub	x22, x22, x27
	mov	x19, x0
	cmp	x22, x27
	mov	x0, #-28
	add	x8, x8, x27, lsl #3
	str	x8, [sp, #32]
	b.lt	.Lsp_BB0_3
.Lsp_BB0_78:
	mov	x9, x27
	cbz	w23, .Lsp_BB0_80
.Lsp_BB0_79:
	subs	x9, x9, #1
	str	xzr, [x8], #8
	b.ne	.Lsp_BB0_79
.Lsp_BB0_80:
	cmp	x19, x20
	b.hs	.Lsp_BB0_89
	cmp	x21, #1
	b.ne	.Lsp_BB0_85
.Lsp_BB0_82:
	ldrb	w8, [x19]
	cmp	w8, #32
	b.hi	.Lsp_BB0_89
	lsr	x8, x28, x8
	tbz	w8, #0, .Lsp_BB0_89
	add	x19, x19, #1
	cmp	x19, x20
	b.ne	.Lsp_BB0_82
	b	.Lsp_BB0_88
.Lsp_BB0_85:
	ldrb	w8, [x19]
	cmp	w8, #32
	b.hi	.Lsp_BB0_89
	lsr	x8, x26, x8
	tbz	w8, #0, .Lsp_BB0_89
	add	x19, x19, #1
	cmp	x19, x20
	b.ne	.Lsp_BB0_85
.Lsp_BB0_88:
	mov	x19, x20
.Lsp_BB0_89:
	cmp	x19, x20
	b.eq	.Lsp_BB0_2
	ldrb	w8, [x19]
	cmp	w8, #34
	b.eq	.Lsp_BB0_94
	cmp	w8, #123
	b.eq	.Lsp_BB0_93
	cmp	w8, #91
	b.ne	.Lsp_BB0_103
.Lsp_BB0_93:
	ldr	w8, [sp, #4]
	add	x0, sp, #16
	mov	x1, x19
	mov	w2, wzr
	mvn	w3, w8
	bl	.Lsp_container
	b	.Lsp_BB0_118
.Lsp_BB0_94:
	add	x8, x19, #1
	sub	x9, x20, x8
	cmp	x9, #8
	b.lt	.Lsp_BB0_97
.Lsp_BB0_95:
	ldr	x10, [x8]
	eor	x11, x10, #0x2222222222222222
	eor	x12, x10, x18
	add	x13, x10, x17
	add	x11, x11, x16
	add	x12, x12, x16
	orr	x11, x13, x11
	orr	x10, x12, x10
	orr	x10, x11, x10
	ands	x10, x10, #0x8080808080808080
	b.ne	.Lsp_BB0_113
	sub	x9, x9, #8
	add	x8, x8, #8
	cmp	x9, #7
	b.gt	.Lsp_BB0_95
.Lsp_BB0_97:
	cmp	x8, x20
	b.hs	.Lsp_BB0_114
.Lsp_BB0_98:
	ldrb	w9, [x8]
	sub	w10, w9, #127
	and	w10, w10, #0xff
	cmp	w10, #161
	b.lo	.Lsp_BB0_114
	cmp	w9, #34
	b.eq	.Lsp_BB0_114
	cmp	w9, #92
	b.eq	.Lsp_BB0_114
	add	x8, x8, #1
	cmp	x8, x20
	b.ne	.Lsp_BB0_98
	mov	x8, x20
	b	.Lsp_BB0_114
.Lsp_BB0_103:
	sub	w9, w8, #49
	cmp	w9, #8
	b.hi	.Lsp_BB0_111
	add	x0, x19, #1
	cmp	x0, x20
	b.hs	.Lsp_BB0_107
.Lsp_BB0_105:
	ldrb	w9, [x0]
	sub	w9, w9, #58
	cmn	w9, #11
	b.ls	.Lsp_BB0_107
	add	x0, x0, #1
	cmp	x0, x20
	b.lo	.Lsp_BB0_105
.Lsp_BB0_107:
	sub	x9, x0, x19
	cmp	x9, #19
	b.gt	.Lsp_BB0_111
	cmp	x0, x20
	b.eq	.Lsp_BB0_119
	ldrb	w9, [x0]
	sub	w9, w9, #46
	cmp	w9, #55
	b.hi	.Lsp_BB0_119
	mov	x10, #36028797027352576
	movk	x10, #1
	lsr	x9, x10, x9
	tbz	w9, #0, .Lsp_BB0_119
.Lsp_BB0_111:
	cmp	w8, #10
	b.eq	.Lsp_BB0_139
	add	x0, sp, #16
	mov	x1, x19
	bl	.Lsp_other
	b	.Lsp_BB0_118
.Lsp_BB0_113:
	rbit	x9, x10
	clz	x9, x9
	add	x8, x8, x9, lsr #3
.Lsp_BB0_114:
	cmp	x8, x20
	b.hs	.Lsp_BB0_117
	ldrb	w9, [x8]
	cmp	w9, #34
	b.ne	.Lsp_BB0_117
	add	x0, x8, #1
	b	.Lsp_BB0_119
.Lsp_BB0_117:
	add	x0, sp, #16
	mov	x1, x19
	mov	x2, xzr
	bl	.Lsp_slow_string
.Lsp_BB0_118:
	ldr	x14, [sp, #8]
	mov	x16, #-72340172838076674
	mov	x17, #-2314885530818453537
	mov	x18, #2025524839466146844
	movk	x16, #65279
	movk	x17, #57312
	orr	x18, x18, #0x4444444444444444
	cbz	x0, .Lsp_BB0_139
.Lsp_BB0_119:
	cbz	w24, .Lsp_BB0_122
	ldr	x9, [sp, #16]
	ldr	x8, [sp, #32]
	sub	x10, x0, x19
	mov	w11, w24
	sub	x9, x19, x9
.Lsp_BB0_121:
	rbit	w12, w11
	sub	w13, w11, #1
	ands	w11, w13, w11
	clz	w12, w12
	lsl	w12, w12, #1
	add	x12, x8, w12, uxtw #3
	stp	x9, x10, [x12]
	b.ne	.Lsp_BB0_121
.Lsp_BB0_122:
	cmp	x0, x20
	b.hs	.Lsp_BB0_131
	cmp	x21, #1
	b.ne	.Lsp_BB0_127
.Lsp_BB0_124:
	ldrb	w8, [x0]
	cmp	w8, #32
	b.hi	.Lsp_BB0_131
	lsr	x8, x28, x8
	tbz	w8, #0, .Lsp_BB0_131
	add	x0, x0, #1
	cmp	x0, x20
	b.ne	.Lsp_BB0_124
	b	.Lsp_BB0_130
.Lsp_BB0_127:
	ldrb	w8, [x0]
	cmp	w8, #32
	b.hi	.Lsp_BB0_131
	lsr	x8, x26, x8
	tbz	w8, #0, .Lsp_BB0_131
	add	x0, x0, #1
	cmp	x0, x20
	b.ne	.Lsp_BB0_127
.Lsp_BB0_130:
	mov	x0, x20
.Lsp_BB0_131:
	cmp	x14, #2
	b.hs	.Lsp_BB0_140
	cmp	x21, #2
	add	x25, x25, #1
	b.ne	.Lsp_BB0_135
	cmp	x0, x20
	b.eq	.Lsp_BB0_2
	ldrb	w8, [x0], #1
	cmp	w8, #44
	b.eq	.Lsp_BB0_77
	b	.Lsp_BB0_141
.Lsp_BB0_135:
	cmp	x0, x20
	b.eq	.Lsp_BB0_138
	ldrb	w8, [x0], #1
	cmp	w8, #10
	b.ne	.Lsp_BB0_2
	cmp	x0, x20
	b.ne	.Lsp_BB0_77
.Lsp_BB0_138:
	mov	x0, x25
	b	.Lsp_BB0_3
.Lsp_BB0_139:
	ldr	x8, [sp, #40]
	neg	x0, x8
	b	.Lsp_BB0_3
.Lsp_BB0_140:
	mov	w8, w23
	cmp	x0, x20
	mov	x9, #-22
	csel	x0, x8, x9, eq
	b	.Lsp_BB0_3
.Lsp_BB0_141:
	cmp	w8, #93
	b.ne	.Lsp_BB0_2
	cmp	x0, x20
	b.hs	.Lsp_BB0_148
	mov	x8, #9728
	movk	x8, #1, lsl #32
.Lsp_BB0_144:
	ldrb	w9, [x0]
	cmp	w9, #32
	b.hi	.Lsp_BB0_148
	lsr	x9, x8, x9
	tbz	w9, #0, .Lsp_BB0_148
	add	x0, x0, #1
	cmp	x0, x20
	b.ne	.Lsp_BB0_144
	mov	x0, x20
.Lsp_BB0_148:
	cmp	x0, x20
	mov	x8, #-22
	csel	x0, x25, x8, eq
	b	.Lsp_BB0_3
.Lsp_func_end0:
.Lsp_container:
	ldr	w8, [x0, #36]
	cmp	w2, w8
	b.ne	.Lsp_BB1_2
	mov	x0, xzr
	ret
.Lsp_BB1_2:
	sub	sp, sp, #128
	stp	x24, x23, [sp, #80]
	mov	x23, x1
	mov	w9, #125
	ldrb	w8, [x23], #1
	stp	x29, x30, [sp, #32]
	stp	x26, x25, [sp, #64]
	add	x29, sp, #32
	ldr	x25, [x0, #8]
	stur	w8, [x29, #-12]
	cmp	w8, #123
	mov	w8, #93
	stp	x20, x19, [sp, #112]
	mov	x20, x0
	csel	w8, w9, w8, eq
	cmp	x23, x25
	stp	x28, x27, [sp, #48]
	stp	x22, x21, [sp, #96]
	str	w8, [sp, #16]
	b.hs	.Lsp_BB1_13
	ldr	w8, [x20, #32]
	cbz	w8, .Lsp_BB1_8
	mov	x8, #8704
	movk	x8, #1, lsl #32
.Lsp_BB1_5:
	ldrb	w9, [x23]
	cmp	w9, #32
	b.hi	.Lsp_BB1_13
	lsr	x9, x8, x9
	tbz	w9, #0, .Lsp_BB1_13
	add	x23, x23, #1
	cmp	x23, x25
	b.ne	.Lsp_BB1_5
	b	.Lsp_BB1_12
.Lsp_BB1_8:
	mov	x8, #9728
	movk	x8, #1, lsl #32
.Lsp_BB1_9:
	ldrb	w9, [x23]
	cmp	w9, #32
	b.hi	.Lsp_BB1_13
	lsr	x9, x8, x9
	tbz	w9, #0, .Lsp_BB1_13
	add	x23, x23, #1
	cmp	x23, x25
	b.ne	.Lsp_BB1_9
.Lsp_BB1_12:
	mov	x23, x25
.Lsp_BB1_13:
	cmp	x23, x25
	b.hs	.Lsp_BB1_16
	ldrb	w8, [x23]
	ldr	w9, [sp, #16]
	cmp	w8, w9
	b.ne	.Lsp_BB1_16
	add	x0, x23, #1
	b	.Lsp_BB1_120
.Lsp_BB1_16:
	mov	w8, w2
	mov	x27, #-72340172838076674
	mov	x28, #-2314885530818453537
	add	x8, x20, x8, lsl #8
	mov	x22, #2025524839466146844
	cmp	w3, #0
	sub	x9, x29, #8
	mov	x26, #9728
	mov	x24, #8704
	movk	x27, #65279
	movk	x28, #57312
	orr	x22, x22, #0x4444444444444444
	movk	x26, #1, lsl #32
	csel	x9, xzr, x9, eq
	add	x19, x8, #296
	movk	x24, #1, lsl #32
	stp	w2, w3, [sp, #8]
	str	x9, [sp]
.Lsp_BB1_17:
	ldur	w8, [x29, #-12]
	cmp	w8, #123
	b.ne	.Lsp_BB1_30
	cmp	x23, x25
	b.eq	.Lsp_BB1_119
	ldrb	w8, [x23]
	cmp	w8, #34
	b.ne	.Lsp_BB1_119
	add	x8, x23, #1
	add	x9, x23, #1
	sub	x10, x25, x8
	cmp	x10, #8
	b.lt	.Lsp_BB1_23
.Lsp_BB1_21:
	ldr	x11, [x9]
	eor	x12, x11, #0x2222222222222222
	eor	x13, x11, x22
	add	x14, x11, x28
	add	x12, x12, x27
	add	x13, x13, x27
	orr	x12, x14, x12
	orr	x11, x13, x11
	orr	x11, x12, x11
	ands	x11, x11, #0x8080808080808080
	b.ne	.Lsp_BB1_31
	sub	x10, x10, #8
	add	x9, x9, #8
	cmp	x10, #7
	b.gt	.Lsp_BB1_21
.Lsp_BB1_23:
	cmp	x9, x25
	b.hs	.Lsp_BB1_29
.Lsp_BB1_24:
	ldrb	w10, [x9]
	sub	w11, w10, #127
	and	w11, w11, #0xff
	cmp	w11, #161
	b.lo	.Lsp_BB1_29
	cmp	w10, #34
	b.eq	.Lsp_BB1_29
	cmp	w10, #92
	b.eq	.Lsp_BB1_29
	add	x9, x9, #1
	cmp	x9, x25
	b.ne	.Lsp_BB1_24
	mov	x9, x25
.Lsp_BB1_29:
	sub	x10, x9, x8
	cmp	x9, x25
	stur	x10, [x29, #-8]
	b.lo	.Lsp_BB1_32
	b	.Lsp_BB1_34
.Lsp_BB1_30:
	mov	w21, wzr
	mov	w3, wzr
	b	.Lsp_BB1_65
.Lsp_BB1_31:
	rbit	x10, x11
	clz	x10, x10
	add	x9, x9, x10, lsr #3
	sub	x10, x9, x8
	cmp	x9, x25
	stur	x10, [x29, #-8]
	b.hs	.Lsp_BB1_34
.Lsp_BB1_32:
	ldrb	w10, [x9]
	cmp	w10, #34
	b.ne	.Lsp_BB1_34
	add	x0, x9, #1
	mov	w18, #1
	b	.Lsp_BB1_35
.Lsp_BB1_34:
	ldr	x2, [sp]
	mov	x0, x20
	mov	x1, x23
	bl	.Lsp_slow_string
	add	x8, x20, #40
	mov	w18, #1
	cbz	x0, .Lsp_BB1_119
.Lsp_BB1_35:
	ldr	w10, [sp, #12]
	cbz	w10, .Lsp_BB1_44
	ldur	x9, [x29, #-8]
	mov	w3, wzr
	mov	w21, wzr
	b	.Lsp_BB1_39
.Lsp_BB1_37:
	lsl	w13, w11, #1
	ldr	x14, [x20, #16]
	lsl	w11, w18, w11
	ubfiz	x13, x13, #3, #32
	add	x14, x14, x13
	str	xzr, [x14, #8]
	ldr	x14, [x20, #16]
	str	xzr, [x14, x13]
	orr	w13, w11, w3
	orr	w11, w11, w21
	ldr	w12, [x12, #12]
	cmp	w12, #0
	csel	w21, w21, w11, eq
	csel	w3, w13, w3, eq
.Lsp_BB1_38:
	sub	w11, w10, #1
	ands	w10, w11, w10
	b.eq	.Lsp_BB1_45
.Lsp_BB1_39:
	rbit	w11, w10
	clz	w11, w11
	add	x12, x19, w11, uxtw #4
	ldr	w13, [x12, #8]
	cmp	x9, x13
	b.ne	.Lsp_BB1_38
	cbz	w13, .Lsp_BB1_37
	ldr	x13, [x12]
	mov	x14, x8
	mov	x15, x9
.Lsp_BB1_42:
	ldrb	w16, [x13], #1
	ldrb	w17, [x14], #1
	cmp	w16, w17
	b.ne	.Lsp_BB1_38
	subs	x15, x15, #1
	b.ne	.Lsp_BB1_42
	b	.Lsp_BB1_37
.Lsp_BB1_44:
	mov	w21, wzr
	mov	w3, wzr
.Lsp_BB1_45:
	ldr	w8, [x20, #32]
	cmp	x0, x25
	b.hs	.Lsp_BB1_54
	cbz	w8, .Lsp_BB1_50
.Lsp_BB1_47:
	ldrb	w9, [x0]
	cmp	w9, #32
	b.hi	.Lsp_BB1_54
	lsr	x9, x24, x9
	tbz	w9, #0, .Lsp_BB1_54
	add	x0, x0, #1
	cmp	x0, x25
	b.ne	.Lsp_BB1_47
	b	.Lsp_BB1_53
.Lsp_BB1_50:
	ldrb	w9, [x0]
	cmp	w9, #32
	b.hi	.Lsp_BB1_54
	lsr	x9, x26, x9
	tbz	w9, #0, .Lsp_BB1_54
	add	x0, x0, #1
	cmp	x0, x25
	b.ne	.Lsp_BB1_50
.Lsp_BB1_53:
	mov	x0, x25
.Lsp_BB1_54:
	cmp	x0, x25
	b.eq	.Lsp_BB1_119
	ldrb	w9, [x0]
	cmp	w9, #58
	b.ne	.Lsp_BB1_119
	add	x23, x0, #1
	cmp	x23, x25
	b.hs	.Lsp_BB1_65
	cbz	w8, .Lsp_BB1_61
.Lsp_BB1_58:
	ldrb	w8, [x23]
	cmp	w8, #32
	b.hi	.Lsp_BB1_65
	lsr	x8, x24, x8
	tbz	w8, #0, .Lsp_BB1_65
	add	x23, x23, #1
	cmp	x23, x25
	b.ne	.Lsp_BB1_58
	b	.Lsp_BB1_64
.Lsp_BB1_61:
	ldrb	w8, [x23]
	cmp	w8, #32
	b.hi	.Lsp_BB1_65
	lsr	x8, x26, x8
	tbz	w8, #0, .Lsp_BB1_65
	add	x23, x23, #1
	cmp	x23, x25
	b.ne	.Lsp_BB1_61
.Lsp_BB1_64:
	mov	x23, x25
.Lsp_BB1_65:
	cmp	x23, x25
	b.eq	.Lsp_BB1_119
	ldrb	w8, [x23]
	cmp	w8, #34
	b.eq	.Lsp_BB1_70
	cmp	w8, #123
	b.eq	.Lsp_BB1_69
	cmp	w8, #91
	b.ne	.Lsp_BB1_80
.Lsp_BB1_69:
	ldr	w8, [sp, #8]
	mov	x0, x20
	mov	x1, x23
	add	w2, w8, #1
	bl	.Lsp_container
	cbnz	x0, .Lsp_BB1_90
	b	.Lsp_BB1_120
.Lsp_BB1_70:
	add	x8, x23, #1
	sub	x9, x25, x8
	cmp	x9, #8
	b.lt	.Lsp_BB1_73
.Lsp_BB1_71:
	ldr	x10, [x8]
	eor	x11, x10, #0x2222222222222222
	eor	x12, x10, x22
	add	x13, x10, x28
	add	x11, x11, x27
	add	x12, x12, x27
	orr	x11, x13, x11
	orr	x10, x12, x10
	orr	x10, x11, x10
	ands	x10, x10, #0x8080808080808080
	b.ne	.Lsp_BB1_115
	sub	x9, x9, #8
	add	x8, x8, #8
	cmp	x9, #7
	b.gt	.Lsp_BB1_71
.Lsp_BB1_73:
	cmp	x8, x25
	b.hs	.Lsp_BB1_79
.Lsp_BB1_74:
	ldrb	w9, [x8]
	sub	w10, w9, #127
	and	w10, w10, #0xff
	cmp	w10, #161
	b.lo	.Lsp_BB1_79
	cmp	w9, #34
	b.eq	.Lsp_BB1_79
	cmp	w9, #92
	b.eq	.Lsp_BB1_79
	add	x8, x8, #1
	cmp	x8, x25
	b.ne	.Lsp_BB1_74
	mov	x8, x25
.Lsp_BB1_79:
	cmp	x8, x25
	b.lo	.Lsp_BB1_116
	b	.Lsp_BB1_118
.Lsp_BB1_80:
	sub	w9, w8, #49
	cmp	w9, #8
	b.hi	.Lsp_BB1_88
	add	x0, x23, #1
	cmp	x0, x25
	b.hs	.Lsp_BB1_84
.Lsp_BB1_82:
	ldrb	w9, [x0]
	sub	w9, w9, #58
	cmn	w9, #11
	b.ls	.Lsp_BB1_84
	add	x0, x0, #1
	cmp	x0, x25
	b.lo	.Lsp_BB1_82
.Lsp_BB1_84:
	sub	x9, x0, x23
	cmp	x9, #19
	b.gt	.Lsp_BB1_88
	cmp	x0, x25
	b.eq	.Lsp_BB1_90
	ldrb	w9, [x0]
	sub	w9, w9, #46
	cmp	w9, #55
	b.hi	.Lsp_BB1_90
	mov	x10, #36028797027352576
	movk	x10, #1
	lsr	x9, x10, x9
	tbz	w9, #0, .Lsp_BB1_90
.Lsp_BB1_88:
	cmp	w8, #10
	b.eq	.Lsp_BB1_119
	mov	x0, x20
	mov	x1, x23
	bl	.Lsp_other
	cbz	x0, .Lsp_BB1_120
.Lsp_BB1_90:
	cbz	w21, .Lsp_BB1_93
.Lsp_BB1_91:
	sub	x8, x0, x23
.Lsp_BB1_92:
	rbit	w9, w21
	ldr	x10, [x20]
	ldr	x11, [x20, #16]
	clz	w9, w9
	sub	x10, x23, x10
	lsl	w9, w9, #1
	ubfiz	x9, x9, #3, #32
	str	x10, [x11, x9]
	sub	w11, w21, #1
	ldr	x10, [x20, #16]
	ands	w21, w11, w21
	add	x9, x10, x9
	str	x8, [x9, #8]
	b.ne	.Lsp_BB1_92
.Lsp_BB1_93:
	ldr	w8, [x20, #32]
	cmp	x0, x25
	b.hs	.Lsp_BB1_102
	cbz	w8, .Lsp_BB1_98
.Lsp_BB1_95:
	ldrb	w9, [x0]
	cmp	w9, #32
	b.hi	.Lsp_BB1_102
	lsr	x9, x24, x9
	tbz	w9, #0, .Lsp_BB1_102
	add	x0, x0, #1
	cmp	x0, x25
	b.ne	.Lsp_BB1_95
	b	.Lsp_BB1_101
.Lsp_BB1_98:
	ldrb	w9, [x0]
	cmp	w9, #32
	b.hi	.Lsp_BB1_102
	lsr	x9, x26, x9
	tbz	w9, #0, .Lsp_BB1_102
	add	x0, x0, #1
	cmp	x0, x25
	b.ne	.Lsp_BB1_98
.Lsp_BB1_101:
	mov	x0, x25
.Lsp_BB1_102:
	cmp	x0, x25
	b.eq	.Lsp_BB1_119
	ldrb	w9, [x0]
	ldr	w10, [sp, #16]
	cmp	w9, w10
	b.eq	.Lsp_BB1_121
	cmp	w9, #44
	b.ne	.Lsp_BB1_119
	add	x23, x0, #1
	cmp	x23, x25
	b.hs	.Lsp_BB1_17
	cbz	w8, .Lsp_BB1_111
.Lsp_BB1_107:
	ldrb	w8, [x23]
	cmp	w8, #32
	b.hi	.Lsp_BB1_17
	lsr	x8, x24, x8
	tbz	w8, #0, .Lsp_BB1_17
	add	x23, x23, #1
	cmp	x23, x25
	b.ne	.Lsp_BB1_107
	mov	x23, x25
	b	.Lsp_BB1_17
.Lsp_BB1_111:
	ldrb	w8, [x23]
	cmp	w8, #32
	b.hi	.Lsp_BB1_17
	lsr	x8, x26, x8
	tbz	w8, #0, .Lsp_BB1_17
	add	x23, x23, #1
	cmp	x23, x25
	b.ne	.Lsp_BB1_111
	mov	x23, x25
	b	.Lsp_BB1_17
.Lsp_BB1_115:
	rbit	x9, x10
	clz	x9, x9
	add	x8, x8, x9, lsr #3
	cmp	x8, x25
	b.hs	.Lsp_BB1_118
.Lsp_BB1_116:
	ldrb	w9, [x8]
	cmp	w9, #34
	b.ne	.Lsp_BB1_118
	add	x0, x8, #1
	cbnz	w21, .Lsp_BB1_91
	b	.Lsp_BB1_93
.Lsp_BB1_118:
	mov	x0, x20
	mov	x1, x23
	mov	x2, xzr
	bl	.Lsp_slow_string
	cbnz	x0, .Lsp_BB1_90
	b	.Lsp_BB1_120
.Lsp_BB1_119:
	mov	x0, xzr
.Lsp_BB1_120:
	ldp	x20, x19, [sp, #112]
	ldp	x22, x21, [sp, #96]
	ldp	x24, x23, [sp, #80]
	ldp	x26, x25, [sp, #64]
	ldp	x28, x27, [sp, #48]
	ldp	x29, x30, [sp, #32]
	add	sp, sp, #128
	ret
.Lsp_BB1_121:
	add	x0, x0, #1
	b	.Lsp_BB1_120
.Lsp_func_end1:
.Lsp_slow_string:
	sub	sp, sp, #368
	ldr	x8, [x0, #8]
	cmp	x2, #0
	stp	x28, x21, [sp, #336]
	stp	x20, x19, [sp, #352]
	mov	x20, x2
	mov	x19, x1
	sub	x8, x8, x1
	mov	x21, x0
	stp	x1, xzr, [sp, #8]
	stp	x8, xzr, [sp, #24]
	add	x8, x0, #40
	add	x0, sp, #8
	csel	x1, xzr, x8, eq
	mov	x3, sp
	mov	w2, #256
	mov	w4, #1
	stp	x29, x30, [sp, #320]
	add	x29, sp, #320
	stp	xzr, xzr, [sp, #40]
	str	xzr, [sp, #56]
	bl	.Lsp_string
	cbz	w0, .Lsp_BB2_2
	ldr	x8, [sp, #56]
	mov	x0, xzr
	str	x8, [x21, #24]
	ldp	x20, x19, [sp, #352]
	ldp	x28, x21, [sp, #336]
	ldp	x29, x30, [sp, #320]
	add	sp, sp, #368
	ret
.Lsp_BB2_2:
	cbz	x20, .Lsp_BB2_4
	ldr	x8, [sp]
	str	x8, [x20]
.Lsp_BB2_4:
	ldr	x8, [sp, #16]
	add	x0, x19, x8
	ldp	x20, x19, [sp, #352]
	ldp	x28, x21, [sp, #336]
	ldp	x29, x30, [sp, #320]
	add	sp, sp, #368
	ret
.Lsp_func_end2:
.Lsp_string:
	sub	sp, sp, #112
	ldp	x8, x11, [x0, #8]
	stp	x29, x30, [sp, #16]
	stp	x28, x27, [sp, #32]
	add	x29, sp, #16
	stp	x26, x25, [sp, #48]
	add	x8, x8, #1
	stp	x24, x23, [sp, #64]
	cmp	x8, x11
	stp	x22, x21, [sp, #80]
	stp	x20, x19, [sp, #96]
	str	x8, [x0, #8]
	b.hs	.Lsp_BB3_68
	mov	x22, #8193
	mov	x19, xzr
	mov	x20, xzr
	mov	w14, #8
	movk	x22, #1024, lsl #48
	mov	w15, #12
	mov	w16, #10
	mov	w17, #13
	mov	w18, #9
	mov	w5, #128
	mov	w6, #160
	mov	w21, #191
	mov	w7, #159
	mov	w23, #144
	mov	w24, #143
	b	.Lsp_BB3_3
.Lsp_BB3_2:
	cmp	x20, #0
	csel	x8, x11, xzr, eq
	add	x19, x19, x8
	ldp	x8, x11, [x0, #8]
	cmp	x8, x11
	b.hs	.Lsp_BB3_68
.Lsp_BB3_3:
	ldr	x9, [x0]
	add	x9, x9, x8
	ldrb	w12, [x9]
	cmp	w12, #34
	b.eq	.Lsp_BB3_73
	cmp	w12, #31
	b.ls	.Lsp_BB3_68
	cmp	w12, #92
	b.ne	.Lsp_BB3_17
	sub	x10, x11, x8
	cmp	x10, #1
	b.ls	.Lsp_BB3_68
	ldrb	w9, [x9, #1]
	add	x8, x8, #2
	str	x8, [x0, #8]
	cmp	w9, #101
	b.le	.Lsp_BB3_19
	cmp	w9, #113
	b.le	.Lsp_BB3_25
	cmp	w9, #114
	b.eq	.Lsp_BB3_36
	cmp	w9, #116
	b.eq	.Lsp_BB3_35
	cmp	w9, #117
	b.ne	.Lsp_BB3_68
	mov	x24, x1
	add	x1, sp, #8
	mov	x25, x2
	mov	w26, w4
	mov	x28, x3
	mov	x27, x0
	bl	.Lsp_hex4
	cbnz	w0, .Lsp_BB3_71
	ldr	w23, [sp, #8]
	mov	w9, #55296
	and	w8, w23, #0xfffffc00
	cmp	w8, w9
	b.eq	.Lsp_BB3_56
	mov	w9, #56320
	mov	x0, x27
	cmp	w8, w9
	b.eq	.Lsp_BB3_78
	mov	x3, x28
	mov	w4, w26
	mov	x2, x25
	mov	x1, x24
	cmp	w23, #127
	b.hi	.Lsp_BB3_63
	sturb	w23, [x29, #-4]
	mov	w11, #1
	mov	w14, #8
	mov	w15, #12
	mov	w16, #10
	mov	w17, #13
	mov	w18, #9
	mov	w5, #128
	mov	w6, #160
	mov	w7, #159
	mov	w23, #144
	mov	w24, #143
	b	.Lsp_BB3_39
.Lsp_BB3_17:
	tbnz	w12, #7, .Lsp_BB3_22
	add	x8, x8, #1
	sturb	w12, [x29, #-4]
	str	x8, [x0, #8]
	b	.Lsp_BB3_38
.Lsp_BB3_19:
	sub	w8, w9, #34
	cmp	w8, #58
	b.hi	.Lsp_BB3_33
	lsr	x8, x22, x8
	tbz	w8, #0, .Lsp_BB3_33
	sturb	w9, [x29, #-4]
	b	.Lsp_BB3_38
.Lsp_BB3_22:
	sub	w10, w12, #194
	sub	x11, x11, x8
	cmp	w10, #29
	b.hi	.Lsp_BB3_28
	cmp	x11, #1
	b.ls	.Lsp_BB3_74
	mov	w12, wzr
	mov	w13, #1
	mov	w11, #2
	b	.Lsp_BB3_51
.Lsp_BB3_25:
	cmp	w9, #102
	b.eq	.Lsp_BB3_37
	cmp	w9, #110
	b.ne	.Lsp_BB3_68
	sturb	w16, [x29, #-4]
	b	.Lsp_BB3_38
.Lsp_BB3_28:
	and	w13, w12, #0xf0
	cmp	w13, #224
	b.ne	.Lsp_BB3_45
	cmp	x11, #3
	b.lo	.Lsp_BB3_74
	cmp	w12, #224
	ldrb	w11, [x9, #1]
	csel	w13, w6, w5, eq
	cmp	w12, #237
	csel	w12, w7, w21, eq
	cmp	w13, w11
	b.hi	.Lsp_BB3_74
	cmp	w12, w11
	b.lo	.Lsp_BB3_74
	mov	w12, #1
	mov	w13, #2
	mov	w11, #3
	b	.Lsp_BB3_51
.Lsp_BB3_33:
	cmp	w9, #98
	b.ne	.Lsp_BB3_68
	sturb	w14, [x29, #-4]
	b	.Lsp_BB3_38
.Lsp_BB3_35:
	sturb	w18, [x29, #-4]
	b	.Lsp_BB3_38
.Lsp_BB3_36:
	sturb	w17, [x29, #-4]
	b	.Lsp_BB3_38
.Lsp_BB3_37:
	sturb	w15, [x29, #-4]
.Lsp_BB3_38:
	mov	w11, #1
.Lsp_BB3_39:
	cbz	x1, .Lsp_BB3_2
	sub	x8, x2, x19
	cmp	x8, x11
	b.hs	.Lsp_BB3_43
	cbz	w4, .Lsp_BB3_76
	mov	w20, #1
	ldp	x8, x11, [x0, #8]
	cmp	x8, x11
	b.lo	.Lsp_BB3_3
	b	.Lsp_BB3_68
.Lsp_BB3_43:
	add	x8, x1, x19
	sub	x9, x29, #4
	mov	x10, x11
.Lsp_BB3_44:
	ldrb	w12, [x9], #1
	subs	x10, x10, #1
	strb	w12, [x8], #1
	b.ne	.Lsp_BB3_44
	b	.Lsp_BB3_2
.Lsp_BB3_45:
	cmp	x11, #4
	b.lo	.Lsp_BB3_74
	sub	w11, w12, #245
	cmn	w11, #5
	b.lo	.Lsp_BB3_74
	cmp	w12, #240
	ldrb	w11, [x9, #1]
	csel	w13, w23, w5, eq
	cmp	w12, #244
	csel	w12, w24, w21, eq
	cmp	w13, w11
	b.hi	.Lsp_BB3_74
	cmp	w12, w11
	b.lo	.Lsp_BB3_74
	ldrsb	w11, [x9, #2]
	cmn	w11, #65
	b.gt	.Lsp_BB3_74
	mov	w12, wzr
	mov	w13, #3
	mov	w11, #4
.Lsp_BB3_51:
	ldrsb	w13, [x9, x13]
	cmn	w13, #65
	b.gt	.Lsp_BB3_74
	ldrh	w13, [x9]
	cmp	w10, #30
	sturh	w13, [x29, #-4]
	b.lo	.Lsp_BB3_55
	ldrb	w10, [x9, #2]
	sturb	w10, [x29, #-2]
	tbnz	w12, #0, .Lsp_BB3_55
	ldrb	w9, [x9, #3]
	sturb	w9, [x29, #-1]
.Lsp_BB3_55:
	add	x8, x8, x11
	str	x8, [x0, #8]
	b	.Lsp_BB3_39
.Lsp_BB3_56:
	ldp	x8, x9, [x27, #8]
	mov	x0, x27
	sub	x9, x9, x8
	cmp	x9, #2
	b.lo	.Lsp_BB3_78
	ldr	x9, [x0]
	add	x9, x9, x8
	ldrb	w10, [x9]
	cmp	w10, #92
	b.ne	.Lsp_BB3_78
	ldrb	w9, [x9, #1]
	cmp	w9, #117
	b.ne	.Lsp_BB3_78
	add	x8, x8, #2
	add	x1, sp, #4
	str	x8, [x0, #8]
	bl	.Lsp_hex4
	cbnz	w0, .Lsp_BB3_71
	ldr	w8, [sp, #4]
	sub	w9, w8, #14, lsl #12
	cmn	w9, #1025
	b.ls	.Lsp_BB3_80
	add	w8, w8, w23, lsl #10
	mov	w9, #9216
	mov	x0, x27
	movk	w9, #64672, lsl #16
	mov	x3, x28
	mov	w4, w26
	add	w23, w8, w9
	mov	x2, x25
	mov	x1, x24
	mov	w24, #143
	str	w23, [sp, #8]
.Lsp_BB3_62:
	lsr	w8, w23, #18
	mov	w9, #128
	mov	w10, #128
	mov	w11, #128
	bfxil	w9, w23, #12, #6
	bfxil	w10, w23, #6, #6
	bfxil	w11, w23, #0, #6
	orr	w8, w8, #0xf0
	sturb	w8, [x29, #-4]
	sturb	w9, [x29, #-3]
	sturb	w10, [x29, #-2]
	sturb	w11, [x29, #-1]
	mov	w11, #4
	b	.Lsp_BB3_67
.Lsp_BB3_63:
	cmp	w23, #2047
	mov	w24, #143
	b.hi	.Lsp_BB3_65
	lsr	w8, w23, #6
	mov	w9, #128
	mov	w11, #2
	bfxil	w9, w23, #0, #6
	orr	w8, w8, #0xc0
	sturb	w8, [x29, #-4]
	sturb	w9, [x29, #-3]
	b	.Lsp_BB3_67
.Lsp_BB3_65:
	lsr	w8, w23, #16
	cbnz	w8, .Lsp_BB3_62
	lsr	w8, w23, #12
	mov	w9, #128
	mov	w10, #128
	bfxil	w9, w23, #6, #6
	bfxil	w10, w23, #0, #6
	mov	w11, #3
	orr	w8, w8, #0xe0
	sturb	w8, [x29, #-4]
	sturb	w9, [x29, #-3]
	sturb	w10, [x29, #-2]
.Lsp_BB3_67:
	mov	w14, #8
	mov	w15, #12
	mov	w16, #10
	mov	w17, #13
	mov	w18, #9
	mov	w5, #128
	mov	w6, #160
	mov	w7, #159
	mov	w23, #144
	b	.Lsp_BB3_39
.Lsp_BB3_68:
	ldr	x8, [x0, #48]
	cbnz	x8, .Lsp_BB3_71
	mov	w8, #22
.Lsp_BB3_70:
	str	x8, [x0, #48]
.Lsp_BB3_71:
	mov	w0, #1
.Lsp_BB3_72:
	ldp	x20, x19, [sp, #96]
	ldp	x22, x21, [sp, #80]
	ldp	x24, x23, [sp, #64]
	ldp	x26, x25, [sp, #48]
	ldp	x28, x27, [sp, #32]
	ldp	x29, x30, [sp, #16]
	add	sp, sp, #112
	ret
.Lsp_BB3_73:
	add	x8, x8, #1
	cmp	x20, #0
	str	x8, [x0, #8]
	mov	w0, wzr
	csinv	x8, x19, xzr, eq
	str	x8, [x3]
	b	.Lsp_BB3_72
.Lsp_BB3_74:
	ldr	x8, [x0, #48]
	cbnz	x8, .Lsp_BB3_71
	mov	w8, #84
	b	.Lsp_BB3_70
.Lsp_BB3_76:
	ldr	x8, [x0, #48]
	cbnz	x8, .Lsp_BB3_71
	mov	w8, #28
	b	.Lsp_BB3_70
.Lsp_BB3_78:
	ldr	x8, [x0, #48]
	cbnz	x8, .Lsp_BB3_71
.Lsp_BB3_79:
	mov	w8, #22
	mov	w0, #1
	str	x8, [x27, #48]
	b	.Lsp_BB3_72
.Lsp_BB3_80:
	ldr	x8, [x27, #48]
	cbnz	x8, .Lsp_BB3_71
	b	.Lsp_BB3_79
.Lsp_func_end3:
.Lsp_hex4:
	ldp	x8, x9, [x0, #8]
	sub	x9, x9, x8
	cmp	x9, #4
	b.hs	.Lsp_BB4_3
.Lsp_BB4_1:
	ldr	x8, [x0, #48]
	cbz	x8, .Lsp_BB4_5
	mov	w0, #1
	ret
.Lsp_BB4_3:
	ldr	x9, [x0]
	add	x12, x9, x8
	ldrb	w9, [x12]
	sub	w10, w9, #48
	cmp	w10, #10
	b.hs	.Lsp_BB4_6
	mov	w10, #-48
	ldrb	w11, [x12, #1]
	sub	w13, w11, #48
	cmp	w13, #10
	b.lo	.Lsp_BB4_8
	b	.Lsp_BB4_11
.Lsp_BB4_5:
	mov	w8, #22
	str	x8, [x0, #48]
	mov	w0, #1
	ret
.Lsp_BB4_6:
	sub	w10, w9, #97
	cmp	w10, #6
	b.hs	.Lsp_BB4_9
	mov	w10, #-87
	ldrb	w11, [x12, #1]
	sub	w13, w11, #48
	cmp	w13, #10
	b.hs	.Lsp_BB4_11
.Lsp_BB4_8:
	mov	w13, #-48
	ldrb	w14, [x12, #2]
	sub	w15, w14, #48
	cmp	w15, #10
	b.lo	.Lsp_BB4_13
	b	.Lsp_BB4_16
.Lsp_BB4_9:
	sub	w10, w9, #65
	cmp	w10, #6
	b.hs	.Lsp_BB4_1
	mov	w10, #-55
	ldrb	w11, [x12, #1]
	sub	w13, w11, #48
	cmp	w13, #10
	b.lo	.Lsp_BB4_8
.Lsp_BB4_11:
	sub	w13, w11, #97
	cmp	w13, #6
	b.hs	.Lsp_BB4_14
	mov	w13, #-87
	ldrb	w14, [x12, #2]
	sub	w15, w14, #48
	cmp	w15, #10
	b.hs	.Lsp_BB4_16
.Lsp_BB4_13:
	mov	w15, #-48
	ldrb	w12, [x12, #3]
	sub	w16, w12, #48
	cmp	w16, #10
	b.lo	.Lsp_BB4_18
	b	.Lsp_BB4_21
.Lsp_BB4_14:
	sub	w13, w11, #65
	cmp	w13, #5
	b.hi	.Lsp_BB4_1
	mov	w13, #-55
	ldrb	w14, [x12, #2]
	sub	w15, w14, #48
	cmp	w15, #10
	b.lo	.Lsp_BB4_13
.Lsp_BB4_16:
	sub	w15, w14, #97
	cmp	w15, #6
	b.hs	.Lsp_BB4_19
	mov	w15, #-87
	ldrb	w12, [x12, #3]
	sub	w16, w12, #48
	cmp	w16, #10
	b.hs	.Lsp_BB4_21
.Lsp_BB4_18:
	mov	w16, #-48
	b	.Lsp_BB4_25
.Lsp_BB4_19:
	sub	w15, w14, #65
	cmp	w15, #5
	b.hi	.Lsp_BB4_1
	mov	w15, #-55
	ldrb	w12, [x12, #3]
	sub	w16, w12, #48
	cmp	w16, #10
	b.lo	.Lsp_BB4_18
.Lsp_BB4_21:
	sub	w16, w12, #97
	cmp	w16, #6
	b.hs	.Lsp_BB4_23
	mov	w16, #-87
	b	.Lsp_BB4_25
.Lsp_BB4_23:
	sub	w16, w12, #65
	cmp	w16, #5
	b.hi	.Lsp_BB4_1
	mov	w16, #-55
.Lsp_BB4_25:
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
.Lsp_func_end4:
.Lsp_other:
	sub	sp, sp, #368
	ldr	x8, [x0, #8]
	stp	x20, x19, [sp, #352]
	mov	x20, x1
	mov	x19, x0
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
	bl	.Lsp_skip
	cbz	w0, .Lsp_BB5_2
	ldr	x8, [sp, #56]
	mov	x0, xzr
	str	x8, [x19, #24]
	ldp	x20, x19, [sp, #352]
	ldr	x28, [sp, #336]
	ldp	x29, x30, [sp, #320]
	add	sp, sp, #368
	ret
.Lsp_BB5_2:
	ldr	x8, [sp, #16]
	add	x0, x20, x8
	ldp	x20, x19, [sp, #352]
	ldr	x28, [sp, #336]
	ldp	x29, x30, [sp, #320]
	add	sp, sp, #368
	ret
.Lsp_func_end5:
.Lsp_skip:
	stp	x29, x30, [sp, #-64]!
	ldp	x9, x8, [x0, #8]
	mov	x29, sp
	str	x23, [sp, #16]
	stp	x22, x21, [sp, #32]
	cmp	x9, x8
	stp	x20, x19, [sp, #48]
	b.hs	.Lsp_BB6_5
	ldr	x10, [x0]
	mov	x11, #9728
	movk	x11, #1, lsl #32
.Lsp_BB6_2:
	ldrb	w12, [x10, x9]
	cmp	w12, #32
	b.hi	.Lsp_BB6_5
	lsr	x12, x11, x12
	tbz	w12, #0, .Lsp_BB6_5
	add	x9, x9, #1
	cmp	x8, x9
	str	x9, [x0, #8]
	b.ne	.Lsp_BB6_2
	b	.Lsp_BB6_123
.Lsp_BB6_5:
	subs	x12, x8, x9
	b.ls	.Lsp_BB6_123
	ldr	x10, [x0]
	add	x11, x10, x9
	ldrb	w19, [x11]
	cmp	w19, #90
	b.gt	.Lsp_BB6_10
	cmp	w19, #34
	b.eq	.Lsp_BB6_23
	cmp	w19, #45
	b.ne	.Lsp_BB6_19
	add	x13, x9, #1
	mov	w12, #1
	str	x13, [x0, #8]
	cmp	x13, x8
	b.lo	.Lsp_BB6_21
	b	.Lsp_BB6_123
.Lsp_BB6_10:
	cmp	w19, #123
	b.eq	.Lsp_BB6_12
	cmp	w19, #91
	b.ne	.Lsp_BB6_19
.Lsp_BB6_12:
	cmp	w19, #123
	mov	w11, #93
	mov	w12, #125
	csel	w20, w12, w11, eq
	cmp	w1, #127
	b.ge	.Lsp_BB6_123
	add	x9, x9, #1
	cmp	x9, x8
	str	x9, [x0, #8]
	b.hs	.Lsp_BB6_24
	mov	x11, #9728
	movk	x11, #1, lsl #32
.Lsp_BB6_15:
	ldrb	w12, [x10, x9]
	cmp	w12, #32
	b.hi	.Lsp_BB6_24
	lsr	x12, x11, x12
	tbz	w12, #0, .Lsp_BB6_24
	add	x9, x9, #1
	cmp	x8, x9
	str	x9, [x0, #8]
	b.ne	.Lsp_BB6_15
	mov	x9, x8
	b	.Lsp_BB6_28
.Lsp_BB6_19:
	sub	w13, w19, #48
	cmp	w13, #10
	b.hs	.Lsp_BB6_56
	mov	w12, wzr
	mov	x13, x9
	cmp	x9, x8
	b.hs	.Lsp_BB6_123
.Lsp_BB6_21:
	ldrb	w14, [x10, x13]
	cmp	w14, #48
	b.ne	.Lsp_BB6_63
	add	x13, x13, #1
	mov	w14, #1
	mov	w15, #1
	str	x13, [x0, #8]
	cmp	x13, x8
	b.lo	.Lsp_BB6_69
	b	.Lsp_BB6_74
.Lsp_BB6_23:
	add	x3, x29, #24
	mov	x1, xzr
	mov	x2, xzr
	mov	w4, wzr
	bl	.Lsp_string
	ldp	x20, x19, [sp, #48]
	ldr	x23, [sp, #16]
	ldp	x22, x21, [sp, #32]
	ldp	x29, x30, [sp], #64
	ret
.Lsp_BB6_24:
	cmp	x9, x8
	b.hs	.Lsp_BB6_28
	ldrb	w11, [x10, x9]
	cmp	w20, w11
	b.ne	.Lsp_BB6_28
	add	x9, x9, #1
.Lsp_BB6_27:
	str	x9, [x0, #8]
	mov	w0, wzr
	ldp	x20, x19, [sp, #48]
	ldr	x23, [sp, #16]
	ldp	x22, x21, [sp, #32]
	ldp	x29, x30, [sp], #64
	ret
.Lsp_BB6_28:
	mov	x21, #9728
	mov	x22, x0
	movk	x21, #1, lsl #32
.Lsp_BB6_29:
	cmp	w19, #123
	b.ne	.Lsp_BB6_46
	cmp	x9, x8
	b.hs	.Lsp_BB6_34
.Lsp_BB6_31:
	ldrb	w11, [x10, x9]
	cmp	w11, #32
	b.hi	.Lsp_BB6_34
	lsr	x11, x21, x11
	tbz	w11, #0, .Lsp_BB6_34
	add	x9, x9, #1
	cmp	x8, x9
	str	x9, [x0, #8]
	b.ne	.Lsp_BB6_31
	b	.Lsp_BB6_123
.Lsp_BB6_34:
	cmp	x9, x8
	b.hs	.Lsp_BB6_123
	ldrb	w8, [x10, x9]
	cmp	w8, #34
	b.ne	.Lsp_BB6_123
	mov	w23, w1
	add	x3, x29, #24
	mov	x1, xzr
	mov	x2, xzr
	mov	w4, wzr
	bl	.Lsp_string
	cbnz	w0, .Lsp_BB6_124
	ldp	x8, x9, [x22, #8]
	mov	x0, x22
	cmp	x8, x9
	b.hs	.Lsp_BB6_42
	ldr	x10, [x0]
	mov	w1, w23
.Lsp_BB6_39:
	ldrb	w11, [x10, x8]
	cmp	w11, #32
	b.hi	.Lsp_BB6_43
	lsr	x11, x21, x11
	tbz	w11, #0, .Lsp_BB6_43
	add	x8, x8, #1
	cmp	x9, x8
	str	x8, [x0, #8]
	b.ne	.Lsp_BB6_39
	b	.Lsp_BB6_123
.Lsp_BB6_42:
	mov	w1, w23
.Lsp_BB6_43:
	cmp	x8, x9
	b.hs	.Lsp_BB6_123
	ldr	x9, [x0]
	ldrb	w9, [x9, x8]
	cmp	w9, #58
	b.ne	.Lsp_BB6_123
	add	x8, x8, #1
	str	x8, [x0, #8]
.Lsp_BB6_46:
	mov	w23, w1
	add	w1, w1, #1
	bl	.Lsp_skip
	cbnz	w0, .Lsp_BB6_124
	ldp	x9, x8, [x22, #8]
	mov	x0, x22
	cmp	x9, x8
	b.hs	.Lsp_BB6_52
	ldr	x10, [x0]
	mov	w1, w23
.Lsp_BB6_49:
	ldrb	w11, [x10, x9]
	cmp	w11, #32
	b.hi	.Lsp_BB6_53
	lsr	x11, x21, x11
	tbz	w11, #0, .Lsp_BB6_53
	add	x9, x9, #1
	cmp	x8, x9
	str	x9, [x0, #8]
	b.ne	.Lsp_BB6_49
	b	.Lsp_BB6_122
.Lsp_BB6_52:
	mov	w1, w23
.Lsp_BB6_53:
	cmp	x9, x8
	b.hs	.Lsp_BB6_121
	ldr	x10, [x0]
	ldrb	w11, [x10, x9]
	add	x9, x9, #1
	str	x9, [x0, #8]
	cmp	w20, w11
	b.eq	.Lsp_BB6_143
	cmp	w11, #44
	b.eq	.Lsp_BB6_29
	b	.Lsp_BB6_123
.Lsp_BB6_56:
	cmp	w19, #102
	b.eq	.Lsp_BB6_90
	cmp	w19, #110
	b.eq	.Lsp_BB6_85
	cmp	w19, #116
	b.ne	.Lsp_BB6_123
	cmp	x12, #3
	b.ls	.Lsp_BB6_123
	ldrb	w8, [x11, #1]
	cmp	w8, #114
	b.ne	.Lsp_BB6_123
	ldrb	w8, [x11, #2]
	cmp	w8, #117
	b.ne	.Lsp_BB6_123
	ldrb	w8, [x11, #3]
	cmp	w8, #101
	b.eq	.Lsp_BB6_89
	b	.Lsp_BB6_123
.Lsp_BB6_63:
	sub	w14, w14, #49
	cmp	w14, #8
	b.hi	.Lsp_BB6_123
	mov	x16, #-3689348814741910324
	mov	w14, wzr
	mov	x15, xzr
	movk	x16, #52429
	mov	w17, #10
.Lsp_BB6_65:
	ldrb	w18, [x10, x13]
	sub	w18, w18, #48
	cmp	w18, #9
	b.hi	.Lsp_BB6_68
	mvn	x1, x18
	madd	x18, x15, x17, x18
	add	x13, x13, #1
	str	x13, [x0, #8]
	umulh	x1, x1, x16
	cmp	x15, x1, lsr #3
	csel	x15, x15, x18, hi
	csinc	w14, w14, wzr, ls
	cmp	x8, x13
	b.ne	.Lsp_BB6_65
	mov	x13, x8
.Lsp_BB6_68:
	sub	x15, x15, #1
	cmp	w14, #0
	lsr	x14, x15, #63
	cset	w15, eq
	cmp	x13, x8
	b.hs	.Lsp_BB6_74
.Lsp_BB6_69:
	ldrb	w16, [x10, x13]
	cmp	w16, #46
	b.ne	.Lsp_BB6_74
	add	x13, x13, #1
	cmp	x13, x8
	str	x13, [x0, #8]
	b.hs	.Lsp_BB6_123
	ldrb	w16, [x10, x13]
	sub	w16, w16, #48
	cmp	w16, #9
	b.hi	.Lsp_BB6_123
.Lsp_BB6_72:
	ldrb	w16, [x10, x13]
	sub	w16, w16, #48
	cmp	w16, #9
	b.hi	.Lsp_BB6_96
	add	x13, x13, #1
	cmp	x8, x13
	str	x13, [x0, #8]
	b.ne	.Lsp_BB6_72
	b	.Lsp_BB6_84
.Lsp_BB6_74:
	mov	w17, #1
	cmp	x13, x8
	b.hs	.Lsp_BB6_97
.Lsp_BB6_75:
	ldrb	w16, [x10, x13]
	and	w16, w16, #0xffffffdf
	cmp	w16, #69
	b.ne	.Lsp_BB6_97
	add	x16, x13, #1
	cmp	x16, x8
	str	x16, [x0, #8]
	b.hs	.Lsp_BB6_80
	ldrb	w17, [x10, x16]
	cmp	w17, #45
	b.eq	.Lsp_BB6_79
	cmp	w17, #43
	b.ne	.Lsp_BB6_80
.Lsp_BB6_79:
	add	x16, x13, #2
	str	x16, [x0, #8]
.Lsp_BB6_80:
	cmp	x16, x8
	b.hs	.Lsp_BB6_123
	ldrb	w13, [x10, x16]
	sub	w13, w13, #48
	cmp	w13, #9
	b.hi	.Lsp_BB6_123
.Lsp_BB6_82:
	ldrb	w13, [x10, x16]
	sub	w13, w13, #48
	cmp	w13, #9
	b.hi	.Lsp_BB6_147
	add	x16, x16, #1
	cmp	x8, x16
	str	x16, [x0, #8]
	b.ne	.Lsp_BB6_82
.Lsp_BB6_84:
	mov	w17, wzr
	cbnz	w15, .Lsp_BB6_98
	b	.Lsp_BB6_99
.Lsp_BB6_85:
	cmp	x12, #3
	b.ls	.Lsp_BB6_123
	ldrb	w8, [x11, #1]
	cmp	w8, #117
	b.ne	.Lsp_BB6_123
	ldrb	w8, [x11, #2]
	cmp	w8, #108
	b.ne	.Lsp_BB6_123
	ldrb	w8, [x11, #3]
	cmp	w8, #108
	b.ne	.Lsp_BB6_123
.Lsp_BB6_89:
	add	x9, x9, #4
	b	.Lsp_BB6_27
.Lsp_BB6_90:
	cmp	x12, #4
	b.ls	.Lsp_BB6_123
	ldrb	w8, [x11, #1]
	cmp	w8, #97
	b.ne	.Lsp_BB6_123
	ldrb	w8, [x11, #2]
	cmp	w8, #108
	b.ne	.Lsp_BB6_123
	ldrb	w8, [x11, #3]
	cmp	w8, #115
	b.ne	.Lsp_BB6_123
	ldrb	w8, [x11, #4]
	cmp	w8, #101
	b.ne	.Lsp_BB6_123
	add	x9, x9, #5
	b	.Lsp_BB6_27
.Lsp_BB6_96:
	mov	w17, wzr
	cmp	x13, x8
	b.lo	.Lsp_BB6_75
.Lsp_BB6_97:
	mov	x8, x13
	cbz	w15, .Lsp_BB6_99
.Lsp_BB6_98:
	and	w12, w12, w14
	bic	w12, w17, w12
	tbnz	w12, #0, .Lsp_BB6_143
.Lsp_BB6_99:
	ldrb	w11, [x11]
	sub	x13, x8, x9
	cmp	w11, #45
	cset	w11, eq
	cmp	x13, x11
	b.ls	.Lsp_BB6_143
	add	x14, x9, x11
	sub	x16, x9, x8
	mov	w2, wzr
	mov	w17, wzr
	mov	x12, xzr
	add	x14, x10, x14
	neg	x15, x11
	add	x16, x16, #1
	mov	x18, x11
	b	.Lsp_BB6_104
.Lsp_BB6_101:
	cmp	w2, #0
	mov	w17, wzr
	cset	w2, ne
	cmp	x16, x15
	b.eq	.Lsp_BB6_120
	sub	x12, x12, x2
	add	x18, x18, #1
.Lsp_BB6_103:
	add	x14, x14, #1
	sub	x15, x15, #1
	mov	w2, w1
.Lsp_BB6_104:
	ldrb	w3, [x14]
	sub	w1, w3, #58
	cmn	w1, #11
	b.hi	.Lsp_BB6_108
	cmp	w3, #46
	b.ne	.Lsp_BB6_112
	cmp	x16, x15
	b.eq	.Lsp_BB6_118
	add	x18, x18, #1
	mov	w1, #1
	b	.Lsp_BB6_103
.Lsp_BB6_108:
	cmp	w2, #0
	cset	w1, ne
	cbnz	w17, .Lsp_BB6_110
	cmp	w3, #48
	b.eq	.Lsp_BB6_101
.Lsp_BB6_110:
	eor	w17, w2, #0x1
	cmp	x16, x15
	add	x12, x12, x17
	b.eq	.Lsp_BB6_119
	add	x18, x18, #1
	mov	w17, #1
	b	.Lsp_BB6_103
.Lsp_BB6_112:
	cbz	w17, .Lsp_BB6_143
	ldrb	w16, [x14, #1]
	mov	w17, #45
	cmp	w16, #43
	ccmp	w16, w17, #4, ne
	mov	w17, #1
	cinc	x18, x17, eq
	sub	x17, x18, x15
	cmp	x17, x13
	b.hs	.Lsp_BB6_127
	add	x14, x14, x18
	mov	w18, #51711
	mov	x15, xzr
	movk	w18, #15258, lsl #16
	mov	w1, #10
	b	.Lsp_BB6_116
.Lsp_BB6_115:
	add	x17, x17, #1
	add	x14, x14, #1
	cmp	x17, x13
	b.hs	.Lsp_BB6_128
.Lsp_BB6_116:
	cmp	x15, x18
	b.gt	.Lsp_BB6_115
	ldrb	w2, [x14]
	madd	x15, x15, x1, x2
	sub	x15, x15, #48
	b	.Lsp_BB6_115
.Lsp_BB6_118:
	cbz	w17, .Lsp_BB6_143
.Lsp_BB6_119:
	mov	x13, xzr
	b	.Lsp_BB6_129
.Lsp_BB6_120:
	mov	w0, w17
	ldp	x20, x19, [sp, #48]
	ldr	x23, [sp, #16]
	ldp	x22, x21, [sp, #32]
	ldp	x29, x30, [sp], #64
	ret
.Lsp_BB6_121:
	mov	x8, x9
.Lsp_BB6_122:
	add	x8, x8, #1
	str	x8, [x0, #8]
.Lsp_BB6_123:
	ldr	x8, [x0, #48]
	cbz	x8, .Lsp_BB6_125
.Lsp_BB6_124:
	mov	w0, #1
	ldp	x20, x19, [sp, #48]
	ldr	x23, [sp, #16]
	ldp	x22, x21, [sp, #32]
	ldp	x29, x30, [sp], #64
	ret
.Lsp_BB6_125:
	mov	w8, #22
.Lsp_BB6_126:
	str	x8, [x0, #48]
	mov	w0, #1
	ldp	x20, x19, [sp, #48]
	ldr	x23, [sp, #16]
	ldp	x22, x21, [sp, #32]
	ldp	x29, x30, [sp], #64
	ret
.Lsp_BB6_127:
	mov	x15, xzr
.Lsp_BB6_128:
	cmp	w16, #45
	cneg	x13, x15, eq
.Lsp_BB6_129:
	add	x12, x13, x12
	cmp	x12, #309
	b.ne	.Lsp_BB6_142
	add	x11, x9, x11
	mov	x12, xzr
	mov	w13, wzr
	sub	x9, x11, x8
	add	x10, x10, x11
	adr	x8, .Lsp_LIMIT
	b	.Lsp_BB6_133
.Lsp_BB6_131:
	cmp	w11, #46
	b.ne	.Lsp_BB6_144
.Lsp_BB6_132:
	adds	x9, x9, #1
	b.hs	.Lsp_BB6_144
.Lsp_BB6_133:
	ldrb	w11, [x10], #1
	sub	w14, w11, #58
	cmn	w14, #11
	b.ls	.Lsp_BB6_131
	cbnz	w13, .Lsp_BB6_137
	cmp	w11, #48
	b.ne	.Lsp_BB6_137
	mov	w13, wzr
	b	.Lsp_BB6_132
.Lsp_BB6_137:
	cmp	x12, #308
	b.hi	.Lsp_BB6_139
	ldrb	w13, [x8, x12]
	b	.Lsp_BB6_140
.Lsp_BB6_139:
	mov	w13, #48
.Lsp_BB6_140:
	cmp	w13, w11
	b.ne	.Lsp_BB6_148
	add	x12, x12, #1
	mov	w13, #1
	b	.Lsp_BB6_132
.Lsp_BB6_142:
	b.gt	.Lsp_BB6_149
.Lsp_BB6_143:
	mov	w0, wzr
	ldp	x20, x19, [sp, #48]
	ldr	x23, [sp, #16]
	ldp	x22, x21, [sp, #32]
	ldp	x29, x30, [sp], #64
	ret
.Lsp_BB6_144:
	cmp	x12, #308
	b.hi	.Lsp_BB6_149
.Lsp_BB6_145:
	ldrb	w9, [x8, x12]
	cmp	w9, #48
	b.ne	.Lsp_BB6_143
	add	x12, x12, #1
	cmp	x12, #309
	b.ne	.Lsp_BB6_145
	b	.Lsp_BB6_149
.Lsp_BB6_147:
	mov	w17, wzr
	mov	x8, x16
	cbnz	w15, .Lsp_BB6_98
	b	.Lsp_BB6_99
.Lsp_BB6_148:
	b.hs	.Lsp_BB6_143
.Lsp_BB6_149:
	ldr	x8, [x0, #48]
	cbnz	x8, .Lsp_BB6_124
	mov	w8, #34
	b	.Lsp_BB6_126
.Lsp_func_end6:
.Lsp_LIMIT:
	.asciz	"179769313486231580793728971405303415079934132710037826936173778980444968292764750946649017977587207096330286416692887910946555547851940402630657488671505820681908902000708383676273854845817711531764475730270069855571366959622842914819860834936475292719074168444365510704342711559699508093042880177904174497792"
.balign 4
