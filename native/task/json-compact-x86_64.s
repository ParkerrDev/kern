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
	mov	r9, qword ptr [rdi + 8]
	mov	r10, qword ptr [rdi + 16]
	mov	rax, qword ptr [rdi + 24]
	mov	rsi, qword ptr [rdi + 32]
	test	rsi, rsi
	sete	cl
	mov	rdx, r10
	or	rdx, r9
	or	rdx, rax
	sets	dl
	sub	rax, r10
	setl	r8b
	or	r8b, cl
	or	r8b, dl
	cmp	r9, rax
	setg	al
	or	al, r8b
	mov	rax, -22
	jne	.Ljc_BB0_82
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
	mov	r8, qword ptr [rdi + 64]
	mov	rcx, qword ptr [rdi + 72]
	test	rcx, rcx
	sete	bpl
	mov	r14, r8
	or	r14, rdx
	sets	r14b
	or	r14b, bpl
	cmp	rdx, r8
	setg	bpl
	test	rbx, rbx
	sete	r15b
	or	r15b, bpl
	or	r15b, r14b
	test	r11, r11
	sets	bpl
	or	bpl, r15b
	jne	.Ljc_BB0_81
	mov	eax, dword ptr [rdi]
	mov	ebp, eax
	and	ebp, 1
	add	rsi, r10
	lea	rdi, [rsi + r9]
	mov	qword ptr [rsp + 8], rdi
	mov	qword ptr [rsp + 16], rcx
	mov	qword ptr [rsp + 24], rdx
	mov	qword ptr [rsp + 32], r8
	mov	qword ptr [rsp + 40], rbx
	mov	qword ptr [rsp + 48], r11
	mov	qword ptr [rsp + 56], 22
	mov	dword ptr [rsp + 64], ebp
	and	eax, 2
	mov	dword ptr [rsp + 68], eax
	test	r9, r9
	sete	al
	test	al, bpl
	jne	.Ljc_BB0_80
	test	r9, r9
	jle	.Ljc_BB0_15
	test	ebp, ebp
	jne	.Ljc_BB0_10
	movabs	rax, 4294977024
.Ljc_BB0_6:
	movzx	r10d, byte ptr [rsi]
	cmp	r10, 32
	ja	.Ljc_BB0_15
	bt	rax, r10
	jae	.Ljc_BB0_15
	inc	rsi
	dec	r9
	jne	.Ljc_BB0_6
	jmp	.Ljc_BB0_78
.Ljc_BB0_10:
	movabs	rax, 4294976000
.Ljc_BB0_11:
	movzx	r10d, byte ptr [rsi]
	cmp	r10, 32
	ja	.Ljc_BB0_15
	bt	rax, r10
	jae	.Ljc_BB0_15
	inc	rsi
	dec	r9
	jne	.Ljc_BB0_11
	jmp	.Ljc_BB0_78
.Ljc_BB0_15:
	cmp	rsi, rdi
	je	.Ljc_BB0_78
	lea	rbx, [rsp + 8]
	movabs	r14, 4294977024
	movabs	r15, 4294976000
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI0_0]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI0_1]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI0_2]
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI0_3]
	movabs	r12, 36028797027352577
	jmp	.Ljc_BB0_19
.Ljc_BB0_78:
	mov	edx, 22
.Ljc_BB0_79:
	neg	rdx
.Ljc_BB0_80:
	mov	rax, rdx
.Ljc_BB0_81:
	add	rsp, 72
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
.Ljc_BB0_82:
	ret
.Ljc_BB0_17:
	mov	rax, rdi
.Ljc_BB0_18:
	mov	rsi, rax
	cmp	rax, rdi
	je	.Ljc_BB0_77
.Ljc_BB0_19:
	movzx	eax, byte ptr [rsi]
	cmp	eax, 123
	je	.Ljc_BB0_31
	cmp	eax, 91
	je	.Ljc_BB0_31
	cmp	eax, 34
	jne	.Ljc_BB0_32
	lea	rax, [rsi + 1]
	mov	r9, rdi
	sub	r9, rax
	cmp	r9, 16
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
	add	r9, -16
	cmp	r9, 15
	jg	.Ljc_BB0_23
.Ljc_BB0_25:
	cmp	rax, rdi
	jae	.Ljc_BB0_45
.Ljc_BB0_26:
	movzx	r9d, byte ptr [rax]
	lea	r10d, [r9 - 127]
	cmp	r10b, -95
	jb	.Ljc_BB0_45
	cmp	r9b, 34
	je	.Ljc_BB0_45
	movzx	r9d, r9b
	cmp	r9d, 92
	je	.Ljc_BB0_45
	inc	rax
	cmp	rax, rdi
	jne	.Ljc_BB0_26
	mov	rax, rdi
	jmp	.Ljc_BB0_45
.Ljc_BB0_31:
	mov	rdi, rbx
	xor	edx, edx
	xor	ecx, ecx
	call	.Ljc_compound
	jmp	.Ljc_BB0_54
.Ljc_BB0_32:
	lea	ecx, [rax - 48]
	cmp	cl, 9
	ja	.Ljc_BB0_42
	lea	rcx, [rsi + 1]
	cmp	al, 48
	je	.Ljc_BB0_38
	cmp	rcx, rdi
	jae	.Ljc_BB0_38
.Ljc_BB0_35:
	movzx	edx, byte ptr [rcx]
	add	dl, -58
	cmp	dl, -10
	jb	.Ljc_BB0_38
	inc	rcx
	cmp	rcx, rdi
	jne	.Ljc_BB0_35
	mov	rcx, rdi
.Ljc_BB0_38:
	mov	rdx, rcx
	sub	rdx, rsi
	cmp	rdx, 19
	jg	.Ljc_BB0_42
	cmp	rcx, rdi
	je	.Ljc_BB0_76
	movzx	edi, byte ptr [rcx]
	add	edi, -46
	cmp	edi, 55
	ja	.Ljc_BB0_76
	bt	r12, rdi
	jae	.Ljc_BB0_76
.Ljc_BB0_42:
	cmp	al, 10
	je	.Ljc_BB0_77
	mov	rdi, rbx
	call	.Ljc_other_scalar
	jmp	.Ljc_BB0_54
.Ljc_BB0_44:
	rep		bsf	r9d, r10d
	add	rax, r9
.Ljc_BB0_45:
	cmp	rax, rdi
	je	.Ljc_BB0_53
	cmp	byte ptr [rax], 34
	jne	.Ljc_BB0_53
	inc	rax
	mov	rdi, rax
	sub	rdi, rsi
	sub	r8, rdx
	cmp	rdi, r8
	ja	.Ljc_BB0_87
	add	rcx, rdx
	add	rdx, rdi
	mov	qword ptr [rsp + 24], rdx
	cmp	rdi, 8
	jb	.Ljc_BB0_50
.Ljc_BB0_49:
	mov	rdx, qword ptr [rsi]
	mov	qword ptr [rcx], rdx
	add	rsi, 8
	add	rcx, 8
	add	rdi, -8
	cmp	rdi, 7
	ja	.Ljc_BB0_49
.Ljc_BB0_50:
	cmp	rdi, 4
	jae	.Ljc_BB0_73
	test	dil, 2
	jne	.Ljc_BB0_74
.Ljc_BB0_52:
	test	dil, 1
	je	.Ljc_BB0_55
	jmp	.Ljc_BB0_75
.Ljc_BB0_53:
	mov	rdi, rbx
	call	.Ljc_escaped
.Ljc_BB0_54:
	test	rax, rax
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI0_0]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI0_1]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI0_2]
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI0_3]
	je	.Ljc_BB0_77
.Ljc_BB0_55:
	mov	rdi, qword ptr [rsp + 8]
	cmp	rax, rdi
	jae	.Ljc_BB0_64
	test	ebp, ebp
	jne	.Ljc_BB0_60
.Ljc_BB0_57:
	movzx	ecx, byte ptr [rax]
	cmp	rcx, 32
	ja	.Ljc_BB0_64
	bt	r14, rcx
	jae	.Ljc_BB0_64
	inc	rax
	cmp	rax, rdi
	jne	.Ljc_BB0_57
	jmp	.Ljc_BB0_63
.Ljc_BB0_60:
	movzx	ecx, byte ptr [rax]
	cmp	rcx, 32
	ja	.Ljc_BB0_64
	bt	r15, rcx
	jae	.Ljc_BB0_64
	inc	rax
	cmp	rax, rdi
	jne	.Ljc_BB0_60
.Ljc_BB0_63:
	mov	rax, rdi
.Ljc_BB0_64:
	test	ebp, ebp
	je	.Ljc_BB0_83
	mov	rsi, qword ptr [rsp + 24]
	mov	r8, qword ptr [rsp + 32]
	cmp	rsi, r8
	je	.Ljc_BB0_85
	mov	rcx, qword ptr [rsp + 16]
	lea	rdx, [rsi + 1]
	mov	qword ptr [rsp + 24], rdx
	mov	byte ptr [rcx + rsi], 10
	cmp	rax, rdi
	je	.Ljc_BB0_80
	cmp	byte ptr [rax], 10
	jne	.Ljc_BB0_86
	inc	rax
	cmp	rax, rdi
	je	.Ljc_BB0_80
	jae	.Ljc_BB0_18
.Ljc_BB0_70:
	movzx	esi, byte ptr [rax]
	cmp	rsi, 32
	ja	.Ljc_BB0_18
	bt	r15, rsi
	jae	.Ljc_BB0_18
	inc	rax
	cmp	rax, rdi
	jne	.Ljc_BB0_70
	jmp	.Ljc_BB0_17
.Ljc_BB0_73:
	mov	edx, dword ptr [rsi]
	mov	dword ptr [rcx], edx
	add	rcx, 4
	add	rsi, 4
	test	dil, 2
	je	.Ljc_BB0_52
