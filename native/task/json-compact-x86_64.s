# clang version 23.1.5
# Rebuild with python3 native/task/json_spans.py.
tx_json_compact:
    push rbp
    mov rbp,rsp
    lea rdi,[rbp+16]
    and rsp,-16
    call .Ljc_kn_json_compact
    leave
    ret 80
.Ljc_CPI0_0:
	.zero	16,32
.Ljc_CPI0_1:
	.zero	16,34
.Ljc_CPI0_2:
	.zero	16,92
.Ljc_CPI0_3:
	.zero	16,127
.Ljc_kn_json_compact:
	mov	r10, qword ptr [rdi + 8]
	mov	rcx, qword ptr [rdi + 16]
	mov	rax, qword ptr [rdi + 24]
	mov	rsi, qword ptr [rdi + 32]
	test	rsi, rsi
	sete	dl
	mov	r8, rcx
	or	r8, r10
	or	r8, rax
	sets	r8b
	sub	rax, rcx
	setl	r9b
	or	r9b, dl
	or	r9b, r8b
	cmp	r10, rax
	setg	al
	or	al, r9b
	mov	rax, -22
	jne	.Ljc_BB0_83
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	sub	rsp, 72
	mov	r11, qword ptr [rdi + 40]
	mov	rbx, qword ptr [rdi + 48]
	mov	rdx, qword ptr [rdi + 56]
	mov	r9, qword ptr [rdi + 64]
	mov	r8, qword ptr [rdi + 72]
	test	r8, r8
	sete	bpl
	mov	r14, r9
	or	r14, rdx
	sets	r14b
	or	r14b, bpl
	cmp	rdx, r9
	setg	bpl
	cmp	r9, 536870913
	setge	r15b
	or	r15b, bpl
	or	r15b, r14b
	test	rbx, rbx
	sete	bpl
	test	r11, r11
	sets	r14b
	or	r14b, bpl
	or	r14b, r15b
	jne	.Ljc_BB0_82
	mov	eax, dword ptr [rdi]
	mov	ebp, eax
	and	ebp, 1
	add	rsi, rcx
	lea	rcx, [rsi + r10]
	mov	qword ptr [rsp + 8], rcx
	mov	qword ptr [rsp + 16], r8
	mov	qword ptr [rsp + 24], rdx
	mov	qword ptr [rsp + 32], r9
	mov	qword ptr [rsp + 40], rbx
	mov	qword ptr [rsp + 48], r11
	mov	qword ptr [rsp + 56], 22
	mov	dword ptr [rsp + 64], ebp
	and	eax, 2
	mov	dword ptr [rsp + 68], eax
	test	r10, r10
	sete	al
	test	al, bpl
	jne	.Ljc_BB0_81
	test	r10, r10
	jle	.Ljc_BB0_15
	test	ebp, ebp
	jne	.Ljc_BB0_10
	movabs	rax, 4294977024
.Ljc_BB0_6:
	movzx	edi, byte ptr [rsi]
	cmp	rdi, 32
	ja	.Ljc_BB0_15
	bt	rax, rdi
	jae	.Ljc_BB0_15
	inc	rsi
	dec	r10
	jne	.Ljc_BB0_6
	jmp	.Ljc_BB0_14
.Ljc_BB0_10:
	movabs	rax, 4294976000
.Ljc_BB0_11:
	movzx	edi, byte ptr [rsi]
	cmp	rdi, 32
	ja	.Ljc_BB0_15
	bt	rax, rdi
	jae	.Ljc_BB0_15
	inc	rsi
	dec	r10
	jne	.Ljc_BB0_11
	jmp	.Ljc_BB0_14
.Ljc_BB0_15:
	cmp	rsi, rcx
	je	.Ljc_BB0_14
	lea	rbx, [rsp + 8]
	movabs	r14, 4294977024
	movabs	r15, 4294976000
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI0_0]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI0_1]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI0_2]
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI0_3]
	movabs	r12, 36028797027352577
	jmp	.Ljc_BB0_19
.Ljc_BB0_14:
	mov	edx, 22
.Ljc_BB0_80:
	neg	rdx
.Ljc_BB0_81:
	mov	rax, rdx
.Ljc_BB0_82:
	add	rsp, 72
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
.Ljc_BB0_83:
	ret
.Ljc_BB0_17:
	mov	rax, rcx
.Ljc_BB0_18:
	mov	rsi, rax
	cmp	rax, rcx
	je	.Ljc_BB0_79
.Ljc_BB0_19:
	movzx	eax, byte ptr [rsi]
	cmp	eax, 123
	je	.Ljc_BB0_31
	cmp	eax, 91
	je	.Ljc_BB0_31
	cmp	eax, 34
	jne	.Ljc_BB0_32
	lea	rax, [rsi + 1]
	mov	rdi, rcx
	sub	rdi, rax
	cmp	rdi, 16
	jl	.Ljc_BB0_25
.Ljc_BB0_23:
	movdqu	xmm0, xmmword ptr [rax]
	movdqa	xmm1, xmm4
	pcmpgtb	xmm1, xmm0
	movdqa	xmm2, xmm0
	pcmpeqb	xmm2, xmm5
	movdqa	xmm3, xmm0
	pcmpeqb	xmm3, xmm6
	por	xmm3, xmm2
	pcmpeqb	xmm0, xmm7
	por	xmm0, xmm1
	por	xmm0, xmm3
	pmovmskb	r10d, xmm0
	test	r10d, r10d
	jne	.Ljc_BB0_44
	add	rax, 16
	add	rdi, -16
	cmp	rdi, 15
	jg	.Ljc_BB0_23
.Ljc_BB0_25:
	cmp	rax, rcx
	jae	.Ljc_BB0_45
.Ljc_BB0_26:
	movzx	edi, byte ptr [rax]
	lea	r10d, [rdi - 127]
	cmp	r10b, -95
	jb	.Ljc_BB0_45
	cmp	dil, 34
	je	.Ljc_BB0_45
	movzx	edi, dil
	cmp	edi, 92
	je	.Ljc_BB0_45
	inc	rax
	cmp	rax, rcx
	jne	.Ljc_BB0_26
	mov	rax, rcx
	jmp	.Ljc_BB0_45
.Ljc_BB0_31:
	mov	rdi, rbx
	xor	edx, edx
	xor	ecx, ecx
	call	.Ljc_compound
	jmp	.Ljc_BB0_54
.Ljc_BB0_32:
	lea	edx, [rax - 48]
	cmp	dl, 9
	ja	.Ljc_BB0_42
	lea	r8, [rsi + 1]
	cmp	al, 48
	je	.Ljc_BB0_38
	cmp	r8, rcx
	jae	.Ljc_BB0_38
.Ljc_BB0_35:
	movzx	edx, byte ptr [r8]
	add	dl, -58
	cmp	dl, -10
	jb	.Ljc_BB0_38
	inc	r8
	cmp	r8, rcx
	jne	.Ljc_BB0_35
	mov	r8, rcx
.Ljc_BB0_38:
	mov	rdx, r8
	sub	rdx, rsi
	cmp	rdx, 19
	jg	.Ljc_BB0_42
	cmp	r8, rcx
	je	.Ljc_BB0_75
	movzx	ecx, byte ptr [r8]
	add	ecx, -46
	cmp	ecx, 55
	ja	.Ljc_BB0_75
	bt	r12, rcx
	jae	.Ljc_BB0_75
.Ljc_BB0_42:
	cmp	al, 10
	je	.Ljc_BB0_79
	mov	rdi, rbx
	call	.Ljc_other_scalar
	jmp	.Ljc_BB0_54
.Ljc_BB0_44:
	rep		bsf	edi, r10d
	add	rax, rdi
.Ljc_BB0_45:
	cmp	rax, rcx
	je	.Ljc_BB0_53
	cmp	byte ptr [rax], 34
	jne	.Ljc_BB0_53
	inc	rax
	mov	rcx, rax
	sub	rcx, rsi
	sub	r9, rdx
	cmp	rcx, r9
	ja	.Ljc_BB0_88
	add	r8, rdx
	add	rdx, rcx
	mov	qword ptr [rsp + 24], rdx
	cmp	rcx, 8
	jb	.Ljc_BB0_73
	je	.Ljc_BB0_52
	mov	edx, 8
.Ljc_BB0_51:
	mov	rdi, qword ptr [rsi + rdx - 8]
	mov	qword ptr [r8 + rdx - 8], rdi
	add	rdx, 8
	cmp	rdx, rcx
	jb	.Ljc_BB0_51
.Ljc_BB0_52:
	mov	rdx, qword ptr [rsi + rcx - 8]
	mov	qword ptr [r8 + rcx - 8], rdx
	jmp	.Ljc_BB0_55
.Ljc_BB0_53:
	mov	rdi, rbx
	call	.Ljc_escaped
.Ljc_BB0_54:
	test	rax, rax
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI0_0]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI0_1]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI0_2]
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI0_3]
	je	.Ljc_BB0_79
.Ljc_BB0_55:
	mov	rcx, qword ptr [rsp + 8]
	cmp	rax, rcx
	jae	.Ljc_BB0_64
	test	ebp, ebp
	jne	.Ljc_BB0_60
.Ljc_BB0_57:
	movzx	edx, byte ptr [rax]
	cmp	rdx, 32
	ja	.Ljc_BB0_64
	bt	r14, rdx
	jae	.Ljc_BB0_64
	inc	rax
	cmp	rax, rcx
	jne	.Ljc_BB0_57
	jmp	.Ljc_BB0_63
.Ljc_BB0_60:
	movzx	edx, byte ptr [rax]
	cmp	rdx, 32
	ja	.Ljc_BB0_64
	bt	r15, rdx
	jae	.Ljc_BB0_64
	inc	rax
	cmp	rax, rcx
	jne	.Ljc_BB0_60
.Ljc_BB0_63:
	mov	rax, rcx
.Ljc_BB0_64:
	test	ebp, ebp
	je	.Ljc_BB0_84
	mov	rsi, qword ptr [rsp + 24]
	mov	r9, qword ptr [rsp + 32]
	cmp	rsi, r9
	je	.Ljc_BB0_86
	mov	r8, qword ptr [rsp + 16]
	lea	rdx, [rsi + 1]
	mov	qword ptr [rsp + 24], rdx
	mov	byte ptr [r8 + rsi], 10
	cmp	rax, rcx
	je	.Ljc_BB0_81
	cmp	byte ptr [rax], 10
	jne	.Ljc_BB0_87
	inc	rax
	cmp	rax, rcx
	je	.Ljc_BB0_81
	jae	.Ljc_BB0_18
.Ljc_BB0_70:
	movzx	esi, byte ptr [rax]
	cmp	rsi, 32
	ja	.Ljc_BB0_18
	bt	r15, rsi
	jae	.Ljc_BB0_18
	inc	rax
	cmp	rax, rcx
	jne	.Ljc_BB0_70
	jmp	.Ljc_BB0_17
.Ljc_BB0_73:
	cmp	rcx, 4
	jb	.Ljc_BB0_76
	mov	edx, dword ptr [rsi]
	mov	dword ptr [r8], edx
	mov	edx, dword ptr [rsi + rcx - 4]
	mov	dword ptr [r8 + rcx - 4], edx
	jmp	.Ljc_BB0_55
.Ljc_BB0_75:
	mov	rdi, rbx
	mov	r13, r8
	call	.Ljc_copy
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI0_3]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI0_2]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI0_1]
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI0_0]
	mov	ecx, eax
	mov	rax, r13
	test	ecx, ecx
	jne	.Ljc_BB0_55
	jmp	.Ljc_BB0_79
.Ljc_BB0_76:
	cmp	rax, rsi
	je	.Ljc_BB0_55
	movzx	edx, byte ptr [rsi]
	mov	byte ptr [r8], dl
	mov	rdx, rcx
	shr	rdx
	movzx	edi, byte ptr [rsi + rdx]
	mov	byte ptr [r8 + rdx], dil
	movzx	edx, byte ptr [rsi + rcx - 1]
	mov	byte ptr [r8 + rcx - 1], dl
	jmp	.Ljc_BB0_55
.Ljc_BB0_79:
	mov	rdx, qword ptr [rsp + 56]
	jmp	.Ljc_BB0_80
.Ljc_BB0_84:
	mov	rdx, -22
	cmp	rax, rcx
	jne	.Ljc_BB0_81
	mov	rdx, qword ptr [rsp + 24]
	jmp	.Ljc_BB0_81
.Ljc_BB0_86:
	mov	rdx, -28
	jmp	.Ljc_BB0_81
.Ljc_BB0_87:
	mov	rdx, -22
	jmp	.Ljc_BB0_81
.Ljc_BB0_88:
	mov	edx, 28
	jmp	.Ljc_BB0_80
.Ljc_func_end0:
.Ljc_CPI1_0:
	.zero	16,32
.Ljc_CPI1_1:
	.zero	16,34
.Ljc_CPI1_2:
	.zero	16,92
.Ljc_CPI1_3:
	.zero	16,127
.Ljc_compound:
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	sub	rsp, 88
	cmp	edx, 127
	je	.Ljc_BB1_4
	mov	rbx, rdi
	mov	rax, qword ptr [rdi + 16]
	cmp	rax, qword ptr [rdi + 24]
	jne	.Ljc_BB1_6
.Ljc_BB1_3:
	mov	qword ptr [rbx + 48], 28
.Ljc_BB1_4:
	xor	r12d, r12d
.Ljc_BB1_5:
	mov	rax, r12
	add	rsp, 88
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	ret
.Ljc_BB1_6:
	mov	r12, rsi
	movzx	edi, byte ptr [rsi]
	mov	r8, qword ptr [rbx + 8]
	lea	rsi, [rax + 1]
	mov	qword ptr [rbx + 16], rsi
	mov	byte ptr [r8 + rax], dil
	movzx	edi, byte ptr [r12]
	cmp	dil, 123
	sete	r13b
	shl	r13b, 5
	mov	rbp, qword ptr [rbx]
	inc	r12
	cmp	r12, rbp
	jae	.Ljc_BB1_17
	cmp	dword ptr [rbx + 56], 0
	je	.Ljc_BB1_12
	movabs	rax, 4294976000
.Ljc_BB1_9:
	movzx	esi, byte ptr [r12]
	cmp	rsi, 32
	ja	.Ljc_BB1_17
	bt	rax, rsi
	jae	.Ljc_BB1_17
	inc	r12
	cmp	r12, rbp
	jne	.Ljc_BB1_9
	jmp	.Ljc_BB1_16
.Ljc_BB1_12:
	movabs	rax, 4294977024
.Ljc_BB1_13:
	movzx	esi, byte ptr [r12]
	cmp	rsi, 32
	ja	.Ljc_BB1_17
	bt	rax, rsi
	jae	.Ljc_BB1_17
	inc	r12
	cmp	r12, rbp
	jne	.Ljc_BB1_13
.Ljc_BB1_16:
	mov	r12, rbp
.Ljc_BB1_17:
	or	r13b, 93
	mov	rsi, qword ptr [rbx + 16]
	mov	rax, qword ptr [rbx + 40]
	mov	qword ptr [rsp + 56], rax
	cmp	r12, rbp
	jae	.Ljc_BB1_22
	cmp	byte ptr [r12], r13b
	jne	.Ljc_BB1_22
	cmp	rsi, qword ptr [rbx + 24]
	je	.Ljc_BB1_3
	mov	rax, qword ptr [rbx + 8]
	lea	rcx, [rsi + 1]
	mov	qword ptr [rbx + 16], rcx
	mov	byte ptr [rax + rsi], r13b