.Ljc_BB0_74:
	movzx	edx, word ptr [rsi]
	mov	word ptr [rcx], dx
	add	rcx, 2
	add	rsi, 2
	test	dil, 1
	je	.Ljc_BB0_55
.Ljc_BB0_75:
	movzx	edx, byte ptr [rsi]
	mov	byte ptr [rcx], dl
	jmp	.Ljc_BB0_55
.Ljc_BB0_76:
	mov	rdi, rbx
	mov	r13, rcx
	call	.Ljc_copy
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI0_3]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI0_2]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI0_1]
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI0_0]
	mov	ecx, eax
	mov	rax, r13
	test	ecx, ecx
	jne	.Ljc_BB0_55
.Ljc_BB0_77:
	mov	rdx, qword ptr [rsp + 56]
	jmp	.Ljc_BB0_79
.Ljc_BB0_83:
	mov	rdx, -22
	cmp	rax, rdi
	jne	.Ljc_BB0_80
	mov	rdx, qword ptr [rsp + 24]
	jmp	.Ljc_BB0_80
.Ljc_BB0_85:
	mov	rdx, -28
	jmp	.Ljc_BB0_80
.Ljc_BB0_86:
	mov	rdx, -22
	jmp	.Ljc_BB0_80
.Ljc_BB0_87:
	mov	edx, 28
	jmp	.Ljc_BB0_79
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
	cmp	edx, 127
	jne	.Ljc_BB1_2
	xor	eax, eax
	ret
.Ljc_BB1_2:
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	sub	rsp, 56
	mov	rbp, rcx
	mov	rbx, rdi
	mov	rcx, qword ptr [rdi + 16]
	cmp	rcx, qword ptr [rdi + 24]
	jne	.Ljc_BB1_6
.Ljc_BB1_3:
	mov	qword ptr [rbx + 48], 28
.Ljc_BB1_4:
	xor	eax, eax
.Ljc_BB1_5:
	add	rsp, 56
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	ret
.Ljc_BB1_6:
	mov	rax, rsi
	movzx	r8d, byte ptr [rsi]
	mov	rsi, qword ptr [rbx + 8]
	lea	rdi, [rcx + 1]
	mov	qword ptr [rbx + 16], rdi
	mov	byte ptr [rsi + rcx], r8b
	movzx	ecx, byte ptr [rax]
	mov	byte ptr [rsp + 7], cl
	cmp	cl, 123
	sete	r12b
	shl	r12b, 5
	mov	r13, qword ptr [rbx]
	inc	rax
	cmp	rax, r13
	jae	.Ljc_BB1_17
	cmp	dword ptr [rbx + 56], 0
	je	.Ljc_BB1_12
	movabs	rcx, 4294976000
.Ljc_BB1_9:
	movzx	esi, byte ptr [rax]
	cmp	rsi, 32
	ja	.Ljc_BB1_17
	bt	rcx, rsi
	jae	.Ljc_BB1_17
	inc	rax
	cmp	rax, r13
	jne	.Ljc_BB1_9
	jmp	.Ljc_BB1_16
.Ljc_BB1_12:
	movabs	rcx, 4294977024
.Ljc_BB1_13:
	movzx	esi, byte ptr [rax]
	cmp	rsi, 32
	ja	.Ljc_BB1_17
	bt	rcx, rsi
	jae	.Ljc_BB1_17
	inc	rax
	cmp	rax, r13
	jne	.Ljc_BB1_13
.Ljc_BB1_16:
	mov	rax, r13
.Ljc_BB1_17:
	or	r12b, 93
	mov	rcx, qword ptr [rbx + 40]
	mov	qword ptr [rsp + 40], rcx
	cmp	rax, r13
	jae	.Ljc_BB1_21
	cmp	byte ptr [rax], r12b
	jne	.Ljc_BB1_21
.Ljc_BB1_19:
	mov	rcx, qword ptr [rbx + 16]
	cmp	rcx, qword ptr [rbx + 24]
	je	.Ljc_BB1_3
	mov	rdx, qword ptr [rbx + 8]
	lea	rsi, [rcx + 1]
	mov	qword ptr [rbx + 16], rsi
	mov	byte ptr [rdx + rcx], r12b
	inc	rax
	jmp	.Ljc_BB1_5
.Ljc_BB1_21:
	inc	edx
	mov	dword ptr [rsp + 36], edx
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI1_0]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI1_1]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI1_2]
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI1_3]
	movabs	r9, 4294977024
	movabs	r14, 4294976000
	mov	qword ptr [rsp + 48], 0
	mov	r10, rbp
.Ljc_BB1_22:
	mov	r8, qword ptr [rbx + 16]
	cmp	byte ptr [rsp + 7], 123
	mov	qword ptr [rsp + 16], r10
	mov	qword ptr [rsp + 24], r8
	jne	.Ljc_BB1_34
	cmp	rax, r13
	je	.Ljc_BB1_4
	cmp	byte ptr [rax], 34
	jne	.Ljc_BB1_4
	lea	r15, [rax + 1]
	mov	rcx, qword ptr [rbx]
	mov	rdx, rcx
	sub	rdx, r15
	cmp	rdx, 16
	jl	.Ljc_BB1_28
.Ljc_BB1_26:
	movdqu	xmm0, xmmword ptr [r15]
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
	pmovmskb	esi, xmm0
	test	esi, esi
	jne	.Ljc_BB1_35
	add	r15, 16
	add	rdx, -16
	cmp	rdx, 15
	jg	.Ljc_BB1_26
.Ljc_BB1_28:
	cmp	r15, rcx
	jae	.Ljc_BB1_36
.Ljc_BB1_29:
	movzx	edx, byte ptr [r15]
	lea	esi, [rdx - 127]
	cmp	sil, -95
	jb	.Ljc_BB1_36
	cmp	dl, 34
	je	.Ljc_BB1_36
	movzx	edx, dl
	cmp	edx, 92
	je	.Ljc_BB1_36
	inc	r15
	cmp	r15, rcx
	jne	.Ljc_BB1_29
	mov	r15, rcx
	jmp	.Ljc_BB1_36
.Ljc_BB1_34:
	mov	r11, r10
	mov	r15, rax
	jmp	.Ljc_BB1_74
.Ljc_BB1_35:
	rep		bsf	edx, esi
	add	r15, rdx
.Ljc_BB1_36:
	cmp	r15, rcx
	je	.Ljc_BB1_44
	cmp	byte ptr [r15], 34
	jne	.Ljc_BB1_44
	inc	r15
	mov	rcx, r15
	sub	rcx, rax
	mov	rdx, qword ptr [rbx + 24]
	sub	rdx, r8
	cmp	rcx, rdx
	ja	.Ljc_BB1_3
	mov	rdx, qword ptr [rbx + 8]
	add	rdx, r8
	lea	rsi, [rcx + r8]
	mov	qword ptr [rbx + 16], rsi
	cmp	rcx, 8
	jb	.Ljc_BB1_41
.Ljc_BB1_40:
	mov	rsi, qword ptr [rax]
	mov	qword ptr [rdx], rsi
	add	rax, 8
	add	rdx, 8
	add	rcx, -8
	cmp	rcx, 7
	ja	.Ljc_BB1_40
.Ljc_BB1_41:
	cmp	rcx, 4
	jae	.Ljc_BB1_99
	test	cl, 2
	jne	.Ljc_BB1_100
.Ljc_BB1_43:
	test	cl, 1
	je	.Ljc_BB1_45
	jmp	.Ljc_BB1_101
.Ljc_BB1_44:
	mov	rdi, rbx
	mov	rsi, rax
	call	.Ljc_escaped
	mov	r8, qword ptr [rsp + 24]
	mov	r10, qword ptr [rsp + 16]
	mov	r15, rax
	test	rax, rax
	je	.Ljc_BB1_4
.Ljc_BB1_45:
	mov	rax, qword ptr [rbx + 16]
	mov	r9, rax
	sub	r9, r8
	mov	rcx, r10
	sub	rcx, rbp
	cmp	rcx, 32
	jl	.Ljc_BB1_48
	mov	rdi, rbx
	mov	rsi, rbp
	mov	rdx, r10
	mov	rcx, qword ptr [rsp + 40]
	call	.Ljc_lookup_wide
	mov	r10, qword ptr [rsp + 16]
	mov	r11, rax
	test	rax, rax
	js	.Ljc_BB1_4
	cmp	r11, r10
	je	.Ljc_BB1_51
	jmp	.Ljc_BB1_52
.Ljc_BB1_48:
	mov	byte ptr [rsp + 8], r12b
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
	mov	rax, qword ptr [rsp + 48]
	bt	rax, rcx
	mov	r11, r10
	jae	.Ljc_BB1_50
	mov	rcx, r8
	mov	rdi, rbx
	mov	rsi, rbp
	mov	rdx, r10
	mov	r8, r9
	call	.Ljc_lookup_small
	mov	r10, qword ptr [rsp + 16]
	mov	r11, rax
.Ljc_BB1_50:
	or	qword ptr [rsp + 48], r12
	movzx	r12d, byte ptr [rsp + 8]
	cmp	r11, r10
	jne	.Ljc_BB1_52
.Ljc_BB1_51:
	mov	rax, qword ptr [rbx + 40]
	sub	rax, r10
	cmp	rax, 1
	jle	.Ljc_BB1_3
.Ljc_BB1_52:
	cmp	r15, r13
	jae	.Ljc_BB1_61
	cmp	dword ptr [rbx + 56], 0
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI1_0]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI1_1]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI1_2]
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI1_3]
	movabs	r9, 4294977024
	mov	r8, qword ptr [rsp + 24]
	je	.Ljc_BB1_57
.Ljc_BB1_54:
	movzx	eax, byte ptr [r15]
	cmp	rax, 32
	ja	.Ljc_BB1_62
	bt	r14, rax
	jae	.Ljc_BB1_62
	inc	r15
	cmp	r15, r13
	jne	.Ljc_BB1_54
	jmp	.Ljc_BB1_60
.Ljc_BB1_57:
	movzx	eax, byte ptr [r15]
	cmp	rax, 32
	ja	.Ljc_BB1_62
	bt	r9, rax
	jae	.Ljc_BB1_62
	inc	r15
	cmp	r15, r13
	jne	.Ljc_BB1_57
.Ljc_BB1_60:
	mov	r15, r13
	jmp	.Ljc_BB1_62
.Ljc_BB1_61:
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI1_0]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI1_1]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI1_2]
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI1_3]
	movabs	r9, 4294977024
	mov	r8, qword ptr [rsp + 24]
.Ljc_BB1_62:
	cmp	r15, r13
	je	.Ljc_BB1_4
	cmp	byte ptr [r15], 58
	jne	.Ljc_BB1_4
	mov	rax, qword ptr [rbx + 16]
	cmp	rax, qword ptr [rbx + 24]
	je	.Ljc_BB1_3
	mov	rcx, qword ptr [rbx + 8]
	lea	rdx, [rax + 1]
	mov	qword ptr [rbx + 16], rdx
	mov	byte ptr [rcx + rax], 58
	inc	r15
	cmp	r15, r13
	jae	.Ljc_BB1_74
	cmp	dword ptr [rbx + 56], 0
	je	.Ljc_BB1_70
.Ljc_BB1_67:
	movzx	eax, byte ptr [r15]
	cmp	rax, 32
	ja	.Ljc_BB1_74
	bt	r14, rax
	jae	.Ljc_BB1_74
	inc	r15
	cmp	r15, r13
	jne	.Ljc_BB1_67
	jmp	.Ljc_BB1_73
.Ljc_BB1_70:
	movzx	eax, byte ptr [r15]
	cmp	rax, 32
	ja	.Ljc_BB1_74
	bt	r9, rax
	jae	.Ljc_BB1_74
	inc	r15
	cmp	r15, r13
	jne	.Ljc_BB1_70
.Ljc_BB1_73:
	mov	r15, r13
.Ljc_BB1_74:
	mov	rcx, qword ptr [rbx]
	cmp	r15, rcx
	je	.Ljc_BB1_4
	mov	rax, qword ptr [rbx + 16]
	movzx	esi, byte ptr [r15]
	cmp	esi, 123
	mov	qword ptr [rsp + 8], rax
	je	.Ljc_BB1_87
	cmp	esi, 91
	je	.Ljc_BB1_87
	cmp	esi, 34
	jne	.Ljc_BB1_88
	lea	rax, [r15 + 1]
	mov	rdx, rcx
	sub	rdx, rax
	cmp	rdx, 16
	jl	.Ljc_BB1_81
.Ljc_BB1_79:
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
	pmovmskb	esi, xmm0
	test	esi, esi
	jne	.Ljc_BB1_102
	add	rax, 16
	add	rdx, -16
	cmp	rdx, 15
	jg	.Ljc_BB1_79
.Ljc_BB1_81:
	cmp	rax, rcx
	jae	.Ljc_BB1_103
.Ljc_BB1_82:
	movzx	edx, byte ptr [rax]
	lea	esi, [rdx - 127]
	cmp	sil, -95
	jb	.Ljc_BB1_103
	cmp	dl, 34
	je	.Ljc_BB1_103
	movzx	edx, dl
	cmp	edx, 92
	je	.Ljc_BB1_103
	inc	rax
	cmp	rax, rcx
	jne	.Ljc_BB1_82
	mov	rax, rcx
	jmp	.Ljc_BB1_103
.Ljc_BB1_87:
	mov	r14d, r12d
	mov	r12, rbp
	mov	rbp, r11
	mov	rdi, rbx
	mov	rsi, r15
	mov	edx, dword ptr [rsp + 36]
	mov	rcx, r10
	call	.Ljc_compound
	jmp	.Ljc_BB1_109
.Ljc_BB1_88:
	lea	eax, [rsi - 48]
	cmp	al, 9
	ja	.Ljc_BB1_97
	lea	rax, [r15 + 1]
	cmp	sil, 48
	setne	dl
	cmp	rax, rcx
	setb	dil
	and	dil, dl
	cmp	dil, 1
	jne	.Ljc_BB1_93
.Ljc_BB1_90:
	movzx	edx, byte ptr [rax]
	add	dl, -58
	cmp	dl, -10
	jb	.Ljc_BB1_93
	inc	rax
	cmp	rax, rcx
	jne	.Ljc_BB1_90
	mov	rax, rcx
.Ljc_BB1_93:
	mov	rdx, rax
	sub	rdx, r15
	cmp	rdx, 19
	jg	.Ljc_BB1_97
	cmp	rax, rcx
	je	.Ljc_BB1_137
	movzx	ecx, byte ptr [rax]
	add	ecx, -46
	cmp	ecx, 55
	ja	.Ljc_BB1_137
	movabs	rdi, 36028797027352577
	bt	rdi, rcx
	jae	.Ljc_BB1_137
.Ljc_BB1_97:
	cmp	sil, 10
	je	.Ljc_BB1_4
	mov	r14d, r12d
	mov	r12, rbp
	mov	rbp, r11
	mov	rdi, rbx
	mov	rsi, r15
	call	.Ljc_other_scalar
	jmp	.Ljc_BB1_109
.Ljc_BB1_99:
	mov	esi, dword ptr [rax]
	mov	dword ptr [rdx], esi
	add	rdx, 4
	add	rax, 4
	test	cl, 2
	je	.Ljc_BB1_43
.Ljc_BB1_100:
	movzx	esi, word ptr [rax]
	mov	word ptr [rdx], si
	add	rdx, 2
	add	rax, 2
	test	cl, 1
	je	.Ljc_BB1_45
.Ljc_BB1_101:
	movzx	eax, byte ptr [rax]
	mov	byte ptr [rdx], al
	jmp	.Ljc_BB1_45
.Ljc_BB1_102:
	rep		bsf	edx, esi
	add	rax, rdx
.Ljc_BB1_103:
	cmp	rax, rcx
	je	.Ljc_BB1_108
	cmp	byte ptr [rax], 34
	jne	.Ljc_BB1_108
	inc	rax
	mov	rdx, rax
	sub	rdx, r15
	mov	rcx, qword ptr [rbx + 24]
	mov	rsi, qword ptr [rsp + 8]
	sub	rcx, rsi
	cmp	rdx, rcx
	ja	.Ljc_BB1_3
	mov	rcx, qword ptr [rbx + 8]
	add	rcx, rsi
	add	rsi, rdx
	mov	qword ptr [rbx + 16], rsi
	cmp	rdx, 8
	jb	.Ljc_BB1_140
.Ljc_BB1_107:
	mov	rsi, qword ptr [r15]
	mov	qword ptr [rcx], rsi
	add	r15, 8
	add	rcx, 8
	add	rdx, -8
	cmp	rdx, 7
	ja	.Ljc_BB1_107
	jmp	.Ljc_BB1_140
.Ljc_BB1_108:
	mov	r14d, r12d
	mov	r12, rbp
	mov	rbp, r11
	mov	rdi, rbx
	mov	rsi, r15
	call	.Ljc_escaped
.Ljc_BB1_109:
	test	rax, rax
	mov	r10, qword ptr [rsp + 16]
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI1_0]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI1_1]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI1_2]
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI1_3]
	movabs	r9, 4294977024
	mov	r8, qword ptr [rsp + 24]
	mov	r11, rbp
	mov	rbp, r12
	mov	r12d, r14d
	movabs	r14, 4294976000
	je	.Ljc_BB1_4
.Ljc_BB1_110:
	cmp	byte ptr [rsp + 7], 123
	jne	.Ljc_BB1_113
	cmp	r11, r10
	jne	.Ljc_BB1_122
	mov	rcx, qword ptr [rbx + 32]
	mov	qword ptr [rcx + 8*r10], r8
	mov	rcx, qword ptr [rbx + 32]
	mov	rdx, qword ptr [rsp + 8]
	mov	qword ptr [rcx + 8*r10 + 8], rdx
	add	r10, 2
.Ljc_BB1_113:
	cmp	rax, r13
	jae	.Ljc_BB1_123
.Ljc_BB1_114:
	cmp	dword ptr [rbx + 56], 0
	je	.Ljc_BB1_118
.Ljc_BB1_115:
	movzx	ecx, byte ptr [rax]
	cmp	rcx, 32
	ja	.Ljc_BB1_123
	bt	r14, rcx
	jae	.Ljc_BB1_123
	inc	rax
	cmp	rax, r13
	jne	.Ljc_BB1_115
	jmp	.Ljc_BB1_121
.Ljc_BB1_118:
	movzx	ecx, byte ptr [rax]
	cmp	rcx, 32
	ja	.Ljc_BB1_123
	bt	r9, rcx
	jae	.Ljc_BB1_123
	inc	rax
	cmp	rax, r13
	jne	.Ljc_BB1_118
.Ljc_BB1_121:
	mov	rax, r13
	jmp	.Ljc_BB1_123
.Ljc_BB1_122:
	mov	rdi, rbx
	mov	rsi, r11
	mov	rdx, r10
	mov	rcx, r8
	mov	r8, qword ptr [rsp + 8]
	mov	r15, rax
	call	.Ljc_replace
	movabs	r9, 4294977024
	movdqu	xmm7, xmmword ptr [rip + .Ljc_CPI1_3]
	movdqu	xmm6, xmmword ptr [rip + .Ljc_CPI1_2]
	movdqu	xmm5, xmmword ptr [rip + .Ljc_CPI1_1]
	movdqu	xmm4, xmmword ptr [rip + .Ljc_CPI1_0]
	mov	r10, qword ptr [rsp + 16]
	mov	rax, r15
	cmp	rax, r13
	jb	.Ljc_BB1_114