.Ljc_BB1_21:
	inc	r12
	jmp	.Ljc_BB1_5
.Ljc_BB1_22:
	inc	edx
	mov	dword ptr [rsp + 52], edx
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI1_0]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI1_1]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI1_2]
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI1_3]
	movabs	r9, 4294977024
	mov	r10, rcx
	movabs	r15, 4294976000
	mov	qword ptr [rsp + 72], rsi
	mov	r8, rsi
	mov	dword ptr [rsp + 28], 0
	mov	qword ptr [rsp + 64], 0
	mov	qword ptr [rsp + 40], rcx
	mov	byte ptr [rsp + 14], dil
	mov	byte ptr [rsp + 15], r13b
	jmp	.Ljc_BB1_25
.Ljc_BB1_23:
	mov	r12, rbp
.Ljc_BB1_24:
	mov	r8, qword ptr [rbx + 16]
.Ljc_BB1_25:
	cmp	dil, 123
	mov	qword ptr [rsp + 16], r10
	mov	qword ptr [rsp + 32], r8
	jne	.Ljc_BB1_37
	cmp	r12, rbp
	je	.Ljc_BB1_4
	cmp	byte ptr [r12], 34
	jne	.Ljc_BB1_4
	lea	r14, [r12 + 1]
	mov	rax, qword ptr [rbx]
	mov	rcx, rax
	sub	rcx, r14
	cmp	rcx, 16
	jl	.Ljc_BB1_31
.Ljc_BB1_29:
	movdqu	xmm0, xmmword ptr [r14]
	movdqa	xmm1, xmm4
	pcmpgtb	xmm1, xmm0
	movdqa	xmm2, xmm0
	pcmpeqb	xmm2, xmm5
	movdqa	xmm3, xmm0
	pcmpeqb	xmm3, xmm6
	por	xmm3, xmm2
	pcmpeqb	xmm0, xmm7
	por	xmm0, xmm1
	por	xmm0, xmm3
	pmovmskb	edx, xmm0
	test	edx, edx
	jne	.Ljc_BB1_38
	add	r14, 16
	add	rcx, -16
	cmp	rcx, 15
	jg	.Ljc_BB1_29
.Ljc_BB1_31:
	cmp	r14, rax
	jae	.Ljc_BB1_39
.Ljc_BB1_32:
	movzx	ecx, byte ptr [r14]
	lea	edx, [rcx - 127]
	cmp	dl, -95
	jb	.Ljc_BB1_39
	cmp	cl, 34
	je	.Ljc_BB1_39
	movzx	ecx, cl
	cmp	ecx, 92
	je	.Ljc_BB1_39
	inc	r14
	cmp	r14, rax
	jne	.Ljc_BB1_32
	mov	r14, rax
	jmp	.Ljc_BB1_39
.Ljc_BB1_37:
	mov	rdi, r10
	mov	r14, r12
	jmp	.Ljc_BB1_77
.Ljc_BB1_38:
	rep		bsf	ecx, edx
	add	r14, rcx
.Ljc_BB1_39:
	cmp	r14, rax
	je	.Ljc_BB1_47
	cmp	byte ptr [r14], 34
	jne	.Ljc_BB1_47
	inc	r14
	mov	rax, r14
	sub	rax, r12
	mov	rcx, qword ptr [rbx + 24]
	sub	rcx, r8
	cmp	rax, rcx
	ja	.Ljc_BB1_3
	mov	rcx, qword ptr [rbx + 8]
	add	rcx, r8
	lea	rdx, [rax + r8]
	mov	qword ptr [rbx + 16], rdx
	cmp	rax, 8
	jb	.Ljc_BB1_102
	mov	r10, qword ptr [rsp + 16]
	je	.Ljc_BB1_46
	mov	edx, 8
.Ljc_BB1_45:
	mov	rsi, qword ptr [r12 + rdx - 8]
	mov	qword ptr [rcx + rdx - 8], rsi
	add	rdx, 8
	cmp	rdx, rax
	jb	.Ljc_BB1_45
.Ljc_BB1_46:
	mov	rdx, qword ptr [r12 + rax - 8]
	mov	qword ptr [rcx + rax - 8], rdx
	jmp	.Ljc_BB1_48
.Ljc_BB1_47:
	mov	rdi, rbx
	mov	rsi, r12
	call	.Ljc_escaped
	mov	r8, qword ptr [rsp + 32]
	mov	r14, rax
	test	rax, rax
	mov	r10, qword ptr [rsp + 16]
	je	.Ljc_BB1_4
.Ljc_BB1_48:
	mov	rax, qword ptr [rbx + 16]
	mov	r9, rax
	sub	r9, r8
	mov	rcx, r10
	mov	rsi, qword ptr [rsp + 40]
	sub	rcx, rsi
	cmp	rcx, 32
	jl	.Ljc_BB1_51
	mov	rdi, rbx
	mov	rdx, r10
	mov	rcx, qword ptr [rsp + 56]
	call	.Ljc_lookup_wide
	mov	r10, qword ptr [rsp + 16]
	mov	rdi, rax
	test	rax, rax
	js	.Ljc_BB1_4
	cmp	rdi, r10
	je	.Ljc_BB1_54
	jmp	.Ljc_BB1_55
.Ljc_BB1_51:
	mov	rcx, qword ptr [rbx + 8]
	movzx	edx, byte ptr [rcx + r8 + 1]
	mov	esi, edx
	shl	esi, 8
	or	rsi, rdx
	movzx	eax, byte ptr [rcx + rax - 2]
	mov	rcx, r9
	shl	rcx, 16
	add	rcx, r9
	add	rcx, rax
	add	rcx, rsi
	movabs	rax, -7046029254386353131
	imul	rcx, rax
	shr	rcx, 58
	mov	r12d, 1
	shl	r12, cl
	mov	rax, qword ptr [rsp + 64]
	bt	rax, rcx
	mov	rdi, r10
	jae	.Ljc_BB1_53
	mov	rcx, r8
	mov	rdi, rbx
	mov	rsi, qword ptr [rsp + 40]
	mov	rdx, r10
	mov	r8, r9
	call	.Ljc_lookup_small
	mov	r10, qword ptr [rsp + 16]
	mov	rdi, rax
.Ljc_BB1_53:
	or	qword ptr [rsp + 64], r12
	cmp	rdi, r10
	jne	.Ljc_BB1_55
.Ljc_BB1_54:
	mov	rax, qword ptr [rbx + 40]
	sub	rax, r10
	cmp	rax, 1
	jle	.Ljc_BB1_3
.Ljc_BB1_55:
	cmp	r14, rbp
	jae	.Ljc_BB1_64
	cmp	dword ptr [rbx + 56], 0
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI1_0]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI1_1]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI1_2]
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI1_3]
	movabs	r9, 4294977024
	mov	r8, qword ptr [rsp + 32]
	je	.Ljc_BB1_60
.Ljc_BB1_57:
	movzx	eax, byte ptr [r14]
	cmp	rax, 32
	ja	.Ljc_BB1_65
	bt	r15, rax
	jae	.Ljc_BB1_65
	inc	r14
	cmp	r14, rbp
	jne	.Ljc_BB1_57
	jmp	.Ljc_BB1_63
.Ljc_BB1_60:
	movzx	eax, byte ptr [r14]
	cmp	rax, 32
	ja	.Ljc_BB1_65
	bt	r9, rax
	jae	.Ljc_BB1_65
	inc	r14
	cmp	r14, rbp
	jne	.Ljc_BB1_60
.Ljc_BB1_63:
	mov	r14, rbp
	jmp	.Ljc_BB1_65
.Ljc_BB1_64:
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI1_0]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI1_1]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI1_2]
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI1_3]
	movabs	r9, 4294977024
	mov	r8, qword ptr [rsp + 32]
.Ljc_BB1_65:
	cmp	r14, rbp
	je	.Ljc_BB1_4
	cmp	byte ptr [r14], 58
	jne	.Ljc_BB1_4
	mov	rax, qword ptr [rbx + 16]
	cmp	rax, qword ptr [rbx + 24]
	je	.Ljc_BB1_3
	mov	rcx, qword ptr [rbx + 8]
	lea	rdx, [rax + 1]
	mov	qword ptr [rbx + 16], rdx
	mov	byte ptr [rcx + rax], 58
	inc	r14
	cmp	r14, rbp
	jae	.Ljc_BB1_77
	cmp	dword ptr [rbx + 56], 0
	je	.Ljc_BB1_73
.Ljc_BB1_70:
	movzx	eax, byte ptr [r14]
	cmp	rax, 32
	ja	.Ljc_BB1_77
	bt	r15, rax
	jae	.Ljc_BB1_77
	inc	r14
	cmp	r14, rbp
	jne	.Ljc_BB1_70
	jmp	.Ljc_BB1_76
.Ljc_BB1_73:
	movzx	eax, byte ptr [r14]
	cmp	rax, 32
	ja	.Ljc_BB1_77
	bt	r9, rax
	jae	.Ljc_BB1_77
	inc	r14
	cmp	r14, rbp
	jne	.Ljc_BB1_73
.Ljc_BB1_76:
	mov	r14, rbp
.Ljc_BB1_77:
	mov	rax, qword ptr [rbx]
	cmp	r14, rax
	je	.Ljc_BB1_4
	mov	r11, qword ptr [rbx + 16]
	movzx	ecx, byte ptr [r14]
	cmp	ecx, 123
	mov	qword ptr [rsp + 80], r11
	je	.Ljc_BB1_90
	cmp	ecx, 91
	je	.Ljc_BB1_90
	cmp	ecx, 34
	jne	.Ljc_BB1_91
	lea	r12, [r14 + 1]
	mov	rcx, rax
	sub	rcx, r12
	cmp	rcx, 16
	jl	.Ljc_BB1_84
.Ljc_BB1_82:
	movdqu	xmm0, xmmword ptr [r12]
	movdqa	xmm1, xmm4
	pcmpgtb	xmm1, xmm0
	movdqa	xmm2, xmm0
	pcmpeqb	xmm2, xmm5
	movdqa	xmm3, xmm0
	pcmpeqb	xmm3, xmm6
	por	xmm3, xmm2
	pcmpeqb	xmm0, xmm7
	por	xmm0, xmm1
	por	xmm0, xmm3
	pmovmskb	edx, xmm0
	test	edx, edx
	jne	.Ljc_BB1_104
	add	r12, 16
	add	rcx, -16
	cmp	rcx, 15
	jg	.Ljc_BB1_82
.Ljc_BB1_84:
	cmp	r12, rax
	jae	.Ljc_BB1_105
.Ljc_BB1_85:
	movzx	ecx, byte ptr [r12]
	lea	edx, [rcx - 127]
	cmp	dl, -95
	jb	.Ljc_BB1_105
	cmp	cl, 34
	je	.Ljc_BB1_105
	movzx	ecx, cl
	cmp	ecx, 92
	je	.Ljc_BB1_105
	inc	r12
	cmp	r12, rax
	jne	.Ljc_BB1_85
	mov	r12, rax
	jmp	.Ljc_BB1_105
.Ljc_BB1_90:
	mov	r13, rdi
	mov	rdi, rbx
	mov	rsi, r14
	mov	edx, dword ptr [rsp + 52]
	mov	rcx, r10
	call	.Ljc_compound
	jmp	.Ljc_BB1_114
.Ljc_BB1_91:
	lea	edx, [rcx - 48]
	cmp	dl, 9
	ja	.Ljc_BB1_100
	lea	r12, [r14 + 1]
	cmp	cl, 48
	setne	dl
	cmp	r12, rax
	setb	sil
	and	sil, dl
	cmp	sil, 1
	jne	.Ljc_BB1_96
.Ljc_BB1_93:
	movzx	edx, byte ptr [r12]
	add	dl, -58
	cmp	dl, -10
	jb	.Ljc_BB1_96
	inc	r12
	cmp	r12, rax
	jne	.Ljc_BB1_93
	mov	r12, rax
.Ljc_BB1_96:
	mov	rdx, r12
	sub	rdx, r14
	cmp	rdx, 19
	jg	.Ljc_BB1_100
	cmp	r12, rax
	je	.Ljc_BB1_142
	movzx	eax, byte ptr [r12]
	add	eax, -46
	cmp	eax, 55
	ja	.Ljc_BB1_142
	movabs	rsi, 36028797027352577
	bt	rsi, rax
	jae	.Ljc_BB1_142
.Ljc_BB1_100:
	cmp	cl, 10
	je	.Ljc_BB1_4
	mov	r13, rdi
	mov	rdi, rbx
	mov	rsi, r14
	call	.Ljc_other_scalar
	jmp	.Ljc_BB1_114
.Ljc_BB1_102:
	cmp	rax, 4
	mov	r10, qword ptr [rsp + 16]
	jb	.Ljc_BB1_138
	mov	edx, dword ptr [r12]
	mov	dword ptr [rcx], edx
	mov	edx, dword ptr [r12 + rax - 4]
	mov	dword ptr [rcx + rax - 4], edx
	jmp	.Ljc_BB1_48
.Ljc_BB1_104:
	rep		bsf	ecx, edx
	add	r12, rcx
.Ljc_BB1_105:
	cmp	r12, rax
	je	.Ljc_BB1_113
	cmp	byte ptr [r12], 34
	jne	.Ljc_BB1_113
	inc	r12
	mov	rax, r12
	sub	rax, r14
	mov	rcx, qword ptr [rbx + 24]
	sub	rcx, r11
	cmp	rax, rcx
	ja	.Ljc_BB1_3
	mov	rcx, qword ptr [rbx + 8]
	add	rcx, r11
	lea	rdx, [rax + r11]
	mov	qword ptr [rbx + 16], rdx
	cmp	rax, 8
	jb	.Ljc_BB1_140
	mov	r13, rdi
	mov	r10, qword ptr [rsp + 16]
	mov	r8, qword ptr [rsp + 32]
	je	.Ljc_BB1_112
	mov	edx, 8
.Ljc_BB1_111:
	mov	rsi, qword ptr [r14 + rdx - 8]
	mov	qword ptr [rcx + rdx - 8], rsi
	add	rdx, 8
	cmp	rdx, rax
	jb	.Ljc_BB1_111
.Ljc_BB1_112:
	mov	rdx, qword ptr [r14 + rax - 8]
	mov	qword ptr [rcx + rax - 8], rdx
	jmp	.Ljc_BB1_153
.Ljc_BB1_113:
	mov	r13, rdi
	mov	rdi, rbx
	mov	rsi, r14
	call	.Ljc_escaped
.Ljc_BB1_114:
	mov	r12, rax
	test	rax, rax
	movzx	edi, byte ptr [rsp + 14]
	mov	r10, qword ptr [rsp + 16]
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI1_0]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI1_1]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI1_2]
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI1_3]
	movabs	r9, 4294977024
	mov	r8, qword ptr [rsp + 32]
	je	.Ljc_BB1_4
	cmp	dil, 123
	jne	.Ljc_BB1_117
.Ljc_BB1_116:
	cmp	r13, r10
	mov	eax, dword ptr [rsp + 28]
	mov	ecx, 1
	cmovne	eax, ecx
	mov	dword ptr [rsp + 28], eax
	lea	rax, [r10 + 2]
	cmove	r10, rax
	mov	rax, qword ptr [rbx + 32]
	mov	qword ptr [rax + 8*r13], r8
	mov	rax, qword ptr [rbx + 16]
	mov	rcx, qword ptr [rbx + 32]
	shl	rax, 32
	not	r8
	mov	rdx, qword ptr [rsp + 80]
	add	rdx, r8
	or	rdx, rax
	mov	qword ptr [rcx + 8*r13 + 8], rdx
.Ljc_BB1_117:
	movzx	r13d, byte ptr [rsp + 15]
	cmp	r12, rbp
	jae	.Ljc_BB1_126
	cmp	dword ptr [rbx + 56], 0
	je	.Ljc_BB1_122
.Ljc_BB1_119:
	movzx	eax, byte ptr [r12]
	cmp	rax, 32
	ja	.Ljc_BB1_126
	bt	r15, rax
	jae	.Ljc_BB1_126
	inc	r12
	cmp	r12, rbp
	jne	.Ljc_BB1_119
	jmp	.Ljc_BB1_125
.Ljc_BB1_122:
	movzx	eax, byte ptr [r12]
	cmp	rax, 32
	ja	.Ljc_BB1_126
	bt	r9, rax
	jae	.Ljc_BB1_126
	inc	r12
	cmp	r12, rbp
	jne	.Ljc_BB1_122
.Ljc_BB1_125:
	mov	r12, rbp
.Ljc_BB1_126:
	cmp	r12, rbp
	je	.Ljc_BB1_4
	movzx	eax, byte ptr [r12]
	cmp	al, r13b
	je	.Ljc_BB1_156
	cmp	al, 44
	jne	.Ljc_BB1_4
	mov	rax, qword ptr [rbx + 16]
	cmp	rax, qword ptr [rbx + 24]
	je	.Ljc_BB1_3
	mov	rcx, qword ptr [rbx + 8]
	lea	rdx, [rax + 1]
	mov	qword ptr [rbx + 16], rdx
	mov	byte ptr [rcx + rax], 44
	inc	r12
	cmp	r12, rbp
	jae	.Ljc_BB1_24
	cmp	dword ptr [rbx + 56], 0
	je	.Ljc_BB1_135
.Ljc_BB1_132:
	movzx	eax, byte ptr [r12]
	cmp	rax, 32
	ja	.Ljc_BB1_24
	bt	r15, rax
	jae	.Ljc_BB1_24
	inc	r12
	cmp	r12, rbp
	jne	.Ljc_BB1_132
	jmp	.Ljc_BB1_23
.Ljc_BB1_135:
	movzx	eax, byte ptr [r12]
	cmp	rax, 32
	ja	.Ljc_BB1_24
	bt	r9, rax
	jae	.Ljc_BB1_24
	inc	r12
	cmp	r12, rbp
	jne	.Ljc_BB1_135
	jmp	.Ljc_BB1_23
.Ljc_BB1_138:
	cmp	r14, r12
	je	.Ljc_BB1_48
	movzx	edx, byte ptr [r12]
	mov	byte ptr [rcx], dl
	mov	rdx, rax
	shr	rdx
	movzx	esi, byte ptr [r12 + rdx]
	mov	byte ptr [rcx + rdx], sil
	movzx	edx, byte ptr [r12 + rax - 1]
	mov	byte ptr [rcx + rax - 1], dl
	jmp	.Ljc_BB1_48
.Ljc_BB1_140:
	cmp	rax, 4
	mov	r10, qword ptr [rsp + 16]
	mov	r8, qword ptr [rsp + 32]
	mov	r13, rdi
	jb	.Ljc_BB1_148
	mov	edx, dword ptr [r14]
	mov	dword ptr [rcx], edx
	mov	edx, dword ptr [r14 + rax - 4]
	mov	dword ptr [rcx + rax - 4], edx
	jmp	.Ljc_BB1_153
.Ljc_BB1_142:
	mov	rax, qword ptr [rbx + 24]
	sub	rax, r11
	cmp	rdx, rax
	ja	.Ljc_BB1_3
	mov	rax, qword ptr [rbx + 8]
	add	rax, r11
	lea	rcx, [rdx + r11]
	mov	qword ptr [rbx + 16], rcx
	mov	r13, rdi
	cmp	rdx, 8
	jb	.Ljc_BB1_150
	je	.Ljc_BB1_147
	mov	ecx, 8
.Ljc_BB1_146:
	mov	rsi, qword ptr [r14 + rcx - 8]
	mov	qword ptr [rax + rcx - 8], rsi
	add	rcx, 8
	cmp	rcx, rdx
	jb	.Ljc_BB1_146
.Ljc_BB1_147:
	mov	rcx, qword ptr [r14 + rdx - 8]
	mov	qword ptr [rax + rdx - 8], rcx
	jmp	.Ljc_BB1_153
.Ljc_BB1_148:
	cmp	r12, r14
	je	.Ljc_BB1_153
	movzx	edx, byte ptr [r14]
	mov	byte ptr [rcx], dl
	mov	rdx, rax
	shr	rdx
	movzx	esi, byte ptr [r14 + rdx]
	mov	byte ptr [rcx + rdx], sil
	movzx	edx, byte ptr [r14 + rax - 1]
	mov	byte ptr [rcx + rax - 1], dl
	jmp	.Ljc_BB1_153
.Ljc_BB1_150:
	cmp	rdx, 4
	jb	.Ljc_BB1_152
	mov	ecx, dword ptr [r14]
	mov	dword ptr [rax], ecx
	mov	ecx, dword ptr [r14 + rdx - 4]
	mov	dword ptr [rax + rdx - 4], ecx
	jmp	.Ljc_BB1_153
.Ljc_BB1_152:
	movzx	ecx, byte ptr [r14]
	mov	byte ptr [rax], cl
	mov	rcx, rdx
	shr	rcx
	movzx	esi, byte ptr [r14 + rcx]
	mov	byte ptr [rax + rcx], sil
	movzx	ecx, byte ptr [r14 + rdx - 1]
	mov	byte ptr [rax + rdx - 1], cl
.Ljc_BB1_153:
	movzx	edi, byte ptr [rsp + 14]
	cmp	dil, 123
	je	.Ljc_BB1_116
	jmp	.Ljc_BB1_117
.Ljc_BB1_156:
	mov	rax, qword ptr [rsp + 56]
	mov	qword ptr [rbx + 40], rax
	cmp	dil, 123
	jne	.Ljc_BB1_161
	cmp	dword ptr [rsp + 28], 0
	jne	.Ljc_BB1_160
	cmp	dword ptr [rbx + 60], 0
	je	.Ljc_BB1_161
	mov	rax, r10
	sub	rax, qword ptr [rsp + 40]
	cmp	rax, 3
	jl	.Ljc_BB1_161
.Ljc_BB1_160:
	mov	rdi, rbx
	mov	rsi, qword ptr [rsp + 40]
	mov	rdx, r10
	mov	rcx, qword ptr [rsp + 72]
	call	.Ljc_gather
	test	eax, eax
	je	.Ljc_BB1_4
.Ljc_BB1_161:
	mov	rax, qword ptr [rbx + 16]
	cmp	rax, qword ptr [rbx + 24]
	je	.Ljc_BB1_3
	mov	rcx, qword ptr [rbx + 8]
	lea	rdx, [rax + 1]
	mov	qword ptr [rbx + 16], rdx
	mov	byte ptr [rcx + rax], r13b
	jmp	.Ljc_BB1_21
.Ljc_func_end1:
.Ljc_copy:
	mov	r9, qword ptr [rdi + 16]
	mov	rax, qword ptr [rdi + 24]
	sub	rax, r9
	cmp	rdx, rax
	jbe	.Ljc_BB2_2
	mov	qword ptr [rdi + 48], 28
	xor	eax, eax
	ret
.Ljc_BB2_2:
	mov	r10, qword ptr [rdi + 8]
	lea	rcx, [r10 + r9]
	lea	rax, [r9 + rdx]
	mov	qword ptr [rdi + 16], rax
	cmp	rdx, 8
	jb	.Ljc_BB2_12
	je	.Ljc_BB2_9
	lea	rdi, [rdx - 9]
	mov	r8, rdi
	shr	r8, 3
	inc	r8
	mov	eax, r8d
	and	eax, 3
	cmp	rdi, 24
	jae	.Ljc_BB2_10
	mov	r8d, 8
	xor	edi, edi
	jmp	.Ljc_BB2_8
.Ljc_BB2_12:
	cmp	rdx, 4
	jb	.Ljc_BB2_14
	mov	eax, dword ptr [rsi]
	mov	dword ptr [rcx], eax
	mov	eax, dword ptr [rsi + rdx - 4]
	mov	dword ptr [rcx + rdx - 4], eax
	mov	eax, 1
	ret
.Ljc_BB2_14:
	mov	eax, 1
	test	rdx, rdx
	je	.Ljc_BB2_16
	movzx	edi, byte ptr [rsi]
	mov	byte ptr [rcx], dil
	mov	rdi, rdx
	shr	rdi
	movzx	r8d, byte ptr [rsi + rdi]
	mov	byte ptr [rcx + rdi], r8b
	movzx	esi, byte ptr [rsi + rdx - 1]
	mov	byte ptr [rcx + rdx - 1], sil
.Ljc_BB2_16:
	ret
.Ljc_BB2_10:
	and	r8, -4
	add	r9, r10
	add	r9, 24
	xor	edi, edi
.Ljc_BB2_11:
	mov	r10, qword ptr [rsi + rdi]
	mov	qword ptr [r9 + rdi - 24], r10
	mov	r10, qword ptr [rsi + rdi + 8]
	mov	qword ptr [r9 + rdi - 16], r10
	mov	r10, qword ptr [rsi + rdi + 16]
	mov	qword ptr [r9 + rdi - 8], r10
	mov	r10, qword ptr [rsi + rdi + 24]
	mov	qword ptr [r9 + rdi], r10
	add	rdi, 32
	add	r8, -4
	jne	.Ljc_BB2_11
	test	rax, rax
	je	.Ljc_BB2_9
	lea	r8, [rdi + 8]
.Ljc_BB2_8:
	mov	r9, qword ptr [rsi + rdi]
	mov	qword ptr [rcx + rdi], r9
	mov	rdi, r8
	add	r8, 8
	dec	rax
	jne	.Ljc_BB2_8
.Ljc_BB2_9:
	mov	rax, qword ptr [rsi + rdx - 8]
	mov	qword ptr [rcx + rdx - 8], rax
	mov	eax, 1
	ret
.Ljc_func_end2:
.Ljc_other_scalar:
	push	r14
	push	rbx
	sub	rsp, 312
	mov	rbx, rsi
	mov	r14, rdi
	mov	rax, qword ptr [rdi]
	sub	rax, rsi
	mov	qword ptr [rsp], rsi
	mov	qword ptr [rsp + 8], 0
	mov	qword ptr [rsp + 16], rax
	xorps	xmm0, xmm0
	movups	xmmword ptr [rsp + 24], xmm0
	movups	xmmword ptr [rsp + 40], xmm0
	mov	rdi, rsp
	xor	esi, esi
	call	.Ljc_skip
	test	eax, eax
	je	.Ljc_BB3_2
	mov	rax, qword ptr [rsp + 48]
	mov	qword ptr [r14 + 48], rax
	jmp	.Ljc_BB3_19
.Ljc_BB3_2:
	mov	rax, qword ptr [rsp + 8]
	mov	rsi, qword ptr [r14 + 16]
	mov	rcx, qword ptr [r14 + 24]
	sub	rcx, rsi
	cmp	rax, rcx
	jbe	.Ljc_BB3_3
	mov	qword ptr [r14 + 48], 28
.Ljc_BB3_19:
	xor	ebx, ebx
.Ljc_BB3_20:
	mov	rax, rbx
	add	rsp, 312
	pop	rbx
	pop	r14
	ret
.Ljc_BB3_3:
	mov	r8, qword ptr [r14 + 8]
	lea	rcx, [r8 + rsi]
	lea	rdx, [rsi + rax]
	mov	qword ptr [r14 + 16], rdx
	cmp	rax, 8
	jb	.Ljc_BB3_13
	je	.Ljc_BB3_10
	lea	r9, [rax - 9]
	mov	rdi, r9
	shr	rdi, 3
	inc	rdi
	mov	edx, edi
	and	edx, 3
	cmp	r9, 24
	jae	.Ljc_BB3_11
	mov	edi, 8
	xor	esi, esi
	jmp	.Ljc_BB3_9
.Ljc_BB3_13:
	cmp	rax, 4
	jb	.Ljc_BB3_15
	mov	edx, dword ptr [rbx]
	mov	dword ptr [rcx], edx
	mov	edx, dword ptr [rbx + rax - 4]
	mov	dword ptr [rcx + rax - 4], edx
	add	rbx, rax
	jmp	.Ljc_BB3_20
.Ljc_BB3_15:
	test	rax, rax
	je	.Ljc_BB3_17
	movzx	edx, byte ptr [rbx]
	mov	byte ptr [rcx], dl
	mov	rdx, rax
	shr	rdx
	movzx	esi, byte ptr [rbx + rdx]
	mov	byte ptr [rcx + rdx], sil
	movzx	edx, byte ptr [rbx + rax - 1]
	mov	byte ptr [rcx + rax - 1], dl
.Ljc_BB3_17:
	add	rbx, rax
	jmp	.Ljc_BB3_20
.Ljc_BB3_11:
	and	rdi, -4
	add	r8, rsi
	add	r8, 24
	xor	esi, esi
.Ljc_BB3_12:
	mov	r9, qword ptr [rbx + rsi]
	mov	qword ptr [r8 + rsi - 24], r9
	mov	r9, qword ptr [rbx + rsi + 8]
	mov	qword ptr [r8 + rsi - 16], r9
	mov	r9, qword ptr [rbx + rsi + 16]
	mov	qword ptr [r8 + rsi - 8], r9
	mov	r9, qword ptr [rbx + rsi + 24]
	mov	qword ptr [r8 + rsi], r9
	add	rsi, 32
	add	rdi, -4
	jne	.Ljc_BB3_12
	test	rdx, rdx
	je	.Ljc_BB3_10
	lea	rdi, [rsi + 8]
.Ljc_BB3_9:
	mov	r8, qword ptr [rbx + rsi]
	mov	qword ptr [rcx + rsi], r8
	mov	rsi, rdi
	add	rdi, 8
	dec	rdx
	jne	.Ljc_BB3_9
.Ljc_BB3_10:
	mov	rdx, qword ptr [rbx + rax - 8]
	mov	qword ptr [rcx + rax - 8], rdx
	add	rbx, rax
	jmp	.Ljc_BB3_20
.Ljc_func_end3:
.Ljc_escaped:
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	sub	rsp, 328
	mov	r14, rdi
	mov	rax, qword ptr [rdi]
	sub	rax, rsi
	mov	qword ptr [rsp + 16], rsi
	mov	qword ptr [rsp + 24], 0
	mov	qword ptr [rsp + 32], rax
	xorps	xmm0, xmm0
	movups	xmmword ptr [rsp + 40], xmm0
	movups	xmmword ptr [rsp + 56], xmm0
	mov	rax, qword ptr [rdi + 16]
	cmp	rax, qword ptr [rdi + 24]
	jne	.Ljc_BB4_2
.Ljc_BB4_1:
	mov	qword ptr [r14 + 48], 28
	jmp	.Ljc_BB4_4