.Ljc_BB1_123:
	cmp	rax, r13
	je	.Ljc_BB1_4
	movzx	ecx, byte ptr [rax]
	cmp	cl, r12b
	je	.Ljc_BB1_148
	cmp	cl, 44
	jne	.Ljc_BB1_4
	mov	rcx, qword ptr [rbx + 16]
	cmp	rcx, qword ptr [rbx + 24]
	je	.Ljc_BB1_3
	mov	rdx, qword ptr [rbx + 8]
	lea	rsi, [rcx + 1]
	mov	qword ptr [rbx + 16], rsi
	mov	byte ptr [rdx + rcx], 44
	inc	rax
	cmp	rax, r13
	jae	.Ljc_BB1_22
	cmp	dword ptr [rbx + 56], 0
	je	.Ljc_BB1_133
.Ljc_BB1_129:
	movzx	ecx, byte ptr [rax]
	cmp	rcx, 32
	ja	.Ljc_BB1_22
	bt	r14, rcx
	jae	.Ljc_BB1_22
	inc	rax
	cmp	rax, r13
	jne	.Ljc_BB1_129
	mov	rax, r13
	jmp	.Ljc_BB1_22
.Ljc_BB1_133:
	movzx	ecx, byte ptr [rax]
	cmp	rcx, 32
	ja	.Ljc_BB1_22
	bt	r9, rcx
	jae	.Ljc_BB1_22
	inc	rax
	cmp	rax, r13
	jne	.Ljc_BB1_133
	mov	rax, r13
	jmp	.Ljc_BB1_22
.Ljc_BB1_137:
	mov	rcx, qword ptr [rbx + 24]
	mov	rsi, qword ptr [rsp + 8]
	sub	rcx, rsi
	cmp	rdx, rcx
	ja	.Ljc_BB1_3
	mov	rcx, qword ptr [rbx + 8]
	add	rcx, rsi
	add	rsi, rdx
	mov	qword ptr [rbx + 16], rsi
	cmp	rdx, 8
	jb	.Ljc_BB1_140
.Ljc_BB1_139:
	mov	rsi, qword ptr [r15]
	mov	qword ptr [rcx], rsi
	add	r15, 8
	add	rcx, 8
	add	rdx, -8
	cmp	rdx, 7
	ja	.Ljc_BB1_139
.Ljc_BB1_140:
	cmp	rdx, 4
	jae	.Ljc_BB1_143
	test	dl, 2
	jne	.Ljc_BB1_144
.Ljc_BB1_142:
	test	dl, 1
	je	.Ljc_BB1_110
	jmp	.Ljc_BB1_145
.Ljc_BB1_143:
	mov	esi, dword ptr [r15]
	mov	dword ptr [rcx], esi
	add	rcx, 4
	add	r15, 4
	test	dl, 2
	je	.Ljc_BB1_142
.Ljc_BB1_144:
	movzx	esi, word ptr [r15]
	mov	word ptr [rcx], si
	add	rcx, 2
	add	r15, 2
	test	dl, 1
	je	.Ljc_BB1_110
.Ljc_BB1_145:
	movzx	edx, byte ptr [r15]
	mov	byte ptr [rcx], dl
	jmp	.Ljc_BB1_110
.Ljc_BB1_148:
	mov	rcx, qword ptr [rsp + 40]
	mov	qword ptr [rbx + 40], rcx
	cmp	byte ptr [rsp + 7], 123
	jne	.Ljc_BB1_19
	cmp	dword ptr [rbx + 60], 0
	je	.Ljc_BB1_19
	mov	rdi, rbx
	mov	rsi, rbp
	mov	rdx, r10
	mov	r14, rax
	call	.Ljc_sorted
	mov	ecx, eax
	mov	rax, r14
	test	ecx, ecx
	jne	.Ljc_BB1_19
	jmp	.Ljc_BB1_4
.Ljc_func_end1:
.Ljc_copy:
	mov	rax, qword ptr [rdi + 16]
	mov	rcx, qword ptr [rdi + 24]
	sub	rcx, rax
	cmp	rdx, rcx
	jbe	.Ljc_BB2_3
	mov	qword ptr [rdi + 48], 28
	xor	eax, eax
	ret
.Ljc_BB2_3:
	mov	rcx, qword ptr [rdi + 8]
	add	rcx, rax
	add	rax, rdx
	mov	qword ptr [rdi + 16], rax
	cmp	rdx, 8
	jb	.Ljc_BB2_10
	lea	rax, [rdx - 8]
	mov	edi, eax
	shr	edi, 3
	inc	edi
	and	edi, 7
	je	.Ljc_BB2_8
	shl	edi, 3
	xor	r8d, r8d
.Ljc_BB2_6:
	mov	r9, qword ptr [rsi + r8]
	mov	qword ptr [rcx + r8], r9
	add	r8, 8
	cmp	rdi, r8
	jne	.Ljc_BB2_6
	add	rcx, r8
	sub	rdx, r8
	add	rsi, r8
.Ljc_BB2_8:
	cmp	rax, 56
	jb	.Ljc_BB2_10
.Ljc_BB2_9:
	mov	rax, qword ptr [rsi]
	mov	qword ptr [rcx], rax
	mov	rax, qword ptr [rsi + 8]
	mov	qword ptr [rcx + 8], rax
	mov	rax, qword ptr [rsi + 16]
	mov	qword ptr [rcx + 16], rax
	mov	rax, qword ptr [rsi + 24]
	mov	qword ptr [rcx + 24], rax
	mov	rax, qword ptr [rsi + 32]
	mov	qword ptr [rcx + 32], rax
	mov	rax, qword ptr [rsi + 40]
	mov	qword ptr [rcx + 40], rax
	mov	rax, qword ptr [rsi + 48]
	mov	qword ptr [rcx + 48], rax
	mov	rax, qword ptr [rsi + 56]
	mov	qword ptr [rcx + 56], rax
	add	rsi, 64
	add	rcx, 64
	add	rdx, -64
	cmp	rdx, 7
	ja	.Ljc_BB2_9
.Ljc_BB2_10:
	cmp	rdx, 4
	jae	.Ljc_BB2_11
	test	dl, 2
	jne	.Ljc_BB2_13
.Ljc_BB2_14:
	mov	eax, 1
	test	dl, 1
	jne	.Ljc_BB2_15
.Ljc_BB2_2:
	ret
.Ljc_BB2_11:
	mov	eax, dword ptr [rsi]
	mov	dword ptr [rcx], eax
	add	rcx, 4
	add	rsi, 4
	test	dl, 2
	je	.Ljc_BB2_14
.Ljc_BB2_13:
	movzx	eax, word ptr [rsi]
	mov	word ptr [rcx], ax
	add	rcx, 2
	add	rsi, 2
	mov	eax, 1
	test	dl, 1
	je	.Ljc_BB2_2
.Ljc_BB2_15:
	movzx	edx, byte ptr [rsi]
	mov	byte ptr [rcx], dl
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
	jmp	.Ljc_BB3_20
.Ljc_BB3_2:
	mov	rax, qword ptr [rsp + 8]
	mov	rdx, qword ptr [r14 + 16]
	mov	rcx, qword ptr [r14 + 24]
	sub	rcx, rdx
	cmp	rax, rcx
	jbe	.Ljc_BB3_3
	mov	qword ptr [r14 + 48], 28
.Ljc_BB3_20:
	xor	ebx, ebx
.Ljc_BB3_21:
	mov	rax, rbx
	add	rsp, 312
	pop	rbx
	pop	r14
	ret
.Ljc_BB3_3:
	mov	rcx, qword ptr [r14 + 8]
	add	rcx, rdx
	add	rdx, rax
	mov	qword ptr [r14 + 16], rdx
	cmp	rax, 8
	jb	.Ljc_BB3_4
	lea	rsi, [rax - 8]
	mov	edi, esi
	shr	edi, 3
	inc	edi
	and	edi, 7
	je	.Ljc_BB3_6
	shl	edi, 3
	xor	edx, edx
.Ljc_BB3_8:
	mov	r8, qword ptr [rbx + rdx]
	mov	qword ptr [rcx + rdx], r8
	add	rdx, 8
	cmp	rdi, rdx
	jne	.Ljc_BB3_8
	add	rcx, rdx
	sub	rax, rdx
	add	rdx, rbx
	cmp	rsi, 56
	jae	.Ljc_BB3_11
	jmp	.Ljc_BB3_12
.Ljc_BB3_4:
	mov	rdx, rbx
	jmp	.Ljc_BB3_12
.Ljc_BB3_6:
	mov	rdx, rbx
	cmp	rsi, 56
	jb	.Ljc_BB3_12
.Ljc_BB3_11:
	mov	rsi, qword ptr [rdx]
	mov	qword ptr [rcx], rsi
	mov	rsi, qword ptr [rdx + 8]
	mov	qword ptr [rcx + 8], rsi
	mov	rsi, qword ptr [rdx + 16]
	mov	qword ptr [rcx + 16], rsi
	mov	rsi, qword ptr [rdx + 24]
	mov	qword ptr [rcx + 24], rsi
	mov	rsi, qword ptr [rdx + 32]
	mov	qword ptr [rcx + 32], rsi
	mov	rsi, qword ptr [rdx + 40]
	mov	qword ptr [rcx + 40], rsi
	mov	rsi, qword ptr [rdx + 48]
	mov	qword ptr [rcx + 48], rsi
	mov	rsi, qword ptr [rdx + 56]
	mov	qword ptr [rcx + 56], rsi
	add	rdx, 64
	add	rcx, 64
	add	rax, -64
	cmp	rax, 7
	ja	.Ljc_BB3_11