.Ljc_BB4_2:
	mov	rbp, rsi
	mov	rcx, qword ptr [r14 + 8]
	lea	rdx, [rax + 1]
	mov	qword ptr [r14 + 16], rdx
	mov	byte ptr [rcx + rax], 34
	mov	r12, qword ptr [r14 + 8]
	mov	r13, qword ptr [r14 + 16]
	lea	rbx, [r12 + r13]
	mov	r15, qword ptr [r14 + 24]
	sub	r15, r13
	lea	rdi, [rsp + 16]
	lea	rcx, [rsp + 8]
	mov	rsi, rbx
	mov	rdx, r15
	call	.Ljc_string
	test	eax, eax
	je	.Ljc_BB4_6
	mov	rax, qword ptr [rsp + 64]
	mov	qword ptr [r14 + 48], rax
.Ljc_BB4_4:
	xor	eax, eax
.Ljc_BB4_5:
	add	rsp, 328
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	ret
.Ljc_BB4_6:
	mov	rcx, qword ptr [rsp + 8]
	test	rcx, rcx
	je	.Ljc_BB4_18
	xor	esi, esi
	mov	edi, 14080
	mov	rdx, rcx
	mov	rax, rbp
	jmp	.Ljc_BB4_9
.Ljc_BB4_8:
	inc	rsi
	cmp	rcx, rsi
	je	.Ljc_BB4_19
.Ljc_BB4_9:
	movzx	r10d, byte ptr [rbx + rsi]
	movzx	r9d, r10b
	cmp	r10b, 32
	jae	.Ljc_BB4_12
	mov	r8d, 5
	cmp	r10b, 13
	ja	.Ljc_BB4_16
	bt	edi, r9d
	jb	.Ljc_BB4_15
	jmp	.Ljc_BB4_16
.Ljc_BB4_12:
	cmp	r10b, 34
	je	.Ljc_BB4_15
	cmp	r9d, 92
	je	.Ljc_BB4_15
	mov	r8d, 5
	cmp	r9d, 127
	jne	.Ljc_BB4_8
	jmp	.Ljc_BB4_16
.Ljc_BB4_15:
	mov	r8d, 1
.Ljc_BB4_16:
	mov	r9, r15
	sub	r9, rdx
	cmp	r8, r9
	ja	.Ljc_BB4_1
	add	rdx, r8
	jmp	.Ljc_BB4_8
.Ljc_BB4_18:
	xor	edx, edx
	mov	rax, rbp
.Ljc_BB4_19:
	cmp	rdx, r15
	je	.Ljc_BB4_1
	mov	rsi, qword ptr [r14 + 16]
	add	rsi, rdx
	inc	rsi
	mov	qword ptr [r14 + 16], rsi
	mov	byte ptr [rbx + rdx], 34
	cmp	rdx, rcx
	jbe	.Ljc_BB4_40
	lea	rsi, [r12 + r13]
	dec	rsi
	jmp	.Ljc_BB4_25
.Ljc_BB4_22:
	mov	dil, 98
.Ljc_BB4_23:
	mov	byte ptr [rbx + rdx - 1], dil
	mov	dil, 92
	mov	r8, -2
.Ljc_BB4_24:
	dec	rcx
	add	rdx, r8
	mov	byte ptr [rbx + rdx], dil
	cmp	rdx, rcx
	jbe	.Ljc_BB4_40
.Ljc_BB4_25:
	movzx	edi, byte ptr [rsi + rcx]
	movzx	r8d, dil
	cmp	r8d, 11
	jle	.Ljc_BB4_30
	cmp	r8d, 33
	jg	.Ljc_BB4_34
	cmp	r8d, 12
	je	.Ljc_BB4_38
	cmp	r8d, 13
	jne	.Ljc_BB4_36
	mov	dil, 114
	jmp	.Ljc_BB4_23
.Ljc_BB4_30:
	cmp	r8d, 8
	je	.Ljc_BB4_22
	cmp	r8d, 9
	je	.Ljc_BB4_39
	cmp	r8d, 10
	jne	.Ljc_BB4_36
	mov	dil, 110
	jmp	.Ljc_BB4_23
.Ljc_BB4_34:
	cmp	r8d, 34
	je	.Ljc_BB4_23
	cmp	r8d, 92
	je	.Ljc_BB4_23
.Ljc_BB4_36:
	cmp	dil, 32
	setae	r9b
	cmp	dil, 127
	setne	r10b
	mov	r8, -1
	test	r9b, r10b
	jne	.Ljc_BB4_24
	mov	r8d, edi
	and	r8b, 15
	lea	r9d, [r8 + 48]
	lea	r10d, [r8 + 87]
	cmp	r8b, 10
	movzx	r8d, r9b
	movzx	r9d, r10b
	cmovb	r9d, r8d
	mov	byte ptr [rbx + rdx - 1], r9b
	shr	dil, 4
	or	dil, 48
	mov	byte ptr [rbx + rdx - 2], dil
	mov	byte ptr [rbx + rdx - 3], 48
	mov	word ptr [rbx + rdx - 5], 12405
	mov	dil, 92
	mov	r8, -6
	jmp	.Ljc_BB4_24
.Ljc_BB4_38:
	mov	dil, 102
	jmp	.Ljc_BB4_23
.Ljc_BB4_39:
	mov	dil, 116
	jmp	.Ljc_BB4_23
.Ljc_BB4_40:
	add	rax, qword ptr [rsp + 24]
	jmp	.Ljc_BB4_5
.Ljc_func_end4:
.Ljc_string:
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	sub	rsp, 24
	mov	rax, qword ptr [rdi + 8]
	mov	r10, qword ptr [rdi + 16]
	inc	rax
	mov	qword ptr [rdi + 8], rax
	cmp	rax, r10
	jae	.Ljc_BB5_71
	lea	r12, [rsi + 3]
	xor	r15d, r15d
	movabs	r13, 288230376151719937
	lea	r14, [rsp + 4]
	mov	ebp, 143
	jmp	.Ljc_BB5_3
.Ljc_BB5_2:
	add	r15, rax
	mov	rax, qword ptr [rdi + 8]
	mov	r10, qword ptr [rdi + 16]
	cmp	rax, r10
	jae	.Ljc_BB5_71
.Ljc_BB5_3:
	mov	r8, qword ptr [rdi]
	movzx	r11d, byte ptr [r8 + rax]
	cmp	r11b, 34
	je	.Ljc_BB5_73
	cmp	r11b, 31
	jbe	.Ljc_BB5_74
	add	r8, rax
	cmp	r11b, 92
	jne	.Ljc_BB5_17
	sub	r10, rax
	cmp	r10, 1
	jbe	.Ljc_BB5_74
	movzx	r8d, byte ptr [r8 + 1]
	add	rax, 2
	mov	qword ptr [rdi + 8], rax
	movzx	eax, r8b
	cmp	eax, 101
	jle	.Ljc_BB5_19
	cmp	eax, 113
	jle	.Ljc_BB5_25
	cmp	eax, 114
	je	.Ljc_BB5_36
	cmp	eax, 116
	je	.Ljc_BB5_35
	cmp	eax, 117
	jne	.Ljc_BB5_74
	mov	qword ptr [rsp + 8], r12
	mov	rbx, rsi
	mov	r13, rdx
	mov	r12, rcx
	mov	rbp, rdi
	mov	rsi, r14
	call	.Ljc_hex4
	test	eax, eax
	jne	.Ljc_BB5_81
	mov	r14d, dword ptr [rsp + 4]
	mov	eax, r14d
	and	eax, -1024
	cmp	eax, 55296
	je	.Ljc_BB5_60
	cmp	eax, 56320
	mov	rdi, rbp
	je	.Ljc_BB5_83
	mov	rcx, r12
	mov	rdx, r13
	mov	rsi, rbx
	cmp	r14d, 127
	ja	.Ljc_BB5_67
	mov	byte ptr [rsp], r14b
	mov	r10d, 1
	mov	r12, qword ptr [rsp + 8]
	movabs	r13, 288230376151719937
	lea	r14, [rsp + 4]
	mov	ebp, 143
	jmp	.Ljc_BB5_39
.Ljc_BB5_17:
	test	r11b, r11b
	js	.Ljc_BB5_22
	mov	byte ptr [rsp], r11b
	inc	rax
	mov	qword ptr [rdi + 8], rax
	jmp	.Ljc_BB5_38
.Ljc_BB5_19:
	lea	r9d, [rax - 34]
	cmp	r9d, 58
	ja	.Ljc_BB5_33
	bt	r13, r9
	jae	.Ljc_BB5_33
	mov	byte ptr [rsp], r8b
	jmp	.Ljc_BB5_38
.Ljc_BB5_22:
	sub	r10, rax
	lea	r9d, [r11 + 62]
	cmp	r9b, 29
	ja	.Ljc_BB5_28
	cmp	r10, 1
	jbe	.Ljc_BB5_79
	mov	r10d, 2
	mov	ebx, 1
	jmp	.Ljc_BB5_54
.Ljc_BB5_25:
	cmp	eax, 102
	je	.Ljc_BB5_37
	cmp	eax, 110
	jne	.Ljc_BB5_74
	mov	byte ptr [rsp], 10
	jmp	.Ljc_BB5_38
.Ljc_BB5_28:
	mov	ebx, r11d
	and	bl, -16
	cmp	bl, -32
	jne	.Ljc_BB5_48
	cmp	r10, 3
	jb	.Ljc_BB5_79
	xor	ebp, ebp
	cmp	r11b, -32
	sete	bpl
	or	ebp, 4
	shl	ebp, 5
	xor	r10d, r10d
	cmp	r11b, -19
	setne	bl
	movzx	r11d, byte ptr [r8 + 1]
	cmp	ebp, r11d
	mov	ebp, 143
	ja	.Ljc_BB5_79
	mov	r10b, bl
	shl	r10d, 5
	or	r10d, 159
	cmp	r10d, r11d
	jb	.Ljc_BB5_79
	mov	r10d, 3
	mov	r11b, 1
	mov	ebx, 2
	jmp	.Ljc_BB5_55
.Ljc_BB5_33:
	cmp	eax, 98
	jne	.Ljc_BB5_74
	mov	byte ptr [rsp], 8
	jmp	.Ljc_BB5_38
.Ljc_BB5_35:
	mov	byte ptr [rsp], 9
	jmp	.Ljc_BB5_38
.Ljc_BB5_36:
	mov	byte ptr [rsp], 13
	jmp	.Ljc_BB5_38
.Ljc_BB5_37:
	mov	byte ptr [rsp], 12
.Ljc_BB5_38:
	mov	r10d, 1
.Ljc_BB5_39:
	mov	eax, r10d
	test	rsi, rsi
	je	.Ljc_BB5_2
	mov	r8, rdx
	sub	r8, r15
	cmp	r8, rax
	jb	.Ljc_BB5_76
	mov	r8d, eax
	and	r8d, 3
	cmp	eax, 4
	jae	.Ljc_BB5_43
	xor	r9d, r9d
	jmp	.Ljc_BB5_46
.Ljc_BB5_43:
	mov	r10d, eax
	and	r10d, -4
	lea	r11, [r12 + r15]
	xor	r9d, r9d
.Ljc_BB5_44:
	movzx	ebx, byte ptr [rsp + r9]
	mov	byte ptr [r11 + r9 - 3], bl
	movzx	ebx, byte ptr [rsp + r9 + 1]
	mov	byte ptr [r11 + r9 - 2], bl
	movzx	ebx, byte ptr [rsp + r9 + 2]
	mov	byte ptr [r11 + r9 - 1], bl
	movzx	ebx, byte ptr [rsp + r9 + 3]
	mov	byte ptr [r11 + r9], bl
	add	r9, 4
	cmp	r10, r9
	jne	.Ljc_BB5_44
	test	r8, r8
	je	.Ljc_BB5_2
.Ljc_BB5_46:
	lea	r10, [rsi + r15]
	add	r10, r9
	add	r9, rsp
	xor	r11d, r11d
.Ljc_BB5_47:
	movzx	ebx, byte ptr [r9 + r11]
	mov	byte ptr [r10 + r11], bl
	inc	r11
	cmp	r8, r11
	jne	.Ljc_BB5_47
	jmp	.Ljc_BB5_2
.Ljc_BB5_48:
	cmp	r10, 4
	jb	.Ljc_BB5_79
	lea	r10d, [r11 + 11]
	cmp	r10b, -5
	jb	.Ljc_BB5_79
	xor	ebx, ebx
	cmp	r11b, -16
	sete	bl
	or	ebx, 8
	shl	ebx, 4
	cmp	r11b, -12
	mov	r10d, 191
	cmove	r10d, ebp
	movzx	r11d, byte ptr [r8 + 1]
	cmp	ebx, r11d
	ja	.Ljc_BB5_79
	cmp	r10d, r11d
	jb	.Ljc_BB5_79
	cmp	byte ptr [r8 + 2], -65
	jg	.Ljc_BB5_79
	mov	r10d, 4
	mov	ebx, 3
.Ljc_BB5_54:
	xor	r11d, r11d
.Ljc_BB5_55:
	cmp	byte ptr [r8 + rbx], -65
	jg	.Ljc_BB5_79
	movzx	ebx, byte ptr [r8]
	mov	byte ptr [rsp], bl
	movzx	ebx, byte ptr [r8 + 1]
	mov	byte ptr [rsp + 1], bl
	cmp	r9b, 30
	jb	.Ljc_BB5_59
	movzx	r9d, byte ptr [r8 + 2]
	mov	byte ptr [rsp + 2], r9b
	test	r11b, r11b
	jne	.Ljc_BB5_59
	movzx	r8d, byte ptr [r8 + 3]
	mov	byte ptr [rsp + 3], r8b
.Ljc_BB5_59:
	mov	r8d, r10d
	add	rax, r8
	mov	qword ptr [rdi + 8], rax
	jmp	.Ljc_BB5_39
.Ljc_BB5_60:
	mov	rdi, rbp
	mov	rax, qword ptr [rbp + 8]
	mov	rcx, qword ptr [rbp + 16]
	sub	rcx, rax
	cmp	rcx, 2
	jb	.Ljc_BB5_83
	mov	rcx, qword ptr [rdi]
	cmp	byte ptr [rcx + rax], 92
	jne	.Ljc_BB5_83
	cmp	byte ptr [rcx + rax + 1], 117
	jne	.Ljc_BB5_83
	add	rax, 2
	mov	qword ptr [rdi + 8], rax
	lea	rsi, [rsp + 20]
	call	.Ljc_hex4
	test	eax, eax
	jne	.Ljc_BB5_81
	mov	eax, dword ptr [rsp + 20]
	lea	ecx, [rax - 57344]
	cmp	ecx, -1025
	jbe	.Ljc_BB5_87
	shl	r14d, 10
	add	r14d, eax
	add	r14d, -56613888
	mov	dword ptr [rsp + 4], r14d
	mov	rdi, rbp
	mov	rcx, r12
	mov	rdx, r13
	mov	rsi, rbx
	mov	r12, qword ptr [rsp + 8]
	movabs	r13, 288230376151719937
	mov	ebp, 143
.Ljc_BB5_66:
	mov	eax, r14d
	shr	eax, 18
	or	al, -16
	mov	byte ptr [rsp], al
	mov	eax, r14d
	shr	eax, 12
	and	al, 63
	or	al, -128
	mov	byte ptr [rsp + 1], al
	mov	eax, r14d
	shr	eax, 6
	and	al, 63
	or	al, -128
	mov	byte ptr [rsp + 2], al
	and	r14b, 63
	or	r14b, -128
	mov	byte ptr [rsp + 3], r14b
	mov	r10d, 4
	lea	r14, [rsp + 4]
	jmp	.Ljc_BB5_39