.Ljc_BB3_12:
	cmp	rax, 4
	jae	.Ljc_BB3_13
	test	al, 2
	jne	.Ljc_BB3_15
.Ljc_BB3_16:
	test	al, 1
	je	.Ljc_BB3_18
.Ljc_BB3_17:
	movzx	eax, byte ptr [rdx]
	mov	byte ptr [rcx], al
.Ljc_BB3_18:
	add	rbx, qword ptr [rsp + 8]
	jmp	.Ljc_BB3_21
.Ljc_BB3_13:
	mov	esi, dword ptr [rdx]
	mov	dword ptr [rcx], esi
	add	rcx, 4
	add	rdx, 4
	test	al, 2
	je	.Ljc_BB3_16
.Ljc_BB3_15:
	movzx	esi, word ptr [rdx]
	mov	word ptr [rcx], si
	add	rcx, 2
	add	rdx, 2
	test	al, 1
	jne	.Ljc_BB3_17
	jmp	.Ljc_BB3_18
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
	mov	r12, rcx
	sub	r12, qword ptr [rdi + 40]
	mov	r10, rdx
	sub	r10, rsi
	cmp	r10, r12
	mov	qword ptr [rsp - 24], rdx
	jge	.Ljc_BB7_1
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
.Ljc_BB7_1:
	lea	r12, [r10 + r10]
	mov	rax, rcx
	sub	rax, rdx
	add	rax, -2
	cmp	r12, rax
	jle	.Ljc_BB7_3
	mov	qword ptr [rdi + 48], 28
	mov	rax, -1
	jmp	.Ljc_BB7_46
.Ljc_BB7_3:
	mov	rax, rcx
	sub	rax, r12
	mov	qword ptr [rdi + 40], rax
	mov	r11, qword ptr [rdi + 32]
	test	r10, r10
	jle	.Ljc_BB7_9
	mov	ebx, r12d
	and	ebx, 6
	mov	r10, rsi
	sub	r10, rdx
	add	r10, r10
	cmp	r10, -8
	jbe	.Ljc_BB7_14
	xor	r10d, r10d
	jmp	.Ljc_BB7_7
.Ljc_BB7_30:
	mov	r13, r12
	add	r10, r11
	inc	r10
	and	r15, -4
	neg	r15
	mov	r8d, 2
	mov	r14, r9
.Ljc_BB7_31:
	movzx	edx, byte ptr [r10 + r8 - 2]
	xor	r14, rdx
	imul	r14, rax
	movzx	edx, byte ptr [r10 + r8 - 1]
	xor	rdx, r14
	imul	rdx, rax
	movzx	r12d, byte ptr [r10 + r8]
	xor	r12, rdx
	imul	r12, rax
	movzx	r14d, byte ptr [r10 + r8 + 1]
	xor	r14, r12
	imul	r14, rax
	lea	rdx, [r15 + r8]
	add	rdx, 4
	add	r8, 4
	cmp	rdx, 2
	jne	.Ljc_BB7_31
	test	rbx, rbx
	je	.Ljc_BB7_33
	lea	r10, [r8 - 1]
	mov	rdx, qword ptr [rsp - 24]
	mov	r12, r13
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
	dec	r12
	and	r8, r12
	mov	rax, qword ptr [rcx + 8*r8]
	cmp	rax, -1
	je	.Ljc_BB7_45
	lea	rbx, [r9 + 1]
	test	r9, r9
	jne	.Ljc_BB7_40
	jmp	.Ljc_BB7_38
.Ljc_BB7_39:
	inc	r8
	and	r8, r12
	mov	rax, qword ptr [rcx + 8*r8]
	cmp	rax, -1
	je	.Ljc_BB7_45
.Ljc_BB7_38:
	mov	rdi, qword ptr [rsi + 8*rax + 8]
	sub	rdi, qword ptr [rsi + 8*rax]
	cmp	rdi, rbx
	jne	.Ljc_BB7_39
	jmp	.Ljc_BB7_46
.Ljc_BB7_44:
	inc	r8
	and	r8, r12
	mov	rax, qword ptr [rcx + 8*r8]
	cmp	rax, -1
	je	.Ljc_BB7_45
.Ljc_BB7_40:
	mov	r10, qword ptr [rsi + 8*rax]
	mov	r14, qword ptr [rsi + 8*rax + 8]
	sub	r14, r10
	cmp	r14, rbx
	jne	.Ljc_BB7_44
	add	r10, r11
	xor	r14d, r14d
.Ljc_BB7_43:
	movzx	ebp, byte ptr [rdi + r14]
	cmp	bpl, byte ptr [r10 + r14]
	jne	.Ljc_BB7_44
	inc	r14
	cmp	r9, r14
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
.Ljc_BB7_14:
	movabs	r14, 9223372036854775800
	and	r14, r12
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
	jge	.Ljc_BB7_27
	mov	qword ptr [rsp - 8], r8
	lea	rax, [r11 + 8*rax]
	movabs	rcx, -7046029254386353131
	lea	r11, [r12 - 1]
	mov	qword ptr [rsp - 16], r12
.Ljc_BB7_11:
	mov	r10, qword ptr [rdi + 32]
	mov	r8, qword ptr [r10 + 8*rsi]
	mov	r10, qword ptr [r10 + 8*rsi + 8]
	mov	rbx, r8
	not	rbx
	add	rbx, r10
	cmp	rbx, 3
	jb	.Ljc_BB7_23
	mov	r14, qword ptr [rdi + 8]
	sub	r10, r8
	lea	rbp, [r10 - 3]
	add	r10, -4
	mov	r15d, ebp
	and	r15d, 3
	cmp	r10, 3
	jae	.Ljc_BB7_16
	mov	r10d, 1
	mov	r13d, 2
	jmp	.Ljc_BB7_21
.Ljc_BB7_16:
	lea	r10, [r14 + r8]
	inc	r10
	and	rbp, -4
	neg	rbp
	mov	r13d, 2
.Ljc_BB7_17:
	movzx	edx, byte ptr [r10 + r13 - 2]
	xor	rbx, rdx
	imul	rbx, rcx
	movzx	edx, byte ptr [r10 + r13 - 1]
	xor	rdx, rbx
	imul	rdx, rcx
	movzx	r12d, byte ptr [r10 + r13]
	xor	r12, rdx
	imul	r12, rcx
	movzx	ebx, byte ptr [r10 + r13 + 1]
	xor	rbx, r12
	imul	rbx, rcx
	lea	rdx, [1*r13 + 4]
	add	rdx, rbp
	add	r13, 4
	cmp	rdx, 2
	jne	.Ljc_BB7_17
	test	r15, r15
	je	.Ljc_BB7_19
	lea	r10, [r13 - 1]
	mov	rdx, qword ptr [rsp - 24]
	mov	r12, qword ptr [rsp - 16]
.Ljc_BB7_21:
	add	r14, r8
.Ljc_BB7_22:
	movzx	r8d, byte ptr [r14 + r10]
	mov	r10, r13
	xor	rbx, r8
	imul	rbx, rcx
	inc	r13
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
	mov	rdx, qword ptr [rsp - 24]
	mov	r12, qword ptr [rsp - 16]
	jmp	.Ljc_BB7_23
.Ljc_BB7_26:
	mov	r8, qword ptr [rsp - 8]
	jmp	.Ljc_BB7_27
.Ljc_BB7_33:
	mov	rdx, qword ptr [rsp - 24]
	mov	r12, r13
	jmp	.Ljc_BB7_36
.Ljc_func_end7:
.Ljc_lookup_small:
	mov	rax, rdx
	cmp	rsi, rdx
	jge	.Ljc_BB8_12
	push	rbp
	push	rbx
	mov	rdx, qword ptr [rdi + 32]
	lea	r9, [r8 + 1]
	test	r8, r8
	jne	.Ljc_BB8_6
	jmp	.Ljc_BB8_3
.Ljc_BB8_2:
	add	rsi, 2
	cmp	rsi, rax
	jge	.Ljc_BB8_11
.Ljc_BB8_3:
	mov	rcx, qword ptr [rdx + 8*rsi + 8]
	sub	rcx, qword ptr [rdx + 8*rsi]
	cmp	rcx, r9
	jne	.Ljc_BB8_2
	jmp	.Ljc_BB8_10
.Ljc_BB8_5:
	add	rsi, 2
	cmp	rsi, rax
	jge	.Ljc_BB8_11
.Ljc_BB8_6:
	mov	r10, qword ptr [rdx + 8*rsi]
	mov	r11, qword ptr [rdx + 8*rsi + 8]
	sub	r11, r10
	cmp	r11, r9
	jne	.Ljc_BB8_5
	mov	rbx, qword ptr [rdi + 8]
	lea	r11, [rbx + rcx]
	add	r10, rbx
	xor	ebx, ebx
.Ljc_BB8_8:
	movzx	ebp, byte ptr [r11 + rbx]
	cmp	bpl, byte ptr [r10 + rbx]
	jne	.Ljc_BB8_5
	inc	rbx
	cmp	r8, rbx
	jne	.Ljc_BB8_8
.Ljc_BB8_10:
	mov	rax, rsi
.Ljc_BB8_11:
	pop	rbx
	pop	rbp
.Ljc_BB8_12:
	ret
.Ljc_func_end8:
.Ljc_replace:
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	mov	r9, qword ptr [rdi + 32]
	mov	r13, qword ptr [r9 + 8*rsi + 8]
	lea	rax, [rsi + 2]
	cmp	rax, rdx
	jne	.Ljc_BB9_2
	mov	qword ptr [rsp - 16], rcx
	lea	rcx, [rdi + 16]
	mov	qword ptr [rsp - 8], rcx
	mov	r10, qword ptr [rdi + 8]
	mov	r15, qword ptr [rdi + 16]
	mov	cl, 1
	xor	ebx, ebx
	mov	r14, r15
	sub	r14, r8
	jne	.Ljc_BB9_12
	jmp	.Ljc_BB9_19
.Ljc_BB9_2:
	mov	r14, qword ptr [r9 + 8*rsi + 16]
	lea	r9, [rdi + 16]
	mov	rbx, rcx
	mov	r10, qword ptr [rdi + 8]
	mov	r15, qword ptr [rdi + 16]
	sub	rbx, r14
	mov	qword ptr [rsp - 8], r9
	jne	.Ljc_BB9_4
	xor	ebx, ebx
	mov	cl, 1
	mov	qword ptr [rsp - 16], r14
	mov	r14, r15
	sub	r14, r8
	jne	.Ljc_BB9_12
	jmp	.Ljc_BB9_19
.Ljc_BB9_4:
	mov	qword ptr [rsp - 24], rsi
	mov	r12d, ebx
	and	r12d, 3
	mov	rsi, r14
	sub	rsi, rcx
	cmp	rsi, -4
	jbe	.Ljc_BB9_14
	xor	ecx, ecx
	jmp	.Ljc_BB9_6
.Ljc_BB9_14:
	mov	rcx, r13
	lea	r13, [r10 + r14]
	mov	rbp, rbx
	and	rbp, -4
	mov	rsi, rcx
	lea	r11, [rcx + r10]
	add	r11, 3
	xor	ecx, ecx
.Ljc_BB9_15:
	movzx	r9d, byte ptr [r13 + rcx - 1]
	mov	byte ptr [r11 + rcx - 3], r9b
	movzx	r9d, byte ptr [r13 + rcx]
	mov	byte ptr [r11 + rcx - 2], r9b
	movzx	r9d, byte ptr [r13 + rcx + 1]
	mov	byte ptr [r11 + rcx - 1], r9b
	movzx	r9d, byte ptr [r13 + rcx + 2]
	mov	byte ptr [r11 + rcx], r9b
	add	rcx, 4
	cmp	rbp, rcx
	jne	.Ljc_BB9_15
	test	r12, r12
	mov	r13, rsi
	je	.Ljc_BB9_10
.Ljc_BB9_6:
	mov	r9, r13
	lea	r11, [rcx + r13]
	add	r11, r10
	add	rcx, r14
	add	rcx, r10
	dec	rcx
	xor	r13d, r13d
.Ljc_BB9_7:
	movzx	ebp, byte ptr [rcx + r13]
	mov	byte ptr [r11 + r13], bpl
	inc	r13
	cmp	r12, r13
	jne	.Ljc_BB9_7
	xor	ecx, ecx
	mov	qword ptr [rsp - 16], r14
	mov	rsi, qword ptr [rsp - 24]
	mov	r13, r9
	mov	r14, r15
	sub	r14, r8
	je	.Ljc_BB9_19
.Ljc_BB9_12:
	mov	r12d, r14d
	and	r12d, 3
	mov	r11, r8
	sub	r11, r15
	cmp	r11, -4
	jbe	.Ljc_BB9_35
	xor	r15d, r15d
	jmp	.Ljc_BB9_17
.Ljc_BB9_35:
	mov	r9, r13
	mov	r13, r14
	and	r13, -4
	lea	r11, [r8 + r10]
	add	r11, 3
	mov	qword ptr [rsp - 24], r9
	lea	r15, [rbx + r9]
	lea	rbp, [r10 + r15]
	add	rbp, 3
	xor	r15d, r15d
.Ljc_BB9_36:
	movzx	r9d, byte ptr [r11 + r15 - 3]
	mov	byte ptr [rbp + r15 - 3], r9b
	movzx	r9d, byte ptr [r11 + r15 - 2]
	mov	byte ptr [rbp + r15 - 2], r9b
	movzx	r9d, byte ptr [r11 + r15 - 1]
	mov	byte ptr [rbp + r15 - 1], r9b
	movzx	r9d, byte ptr [r11 + r15]
	mov	byte ptr [rbp + r15], r9b
	add	r15, 4
	cmp	r13, r15
	jne	.Ljc_BB9_36
	test	r12, r12
	mov	r13, qword ptr [rsp - 24]
	je	.Ljc_BB9_19
.Ljc_BB9_17:
	lea	r11, [rbx + r15]
	add	r11, r13
	add	r11, r10
	add	r8, r10
	add	r8, r15
	xor	r15d, r15d
.Ljc_BB9_18:
	movzx	r9d, byte ptr [r8 + r15]
	mov	byte ptr [r11 + r15], r9b
	inc	r15
	cmp	r12, r15
	jne	.Ljc_BB9_18
.Ljc_BB9_19:
	lea	r15, [rbx + r13]
	lea	r8, [r15 + r14]
	mov	r12, qword ptr [rsp - 8]
	mov	qword ptr [r12], r8
	test	cl, cl
	jne	.Ljc_BB9_34
	lea	r8, [r10 + r13]
	add	rbx, r8
	lea	rcx, [r10 + r15]
	dec	rcx
	mov	r11, r8
.Ljc_BB9_21:
	movzx	r9d, byte ptr [r11]
	movzx	ebp, byte ptr [rcx]
	mov	byte ptr [r11], bpl
	inc	r11
	mov	byte ptr [rcx], r9b
	cmp	r11, rcx
	lea	rcx, [rcx - 1]
	jb	.Ljc_BB9_21
	mov	rcx, qword ptr [r12]
	cmp	r15, rcx
	jae	.Ljc_BB9_26
	add	rcx, r10
	dec	rcx
.Ljc_BB9_24:
	movzx	r9d, byte ptr [rbx]
	movzx	r11d, byte ptr [rcx]
	mov	byte ptr [rbx], r11b
	inc	rbx
	mov	byte ptr [rcx], r9b
	cmp	rbx, rcx
	lea	rcx, [rcx - 1]
	jb	.Ljc_BB9_24
	mov	rcx, qword ptr [r12]
.Ljc_BB9_26:
	cmp	r13, rcx
	jae	.Ljc_BB9_29
	add	rcx, r10
	dec	rcx
.Ljc_BB9_28:
	movzx	r9d, byte ptr [r8]
	movzx	r10d, byte ptr [rcx]
	mov	byte ptr [r8], r10b
	inc	r8
	mov	byte ptr [rcx], r9b
	cmp	r8, rcx
	lea	rcx, [rcx - 1]
	jb	.Ljc_BB9_28
.Ljc_BB9_29:
	cmp	rax, rdx
	jge	.Ljc_BB9_34
	sub	r13, qword ptr [rsp - 16]
	lea	rcx, [r14 + r13]
	inc	rcx
	mov	r9d, edx
	xor	r9d, 2
	sub	r9d, esi
	mov	r8, rdx
	sub	r8, rsi
	add	r8, -3
	and	r9d, 3
	je	.Ljc_BB9_32
.Ljc_BB9_31:
	mov	rsi, qword ptr [rdi + 32]
	add	qword ptr [rsi + 8*rax], rcx
	inc	rax
	dec	r9
	jne	.Ljc_BB9_31
.Ljc_BB9_32:
	cmp	r8, 3
	jb	.Ljc_BB9_34
.Ljc_BB9_33:
	mov	rsi, qword ptr [rdi + 32]
	add	qword ptr [rsi + 8*rax], rcx
	mov	rsi, qword ptr [rdi + 32]
	add	qword ptr [rsi + 8*rax + 8], rcx
	mov	rsi, qword ptr [rdi + 32]
	add	qword ptr [rsi + 8*rax + 16], rcx
	mov	rsi, qword ptr [rdi + 32]
	add	qword ptr [rsi + 8*rax + 24], rcx
	add	rax, 4
	cmp	rdx, rax
	jne	.Ljc_BB9_33
.Ljc_BB9_34:
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	ret
.Ljc_BB9_10:
	xor	ecx, ecx
	mov	qword ptr [rsp - 16], r14
	mov	rsi, qword ptr [rsp - 24]
	mov	r14, r15
	sub	r14, r8
	jne	.Ljc_BB9_12
	jmp	.Ljc_BB9_19
.Ljc_func_end9:
.Ljc_sorted:
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	mov	rbx, rdx
	sub	rbx, rsi
	mov	eax, 1
	cmp	rbx, 4
	jl	.Ljc_BB10_137
	mov	rax, rbx
	shr	rax, 63
	add	rax, rbx
	sar	rax
	mov	rcx, qword ptr [rdi + 40]
	sub	rcx, rdx
	mov	qword ptr [rsp - 80], rax
	add	rax, rax
	cmp	rcx, rax
	jl	.Ljc_BB10_136
	mov	qword ptr [rsp - 56], rax
	mov	rcx, qword ptr [rdi + 32]
	mov	r14, qword ptr [rsp - 80]
	lea	r8, [r14 - 1]
	mov	eax, r14d
	and	eax, 3
	cmp	r8, 3
	jae	.Ljc_BB10_61
	xor	r15d, r15d
	jmp	.Ljc_BB10_5
.Ljc_BB10_61:
	movabs	r8, 4611686018427387900
	and	r8, r14
	lea	r9, [rcx + 8*rdx]
	add	r9, 24
	xor	r15d, r15d
	mov	r10, rsi
.Ljc_BB10_62:
	mov	qword ptr [r9 + 8*r15 - 24], r10
	lea	r11, [r10 + 2]
	mov	qword ptr [r9 + 8*r15 - 16], r11
	lea	r11, [r10 + 4]
	mov	qword ptr [r9 + 8*r15 - 8], r11
	lea	r11, [r10 + 6]
	mov	qword ptr [r9 + 8*r15], r11
	add	r15, 4
	add	r10, 8
	cmp	r8, r15
	jne	.Ljc_BB10_62
	test	rax, rax
	je	.Ljc_BB10_7