.Ljc_BB5_67:
	cmp	r14d, 2047
	mov	r12, qword ptr [rsp + 8]
	movabs	r13, 288230376151719937
	mov	ebp, 143
	ja	.Ljc_BB5_69
	mov	eax, r14d
	shr	eax, 6
	or	al, -64
	mov	byte ptr [rsp], al
	and	r14b, 63
	or	r14b, -128
	mov	byte ptr [rsp + 1], r14b
	mov	r10d, 2
	lea	r14, [rsp + 4]
	jmp	.Ljc_BB5_39
.Ljc_BB5_69:
	cmp	r14d, 65535
	ja	.Ljc_BB5_66
	mov	eax, r14d
	shr	eax, 12
	or	al, -32
	mov	byte ptr [rsp], al
	mov	eax, r14d
	shr	eax, 6
	and	al, 63
	or	al, -128
	mov	byte ptr [rsp + 1], al
	and	r14b, 63
	or	r14b, -128
	mov	byte ptr [rsp + 2], r14b
	mov	r10d, 3
	lea	r14, [rsp + 4]
	jmp	.Ljc_BB5_39
.Ljc_BB5_71:
	mov	eax, 1
	cmp	qword ptr [rdi + 48], 0
	jne	.Ljc_BB5_82
	mov	qword ptr [rdi + 48], 22
	jmp	.Ljc_BB5_82
.Ljc_BB5_74:
	cmp	qword ptr [rdi + 48], 0
	jne	.Ljc_BB5_81
	mov	qword ptr [rdi + 48], 22
	jmp	.Ljc_BB5_81
.Ljc_BB5_73:
	inc	rax
	mov	qword ptr [rdi + 8], rax
	mov	qword ptr [rcx], r15
	xor	eax, eax
	jmp	.Ljc_BB5_82
.Ljc_BB5_76:
	cmp	qword ptr [rdi + 48], 0
	jne	.Ljc_BB5_81
	mov	qword ptr [rdi + 48], 28
	jmp	.Ljc_BB5_81
.Ljc_BB5_79:
	cmp	qword ptr [rdi + 48], 0
	jne	.Ljc_BB5_81
	mov	qword ptr [rdi + 48], 84
	jmp	.Ljc_BB5_81
.Ljc_BB5_83:
	cmp	qword ptr [rdi + 48], 0
	jne	.Ljc_BB5_81
.Ljc_BB5_86:
	mov	qword ptr [rbp + 48], 22
.Ljc_BB5_81:
	mov	eax, 1
.Ljc_BB5_82:
	add	rsp, 24
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	ret
.Ljc_BB5_87:
	cmp	qword ptr [rbp + 48], 0
	jne	.Ljc_BB5_81
	jmp	.Ljc_BB5_86
.Ljc_func_end5:
.Ljc_hex4:
	mov	rax, qword ptr [rdi + 8]
	mov	rcx, qword ptr [rdi + 16]
	sub	rcx, rax
	cmp	rcx, 4
	jae	.Ljc_BB6_1
	mov	eax, 1
	cmp	qword ptr [rdi + 48], 0
	je	.Ljc_BB6_7
	ret
.Ljc_BB6_1:
	push	rbp
	push	r14
	push	rbx
	mov	r9, qword ptr [rdi]
	movzx	edx, byte ptr [r9 + rax]
	lea	r10d, [rdx - 48]
	mov	ecx, -48
	mov	r8d, -48
	cmp	r10b, 10
	jb	.Ljc_BB6_9
	lea	r10d, [rdx - 97]
	mov	r8d, -87
	cmp	r10b, 6
	jb	.Ljc_BB6_9
	lea	r10d, [rdx - 65]
	mov	r8d, -55
	cmp	r10b, 6
	jae	.Ljc_BB6_4
.Ljc_BB6_9:
	movzx	r10d, byte ptr [r9 + rax + 1]
	lea	r11d, [r10 - 48]
	cmp	r11b, 10
	jb	.Ljc_BB6_12
	lea	r11d, [r10 - 97]
	mov	ecx, -87
	cmp	r11b, 6
	jb	.Ljc_BB6_12
	lea	r11d, [r10 - 65]
	mov	ecx, -55
	cmp	r11b, 5
	ja	.Ljc_BB6_4
.Ljc_BB6_12:
	movzx	r11d, byte ptr [r9 + rax + 2]
	lea	r14d, [r11 - 48]
	mov	ebx, -48
	mov	ebp, -48
	cmp	r14b, 10
	jb	.Ljc_BB6_15
	lea	r14d, [r11 - 97]
	mov	ebp, -87
	cmp	r14b, 6
	jb	.Ljc_BB6_15
	lea	r14d, [r11 - 65]
	mov	ebp, -55
	cmp	r14b, 5
	ja	.Ljc_BB6_4
.Ljc_BB6_15:
	movzx	r9d, byte ptr [r9 + rax + 3]
	lea	r14d, [r9 - 48]
	cmp	r14b, 10
	jb	.Ljc_BB6_18
	lea	r14d, [r9 - 97]
	mov	ebx, -87
	cmp	r14b, 6
	jb	.Ljc_BB6_18
	lea	r14d, [r9 - 65]
	mov	ebx, -55
	cmp	r14b, 5
	ja	.Ljc_BB6_4
.Ljc_BB6_18:
	add	r8d, edx
	add	ecx, r10d
	add	ebp, r11d
	shl	r8d, 8
	shl	ecx, 4
	add	ecx, r8d
	add	ecx, ebp
	add	ebx, r9d
	shl	ecx, 4
	add	ecx, ebx
	add	rax, 4
	mov	qword ptr [rdi + 8], rax
	mov	dword ptr [rsi], ecx
	xor	eax, eax
.Ljc_BB6_19:
	pop	rbx
	pop	r14
	pop	rbp
	ret
.Ljc_BB6_4:
	mov	eax, 1
	cmp	qword ptr [rdi + 48], 0
	jne	.Ljc_BB6_19
	mov	qword ptr [rdi + 48], 22
	pop	rbx
	pop	r14
	pop	rbp
	ret
.Ljc_BB6_7:
	mov	qword ptr [rdi + 48], 22
	ret
.Ljc_func_end6:
.Ljc_lookup_wide:
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	mov	r13, rcx
	sub	r13, qword ptr [rdi + 40]
	mov	r10, rdx
	sub	r10, rsi
	cmp	r10, r13
	jl	.Ljc_BB7_27
	lea	r13, [r10 + r10]
	mov	rax, rcx
	sub	rax, rdx
	add	rax, -2
	cmp	r13, rax
	jle	.Ljc_BB7_3
	mov	qword ptr [rdi + 48], 28
	mov	rax, -1
	jmp	.Ljc_BB7_46
.Ljc_BB7_3:
	mov	qword ptr [rsp - 24], r8
	mov	rax, rcx
	sub	rax, r13
	mov	qword ptr [rdi + 40], rax
	mov	r11, qword ptr [rdi + 32]
	test	r10, r10
	jle	.Ljc_BB7_9
	mov	ebx, r13d
	and	ebx, 6
	mov	r10, rsi
	sub	r10, rdx
	add	r10, r10
	cmp	r10, -8
	jbe	.Ljc_BB7_14
	xor	r10d, r10d
	jmp	.Ljc_BB7_7
.Ljc_BB7_14:
	movabs	r14, 9223372036854775800
	and	r14, r13
	mov	r10, rsi
	shl	r10, 4
	lea	r10, [r10 + 8*rcx]
	mov	r15, rdx
	shl	r15, 4
	sub	r10, r15
	lea	r15, [r10 + r11]
	add	r15, 56
	xor	r10d, r10d
.Ljc_BB7_15:
	mov	qword ptr [r15 + 8*r10 - 56], -1
	mov	qword ptr [r15 + 8*r10 - 48], -1
	mov	qword ptr [r15 + 8*r10 - 40], -1
	mov	qword ptr [r15 + 8*r10 - 32], -1
	mov	qword ptr [r15 + 8*r10 - 24], -1
	mov	qword ptr [r15 + 8*r10 - 16], -1
	mov	qword ptr [r15 + 8*r10 - 8], -1
	mov	qword ptr [r15 + 8*r10], -1
	add	r10, 8
	cmp	r14, r10
	jne	.Ljc_BB7_15
	test	rbx, rbx
	je	.Ljc_BB7_9
.Ljc_BB7_7:
	mov	r14, rsi
	shl	r14, 4
	lea	r10, [r14 + 8*r10]
	lea	rcx, [r10 + 8*rcx]
	mov	r10, rdx
	shl	r10, 4
	sub	rcx, r10
	add	rcx, r11
	xor	r10d, r10d
.Ljc_BB7_8:
	mov	qword ptr [rcx + 8*r10], -1
	inc	r10
	cmp	rbx, r10
	jne	.Ljc_BB7_8
.Ljc_BB7_9:
	cmp	rsi, rdx
	jge	.Ljc_BB7_26
	lea	rax, [r11 + 8*rax]
	movabs	rcx, -7046029254386353131
	lea	r11, [r13 - 1]
	mov	qword ptr [rsp - 8], rdx
	mov	qword ptr [rsp - 16], r13
.Ljc_BB7_11:
	mov	r10, qword ptr [rdi + 32]
	mov	ebx, dword ptr [r10 + 8*rsi + 8]
	cmp	rbx, 3
	jb	.Ljc_BB7_23
	mov	r14, qword ptr [rdi + 8]
	mov	r8, qword ptr [r10 + 8*rsi]
	lea	rbp, [rbx - 2]
	lea	r10, [rbx - 3]
	mov	r15d, ebp
	and	r15d, 3
	cmp	r10, 3
	jae	.Ljc_BB7_16
	mov	r10d, 1
	mov	r12d, 2
	jmp	.Ljc_BB7_21
.Ljc_BB7_16:
	lea	r10, [r14 + r8]
	inc	r10
	and	rbp, -4
	neg	rbp
	mov	r12d, 2
.Ljc_BB7_17:
	movzx	edx, byte ptr [r10 + r12 - 2]
	xor	rbx, rdx
	imul	rbx, rcx
	movzx	edx, byte ptr [r10 + r12 - 1]
	xor	rdx, rbx
	imul	rdx, rcx
	movzx	r13d, byte ptr [r10 + r12]
	xor	r13, rdx
	imul	r13, rcx
	movzx	ebx, byte ptr [r10 + r12 + 1]
	xor	rbx, r13
	imul	rbx, rcx
	lea	rdx, [r12 + rbp]
	add	rdx, 4
	add	r12, 4
	cmp	rdx, 2
	jne	.Ljc_BB7_17
	test	r15, r15
	je	.Ljc_BB7_19
	lea	r10, [r12 - 1]
	mov	rdx, qword ptr [rsp - 8]
	mov	r13, qword ptr [rsp - 16]
.Ljc_BB7_21:
	add	r14, r8
.Ljc_BB7_22:
	movzx	r8d, byte ptr [r14 + r10]
	mov	r10, r12
	xor	rbx, r8
	imul	rbx, rcx
	inc	r12
	dec	r15
	jne	.Ljc_BB7_22
.Ljc_BB7_23:
	mov	r10, rbx
	shr	r10, 32
	xor	r10, rbx
.Ljc_BB7_24:
	mov	rbx, r10
	and	rbx, r11
	lea	r10, [rbx + 1]
	cmp	qword ptr [rax + 8*rbx], -1
	jne	.Ljc_BB7_24
	mov	qword ptr [rax + 8*rbx], rsi
	add	rsi, 2
	cmp	rsi, rdx
	jl	.Ljc_BB7_11
	jmp	.Ljc_BB7_26
.Ljc_BB7_19:
	mov	rdx, qword ptr [rsp - 8]
	mov	r13, qword ptr [rsp - 16]
	jmp	.Ljc_BB7_23
.Ljc_BB7_26:
	mov	r8, qword ptr [rsp - 24]
.Ljc_BB7_27:
	mov	r11, qword ptr [rdi + 8]
	mov	rsi, qword ptr [rdi + 32]
	mov	rax, qword ptr [rdi + 40]
	lea	rcx, [rsi + 8*rax]
	lea	rdi, [r11 + r8]
	mov	r14, r9
	cmp	r9, 3
	jb	.Ljc_BB7_36
	mov	r10, r8
	movabs	rax, -7046029254386353131
	lea	r15, [r9 - 2]
	lea	r8, [r9 - 3]
	mov	ebx, r15d
	and	ebx, 3
	cmp	r8, 3
	jae	.Ljc_BB7_30
	mov	r10d, 1
	mov	r8d, 2
	mov	r14, r9
	jmp	.Ljc_BB7_35
.Ljc_BB7_30:
	mov	rbp, r13
	add	r10, r11
	inc	r10
	and	r15, -4
	neg	r15
	mov	r8d, 2
	mov	r14, r9
.Ljc_BB7_31:
	movzx	r12d, byte ptr [r10 + r8 - 2]
	xor	r14, r12
	imul	r14, rax
	movzx	r13d, byte ptr [r10 + r8 - 1]
	xor	r13, r14
	imul	r13, rax
	movzx	r12d, byte ptr [r10 + r8]
	xor	r12, r13
	imul	r12, rax
	movzx	r14d, byte ptr [r10 + r8 + 1]
	xor	r14, r12
	imul	r14, rax
	lea	r12, [r15 + r8]
	add	r12, 4
	add	r8, 4
	cmp	r12, 2
	jne	.Ljc_BB7_31
	test	rbx, rbx
	je	.Ljc_BB7_33
	lea	r10, [r8 - 1]
	mov	r13, rbp
.Ljc_BB7_35:
	movzx	r15d, byte ptr [rdi + r10]
	mov	r10, r8
	xor	r14, r15
	imul	r14, rax
	inc	r8
	dec	rbx
	jne	.Ljc_BB7_35
.Ljc_BB7_36:
	mov	r8, r14
	shr	r8, 32
	xor	r8, r14
	dec	r13
	and	r8, r13
	mov	rax, qword ptr [rcx + 8*r8]
	cmp	rax, -1
	je	.Ljc_BB7_45
	test	r9, r9
	jne	.Ljc_BB7_40
	jmp	.Ljc_BB7_38
.Ljc_BB7_39:
	inc	r8
	and	r8, r13
	mov	rax, qword ptr [rcx + 8*r8]
	cmp	rax, -1
	je	.Ljc_BB7_45
.Ljc_BB7_38:
	cmp	dword ptr [rsi + 8*rax + 8], 0
	jne	.Ljc_BB7_39
	jmp	.Ljc_BB7_46
.Ljc_BB7_44:
	inc	r8
	and	r8, r13
	mov	rax, qword ptr [rcx + 8*r8]
	cmp	rax, -1
	je	.Ljc_BB7_45
.Ljc_BB7_40:
	mov	r10d, dword ptr [rsi + 8*rax + 8]
	cmp	r10, r9
	jne	.Ljc_BB7_44
	mov	r10, qword ptr [rsi + 8*rax]
	add	r10, r11
	xor	ebx, ebx
.Ljc_BB7_43:
	movzx	ebp, byte ptr [rdi + rbx]
	cmp	bpl, byte ptr [r10 + rbx]
	jne	.Ljc_BB7_44
	inc	rbx
	cmp	r9, rbx
	jne	.Ljc_BB7_43
	jmp	.Ljc_BB7_46