.Ljc_BB10_5:
	lea	r8, [8*rdx]
	lea	r8, [r8 + 8*r15]
	add	r8, rcx
	lea	r11, [rsi + 2*r15]
	add	eax, eax
	xor	r9d, r9d
.Ljc_BB10_6:
	lea	r10, [r11 + r9]
	mov	qword ptr [r8 + 4*r9], r10
	add	r9, 2
	cmp	rax, r9
	jne	.Ljc_BB10_6
.Ljc_BB10_7:
	mov	qword ptr [rsp - 48], rsi
	lea	r15, [rcx + 8*rdx]
	cmp	rbx, 34
	mov	qword ptr [rsp - 40], rdx
	jae	.Ljc_BB10_8
	cmp	r14, 3
	mov	eax, 2
	cmovge	rax, r14
	mov	qword ptr [rsp - 72], rax
	mov	ecx, 1
	mov	edx, -1
	jmp	.Ljc_BB10_64
.Ljc_BB10_108:
	xor	r8d, r8d
.Ljc_BB10_109:
	mov	qword ptr [r15 + 8*r8], rsi
	inc	rcx
	cmp	rcx, qword ptr [rsp - 72]
	je	.Ljc_BB10_110
.Ljc_BB10_64:
	mov	rsi, qword ptr [r15 + 8*rcx]
	mov	r8, rcx
.Ljc_BB10_65:
	mov	r9, qword ptr [r15 + 8*r8 - 8]
	mov	r10, qword ptr [rdi + 16]
	mov	rax, qword ptr [rdi + 32]
	mov	r14, qword ptr [rax + 8*rsi]
	inc	r14
	mov	rbx, qword ptr [rax + 8*r9]
	inc	rbx
.Ljc_BB10_66:
	cmp	r14, r10
	jae	.Ljc_BB10_109
	cmp	rbx, r10
	jae	.Ljc_BB10_109
	mov	r12, qword ptr [rdi + 8]
	movzx	r11d, byte ptr [r12 + r14]
	cmp	r11d, 92
	jne	.Ljc_BB10_79
	lea	rax, [r14 + 2]
	movzx	r11d, byte ptr [r12 + r14 + 1]
	cmp	r11d, 113
	jg	.Ljc_BB10_75
	cmp	r11d, 98
	je	.Ljc_BB10_71
	cmp	r11d, 102
	je	.Ljc_BB10_86
	cmp	r11d, 110
	jne	.Ljc_BB10_88
	mov	r11d, 10
	jmp	.Ljc_BB10_88
.Ljc_BB10_79:
	cmp	r11d, 34
	je	.Ljc_BB10_84
	movzx	eax, byte ptr [r12 + rbx]
	cmp	r11b, al
	je	.Ljc_BB10_84
	cmp	al, 92
	je	.Ljc_BB10_84
	cmp	al, 34
	jne	.Ljc_BB10_83
.Ljc_BB10_84:
	inc	r14
	cmp	r11d, 34
	cmove	r11d, edx
	mov	rax, r14
.Ljc_BB10_88:
	lea	r13, [rbx + 1]
	movzx	ebp, byte ptr [r12 + rbx]
	cmp	ebp, 34
	je	.Ljc_BB10_89
	cmp	ebp, 92
	jne	.Ljc_BB10_104
	lea	r13, [rbx + 2]
	movzx	ebp, byte ptr [r12 + rbx + 1]
	cmp	ebp, 113
	jg	.Ljc_BB10_97
	cmp	ebp, 98
	je	.Ljc_BB10_93
	cmp	ebp, 102
	je	.Ljc_BB10_101
	cmp	ebp, 110
	jne	.Ljc_BB10_104
	mov	ebp, 10
	jmp	.Ljc_BB10_104
.Ljc_BB10_89:
	mov	ebp, -1
.Ljc_BB10_104:
	test	r11d, r11d
	js	.Ljc_BB10_106
	mov	r14, rax
	mov	rbx, r13
	cmp	r11d, ebp
	je	.Ljc_BB10_66
	jmp	.Ljc_BB10_106
.Ljc_BB10_75:
	cmp	r11d, 114
	je	.Ljc_BB10_87
	cmp	r11d, 116
	je	.Ljc_BB10_85
	cmp	r11d, 117
	jne	.Ljc_BB10_88
	lea	rax, [r14 + 6]
	movzx	r11d, byte ptr [r12 + r14 + 4]
	movzx	r14d, byte ptr [r12 + r14 + 5]
	shl	r11d, 4
	cmp	r14d, 58
	lea	ebp, [r11 + r14 - 48]
	lea	r11d, [r11 + r14 - 87]
	cmovb	r11d, ebp
	add	r11d, -768
	jmp	.Ljc_BB10_88
.Ljc_BB10_97:
	cmp	ebp, 114
	je	.Ljc_BB10_102
	cmp	ebp, 117
	je	.Ljc_BB10_103
	cmp	ebp, 116
	jne	.Ljc_BB10_104
	mov	ebp, 9
	jmp	.Ljc_BB10_104
.Ljc_BB10_71:
	mov	r11d, 8
	jmp	.Ljc_BB10_88
.Ljc_BB10_87:
	mov	r11d, 13
	jmp	.Ljc_BB10_88
.Ljc_BB10_86:
	mov	r11d, 12
	jmp	.Ljc_BB10_88
.Ljc_BB10_85:
	mov	r11d, 9
	jmp	.Ljc_BB10_88
.Ljc_BB10_93:
	mov	ebp, 8
	jmp	.Ljc_BB10_104
.Ljc_BB10_102:
	mov	ebp, 13
	jmp	.Ljc_BB10_104
.Ljc_BB10_101:
	mov	ebp, 12
	jmp	.Ljc_BB10_104
.Ljc_BB10_103:
	lea	r13, [rbx + 6]
	movzx	r14d, byte ptr [r12 + rbx + 4]
	movzx	ebx, byte ptr [r12 + rbx + 5]
	shl	r14d, 4
	cmp	ebx, 58
	lea	r12d, [r14 + rbx - 48]
	lea	ebp, [r14 + rbx - 87]
	cmovb	ebp, r12d
	add	ebp, -768
	jmp	.Ljc_BB10_104
.Ljc_BB10_106:
	cmp	r11d, ebp
	jl	.Ljc_BB10_107
	jmp	.Ljc_BB10_109
.Ljc_BB10_83:
	cmp	r11b, al
	jae	.Ljc_BB10_109
.Ljc_BB10_107:
	mov	qword ptr [r15 + 8*r8], r9
	dec	r8
	jne	.Ljc_BB10_65
	jmp	.Ljc_BB10_108
.Ljc_BB10_8:
	lea	r10, [r15 + 8*r14]
	mov	ecx, 1
	jmp	.Ljc_BB10_9
.Ljc_BB10_60:
	mov	r15, rbp
	mov	rcx, rdx
	cmp	rdx, r14
	jge	.Ljc_BB10_111
.Ljc_BB10_9:
	mov	rbp, r10
	mov	r10, r15
	lea	rdx, [rcx + rcx]
	mov	rsi, rdx
	xor	eax, eax
	mov	qword ptr [rsp - 24], rcx
	mov	qword ptr [rsp - 32], rdx
	jmp	.Ljc_BB10_10
.Ljc_BB10_59:
	mov	rdx, qword ptr [rsp - 32]
	mov	rsi, qword ptr [rsp - 8]
	add	rsi, rdx
	mov	rcx, qword ptr [rsp - 16]
	mov	rax, rcx
	mov	r14, qword ptr [rsp - 80]
	cmp	rcx, r14
	mov	rcx, qword ptr [rsp - 24]
	jge	.Ljc_BB10_60
.Ljc_BB10_10:
	cmp	r14, rsi
	mov	qword ptr [rsp - 8], rsi
	cmovl	rsi, r14
	mov	qword ptr [rsp - 72], rsi
	add	rcx, rax
	cmp	rcx, r14
	cmovge	rcx, r14
	mov	qword ptr [rsp - 64], rcx
	add	rdx, rax
	cmp	rdx, r14
	mov	rcx, r14
	mov	qword ptr [rsp - 16], rdx
	cmovl	rcx, rdx
	cmp	rax, rcx
	jge	.Ljc_BB10_59
	mov	r12, rax
	mov	r13, qword ptr [rsp - 64]
	jmp	.Ljc_BB10_12
.Ljc_BB10_23:
	mov	rdx, r13
	mov	r13, rax
	inc	rax
.Ljc_BB10_58:
	mov	rsi, qword ptr [r10 + 8*r13]
	mov	qword ptr [rbp + 8*r12], rsi
	inc	r12
	mov	r13, rdx
	cmp	r12, qword ptr [rsp - 72]
	je	.Ljc_BB10_59
.Ljc_BB10_12:
	cmp	r13, rcx
	je	.Ljc_BB10_23
	cmp	rax, qword ptr [rsp - 64]
	jge	.Ljc_BB10_57
	mov	rsi, qword ptr [r10 + 8*rax]
	mov	r8, qword ptr [r10 + 8*r13]
	mov	rdx, qword ptr [rdi + 16]
	mov	r9, qword ptr [rdi + 32]
	mov	rbx, qword ptr [r9 + 8*rsi]
	inc	rbx
	mov	rsi, qword ptr [r9 + 8*r8]
	inc	rsi
.Ljc_BB10_15:
	cmp	rbx, rdx
	jae	.Ljc_BB10_57
	cmp	rsi, rdx
	jae	.Ljc_BB10_57
	mov	r15, qword ptr [rdi + 8]
	movzx	r14d, byte ptr [r15 + rbx]
	cmp	r14d, 92
	jne	.Ljc_BB10_18
	lea	r8, [rbx + 2]
	movzx	r14d, byte ptr [r15 + rbx + 1]
	cmp	r14d, 113
	jg	.Ljc_BB10_31
	cmp	r14d, 98
	je	.Ljc_BB10_27
	cmp	r14d, 102
	je	.Ljc_BB10_36
	cmp	r14d, 110
	jne	.Ljc_BB10_38
	mov	r14d, 10
	jmp	.Ljc_BB10_38