.Ljc_BB7_45:
	mov	qword ptr [rcx + 8*r8], rdx
	mov	rax, rdx
.Ljc_BB7_46:
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	ret
.Ljc_BB7_33:
	mov	r13, rbp
	jmp	.Ljc_BB7_36
.Ljc_func_end7:
.Ljc_lookup_small:
	mov	rax, rdx
	cmp	rsi, rdx
	jge	.Ljc_BB8_12
	push	rbx
	mov	rdx, qword ptr [rdi + 32]
	test	r8, r8
	jne	.Ljc_BB8_6
	jmp	.Ljc_BB8_3
.Ljc_BB8_2:
	add	rsi, 2
	cmp	rsi, rax
	jge	.Ljc_BB8_11
.Ljc_BB8_3:
	cmp	dword ptr [rdx + 8*rsi + 8], 0
	jne	.Ljc_BB8_2
	jmp	.Ljc_BB8_10
.Ljc_BB8_5:
	add	rsi, 2
	cmp	rsi, rax
	jge	.Ljc_BB8_11
.Ljc_BB8_6:
	mov	r9d, dword ptr [rdx + 8*rsi + 8]
	cmp	r9, r8
	jne	.Ljc_BB8_5
	mov	r9, qword ptr [rdi + 8]
	lea	r10, [r9 + rcx]
	add	r9, qword ptr [rdx + 8*rsi]
	xor	r11d, r11d
.Ljc_BB8_8:
	movzx	ebx, byte ptr [r10 + r11]
	cmp	bl, byte ptr [r9 + r11]
	jne	.Ljc_BB8_5
	inc	r11
	cmp	r8, r11
	jne	.Ljc_BB8_8
.Ljc_BB8_10:
	mov	rax, rsi
.Ljc_BB8_11:
	pop	rbx
.Ljc_BB8_12:
	ret
.Ljc_func_end8:
.Ljc_gather:
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	sub	rsp, 104
	mov	r13, rdx
	sub	r13, rsi
	mov	r14, r13
	shr	r14, 63
	add	r14, r13
	sar	r14
	cmp	dword ptr [rdi + 60], 0
	setne	al
	cmp	r13, 4
	setge	r10b
	and	r10b, al
	xor	r12d, r12d
	mov	ebp, 0
	cmp	r10b, 1
	mov	qword ptr [rsp + 16], r14
	jne	.Ljc_BB9_113
	mov	rax, qword ptr [rdi + 40]
	sub	rax, rdx
	lea	r8, [r14 + r14]
	cmp	rax, r8
	jl	.Ljc_BB9_115
	mov	byte ptr [rsp + 15], r10b
	mov	rax, qword ptr [rdi + 32]
	lea	r8, [r14 - 1]
	mov	r11d, r14d
	and	r11d, 3
	cmp	r8, 3
	mov	qword ptr [rsp + 48], rcx
	jae	.Ljc_BB9_4
	xor	r15d, r15d
	jmp	.Ljc_BB9_7
.Ljc_BB9_4:
	movabs	rbx, 4611686018427387900
	and	rbx, r14
	lea	r8, [rax + 8*rdx]
	add	r8, 24
	xor	r15d, r15d
	mov	r9, rsi
.Ljc_BB9_5:
	mov	qword ptr [r8 + 8*r15 - 24], r9
	lea	r10, [r9 + 2]
	mov	qword ptr [r8 + 8*r15 - 16], r10
	lea	r10, [r9 + 4]
	mov	qword ptr [r8 + 8*r15 - 8], r10
	lea	r10, [r9 + 6]
	mov	qword ptr [r8 + 8*r15], r10
	add	r15, 4
	add	r9, 8
	cmp	rbx, r15
	jne	.Ljc_BB9_5
	test	r11, r11
	je	.Ljc_BB9_9
.Ljc_BB9_7:
	lea	rcx, [8*rdx]
	lea	rcx, [rcx + 8*r15]
	add	rcx, rax
	lea	r10, [rsi + 2*r15]
	add	r11d, r11d
	xor	r8d, r8d
.Ljc_BB9_8:
	lea	r9, [r10 + r8]
	mov	qword ptr [rcx + 4*r8], r9
	add	r8, 2
	cmp	r11, r8
	jne	.Ljc_BB9_8
.Ljc_BB9_9:
	mov	qword ptr [rsp + 40], rsi
	mov	qword ptr [rsp + 32], rdx
	lea	r12, [rax + 8*rdx]
	mov	qword ptr [rsp + 24], r13
	cmp	r13, 34
	jae	.Ljc_BB9_57
	mov	eax, 1
	mov	ecx, -1
	jmp	.Ljc_BB9_13
.Ljc_BB9_11:
	xor	esi, esi
.Ljc_BB9_12:
	mov	qword ptr [r12 + 8*rsi], rdx
	inc	rax
	mov	rdx, qword ptr [rsp + 16]
	cmp	rax, rdx
	je	.Ljc_BB9_110
.Ljc_BB9_13:
	mov	rdx, qword ptr [r12 + 8*rax]
	mov	rsi, rax
.Ljc_BB9_14:
	mov	r8, qword ptr [r12 + 8*rsi - 8]
	mov	r10, qword ptr [rdi + 16]
	mov	r9, qword ptr [rdi + 32]
	mov	r13, qword ptr [r9 + 8*rdx]
	inc	r13
	mov	r9, qword ptr [r9 + 8*r8]
	inc	r9
.Ljc_BB9_15:
	cmp	r13, r10
	jae	.Ljc_BB9_12
	cmp	r9, r10
	jae	.Ljc_BB9_12
	mov	r14, qword ptr [rdi + 8]
	movzx	r11d, byte ptr [r14 + r13]
	cmp	r11d, 92
	jne	.Ljc_BB9_23
	lea	rbx, [r13 + 2]
	movzx	r11d, byte ptr [r14 + r13 + 1]
	cmp	r11d, 113
	jg	.Ljc_BB9_38
	cmp	r11d, 98
	je	.Ljc_BB9_46
	cmp	r11d, 102
	je	.Ljc_BB9_48
	cmp	r11d, 110
	jne	.Ljc_BB9_28
	mov	r11d, 10
	jmp	.Ljc_BB9_28
.Ljc_BB9_23:
	cmp	r11d, 34
	je	.Ljc_BB9_27
	movzx	ebx, byte ptr [r14 + r9]
	cmp	r11b, bl
	je	.Ljc_BB9_27
	cmp	bl, 92
	je	.Ljc_BB9_27
	cmp	bl, 34
	jne	.Ljc_BB9_55
.Ljc_BB9_27:
	inc	r13
	cmp	r11d, 34
	cmove	r11d, ecx
	mov	rbx, r13
.Ljc_BB9_28:
	lea	r15, [r9 + 1]
	movzx	ebp, byte ptr [r14 + r9]
	cmp	ebp, 34
	je	.Ljc_BB9_35
	cmp	ebp, 92
	jne	.Ljc_BB9_36
	lea	r15, [r9 + 2]
	movzx	ebp, byte ptr [r14 + r9 + 1]
	cmp	ebp, 113
	jg	.Ljc_BB9_42
	cmp	ebp, 98
	je	.Ljc_BB9_50
	cmp	ebp, 102
	je	.Ljc_BB9_52
	cmp	ebp, 110
	jne	.Ljc_BB9_36
	mov	ebp, 10
	jmp	.Ljc_BB9_36
.Ljc_BB9_35:
	mov	ebp, -1
.Ljc_BB9_36:
	test	r11d, r11d
	js	.Ljc_BB9_54
	mov	r13, rbx
	mov	r9, r15
	cmp	r11d, ebp
	je	.Ljc_BB9_15
	jmp	.Ljc_BB9_54
.Ljc_BB9_38:
	cmp	r11d, 114
	je	.Ljc_BB9_47
	cmp	r11d, 116
	je	.Ljc_BB9_49
	cmp	r11d, 117
	jne	.Ljc_BB9_28
	lea	rbx, [r13 + 6]
	movzx	r11d, byte ptr [r14 + r13 + 4]
	movzx	r15d, byte ptr [r14 + r13 + 5]
	shl	r11d, 4
	cmp	r15d, 58
	lea	ebp, [r11 + r15 - 48]
	lea	r11d, [r11 + r15 - 87]
	cmovb	r11d, ebp
	add	r11d, -768
	jmp	.Ljc_BB9_28
.Ljc_BB9_42:
	cmp	ebp, 114
	je	.Ljc_BB9_51
	cmp	ebp, 117
	je	.Ljc_BB9_53
	cmp	ebp, 116
	jne	.Ljc_BB9_36
	mov	ebp, 9
	jmp	.Ljc_BB9_36
.Ljc_BB9_46:
	mov	r11d, 8
	jmp	.Ljc_BB9_28
.Ljc_BB9_47:
	mov	r11d, 13
	jmp	.Ljc_BB9_28
.Ljc_BB9_48:
	mov	r11d, 12
	jmp	.Ljc_BB9_28
.Ljc_BB9_49:
	mov	r11d, 9
	jmp	.Ljc_BB9_28
.Ljc_BB9_50:
	mov	ebp, 8
	jmp	.Ljc_BB9_36
.Ljc_BB9_51:
	mov	ebp, 13
	jmp	.Ljc_BB9_36
.Ljc_BB9_52:
	mov	ebp, 12
	jmp	.Ljc_BB9_36
.Ljc_BB9_53:
	lea	r15, [r9 + 6]
	movzx	r13d, byte ptr [r14 + r9 + 4]
	movzx	r9d, byte ptr [r14 + r9 + 5]
	shl	r13d, 4
	cmp	r9d, 58
	lea	r14d, [r13 + r9 - 48]
	lea	ebp, [r13 + r9 - 87]
	cmovb	ebp, r14d
	add	ebp, -768
	jmp	.Ljc_BB9_36
.Ljc_BB9_54:
	cmp	r11d, ebp
	jl	.Ljc_BB9_56
	jmp	.Ljc_BB9_12
.Ljc_BB9_55:
	cmp	r11b, bl
	jae	.Ljc_BB9_12
.Ljc_BB9_56:
	mov	qword ptr [r12 + 8*rsi], r8
	dec	rsi
	jne	.Ljc_BB9_14
	jmp	.Ljc_BB9_11
.Ljc_BB9_57:
	lea	rbx, [r12 + 8*r14]
	mov	eax, 1
	jmp	.Ljc_BB9_59
.Ljc_BB9_58:
	mov	r12, rbp
	mov	rax, rcx
	cmp	rcx, r14
	jae	.Ljc_BB9_111
.Ljc_BB9_59:
	mov	rbp, rbx
	mov	rbx, r12
	lea	rcx, [rax + rax]
	mov	rsi, rcx
	xor	edx, edx
	mov	qword ptr [rsp + 72], rax
	mov	qword ptr [rsp + 64], rcx
	jmp	.Ljc_BB9_61
.Ljc_BB9_60:
	mov	rcx, qword ptr [rsp + 64]
	mov	rsi, qword ptr [rsp + 88]
	add	rsi, rcx
	mov	r14, qword ptr [rsp + 16]
	mov	rdx, qword ptr [rsp + 80]
	cmp	rdx, r14
	mov	rax, qword ptr [rsp + 72]
	jae	.Ljc_BB9_58
.Ljc_BB9_61:
	cmp	r14, rsi
	mov	qword ptr [rsp + 88], rsi
	cmovl	rsi, r14
	mov	qword ptr [rsp + 96], rsi
	add	rax, rdx
	cmp	rax, r14
	cmovge	rax, r14
	mov	qword ptr [rsp + 56], rax
	add	rcx, rdx
	cmp	rcx, r14
	mov	rax, r14
	mov	qword ptr [rsp + 80], rcx
	cmovl	rax, rcx
	cmp	rdx, rax
	jge	.Ljc_BB9_60
	mov	r13, rdx
	mov	r10, qword ptr [rsp + 56]
	jmp	.Ljc_BB9_65
.Ljc_BB9_63:
	mov	rcx, r10
	mov	r10, rdx
	inc	rdx
.Ljc_BB9_64:
	mov	rsi, qword ptr [rbx + 8*r10]
	mov	rbp, r12
	mov	qword ptr [r12 + 8*r13], rsi
	inc	r13
	mov	r10, rcx
	cmp	r13, qword ptr [rsp + 96]
	je	.Ljc_BB9_60
.Ljc_BB9_65:
	mov	r12, rbp
	cmp	r10, rax
	je	.Ljc_BB9_63
	cmp	rdx, qword ptr [rsp + 56]
	jge	.Ljc_BB9_109
	mov	rsi, qword ptr [rbx + 8*rdx]
	mov	r8, qword ptr [rbx + 8*r10]
	mov	rcx, qword ptr [rdi + 16]
	mov	r11, qword ptr [rdi + 32]
	mov	r9, qword ptr [r11 + 8*rsi]
	inc	r9
	mov	r8, qword ptr [r11 + 8*r8]
	inc	r8
.Ljc_BB9_68:
	cmp	r9, rcx
	jae	.Ljc_BB9_109
	cmp	r8, rcx
	jae	.Ljc_BB9_109
	mov	r15, qword ptr [rdi + 8]
	movzx	r14d, byte ptr [r15 + r9]
	cmp	r14d, 92
	jne	.Ljc_BB9_76
	lea	rsi, [r9 + 2]
	movzx	r14d, byte ptr [r15 + r9 + 1]
	cmp	r14d, 113
	jg	.Ljc_BB9_91
	cmp	r14d, 98
	je	.Ljc_BB9_99
	cmp	r14d, 102
	je	.Ljc_BB9_101
	cmp	r14d, 110
	jne	.Ljc_BB9_81
	mov	r14d, 10
	jmp	.Ljc_BB9_81
.Ljc_BB9_76:
	cmp	r14d, 34
	je	.Ljc_BB9_80
	movzx	esi, byte ptr [r15 + r8]
	cmp	r14b, sil
	je	.Ljc_BB9_80
	cmp	sil, 92
	je	.Ljc_BB9_80
	cmp	sil, 34
	jne	.Ljc_BB9_108
.Ljc_BB9_80:
	inc	r9
	cmp	r14d, 34
	mov	esi, -1
	cmove	r14d, esi
	mov	rsi, r9
.Ljc_BB9_81:
	lea	r11, [r8 + 1]
	movzx	ebp, byte ptr [r15 + r8]
	cmp	ebp, 34
	je	.Ljc_BB9_88
	cmp	ebp, 92
	jne	.Ljc_BB9_89
	lea	r11, [r8 + 2]
	movzx	ebp, byte ptr [r15 + r8 + 1]
	cmp	ebp, 113
	jg	.Ljc_BB9_95
	cmp	ebp, 98
	je	.Ljc_BB9_103
	cmp	ebp, 102
	je	.Ljc_BB9_105
	cmp	ebp, 110
	jne	.Ljc_BB9_89
	mov	ebp, 10
	jmp	.Ljc_BB9_89
.Ljc_BB9_88:
	mov	ebp, -1
.Ljc_BB9_89:
	test	r14d, r14d
	js	.Ljc_BB9_107
	mov	r9, rsi
	mov	r8, r11
	cmp	r14d, ebp
	je	.Ljc_BB9_68
	jmp	.Ljc_BB9_107
.Ljc_BB9_91:
	cmp	r14d, 114
	je	.Ljc_BB9_100
	cmp	r14d, 116
	je	.Ljc_BB9_102
	cmp	r14d, 117
	jne	.Ljc_BB9_81
	lea	rsi, [r9 + 6]
	movzx	r11d, byte ptr [r15 + r9 + 4]
	movzx	r9d, byte ptr [r15 + r9 + 5]
	shl	r11d, 4
	cmp	r9d, 58
	lea	ebp, [r11 + r9 - 48]
	lea	r14d, [r11 + r9 - 87]
	cmovb	r14d, ebp
	add	r14d, -768
	jmp	.Ljc_BB9_81
.Ljc_BB9_95:
	cmp	ebp, 114
	je	.Ljc_BB9_104
	cmp	ebp, 117
	je	.Ljc_BB9_106
	cmp	ebp, 116
	jne	.Ljc_BB9_89
	mov	ebp, 9
	jmp	.Ljc_BB9_89
.Ljc_BB9_99:
	mov	r14d, 8
	jmp	.Ljc_BB9_81
.Ljc_BB9_100:
	mov	r14d, 13
	jmp	.Ljc_BB9_81
.Ljc_BB9_101:
	mov	r14d, 12
	jmp	.Ljc_BB9_81
.Ljc_BB9_102:
	mov	r14d, 9
	jmp	.Ljc_BB9_81
.Ljc_BB9_103:
	mov	ebp, 8
	jmp	.Ljc_BB9_89
.Ljc_BB9_104:
	mov	ebp, 13
	jmp	.Ljc_BB9_89
.Ljc_BB9_105:
	mov	ebp, 12
	jmp	.Ljc_BB9_89
.Ljc_BB9_106:
	lea	r11, [r8 + 6]
	movzx	r9d, byte ptr [r15 + r8 + 4]
	movzx	r8d, byte ptr [r15 + r8 + 5]
	shl	r9d, 4
	cmp	r8d, 58
	lea	r15d, [r9 + r8 - 48]
	lea	ebp, [r9 + r8 - 87]
	cmovb	ebp, r15d
	add	ebp, -768
	jmp	.Ljc_BB9_89
.Ljc_BB9_107:
	cmp	r14d, ebp
	jl	.Ljc_BB9_63
	jmp	.Ljc_BB9_109
.Ljc_BB9_108:
	cmp	r14b, sil
	jb	.Ljc_BB9_63
.Ljc_BB9_109:
	lea	rcx, [r10 + 1]
	jmp	.Ljc_BB9_64
.Ljc_BB9_110:
	mov	rbp, r12
	mov	rcx, qword ptr [rsp + 48]
	lea	r12, [rdx + rdx]
	jmp	.Ljc_BB9_112
.Ljc_BB9_111:
	mov	rcx, qword ptr [rsp + 48]
	lea	r12, [r14 + r14]
.Ljc_BB9_112:
	mov	rsi, qword ptr [rsp + 40]
	mov	rdx, qword ptr [rsp + 32]
	mov	r13, qword ptr [rsp + 24]
	movzx	r10d, byte ptr [rsp + 15]
.Ljc_BB9_113:
	add	r12, rdx
	mov	rax, qword ptr [rdi + 16]
	mov	r8, qword ptr [rdi + 40]
	sub	rax, rcx
	lea	r9, [rax + 7]
	shr	r9, 3
	sub	r8, r12
	cmp	r9, r8
	jbe	.Ljc_BB9_116
	test	r10b, r10b
	je	.Ljc_BB9_134
.Ljc_BB9_115:
	mov	qword ptr [rdi + 48], 28
	xor	eax, eax
	jmp	.Ljc_BB9_137
.Ljc_BB9_116:
	cmp	r13, 1
	jle	.Ljc_BB9_135
	shl	r12, 3
	add	r12, qword ptr [rdi + 32]
	xor	r15d, r15d
	xor	edx, edx
	jmp	.Ljc_BB9_120
.Ljc_BB9_118:
	mov	r8, qword ptr [rbx + r9 - 8]
	mov	qword ptr [r10 + r15 - 8], r8
.Ljc_BB9_119:
	add	r15, r13
	inc	rdx
	cmp	rdx, qword ptr [rsp + 16]
	je	.Ljc_BB9_138
.Ljc_BB9_120:
	test	rbp, rbp
	je	.Ljc_BB9_122
	mov	r9, qword ptr [rbp + 8*rdx]
	mov	r10, qword ptr [rdi + 32]
	mov	r8, qword ptr [r10 + 8*r9]
	test	rdx, rdx
	jne	.Ljc_BB9_123
	jmp	.Ljc_BB9_125
.Ljc_BB9_122:
	lea	r9, [rsi + 2*rdx]
	mov	r10, qword ptr [rdi + 32]
	mov	r8, qword ptr [r10 + 8*r9]
	test	rdx, rdx
	je	.Ljc_BB9_125
.Ljc_BB9_123:
	cmp	r15, rax
	je	.Ljc_BB9_115
	mov	byte ptr [r12 + r15], 44
	inc	r15
	mov	r10, qword ptr [rdi + 32]
.Ljc_BB9_125:
	mov	r13, r15
	mov	r9, qword ptr [r10 + 8*r9 + 8]
	shr	r9, 32
	mov	r15, r9
	sub	r15, r8
	mov	r10, rax
	sub	r10, r13
	cmp	r15, r10
	ja	.Ljc_BB9_115
	mov	rbx, qword ptr [rdi + 8]
	lea	r11, [rbx + r8]
	lea	r10, [r12 + r13]
	cmp	r15, 8
	jb	.Ljc_BB9_130
	je	.Ljc_BB9_118
	mov	r8d, 8
.Ljc_BB9_129:
	mov	r14, qword ptr [r11 + r8 - 8]
	mov	qword ptr [r10 + r8 - 8], r14
	add	r8, 8
	cmp	r8, r15
	jb	.Ljc_BB9_129
	jmp	.Ljc_BB9_118
.Ljc_BB9_130:
	cmp	r15, 4
	jb	.Ljc_BB9_132
	mov	r8d, dword ptr [r11]
	mov	dword ptr [r10], r8d
	mov	r8d, dword ptr [rbx + r9 - 4]
	mov	dword ptr [r10 + r15 - 4], r8d
	jmp	.Ljc_BB9_119
.Ljc_BB9_132:
	cmp	r9, r8
	je	.Ljc_BB9_119
	movzx	r8d, byte ptr [r11]
	mov	byte ptr [r10], r8b
	mov	r8, r15
	shr	r8
	movzx	r9d, byte ptr [r11 + r8]
	mov	byte ptr [r10 + r8], r9b
	movzx	r8d, byte ptr [r11 + r15 - 1]
	mov	byte ptr [r10 + r15 - 1], r8b
	jmp	.Ljc_BB9_119
.Ljc_BB9_134:
	call	.Ljc_gather_in_place
	jmp	.Ljc_BB9_136
.Ljc_BB9_135:
	mov	qword ptr [rdi + 16], rcx
.Ljc_BB9_136:
	mov	eax, 1
.Ljc_BB9_137:
	add	rsp, 104
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	ret
.Ljc_BB9_138:
	mov	qword ptr [rdi + 16], rcx
	mov	rax, qword ptr [rdi + 24]
	sub	rax, rcx
	cmp	r15, rax
	ja	.Ljc_BB9_115
	lea	rax, [r15 + rcx]
	add	rcx, qword ptr [rdi + 8]
	mov	qword ptr [rdi + 16], rax
	cmp	r15, 8
	jb	.Ljc_BB9_144
	je	.Ljc_BB9_143
	mov	eax, 8
.Ljc_BB9_142:
	mov	rdx, qword ptr [r12 + rax - 8]
	mov	qword ptr [rcx + rax - 8], rdx
	add	rax, 8
	cmp	rax, r15
	jb	.Ljc_BB9_142
.Ljc_BB9_143:
	mov	rax, qword ptr [r12 + r15 - 8]
	mov	qword ptr [rcx + r15 - 8], rax
	jmp	.Ljc_BB9_136
.Ljc_BB9_144:
	cmp	r15, 4
	jb	.Ljc_BB9_146
	mov	eax, dword ptr [r12]
	mov	dword ptr [rcx], eax
	mov	eax, dword ptr [r12 + r15 - 4]
	mov	dword ptr [rcx + r15 - 4], eax
	jmp	.Ljc_BB9_136
.Ljc_BB9_146:
	mov	eax, 1
	test	r15, r15
	je	.Ljc_BB9_137
	movzx	edx, byte ptr [r12]
	mov	byte ptr [rcx], dl
	mov	rdx, r15
	shr	rdx
	movzx	esi, byte ptr [r12 + rdx]
	mov	byte ptr [rcx + rdx], sil
	movzx	edx, byte ptr [r12 + r15 - 1]
	mov	byte ptr [rcx + r15 - 1], dl
	jmp	.Ljc_BB9_137
.Ljc_func_end9:
.Ljc_gather_in_place:
	cmp	rsi, rdx
	jge	.Ljc_BB10_1
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	mov	rax, qword ptr [rdi + 8]
	lea	r8, [rax - 1]
	mov	r9, rsi
	jmp	.Ljc_BB10_4
.Ljc_BB10_5:
	add	r9, 2
.Ljc_BB10_20:
	add	r10, rcx
	mov	rcx, r10
	cmp	r9, rdx
	jge	.Ljc_BB10_21
.Ljc_BB10_4:
	mov	r10, qword ptr [rdi + 32]
	xor	ebx, ebx
	cmp	r9, rsi
	setne	bl
	mov	r11, qword ptr [r10 + 8*r9]
	sub	r11, rbx
	mov	rbx, qword ptr [r10 + 8*r9 + 8]
	shr	rbx, 32
	mov	r10, rbx
	sub	r10, r11
	cmp	rcx, r11
	je	.Ljc_BB10_5
	lea	r14, [rax + rcx]
	cmp	rcx, r11
	jae	.Ljc_BB10_9
	lea	r15, [r8 + r11]
	mov	r12, r14
.Ljc_BB10_8:
	movzx	ebp, byte ptr [r12]
	movzx	r13d, byte ptr [r15]
	mov	byte ptr [r12], r13b
	inc	r12
	mov	byte ptr [r15], bpl
	cmp	r12, r15
	lea	r15, [r15 - 1]
	jb	.Ljc_BB10_8
.Ljc_BB10_9:
	cmp	rbx, r11
	jbe	.Ljc_BB10_12
	lea	r15, [rax + r11]
	lea	r12, [r8 + rbx]
.Ljc_BB10_11:
	movzx	ebp, byte ptr [r15]
	movzx	r13d, byte ptr [r12]
	mov	byte ptr [r15], r13b
	inc	r15
	mov	byte ptr [r12], bpl
	cmp	r15, r12
	lea	r12, [r12 - 1]
	jb	.Ljc_BB10_11
.Ljc_BB10_12:
	cmp	rcx, rbx
	jae	.Ljc_BB10_15
	add	rbx, r8
.Ljc_BB10_14:
	movzx	ebp, byte ptr [r14]
	movzx	r15d, byte ptr [rbx]
	mov	byte ptr [r14], r15b
	inc	r14
	mov	byte ptr [rbx], bpl
	cmp	r14, rbx
	lea	rbx, [rbx - 1]
	jb	.Ljc_BB10_14
.Ljc_BB10_15:
	add	r9, 2
	cmp	r9, rdx
	jge	.Ljc_BB10_20
	mov	rbx, r10
	shl	rbx, 32
	mov	r14, r9
	jmp	.Ljc_BB10_17
.Ljc_BB10_19:
	add	r14, 2
	cmp	r14, rdx
	jge	.Ljc_BB10_20
.Ljc_BB10_17:
	mov	r15, qword ptr [rdi + 32]
	mov	r12, qword ptr [r15 + 8*r14]
	cmp	r12, r11
	jae	.Ljc_BB10_19
	add	r12, r10
	mov	qword ptr [r15 + 8*r14], r12
	mov	r15, qword ptr [rdi + 32]
	add	qword ptr [r15 + 8*r14 + 8], rbx
	jmp	.Ljc_BB10_19
.Ljc_BB10_1:
	mov	qword ptr [rdi + 16], rcx
	ret
.Ljc_BB10_21:
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	mov	qword ptr [rdi + 16], r10
	ret
.Ljc_func_end10:
.Ljc_skip:
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	push	rax
	mov	r9, qword ptr [rdi + 8]
	mov	rcx, qword ptr [rdi + 16]
	cmp	r9, rcx
	jae	.Ljc_BB11_5
	mov	rax, qword ptr [rdi]
	movabs	rdx, 4294977024
.Ljc_BB11_2:
	movzx	r8d, byte ptr [rax + r9]
	cmp	r8, 32
	ja	.Ljc_BB11_5
	bt	rdx, r8
	jae	.Ljc_BB11_5
	inc	r9
	mov	qword ptr [rdi + 8], r9
	cmp	rcx, r9
	jne	.Ljc_BB11_2
	jmp	.Ljc_BB11_13
.Ljc_BB11_5:
	mov	rax, rcx
	sub	rax, r9
	jbe	.Ljc_BB11_13
	mov	r8, qword ptr [rdi]
	movzx	r14d, byte ptr [r8 + r9]
	cmp	r14d, 90
	jg	.Ljc_BB11_10
	cmp	r14d, 34
	je	.Ljc_BB11_26
	cmp	r14d, 45
	jne	.Ljc_BB11_17
	lea	r11, [r9 + 1]
	mov	qword ptr [rdi + 8], r11
	mov	sil, 1
	cmp	r11, rcx
	jae	.Ljc_BB11_13
	jmp	.Ljc_BB11_19
.Ljc_BB11_10:
	cmp	r14d, 123
	je	.Ljc_BB11_12
	cmp	r14d, 91
	jne	.Ljc_BB11_17
.Ljc_BB11_12:
	xor	ebp, ebp
	cmp	r14d, 123
	sete	al
	cmp	esi, 127
	jl	.Ljc_BB11_21
.Ljc_BB11_13:
	mov	eax, 1
.Ljc_BB11_14:
	cmp	qword ptr [rdi + 48], 0
	jne	.Ljc_BB11_16
	mov	qword ptr [rdi + 48], 22
.Ljc_BB11_16:
	add	rsp, 8
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	ret
.Ljc_BB11_17:
	lea	edx, [r14 - 48]
	cmp	dl, 10
	jae	.Ljc_BB11_58
	xor	esi, esi
	mov	r11, r9
	cmp	r11, rcx
	jae	.Ljc_BB11_13
.Ljc_BB11_19:
	movzx	eax, byte ptr [r8 + r11]
	cmp	al, 48
	jne	.Ljc_BB11_65
	inc	r11
	mov	qword ptr [rdi + 8], r11
	mov	r10b, 1
	mov	al, 1
	mov	edx, 1
	cmp	r11, rcx
	jb	.Ljc_BB11_71
	jmp	.Ljc_BB11_89
.Ljc_BB11_21:
	mov	bpl, al
	shl	ebp, 5
	or	ebp, 93
	inc	r9
	mov	qword ptr [rdi + 8], r9
	movabs	r15, 4294977024
	cmp	r9, rcx
	jae	.Ljc_BB11_27
.Ljc_BB11_22:
	movzx	eax, byte ptr [r8 + r9]
	cmp	rax, 32
	ja	.Ljc_BB11_27
	bt	r15, rax
	jae	.Ljc_BB11_27
	inc	r9
	mov	qword ptr [rdi + 8], r9
	cmp	rcx, r9
	jne	.Ljc_BB11_22
	mov	r9, rcx
	jmp	.Ljc_BB11_31