.Ljc_BB10_18:
	cmp	r14d, 34
	je	.Ljc_BB10_24
	movzx	r8d, byte ptr [r15 + rsi]
	cmp	r14b, r8b
	je	.Ljc_BB10_24
	cmp	r8b, 92
	je	.Ljc_BB10_24
	cmp	r8b, 34
	jne	.Ljc_BB10_22
.Ljc_BB10_24:
	inc	rbx
	cmp	r14d, 34
	mov	r8d, -1
	cmove	r14d, r8d
	mov	r8, rbx
.Ljc_BB10_38:
	lea	r9, [rsi + 1]
	movzx	r11d, byte ptr [r15 + rsi]
	cmp	r11d, 34
	je	.Ljc_BB10_39
	cmp	r11d, 92
	jne	.Ljc_BB10_54
	lea	r9, [rsi + 2]
	movzx	r11d, byte ptr [r15 + rsi + 1]
	cmp	r11d, 113
	jg	.Ljc_BB10_47
	cmp	r11d, 98
	je	.Ljc_BB10_43
	cmp	r11d, 102
	je	.Ljc_BB10_52
	cmp	r11d, 110
	jne	.Ljc_BB10_54
	mov	r11d, 10
	jmp	.Ljc_BB10_54
.Ljc_BB10_39:
	mov	r11d, -1
.Ljc_BB10_54:
	test	r14d, r14d
	js	.Ljc_BB10_56
	mov	rbx, r8
	mov	rsi, r9
	cmp	r14d, r11d
	je	.Ljc_BB10_15
	jmp	.Ljc_BB10_56
.Ljc_BB10_31:
	cmp	r14d, 114
	je	.Ljc_BB10_35
	cmp	r14d, 116
	je	.Ljc_BB10_37
	cmp	r14d, 117
	jne	.Ljc_BB10_38
	lea	r8, [rbx + 6]
	movzx	r9d, byte ptr [r15 + rbx + 4]
	movzx	r11d, byte ptr [r15 + rbx + 5]
	shl	r9d, 4
	cmp	r11d, 58
	lea	ebx, [r9 + r11 - 48]
	lea	r14d, [r9 + r11 - 87]
	cmovb	r14d, ebx
	add	r14d, -768
	jmp	.Ljc_BB10_38
.Ljc_BB10_47:
	cmp	r11d, 114
	je	.Ljc_BB10_51
	cmp	r11d, 116
	je	.Ljc_BB10_53
	cmp	r11d, 117
	jne	.Ljc_BB10_54
	lea	r9, [rsi + 6]
	movzx	r11d, byte ptr [r15 + rsi + 4]
	movzx	esi, byte ptr [r15 + rsi + 5]
	shl	r11d, 4
	cmp	esi, 58
	lea	ebx, [r11 + rsi - 48]
	lea	r11d, [r11 + rsi - 87]
	cmovb	r11d, ebx
	add	r11d, -768
	jmp	.Ljc_BB10_54
.Ljc_BB10_27:
	mov	r14d, 8
	jmp	.Ljc_BB10_38
.Ljc_BB10_35:
	mov	r14d, 13
	jmp	.Ljc_BB10_38
.Ljc_BB10_36:
	mov	r14d, 12
	jmp	.Ljc_BB10_38
.Ljc_BB10_37:
	mov	r14d, 9
	jmp	.Ljc_BB10_38
.Ljc_BB10_43:
	mov	r11d, 8
	jmp	.Ljc_BB10_54
.Ljc_BB10_51:
	mov	r11d, 13
	jmp	.Ljc_BB10_54
.Ljc_BB10_52:
	mov	r11d, 12
	jmp	.Ljc_BB10_54
.Ljc_BB10_53:
	mov	r11d, 9
	jmp	.Ljc_BB10_54
.Ljc_BB10_56:
	cmp	r14d, r11d
	jl	.Ljc_BB10_23
	jmp	.Ljc_BB10_57
.Ljc_BB10_22:
	cmp	r14b, r8b
	jb	.Ljc_BB10_23
.Ljc_BB10_57:
	lea	rdx, [r13 + 1]
	jmp	.Ljc_BB10_58
.Ljc_BB10_110:
	mov	rbp, r15
.Ljc_BB10_111:
	mov	r15, qword ptr [rdi + 16]
	mov	rdx, qword ptr [rdi + 32]
	mov	rax, qword ptr [rsp - 48]
	mov	rcx, qword ptr [rdx + 8*rax]
	mov	rsi, r15
	sub	rsi, rcx
	lea	r8, [rsi + 7]
	shr	r8, 3
	mov	r9, qword ptr [rdi + 40]
	mov	r14, qword ptr [rsp - 40]
	mov	rax, qword ptr [rsp - 56]
	sub	r9, rax
	sub	r9, r14
	cmp	r8, r9
	mov	r8, rax
	mov	eax, 1
	jbe	.Ljc_BB10_112
.Ljc_BB10_136:
	mov	qword ptr [rdi + 48], 28
	xor	eax, eax
.Ljc_BB10_137:
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	ret
.Ljc_BB10_112:
	lea	rdx, [rdx + 8*r14]
	lea	rdx, [rdx + 8*r8]
	mov	r8, qword ptr [rdi + 8]
	add	r8, rcx
	mov	r9, rdx
	cmp	rsi, 8
	jb	.Ljc_BB10_114
.Ljc_BB10_113:
	mov	r10, qword ptr [r8]
	mov	qword ptr [r9], r10
	add	r8, 8
	add	r9, 8
	add	rsi, -8
	cmp	rsi, 7
	ja	.Ljc_BB10_113
.Ljc_BB10_114:
	cmp	rsi, 4
	jae	.Ljc_BB10_115
	test	sil, 2
	jne	.Ljc_BB10_117
.Ljc_BB10_118:
	test	sil, 1
	je	.Ljc_BB10_120
.Ljc_BB10_119:
	movzx	esi, byte ptr [r8]
	mov	byte ptr [r9], sil
.Ljc_BB10_120:
	mov	qword ptr [rdi + 16], rcx
	mov	r8, qword ptr [rsp - 80]
	cmp	r8, 2
	mov	esi, 1
	cmovge	rsi, r8
	xor	r8d, r8d
	jmp	.Ljc_BB10_121
.Ljc_BB10_135:
	inc	r8
	cmp	r8, rsi
	je	.Ljc_BB10_137
.Ljc_BB10_121:
	mov	r9, qword ptr [rbp + 8*r8]
	mov	r11, qword ptr [rdi + 32]
	lea	rbx, [r9 + 2]
	mov	r10, r15
	cmp	rbx, r14
	je	.Ljc_BB10_123
	mov	r10, qword ptr [r11 + 8*r9 + 16]
	dec	r10
.Ljc_BB10_123:
	mov	r11, qword ptr [r11 + 8*r9]
	mov	rbx, qword ptr [rdi + 16]
	mov	r9, qword ptr [rdi + 24]
	test	r8, r8
	je	.Ljc_BB10_126
	cmp	rbx, r9
	je	.Ljc_BB10_136
	mov	r9, qword ptr [rdi + 8]
	mov	r12, r14
	lea	r14, [rbx + 1]
	mov	qword ptr [rdi + 16], r14
	mov	r14, r12
	mov	byte ptr [r9 + rbx], 44
	mov	rbx, qword ptr [rdi + 16]
	mov	r9, qword ptr [rdi + 24]
.Ljc_BB10_126:
	sub	r10, r11
	sub	r9, rbx
	cmp	r10, r9
	ja	.Ljc_BB10_136
	sub	r11, rcx
	add	r11, rdx
	mov	r9, qword ptr [rdi + 8]
	add	r9, rbx
	add	rbx, r10
	mov	qword ptr [rdi + 16], rbx
	cmp	r10, 8
	jb	.Ljc_BB10_129
.Ljc_BB10_128:
	mov	rbx, qword ptr [r11]
	mov	qword ptr [r9], rbx
	add	r11, 8
	add	r9, 8
	add	r10, -8
	cmp	r10, 7
	ja	.Ljc_BB10_128
.Ljc_BB10_129:
	cmp	r10, 4
	jae	.Ljc_BB10_130
	test	r10b, 2
	jne	.Ljc_BB10_132
.Ljc_BB10_133:
	test	r10b, 1
	je	.Ljc_BB10_135
	jmp	.Ljc_BB10_134
.Ljc_BB10_130:
	mov	ebx, dword ptr [r11]
	mov	dword ptr [r9], ebx
	add	r9, 4
	add	r11, 4
	test	r10b, 2
	je	.Ljc_BB10_133
.Ljc_BB10_132:
	movzx	ebx, word ptr [r11]
	mov	word ptr [r9], bx
	add	r9, 2
	add	r11, 2
	test	r10b, 1
	je	.Ljc_BB10_135
.Ljc_BB10_134:
	movzx	r10d, byte ptr [r11]
	mov	byte ptr [r9], r10b
	jmp	.Ljc_BB10_135
.Ljc_BB10_115:
	mov	r10d, dword ptr [r8]
	mov	dword ptr [r9], r10d
	add	r9, 4
	add	r8, 4
	test	sil, 2
	je	.Ljc_BB10_118
.Ljc_BB10_117:
	movzx	r10d, word ptr [r8]
	mov	word ptr [r9], r10w
	add	r9, 2
	add	r8, 2
	test	sil, 1
	jne	.Ljc_BB10_119
	jmp	.Ljc_BB10_120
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