.Ljc_BB11_26:
	mov	rcx, rsp
	xor	esi, esi
	xor	edx, edx
	call	.Ljc_string
	jmp	.Ljc_BB11_16
.Ljc_BB11_27:
	cmp	r9, rcx
	jae	.Ljc_BB11_31
	movzx	eax, byte ptr [r8 + r9]
	cmp	ebp, eax
	jne	.Ljc_BB11_31
	inc	r9
.Ljc_BB11_30:
	mov	qword ptr [rdi + 8], r9
	xor	eax, eax
	jmp	.Ljc_BB11_16
.Ljc_BB11_31:
	inc	esi
	mov	rbx, rsp
	mov	r12, rdi
.Ljc_BB11_32:
	cmp	r14d, 123
	jne	.Ljc_BB11_48
	cmp	r9, rcx
	jae	.Ljc_BB11_37
.Ljc_BB11_34:
	movzx	eax, byte ptr [r8 + r9]
	cmp	rax, 32
	ja	.Ljc_BB11_37
	bt	r15, rax
	jae	.Ljc_BB11_37
	inc	r9
	mov	qword ptr [rdi + 8], r9
	cmp	rcx, r9
	jne	.Ljc_BB11_34
	jmp	.Ljc_BB11_13
.Ljc_BB11_37:
	cmp	r9, rcx
	jae	.Ljc_BB11_13
	cmp	byte ptr [r8 + r9], 34
	jne	.Ljc_BB11_13
	mov	r13d, esi
	xor	esi, esi
	xor	edx, edx
	mov	rcx, rbx
	call	.Ljc_string
	mov	ecx, eax
	mov	eax, 1
	test	ecx, ecx
	jne	.Ljc_BB11_16
	mov	rdi, r12
	mov	rcx, qword ptr [r12 + 8]
	mov	rdx, qword ptr [r12 + 16]
	cmp	rcx, rdx
	mov	esi, r13d
	jae	.Ljc_BB11_45
	mov	r8, qword ptr [rdi]
.Ljc_BB11_42:
	movzx	r9d, byte ptr [r8 + rcx]
	cmp	r9, 32
	ja	.Ljc_BB11_45
	bt	r15, r9
	jae	.Ljc_BB11_45
	inc	rcx
	mov	qword ptr [rdi + 8], rcx
	cmp	rdx, rcx
	jne	.Ljc_BB11_42
	jmp	.Ljc_BB11_14
.Ljc_BB11_45:
	cmp	rcx, rdx
	jae	.Ljc_BB11_14
	mov	rdx, qword ptr [rdi]
	cmp	byte ptr [rdx + rcx], 58
	jne	.Ljc_BB11_14
	inc	rcx
	mov	qword ptr [rdi + 8], rcx
.Ljc_BB11_48:
	mov	r13d, esi
	call	.Ljc_skip
	mov	ecx, eax
	mov	eax, 1
	test	ecx, ecx
	jne	.Ljc_BB11_16
	mov	rdi, r12
	mov	r9, qword ptr [r12 + 8]
	mov	rcx, qword ptr [r12 + 16]
	cmp	r9, rcx
	jae	.Ljc_BB11_54
	mov	rdx, qword ptr [rdi]
	mov	esi, r13d
.Ljc_BB11_51:
	movzx	r8d, byte ptr [rdx + r9]
	cmp	r8, 32
	ja	.Ljc_BB11_55
	bt	r15, r8
	jae	.Ljc_BB11_55
	inc	r9
	mov	qword ptr [rdi + 8], r9
	cmp	rcx, r9
	jne	.Ljc_BB11_51
	jmp	.Ljc_BB11_145
.Ljc_BB11_54:
	mov	esi, r13d
.Ljc_BB11_55:
	cmp	r9, rcx
	jae	.Ljc_BB11_144
	mov	r8, qword ptr [rdi]
	movzx	edx, byte ptr [r8 + r9]
	inc	r9
	mov	qword ptr [rdi + 8], r9
	cmp	ebp, edx
	je	.Ljc_BB11_146
	cmp	dl, 44
	je	.Ljc_BB11_32
	jmp	.Ljc_BB11_14
.Ljc_BB11_58:
	cmp	r14d, 102
	je	.Ljc_BB11_82
	cmp	r14d, 110
	je	.Ljc_BB11_77
	cmp	r14d, 116
	jne	.Ljc_BB11_13
	cmp	rax, 3
	jbe	.Ljc_BB11_13
	cmp	byte ptr [r8 + r9 + 1], 114
	jne	.Ljc_BB11_13
	cmp	byte ptr [r8 + r9 + 2], 117
	jne	.Ljc_BB11_13
	cmp	byte ptr [r8 + r9 + 3], 101
	jne	.Ljc_BB11_13
	jmp	.Ljc_BB11_81
.Ljc_BB11_65:
	add	al, -49
	cmp	al, 8
	ja	.Ljc_BB11_13
	xor	ebx, ebx
	movabs	r14, -3689348814741910323
	mov	ebp, 1
	xor	r10d, r10d
.Ljc_BB11_67:
	movzx	eax, byte ptr [r8 + r11]
	add	eax, -48
	cmp	eax, 9
	ja	.Ljc_BB11_70
	mov	eax, eax
	lea	rdx, [r10 + 4*r10]
	lea	r15, [rax + 2*rdx]
	not	rax
	mul	r14
	shr	rdx, 3
	cmp	r10, rdx
	cmovbe	r10, r15
	cmova	ebx, ebp
	inc	r11
	mov	qword ptr [rdi + 8], r11
	cmp	rcx, r11
	jne	.Ljc_BB11_67
	mov	r11, rcx
.Ljc_BB11_70:
	test	ebx, ebx
	sete	al
	dec	r10
	shr	r10, 63
	mov	edx, 1
	cmp	r11, rcx
	jae	.Ljc_BB11_89
.Ljc_BB11_71:
	cmp	byte ptr [r8 + r11], 46
	jne	.Ljc_BB11_89
	inc	r11
	mov	qword ptr [rdi + 8], r11
	cmp	r11, rcx
	jae	.Ljc_BB11_13
	movzx	edx, byte ptr [r8 + r11]
	add	dl, -48
	cmp	dl, 9
	ja	.Ljc_BB11_13
.Ljc_BB11_74:
	movzx	edx, byte ptr [r8 + r11]
	add	dl, -48
	cmp	dl, 9
	ja	.Ljc_BB11_88
	inc	r11
	mov	qword ptr [rdi + 8], r11
	cmp	rcx, r11
	jne	.Ljc_BB11_74
	xor	edx, edx
	test	al, al
	jne	.Ljc_BB11_102
	jmp	.Ljc_BB11_103
.Ljc_BB11_77:
	cmp	rax, 3
	jbe	.Ljc_BB11_13
	cmp	byte ptr [r8 + r9 + 1], 117
	jne	.Ljc_BB11_13
	cmp	byte ptr [r8 + r9 + 2], 108
	jne	.Ljc_BB11_13
	cmp	byte ptr [r8 + r9 + 3], 108
	jne	.Ljc_BB11_13
.Ljc_BB11_81:
	add	r9, 4
	jmp	.Ljc_BB11_30
.Ljc_BB11_82:
	cmp	rax, 4
	jbe	.Ljc_BB11_13
	cmp	byte ptr [r8 + r9 + 1], 97
	jne	.Ljc_BB11_13
	cmp	byte ptr [r8 + r9 + 2], 108
	jne	.Ljc_BB11_13
	cmp	byte ptr [r8 + r9 + 3], 115
	jne	.Ljc_BB11_13
	cmp	byte ptr [r8 + r9 + 4], 101
	jne	.Ljc_BB11_13
	add	r9, 5
	jmp	.Ljc_BB11_30
.Ljc_BB11_88:
	xor	edx, edx
.Ljc_BB11_89:
	cmp	r11, rcx
	jae	.Ljc_BB11_99
	movzx	ebx, byte ptr [r8 + r11]
	and	bl, -33
	cmp	bl, 69
	jne	.Ljc_BB11_100
	lea	rbx, [r11 + 1]
	mov	qword ptr [rdi + 8], rbx
	cmp	rbx, rcx
	jae	.Ljc_BB11_95
	movzx	edx, byte ptr [r8 + rbx]
	cmp	edx, 45
	je	.Ljc_BB11_94
	cmp	edx, 43
	jne	.Ljc_BB11_95
.Ljc_BB11_94:
	add	r11, 2
	mov	qword ptr [rdi + 8], r11
	mov	rbx, r11
.Ljc_BB11_95:
	cmp	rbx, rcx
	jae	.Ljc_BB11_13
	movzx	edx, byte ptr [r8 + rbx]
	add	dl, -48
	cmp	dl, 9
	ja	.Ljc_BB11_13
.Ljc_BB11_97:
	movzx	r11d, byte ptr [r8 + rbx]
	add	r11b, -48
	xor	edx, edx
	cmp	r11b, 9
	ja	.Ljc_BB11_147
	inc	rbx
	mov	qword ptr [rdi + 8], rbx
	cmp	rcx, rbx
	jne	.Ljc_BB11_97
	jmp	.Ljc_BB11_101
.Ljc_BB11_99:
	mov	rcx, r11
	test	al, al
	jne	.Ljc_BB11_102
	jmp	.Ljc_BB11_103
.Ljc_BB11_100:
	mov	rcx, r11
.Ljc_BB11_101:
	test	al, al
	je	.Ljc_BB11_103
.Ljc_BB11_102:
	and	sil, r10b
	not	sil
	test	sil, dl
	jne	.Ljc_BB11_146
.Ljc_BB11_103:
	mov	r10, rcx
	sub	r10, r9
	xor	r15d, r15d
	cmp	byte ptr [r8 + r9], 45
	sete	r15b
	cmp	r10, r15
	jbe	.Ljc_BB11_146
	lea	rdx, [r9 + r15]
	lea	r11, [r8 + rdx]
	mov	r14, r15
	neg	r14
	sub	r9, rcx
	inc	r9
	xor	ebx, ebx
	xor	r12d, r12d
	xor	eax, eax
	xor	esi, esi
	jmp	.Ljc_BB11_108
.Ljc_BB11_105:
	cmp	r12d, 1
	adc	rsi, -1
	xor	eax, eax
	cmp	r9, r14
	je	.Ljc_BB11_16
	inc	r15
.Ljc_BB11_107:
	movzx	r12d, bpl
	inc	r11
	dec	r14
.Ljc_BB11_108:
	movzx	r13d, byte ptr [r11]
	lea	ebp, [r13 - 58]
	cmp	bpl, -11
	ja	.Ljc_BB11_112
	cmp	r13b, 46
	jne	.Ljc_BB11_118
	cmp	r9, r14
	je	.Ljc_BB11_124
	inc	r15
	mov	bpl, 1
	jmp	.Ljc_BB11_107
.Ljc_BB11_112:
	test	r12d, r12d
	setne	bpl
	test	eax, eax
	jne	.Ljc_BB11_114
	cmp	r13b, 48
	je	.Ljc_BB11_105
.Ljc_BB11_114:
	xor	r12d, 1
	add	rsi, r12
	cmp	r9, r14
	je	.Ljc_BB11_127
	inc	r15
	mov	eax, 1
	jmp	.Ljc_BB11_107
.Ljc_BB11_118:
	test	eax, eax
	je	.Ljc_BB11_146
	movzx	eax, byte ptr [r11 + 1]
	lea	ebx, [rax - 43]
	and	bl, -3
	xor	r9d, r9d
	cmp	bl, 1
	mov	r15d, 0
	adc	r15, 1
	mov	rbx, r15
	sub	rbx, r14
	cmp	rbx, r10
	jae	.Ljc_BB11_126
	add	r11, r15
	xor	r9d, r9d
	jmp	.Ljc_BB11_122
.Ljc_BB11_121:
	inc	rbx
	inc	r11
	cmp	rbx, r10
	jae	.Ljc_BB11_126
.Ljc_BB11_122:
	cmp	r9, 999999999
	jg	.Ljc_BB11_121
	lea	r9, [r9 + 4*r9]
	movzx	r14d, byte ptr [r11]
	lea	r9, [r14 + 2*r9]
	add	r9, -48
	jmp	.Ljc_BB11_121
.Ljc_BB11_124:
	xor	ebx, ebx
	test	eax, eax
	jne	.Ljc_BB11_127
	jmp	.Ljc_BB11_146
.Ljc_BB11_126:
	mov	rbx, r9
	neg	rbx
	cmp	al, 45
	cmovne	rbx, r9
.Ljc_BB11_127:
	add	rsi, rbx
	cmp	rsi, 309
	jne	.Ljc_BB11_138
	xor	eax, eax
	lea	rsi, [rip + .Ljc_LIMIT]
	xor	r9d, r9d
	jmp	.Ljc_BB11_131
.Ljc_BB11_129:
	cmp	r10d, 46
	jne	.Ljc_BB11_140
.Ljc_BB11_130:
	inc	rdx
	cmp	rcx, rdx
	je	.Ljc_BB11_140
.Ljc_BB11_131:
	movzx	r10d, byte ptr [r8 + rdx]
	lea	r11d, [r10 - 58]
	cmp	r11b, -11
	jbe	.Ljc_BB11_129
	test	r9d, r9d
	jne	.Ljc_BB11_134
	xor	r9d, r9d
	cmp	r10b, 48
	je	.Ljc_BB11_130
.Ljc_BB11_134:
	mov	r9d, 48
	cmp	rax, 308
	ja	.Ljc_BB11_136
	movsx	r9d, byte ptr [rax + rsi]
.Ljc_BB11_136:
	cmp	r9d, r10d
	jne	.Ljc_BB11_149
	inc	rax
	mov	r9d, 1
	jmp	.Ljc_BB11_130
.Ljc_BB11_138:
	jg	.Ljc_BB11_150
.Ljc_BB11_146:
	xor	eax, eax
	jmp	.Ljc_BB11_16
.Ljc_BB11_140:
	cmp	rax, 308
	ja	.Ljc_BB11_150
.Ljc_BB11_141:
	cmp	byte ptr [rax + rsi], 48
	jne	.Ljc_BB11_146
	inc	rax
	cmp	rax, 309
	jne	.Ljc_BB11_141
	jmp	.Ljc_BB11_150
.Ljc_BB11_144:
	mov	rcx, r9
.Ljc_BB11_145:
	inc	rcx
	mov	qword ptr [rdi + 8], rcx
	jmp	.Ljc_BB11_14
.Ljc_BB11_147:
	mov	rcx, rbx
	test	al, al
	jne	.Ljc_BB11_102
	jmp	.Ljc_BB11_103
.Ljc_BB11_149:
	jge	.Ljc_BB11_146
.Ljc_BB11_150:
	mov	eax, 1
	cmp	qword ptr [rdi + 48], 0
	jne	.Ljc_BB11_16
	mov	qword ptr [rdi + 48], 34
	jmp	.Ljc_BB11_16
.Ljc_func_end11:
.Ljc_LIMIT:
	.asciz	"179769313486231580793728971405303415079934132710037826936173778980444968292764750946649017977587207096330286416692887910946555547851940402630657488671505820681908902000708383676273854845817711531764475730270069855571366959622842914819860834936475292719074168444365510704342711559699508093042880177904174497792"
tx_json_compact_end:
