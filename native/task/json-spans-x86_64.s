# clang version 23.1.5
# Rebuild with python3 native/task/json_spans.py.
tx_json_spans:
    push rbp
    mov rbp,rsp
    lea rdi,[rbp+16]
    and rsp,-16
    call .Lsp_kn_json_spans
    leave
    ret 80
.Lsp_CPI0_0:
	.zero	16,32
.Lsp_CPI0_1:
	.zero	16,34
.Lsp_CPI0_2:
	.zero	16,92
.Lsp_kn_json_spans:
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	sub	rsp, 4440
	mov	rbx, qword ptr [rdi]
	mov	rsi, qword ptr [rdi + 8]
	xor	r9d, r9d
	test	rbx, rbx
	setne	r11b
	mov	r10, qword ptr [rdi + 32]
	mov	rax, qword ptr [rdi + 24]
	mov	r14, qword ptr [rdi + 16]
	test	r10, r10
	sete	cl
	mov	rdx, r14
	or	rdx, rax
	or	rdx, rsi
	sets	dl
	sub	rax, r14
	setl	r8b
	or	r8b, cl
	or	r8b, dl
	cmp	rsi, rax
	setg	al
	or	al, r8b
	mov	rax, -22
	jne	.Lsp_BB0_2
	mov	qword ptr [rsp + 16], rbx
	mov	rdx, qword ptr [rdi + 72]
	mov	r15, qword ptr [rdi + 64]
	mov	r8, qword ptr [rdi + 56]
	mov	r12, qword ptr [rdi + 40]
	mov	rcx, qword ptr [rdi + 48]
	test	r8, r8
	sete	dil
	mov	rbx, rcx
	or	rbx, r12
	sets	bl
	or	bl, dil
	cmp	r12, rcx
	setg	cl
	test	rdx, rdx
	sete	dil
	or	dil, cl
	or	dil, bl
	test	r15, r15
	sets	cl
	or	cl, dil
	je	.Lsp_BB0_3
.Lsp_BB0_2:
	add	rsp, 4440
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	ret
.Lsp_BB0_3:
	mov	qword ptr [rsp + 24], r15
	mov	r9b, r11b
	mov	qword ptr [rsp + 64], rdx
	mov	qword ptr [rsp + 48], r10
	add	r14, r10
	lea	r15, [r14 + rsi]
	mov	qword ptr [rsp + 56], r15
	mov	qword ptr [rsp + 72], 22
	mov	dword ptr [rsp + 80], r9d
	test	r12, r12
	jle	.Lsp_BB0_46
	add	r12, r8
	xor	ebx, ebx
	xor	edi, edi
.Lsp_BB0_5:
	cmp	byte ptr [r8], 46
	jne	.Lsp_BB0_9
	inc	r8
	cmp	r8, r12
	je	.Lsp_BB0_8
	cmp	byte ptr [r8], 10
	jne	.Lsp_BB0_9
.Lsp_BB0_8:
	bts	edi, ebx
.Lsp_BB0_9:
	mov	dword ptr [rsp + 12], edi
	bt	edi, ebx
	jae	.Lsp_BB0_13
	mov	r11, r8
.Lsp_BB0_11:
	cmp	r11, r12
	jae	.Lsp_BB0_42
	inc	r11
	mov	r8, r11
	cmp	r11, r12
	mov	edi, dword ptr [rsp + 12]
	jne	.Lsp_BB0_43
	jmp	.Lsp_BB0_45
.Lsp_BB0_13:
	mov	r10, rbx
	shl	r10, 4
	lea	rax, [rsp + 344]
	add	r10, rax
	xor	r13d, r13d
.Lsp_BB0_14:
	cmp	r8, r12
	jae	.Lsp_BB0_45
	mov	r11, r8
	jmp	.Lsp_BB0_18
.Lsp_BB0_16:
	cmp	byte ptr [r11 + rcx], -64
	jge	.Lsp_BB0_120
.Lsp_BB0_17:
	add	r11, rax
	cmp	r11, r12
	jae	.Lsp_BB0_35
.Lsp_BB0_18:
	movzx	ebp, byte ptr [r11]
	cmp	ebp, 10
	je	.Lsp_BB0_35
	cmp	ebp, 46
	je	.Lsp_BB0_35
	mov	eax, 1
	test	bpl, bpl
	jns	.Lsp_BB0_17
	mov	rcx, r12
	sub	rcx, r11
	lea	eax, [rbp + 62]
	cmp	al, 29
	ja	.Lsp_BB0_24
	cmp	rcx, 1
	jbe	.Lsp_BB0_120
	mov	eax, 2
	mov	ecx, 1
	jmp	.Lsp_BB0_16
.Lsp_BB0_24:
	mov	eax, ebp
	and	al, -16
	cmp	al, -32
	jne	.Lsp_BB0_29
	mov	rax, -84
	cmp	rcx, 3
	jb	.Lsp_BB0_2
	xor	r9d, r9d
	cmp	bpl, -32
	sete	r9b
	or	r9d, 4
	shl	r9d, 5
	xor	ecx, ecx
	cmp	bpl, -19
	setne	dil
	movzx	ebp, byte ptr [r11 + 1]
	cmp	r9d, ebp
	ja	.Lsp_BB0_2
	mov	cl, dil
	shl	ecx, 5
	or	ecx, 159
	cmp	ecx, ebp
	jb	.Lsp_BB0_2
	mov	eax, 3
	mov	ecx, 2
	jmp	.Lsp_BB0_16
.Lsp_BB0_29:
	mov	rax, -84
	cmp	rcx, 4
	jb	.Lsp_BB0_2
	lea	ecx, [rbp + 11]
	cmp	cl, -5
	jb	.Lsp_BB0_2
	xor	r9d, r9d
	cmp	bpl, -16
	sete	r9b
	or	r9d, 8
	shl	r9d, 4
	cmp	bpl, -12
	mov	ecx, 191
	mov	edi, 143
	cmove	ecx, edi
	movzx	edi, byte ptr [r11 + 1]
	cmp	r9d, edi
	ja	.Lsp_BB0_2
	cmp	ecx, edi
	jb	.Lsp_BB0_2
	cmp	byte ptr [r11 + 2], -65
	jg	.Lsp_BB0_2
	mov	eax, 4
	mov	ecx, 3
	jmp	.Lsp_BB0_16
.Lsp_BB0_35:
	mov	rbp, r11
	mov	rax, -22
	sub	rbp, r8
	je	.Lsp_BB0_2
	cmp	rbp, 255
	jg	.Lsp_BB0_2
	cmp	r13, 16
	je	.Lsp_BB0_2
	cmp	r11, r12
	je	.Lsp_BB0_40
	cmp	byte ptr [r11], 10
	sete	al
	jmp	.Lsp_BB0_41
.Lsp_BB0_40:
	mov	al, 1
.Lsp_BB0_41:
	movzx	eax, al
	lea	rcx, [r13 + 1]
	shl	r13, 8
	mov	qword ptr [r10 + r13], r8
	mov	dword ptr [r10 + r13 + 8], ebp
	mov	dword ptr [r10 + r13 + 12], eax
	xor	al, 1
	movzx	eax, al
	add	r11, rax
	mov	r13, rcx
	mov	r8, r11
	test	al, al
	jne	.Lsp_BB0_14
	jmp	.Lsp_BB0_11
.Lsp_BB0_42:
	mov	r8, r11
	mov	edi, dword ptr [rsp + 12]
.Lsp_BB0_43:
	inc	rbx
	cmp	r8, r12
	jae	.Lsp_BB0_47
	cmp	rbx, 16
	jne	.Lsp_BB0_5
.Lsp_BB0_45:
	mov	rax, -22
	jmp	.Lsp_BB0_2
.Lsp_BB0_46:
	xor	ebx, ebx
	xor	edi, edi
.Lsp_BB0_47:
	mov	r11, qword ptr [rsp + 16]
	test	r11, r11
	setne	al
	mov	r8d, -1
	mov	ecx, ebx
	shl	r8d, cl
	test	rsi, rsi
	sete	cl
	test	al, cl
	je	.Lsp_BB0_49
	xor	eax, eax
	jmp	.Lsp_BB0_2
.Lsp_BB0_120:
	mov	rax, -84
	jmp	.Lsp_BB0_2
.Lsp_BB0_49:
	lea	r9d, [rbx + rbx]
	cmp	qword ptr [rsp + 24], r9
	jge	.Lsp_BB0_52
.Lsp_BB0_50:
	mov	rax, -28
	jmp	.Lsp_BB0_2
.Lsp_BB0_52:
	mov	dword ptr [rsp + 12], edi
	or	r8d, edi
	not	r8d
	mov	dword ptr [rsp + 36], r8d
	mov	ebp, r9d
	and	ebp, 6
	mov	r13d, r9d
	and	r13d, -8
	xor	r10d, r10d
	movabs	r12, 4294976000
	movabs	rsi, 4294977024
	movdqu	xmm3, xmmword ptr [rip + .Lsp_CPI0_0]
	movdqu	xmm4, xmmword ptr [rip + .Lsp_CPI0_1]
	movdqu	xmm5, xmmword ptr [rip + .Lsp_CPI0_2]
	xorps	xmm6, xmm6
	mov	qword ptr [rsp + 40], r9
.Lsp_BB0_53:
	test	ebx, ebx
	je	.Lsp_BB0_59
	xor	eax, eax
	cmp	ebx, 4
	jb	.Lsp_BB0_57
.Lsp_BB0_55:
	movups	xmmword ptr [rdx + 8*rax], xmm6
	movups	xmmword ptr [rdx + 8*rax + 16], xmm6
	movups	xmmword ptr [rdx + 8*rax + 32], xmm6
	movups	xmmword ptr [rdx + 8*rax + 48], xmm6
	add	rax, 8
	cmp	r13, rax
	jne	.Lsp_BB0_55
	test	rbp, rbp
	je	.Lsp_BB0_59
.Lsp_BB0_57:
	lea	rax, [rdx + 8*rax]
	xor	ecx, ecx
.Lsp_BB0_58:
	mov	qword ptr [rax + 8*rcx], 0
	inc	rcx
	cmp	rbp, rcx
	jne	.Lsp_BB0_58
.Lsp_BB0_59:
	cmp	r14, r15
	jae	.Lsp_BB0_68
	test	r11, r11
	je	.Lsp_BB0_64
.Lsp_BB0_61:
	movzx	eax, byte ptr [r14]
	cmp	rax, 32
	ja	.Lsp_BB0_68
	bt	r12, rax
	jae	.Lsp_BB0_68
	inc	r14
	cmp	r14, r15
	jne	.Lsp_BB0_61
	jmp	.Lsp_BB0_67
.Lsp_BB0_64:
	movzx	eax, byte ptr [r14]
	cmp	rax, 32
	ja	.Lsp_BB0_68
	bt	rsi, rax
	jae	.Lsp_BB0_68
	inc	r14
	cmp	r14, r15
	jne	.Lsp_BB0_64
.Lsp_BB0_67:
	mov	r14, r15
.Lsp_BB0_68:
	mov	rax, -22
	cmp	r14, r15
	je	.Lsp_BB0_2
	movzx	edx, byte ptr [r14]
	cmp	edx, 34
	je	.Lsp_BB0_73
	cmp	edx, 123
	je	.Lsp_BB0_72
	cmp	edx, 91
	jne	.Lsp_BB0_82
.Lsp_BB0_72:
	mov	r12, r10
	lea	rdi, [rsp + 48]
	mov	rsi, r14
	xor	edx, edx
	mov	ecx, dword ptr [rsp + 36]
	call	.Lsp_container
	jmp	.Lsp_BB0_101
.Lsp_BB0_73:
	lea	rcx, [r14 + 1]
	mov	rdx, r15
	sub	rdx, rcx
	cmp	rdx, 16
	jl	.Lsp_BB0_76
.Lsp_BB0_74:
	movdqu	xmm0, xmmword ptr [rcx]
	movdqa	xmm1, xmm3
	pcmpgtb	xmm1, xmm0
	movdqa	xmm2, xmm0
	pcmpeqb	xmm2, xmm4
	pcmpeqb	xmm0, xmm5
	por	xmm0, xmm2
	por	xmm0, xmm1
	pmovmskb	esi, xmm0
	test	esi, esi
	jne	.Lsp_BB0_93
	add	rcx, 16
	add	rdx, -16
	cmp	rdx, 15
	jg	.Lsp_BB0_74
.Lsp_BB0_76:
	cmp	rcx, r15
	jae	.Lsp_BB0_96
.Lsp_BB0_77:
	movzx	edx, byte ptr [rcx]
	cmp	dl, 32
	jl	.Lsp_BB0_96
	cmp	dl, 34
	je	.Lsp_BB0_96
	movzx	edx, dl
	cmp	edx, 92
	je	.Lsp_BB0_96
	inc	rcx
	cmp	rcx, r15
	jne	.Lsp_BB0_77
	mov	r12, r10
	mov	rcx, r15
	jmp	.Lsp_BB0_97
.Lsp_BB0_82:
	lea	ecx, [rdx - 49]
	cmp	cl, 8
	ja	.Lsp_BB0_90
	lea	rcx, [r14 + 1]
	cmp	rcx, r15
	jae	.Lsp_BB0_86
.Lsp_BB0_84:
	movzx	esi, byte ptr [rcx]
	add	sil, -58
	cmp	sil, -11
	jbe	.Lsp_BB0_86
	inc	rcx
	cmp	rcx, r15
	jb	.Lsp_BB0_84
.Lsp_BB0_86:
	mov	rsi, rcx
	sub	rsi, r14
	cmp	rsi, 19
	jg	.Lsp_BB0_90
	cmp	rcx, r15
	je	.Lsp_BB0_102
	movzx	esi, byte ptr [rcx]
	add	esi, -46
	cmp	esi, 55
	ja	.Lsp_BB0_102
	movabs	rdi, 36028797027352577
	bt	rdi, rsi
	jae	.Lsp_BB0_102
.Lsp_BB0_90:
	cmp	dl, 10
	je	.Lsp_BB0_122
	mov	r12, r10
	lea	rdi, [rsp + 48]
	mov	rsi, r14
	call	.Lsp_other
	jmp	.Lsp_BB0_101
.Lsp_BB0_96:
	mov	r12, r10
	jmp	.Lsp_BB0_97
.Lsp_BB0_93:
	mov	r12, r10
	rep		bsf	edx, esi
	add	rcx, rdx
.Lsp_BB0_97:
	cmp	rcx, r15
	jae	.Lsp_BB0_100
	cmp	byte ptr [rcx], 34
	jne	.Lsp_BB0_100
	inc	rcx
	mov	r10, r12
	mov	r11, qword ptr [rsp + 16]
	movabs	r12, 4294976000
	jmp	.Lsp_BB0_102
.Lsp_BB0_100:
	lea	rdi, [rsp + 48]
	mov	rsi, r14
	xor	edx, edx
	call	.Lsp_slow_string
.Lsp_BB0_101:
	mov	rcx, rax
	test	rax, rax
	mov	rax, -22
	mov	r9, qword ptr [rsp + 40]
	mov	r10, r12
	mov	r11, qword ptr [rsp + 16]
	movabs	r12, 4294976000
	movdqu	xmm3, xmmword ptr [rip + .Lsp_CPI0_0]
	movdqu	xmm4, xmmword ptr [rip + .Lsp_CPI0_1]
	movdqu	xmm5, xmmword ptr [rip + .Lsp_CPI0_2]
	xorps	xmm6, xmm6
	je	.Lsp_BB0_122
.Lsp_BB0_102:
	cmp	dword ptr [rsp + 12], 0
	je	.Lsp_BB0_105
	mov	rdx, rcx
	sub	rdx, r14
	sub	r14, qword ptr [rsp + 48]
	mov	rsi, qword ptr [rsp + 64]
	mov	edi, dword ptr [rsp + 12]
.Lsp_BB0_104:
	rep		bsf	r8d, edi
	shl	r8d, 4
	mov	qword ptr [rsi + r8], r14
	mov	qword ptr [rsi + r8 + 8], rdx
	lea	r8d, [rdi - 1]
	and	r8d, edi
	mov	edi, r8d
	jne	.Lsp_BB0_104
.Lsp_BB0_105:
	cmp	rcx, r15
	jae	.Lsp_BB0_114
	test	r11, r11
	movabs	rsi, 4294977024
	je	.Lsp_BB0_110
.Lsp_BB0_107:
	movzx	edx, byte ptr [rcx]
	cmp	rdx, 32
	ja	.Lsp_BB0_115
	bt	r12, rdx
	jae	.Lsp_BB0_115
	inc	rcx
	cmp	rcx, r15
	jne	.Lsp_BB0_107
	jmp	.Lsp_BB0_113
.Lsp_BB0_110:
	movzx	edx, byte ptr [rcx]
	cmp	rdx, 32
	ja	.Lsp_BB0_115
	bt	rsi, rdx
	jae	.Lsp_BB0_115
	inc	rcx
	cmp	rcx, r15
	jne	.Lsp_BB0_110
.Lsp_BB0_113:
	mov	rcx, r15
	jmp	.Lsp_BB0_115
.Lsp_BB0_114:
	movabs	rsi, 4294977024
.Lsp_BB0_115:
	test	r11, r11
	je	.Lsp_BB0_124
	inc	r10
	cmp	rcx, r15
	je	.Lsp_BB0_126
	cmp	byte ptr [rcx], 10
	jne	.Lsp_BB0_2
	inc	rcx
	cmp	rcx, r15
	je	.Lsp_BB0_126
	lea	rdx, [8*r9]
	add	rdx, qword ptr [rsp + 64]
	mov	qword ptr [rsp + 64], rdx
	mov	rax, qword ptr [rsp + 24]
	sub	rax, r9
	mov	r14, rcx
	mov	qword ptr [rsp + 24], rax
	cmp	rax, r9
	mov	r11, qword ptr [rsp + 16]
	jge	.Lsp_BB0_53
	jmp	.Lsp_BB0_50
.Lsp_BB0_126:
	mov	rax, r10
	jmp	.Lsp_BB0_2
.Lsp_BB0_122:
	xor	eax, eax
	sub	rax, qword ptr [rsp + 72]
	jmp	.Lsp_BB0_2
.Lsp_BB0_124:
	cmp	rcx, r15
	mov	ecx, ebx
	mov	rax, -22
	cmove	rax, rcx
	jmp	.Lsp_BB0_2
.Lsp_func_end0:
.Lsp_CPI1_0:
	.zero	16,32
.Lsp_CPI1_1:
	.zero	16,34
.Lsp_CPI1_2:
	.zero	16,92
.Lsp_container:
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	sub	rsp, 40
	cmp	edx, 127
	jne	.Lsp_BB1_3
.Lsp_BB1_1:
	xor	r15d, r15d
.Lsp_BB1_2:
	mov	rax, r15
	add	rsp, 40
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	ret
.Lsp_BB1_3:
	mov	r15, rsi
	mov	r14, rdi
	mov	r13, qword ptr [rdi + 8]
	movzx	eax, byte ptr [rsi]
	mov	byte ptr [rsp + 15], al
	cmp	al, 123
	sete	sil
	shl	sil, 5
	inc	r15
	cmp	r15, r13
	mov	dword ptr [rsp + 16], ecx
	jae	.Lsp_BB1_15
	cmp	dword ptr [r14 + 32], 0
	je	.Lsp_BB1_9
	movabs	rax, 4294976000
.Lsp_BB1_6:
	movzx	ecx, byte ptr [r15]
	cmp	rcx, 32
	ja	.Lsp_BB1_14
	bt	rax, rcx
	jae	.Lsp_BB1_14
	inc	r15
	cmp	r15, r13
	jne	.Lsp_BB1_6
	jmp	.Lsp_BB1_13
.Lsp_BB1_9:
	movabs	rax, 4294977024
.Lsp_BB1_10:
	movzx	ecx, byte ptr [r15]
	cmp	rcx, 32
	ja	.Lsp_BB1_14
	bt	rax, rcx
	jae	.Lsp_BB1_14
	inc	r15
	cmp	r15, r13
	jne	.Lsp_BB1_10
.Lsp_BB1_13:
	mov	r15, r13
.Lsp_BB1_14:
	mov	ecx, dword ptr [rsp + 16]
.Lsp_BB1_15:
	or	sil, 93
	cmp	r15, r13
	jae	.Lsp_BB1_18
	cmp	byte ptr [r15], sil
	jne	.Lsp_BB1_18
.Lsp_BB1_17:
	inc	r15
	jmp	.Lsp_BB1_2
.Lsp_BB1_18:
	xor	eax, eax
	test	ecx, ecx
	lea	rcx, [rsp + 24]
	cmove	rcx, rax
	mov	qword ptr [rsp + 32], rcx
	mov	eax, edx
	shl	rax, 8
	lea	r12, [r14 + rax]
	add	r12, 296
	inc	edx
	mov	dword ptr [rsp + 20], edx
	movdqu	xmm3, xmmword ptr [rip + .Lsp_CPI1_0]
	movdqu	xmm4, xmmword ptr [rip + .Lsp_CPI1_1]
	movdqu	xmm5, xmmword ptr [rip + .Lsp_CPI1_2]
	movabs	r8, 4294977024
	movabs	r9, 4294976000
	mov	byte ptr [rsp + 14], sil
.Lsp_BB1_19:
	cmp	byte ptr [rsp + 15], 123
	jne	.Lsp_BB1_31
	cmp	r15, r13
	je	.Lsp_BB1_1
	cmp	byte ptr [r15], 34
	jne	.Lsp_BB1_1
	lea	rdx, [r15 + 1]
	mov	rcx, r13
	sub	rcx, rdx
	mov	rax, rdx
	cmp	rcx, 16
	jl	.Lsp_BB1_25
.Lsp_BB1_23:
	movdqu	xmm0, xmmword ptr [rax]
	movdqa	xmm1, xmm3
	pcmpgtb	xmm1, xmm0
	movdqa	xmm2, xmm0
	pcmpeqb	xmm2, xmm4
	pcmpeqb	xmm0, xmm5
	por	xmm0, xmm2
	por	xmm0, xmm1
	pmovmskb	esi, xmm0
	test	esi, esi
	jne	.Lsp_BB1_32
	add	rax, 16
	add	rcx, -16
	cmp	rcx, 15
	jg	.Lsp_BB1_23
.Lsp_BB1_25:
	cmp	rax, r13
	jae	.Lsp_BB1_33
.Lsp_BB1_26:
	movzx	ecx, byte ptr [rax]
	cmp	cl, 32
	jl	.Lsp_BB1_33
	cmp	cl, 34
	je	.Lsp_BB1_33
	movzx	ecx, cl
	cmp	ecx, 92
	je	.Lsp_BB1_33
	inc	rax
	cmp	rax, r13
	jne	.Lsp_BB1_26
	mov	rax, r13
	jmp	.Lsp_BB1_33
.Lsp_BB1_31:
	xor	ebp, ebp
	xor	eax, eax
	jmp	.Lsp_BB1_70
.Lsp_BB1_32:
	rep		bsf	ecx, esi
	add	rax, rcx
.Lsp_BB1_33:
	mov	rcx, rax
	sub	rcx, rdx
	mov	qword ptr [rsp + 24], rcx
	cmp	rax, r13
	jae	.Lsp_BB1_36
	cmp	byte ptr [rax], 34
	jne	.Lsp_BB1_36
	inc	rax
	mov	r15, rax
	jmp	.Lsp_BB1_37
.Lsp_BB1_36:
	mov	rdi, r14
	mov	rsi, r15
	mov	rdx, qword ptr [rsp + 32]
	call	.Lsp_slow_string
	mov	r15, rax
	lea	rdx, [r14 + 36]
	test	rax, rax
	je	.Lsp_BB1_1
.Lsp_BB1_37:
	mov	ecx, dword ptr [rsp + 16]
	test	ecx, ecx
	je	.Lsp_BB1_48
	xor	eax, eax
	mov	rsi, qword ptr [rsp + 24]
	mov	edi, ecx
	xor	ebp, ebp
	jmp	.Lsp_BB1_42
.Lsp_BB1_39:
	mov	r10, qword ptr [r14 + 16]
	mov	qword ptr [r10 + r8 + 8], 0
	mov	r10d, 1
	shl	r10d, cl
	mov	rcx, qword ptr [r14 + 16]
	mov	qword ptr [rcx + r8], 0
	cmp	dword ptr [r9 + 12], 0
	je	.Lsp_BB1_47
	or	ebp, r10d
.Lsp_BB1_41:
	lea	ecx, [rdi - 1]
	and	ecx, edi
	mov	edi, ecx
	je	.Lsp_BB1_49
.Lsp_BB1_42:
	rep		bsf	ecx, edi
	mov	r8d, ecx
	shl	r8d, 4
	mov	r10d, dword ptr [r12 + r8 + 8]
	cmp	rsi, r10
	jne	.Lsp_BB1_41
	lea	r9, [r12 + r8]
	test	r10d, r10d
	je	.Lsp_BB1_39
	mov	r10, qword ptr [r9]
	xor	r11d, r11d
.Lsp_BB1_45:
	movzx	ebx, byte ptr [r10 + r11]
	cmp	bl, byte ptr [rdx + r11]
	jne	.Lsp_BB1_41
	inc	r11
	cmp	rsi, r11
	jne	.Lsp_BB1_45
	jmp	.Lsp_BB1_39
.Lsp_BB1_47:
	or	eax, r10d
	jmp	.Lsp_BB1_41
.Lsp_BB1_48:
	xor	ebp, ebp
	xor	eax, eax
.Lsp_BB1_49:
	mov	ecx, dword ptr [r14 + 32]
	cmp	r15, r13
	jae	.Lsp_BB1_58
	test	ecx, ecx
	movabs	r8, 4294977024
	movabs	r9, 4294976000
	je	.Lsp_BB1_54
.Lsp_BB1_51:
	movzx	edx, byte ptr [r15]
	cmp	rdx, 32
	ja	.Lsp_BB1_59
	bt	r9, rdx
	jae	.Lsp_BB1_59
	inc	r15
	cmp	r15, r13
	jne	.Lsp_BB1_51
	jmp	.Lsp_BB1_57
.Lsp_BB1_54:
	movzx	edx, byte ptr [r15]
	cmp	rdx, 32
	ja	.Lsp_BB1_59
	bt	r8, rdx
	jae	.Lsp_BB1_59
	inc	r15
	cmp	r15, r13
	jne	.Lsp_BB1_54
.Lsp_BB1_57:
	mov	r15, r13
	jmp	.Lsp_BB1_59
.Lsp_BB1_58:
	movabs	r8, 4294977024
	movabs	r9, 4294976000
.Lsp_BB1_59:
	cmp	r15, r13
	je	.Lsp_BB1_1
	cmp	byte ptr [r15], 58
	jne	.Lsp_BB1_1
	inc	r15
	movdqu	xmm3, xmmword ptr [rip + .Lsp_CPI1_0]
	movdqu	xmm4, xmmword ptr [rip + .Lsp_CPI1_1]
	movdqu	xmm5, xmmword ptr [rip + .Lsp_CPI1_2]
	cmp	r15, r13
	jae	.Lsp_BB1_70
	test	ecx, ecx
	je	.Lsp_BB1_66
.Lsp_BB1_63:
	movzx	ecx, byte ptr [r15]
	cmp	rcx, 32
	ja	.Lsp_BB1_70
	bt	r9, rcx
	jae	.Lsp_BB1_70
	inc	r15
	cmp	r15, r13
	jne	.Lsp_BB1_63
	jmp	.Lsp_BB1_69
.Lsp_BB1_66:
	movzx	ecx, byte ptr [r15]
	cmp	rcx, 32
	ja	.Lsp_BB1_70
	bt	r8, rcx
	jae	.Lsp_BB1_70
	inc	r15
	cmp	r15, r13
	jne	.Lsp_BB1_66
.Lsp_BB1_69:
	mov	r15, r13
.Lsp_BB1_70:
	cmp	r15, r13
	je	.Lsp_BB1_1
	movzx	ecx, byte ptr [r15]
	cmp	ecx, 34
	je	.Lsp_BB1_75
	cmp	ecx, 123
	je	.Lsp_BB1_74
	cmp	ecx, 91
	jne	.Lsp_BB1_85
.Lsp_BB1_74:
	mov	rdi, r14
	mov	rsi, r15
	mov	edx, dword ptr [rsp + 20]
	mov	ecx, eax
	call	.Lsp_container
	jmp	.Lsp_BB1_99
.Lsp_BB1_75:
	lea	rax, [r15 + 1]
	mov	rcx, r13
	sub	rcx, rax
	cmp	rcx, 16
	jl	.Lsp_BB1_78
.Lsp_BB1_76:
	movdqu	xmm0, xmmword ptr [rax]
	movdqa	xmm1, xmm3
	pcmpgtb	xmm1, xmm0
	movdqa	xmm2, xmm0
	pcmpeqb	xmm2, xmm4
	pcmpeqb	xmm0, xmm5
	por	xmm0, xmm2
	por	xmm0, xmm1
	pmovmskb	edx, xmm0
	test	edx, edx
	jne	.Lsp_BB1_95
	add	rax, 16
	add	rcx, -16
	cmp	rcx, 15
	jg	.Lsp_BB1_76
.Lsp_BB1_78:
	cmp	rax, r13
	jae	.Lsp_BB1_84
.Lsp_BB1_79:
	movzx	ecx, byte ptr [rax]
	cmp	cl, 32
	jl	.Lsp_BB1_84
	cmp	cl, 34
	je	.Lsp_BB1_84
	movzx	ecx, cl
	cmp	ecx, 92
	je	.Lsp_BB1_84
	inc	rax
	cmp	rax, r13
	jne	.Lsp_BB1_79
	mov	rax, r13
.Lsp_BB1_84:
	cmp	rax, r13
	jb	.Lsp_BB1_96
	jmp	.Lsp_BB1_98
.Lsp_BB1_85:
	lea	eax, [rcx - 49]
	cmp	al, 8
	ja	.Lsp_BB1_93
	lea	rax, [r15 + 1]
	cmp	rax, r13
	jae	.Lsp_BB1_89
.Lsp_BB1_87:
	movzx	edx, byte ptr [rax]
	add	dl, -58
	cmp	dl, -11
	jbe	.Lsp_BB1_89
	inc	rax
	cmp	rax, r13
	jb	.Lsp_BB1_87
.Lsp_BB1_89:
	mov	rdx, rax
	sub	rdx, r15
	cmp	rdx, 19
	jg	.Lsp_BB1_93
	cmp	rax, r13
	je	.Lsp_BB1_100
	movzx	edx, byte ptr [rax]
	add	edx, -46
	cmp	edx, 55
	ja	.Lsp_BB1_100
	movabs	rsi, 36028797027352577
	bt	rsi, rdx
	jae	.Lsp_BB1_100
.Lsp_BB1_93:
	cmp	cl, 10
	je	.Lsp_BB1_1
	mov	rdi, r14
	mov	rsi, r15
	call	.Lsp_other
	jmp	.Lsp_BB1_99
.Lsp_BB1_95:
	rep		bsf	ecx, edx
	add	rax, rcx
	cmp	rax, r13
	jae	.Lsp_BB1_98
.Lsp_BB1_96:
	cmp	byte ptr [rax], 34
	jne	.Lsp_BB1_98
	inc	rax
	movabs	r8, 4294977024
	movabs	r9, 4294976000
	jmp	.Lsp_BB1_100
.Lsp_BB1_98:
	mov	rdi, r14
	mov	rsi, r15
	xor	edx, edx
	call	.Lsp_slow_string
.Lsp_BB1_99:
	test	rax, rax
	movdqu	xmm3, xmmword ptr [rip + .Lsp_CPI1_0]
	movdqu	xmm4, xmmword ptr [rip + .Lsp_CPI1_1]
	movdqu	xmm5, xmmword ptr [rip + .Lsp_CPI1_2]
	movabs	r8, 4294977024
	movabs	r9, 4294976000
	je	.Lsp_BB1_1
.Lsp_BB1_100:
	test	ebp, ebp
	je	.Lsp_BB1_103
	mov	rcx, rax
	sub	rcx, r15
.Lsp_BB1_102:
	rep		bsf	edx, ebp
	mov	rsi, r15
	sub	rsi, qword ptr [r14]
	mov	rdi, qword ptr [r14 + 16]
	shl	edx, 4
	mov	qword ptr [rdi + rdx], rsi
	mov	rsi, qword ptr [r14 + 16]
	mov	qword ptr [rsi + rdx + 8], rcx
	lea	edx, [rbp - 1]
	and	edx, ebp
	mov	ebp, edx
	jne	.Lsp_BB1_102
.Lsp_BB1_103:
	mov	ecx, dword ptr [r14 + 32]
	cmp	rax, r13
	jae	.Lsp_BB1_113
	test	ecx, ecx
	movzx	esi, byte ptr [rsp + 14]
	je	.Lsp_BB1_109
	mov	r15, rax
.Lsp_BB1_106:
	movzx	eax, byte ptr [r15]
	cmp	rax, 32
	ja	.Lsp_BB1_114
	bt	r9, rax
	jae	.Lsp_BB1_114
	inc	r15
	cmp	r15, r13
	jne	.Lsp_BB1_106
	jmp	.Lsp_BB1_112
.Lsp_BB1_109:
	movzx	edx, byte ptr [rax]
	cmp	rdx, 32
	ja	.Lsp_BB1_128
	bt	r8, rdx
	jae	.Lsp_BB1_128
	inc	rax
	cmp	rax, r13
	jne	.Lsp_BB1_109
.Lsp_BB1_112:
	mov	r15, r13
	cmp	r15, r13
	jne	.Lsp_BB1_115
	jmp	.Lsp_BB1_1
.Lsp_BB1_113:
	mov	r15, rax
	movzx	esi, byte ptr [rsp + 14]
.Lsp_BB1_114:
	cmp	r15, r13
	je	.Lsp_BB1_1
.Lsp_BB1_115:
	movzx	eax, byte ptr [r15]
	cmp	al, sil
	je	.Lsp_BB1_17
	cmp	al, 44
	jne	.Lsp_BB1_1
	inc	r15
	cmp	r15, r13
	jae	.Lsp_BB1_19
	test	ecx, ecx
	je	.Lsp_BB1_123
.Lsp_BB1_119:
	movzx	eax, byte ptr [r15]
	cmp	rax, 32
	ja	.Lsp_BB1_19
	bt	r9, rax
	jae	.Lsp_BB1_19
	inc	r15
	cmp	r15, r13
	jne	.Lsp_BB1_119
	mov	r15, r13
	jmp	.Lsp_BB1_19
.Lsp_BB1_123:
	movzx	eax, byte ptr [r15]
	cmp	rax, 32
	ja	.Lsp_BB1_19
	bt	r8, rax
	jae	.Lsp_BB1_19
	inc	r15
	cmp	r15, r13
	jne	.Lsp_BB1_123
	mov	r15, r13
	jmp	.Lsp_BB1_19
.Lsp_BB1_128:
	mov	r15, rax
	cmp	r15, r13
	jne	.Lsp_BB1_115
	jmp	.Lsp_BB1_1
.Lsp_func_end1:
.Lsp_slow_string:
	push	r15
	push	r14
	push	rbx
	sub	rsp, 320
	mov	r14, rdx
	mov	rbx, rsi
	mov	r15, rdi
	mov	rax, qword ptr [rdi + 8]
	sub	rax, rsi
	mov	qword ptr [rsp + 8], rsi
	mov	qword ptr [rsp + 16], 0
	mov	qword ptr [rsp + 24], rax
	xorps	xmm0, xmm0
	movups	xmmword ptr [rsp + 32], xmm0
	movups	xmmword ptr [rsp + 48], xmm0
	lea	rsi, [rdi + 36]
	test	rdx, rdx
	cmove	rsi, rdx
	lea	rdi, [rsp + 8]
	mov	rcx, rsp
	mov	edx, 256
	mov	r8d, 1
	call	.Lsp_string
	test	eax, eax
	je	.Lsp_BB2_2
	mov	rax, qword ptr [rsp + 56]
	mov	qword ptr [r15 + 24], rax
	xor	ebx, ebx
	jmp	.Lsp_BB2_5
.Lsp_BB2_2:
	test	r14, r14
	je	.Lsp_BB2_4
	mov	rax, qword ptr [rsp]
	mov	qword ptr [r14], rax
.Lsp_BB2_4:
	add	rbx, qword ptr [rsp + 16]
.Lsp_BB2_5:
	mov	rax, rbx
	add	rsp, 320
	pop	rbx
	pop	r14
	pop	r15
	ret
.Lsp_func_end2:
.Lsp_string:
	push	rbp
	push	r15
	push	r14
	push	r13
	push	r12
	push	rbx
	sub	rsp, 56
	mov	rax, qword ptr [rdi + 8]
	mov	r9, qword ptr [rdi + 16]
	inc	rax
	mov	qword ptr [rdi + 8], rax
	cmp	rax, r9
	jae	.Lsp_BB3_75
	lea	r13, [rsi + 3]
	xor	r12d, r12d
	xor	r15d, r15d
	xor	r14d, r14d
	jmp	.Lsp_BB3_4
.Lsp_BB3_2:
	test	r14d, r14d
	cmovne	r9d, r12d
	add	r15, r9
.Lsp_BB3_3:
	mov	rax, qword ptr [rdi + 8]
	mov	r9, qword ptr [rdi + 16]
	cmp	rax, r9
	jae	.Lsp_BB3_75
.Lsp_BB3_4:
	mov	r10, qword ptr [rdi]
	movzx	ebx, byte ptr [r10 + rax]
	cmp	bl, 34
	je	.Lsp_BB3_77
	cmp	bl, 31
	jbe	.Lsp_BB3_78
	add	r10, rax
	cmp	bl, 92
	jne	.Lsp_BB3_18
	sub	r9, rax
	cmp	r9, 1
	jbe	.Lsp_BB3_78
	movzx	r9d, byte ptr [r10 + 1]
	add	rax, 2
	mov	qword ptr [rdi + 8], rax
	movzx	eax, r9b
	cmp	eax, 101
	jle	.Lsp_BB3_20
	cmp	eax, 113
	jle	.Lsp_BB3_26
	cmp	eax, 114
	je	.Lsp_BB3_37
	cmp	eax, 116
	je	.Lsp_BB3_36
	cmp	eax, 117
	jne	.Lsp_BB3_78
	mov	qword ptr [rsp + 32], r13
	mov	qword ptr [rsp + 48], rsi
	mov	r13, rdx
	mov	r12d, r8d
	mov	rbp, rcx
	mov	qword ptr [rsp + 16], rdi
	lea	rsi, [rsp + 28]
	call	.Lsp_hex4
	test	eax, eax
	jne	.Lsp_BB3_87
	mov	ebx, dword ptr [rsp + 28]
	mov	eax, ebx
	and	eax, -1024
	cmp	eax, 55296
	je	.Lsp_BB3_64
	cmp	eax, 56320
	mov	rdi, qword ptr [rsp + 16]
	mov	rsi, qword ptr [rsp + 48]
	je	.Lsp_BB3_83
	mov	rcx, rbp
	mov	r8d, r12d
	mov	rdx, r13
	cmp	ebx, 127
	ja	.Lsp_BB3_71
	mov	byte ptr [rsp + 12], bl
	mov	r9d, 1
	mov	r13, qword ptr [rsp + 32]
	xor	r12d, r12d
	jmp	.Lsp_BB3_40
.Lsp_BB3_18:
	test	bl, bl
	js	.Lsp_BB3_23
	mov	byte ptr [rsp + 12], bl
	inc	rax
	mov	qword ptr [rdi + 8], rax
	jmp	.Lsp_BB3_39
.Lsp_BB3_20:
	lea	r10d, [rax - 34]
	cmp	r10d, 58
	ja	.Lsp_BB3_34
	movabs	r11, 288230376151719937
	bt	r11, r10
	jae	.Lsp_BB3_34
	mov	byte ptr [rsp + 12], r9b
	jmp	.Lsp_BB3_39
.Lsp_BB3_23:
	sub	r9, rax
	lea	r11d, [rbx + 62]
	cmp	r11b, 29
	ja	.Lsp_BB3_29
	cmp	r9, 1
	jbe	.Lsp_BB3_81
	mov	r9d, 2
	mov	r12d, 1
	jmp	.Lsp_BB3_58
.Lsp_BB3_26:
	cmp	eax, 102
	je	.Lsp_BB3_38
	cmp	eax, 110
	jne	.Lsp_BB3_78
	mov	byte ptr [rsp + 12], 10
	jmp	.Lsp_BB3_39
.Lsp_BB3_29:
	mov	ebp, ebx
	and	bpl, -16
	cmp	bpl, -32
	jne	.Lsp_BB3_52
	cmp	r9, 3
	jb	.Lsp_BB3_81
	xor	r12d, r12d
	cmp	bl, -32
	sete	r12b
	or	r12d, 4
	shl	r12d, 5
	xor	r9d, r9d
	cmp	bl, -19
	setne	bpl
	movzx	ebx, byte ptr [r10 + 1]
	cmp	r12d, ebx
	ja	.Lsp_BB3_81
	mov	r9b, bpl
	shl	r9d, 5
	or	r9d, 159
	cmp	r9d, ebx
	jb	.Lsp_BB3_81
	mov	r9d, 3
	mov	bl, 1
	mov	r12d, 2
	jmp	.Lsp_BB3_59
.Lsp_BB3_34:
	cmp	eax, 98
	jne	.Lsp_BB3_78
	mov	byte ptr [rsp + 12], 8
	jmp	.Lsp_BB3_39
.Lsp_BB3_36:
	mov	byte ptr [rsp + 12], 9
	jmp	.Lsp_BB3_39
.Lsp_BB3_37:
	mov	byte ptr [rsp + 12], 13
	jmp	.Lsp_BB3_39
.Lsp_BB3_38:
	mov	byte ptr [rsp + 12], 12
.Lsp_BB3_39:
	mov	r9d, 1
.Lsp_BB3_40:
	test	rsi, rsi
	je	.Lsp_BB3_2
	mov	r10d, r9d
	mov	rax, rdx
	sub	rax, r15
	cmp	rax, r10
	jae	.Lsp_BB3_45
	mov	r14d, 1
	test	r8d, r8d
	jne	.Lsp_BB3_3
	jmp	.Lsp_BB3_43
.Lsp_BB3_45:
	mov	eax, r10d
	and	eax, 3
	cmp	r9d, 4
	jae	.Lsp_BB3_47
	xor	r11d, r11d
	jmp	.Lsp_BB3_50
.Lsp_BB3_47:
	and	r10d, -4
	lea	rbx, [r15 + r13]
	xor	r11d, r11d
.Lsp_BB3_48:
	movzx	ebp, byte ptr [rsp + r11 + 12]
	mov	byte ptr [rbx + r11 - 3], bpl
	movzx	ebp, byte ptr [rsp + r11 + 13]
	mov	byte ptr [rbx + r11 - 2], bpl
	movzx	ebp, byte ptr [rsp + r11 + 14]
	mov	byte ptr [rbx + r11 - 1], bpl
	movzx	ebp, byte ptr [rsp + r11 + 15]
	mov	byte ptr [rbx + r11], bpl
	add	r11, 4
	cmp	r10, r11
	jne	.Lsp_BB3_48
	test	rax, rax
	je	.Lsp_BB3_2
.Lsp_BB3_50:
	lea	r10, [rsi + r15]
	add	r10, r11
	add	r11, rsp
	add	r11, 12
	xor	ebx, ebx
.Lsp_BB3_51:
	movzx	ebp, byte ptr [r11 + rbx]
	mov	byte ptr [r10 + rbx], bpl
	inc	rbx
	cmp	rax, rbx
	jne	.Lsp_BB3_51
	jmp	.Lsp_BB3_2
.Lsp_BB3_52:
	cmp	r9, 4
	jb	.Lsp_BB3_81
	lea	r9d, [rbx + 11]
	cmp	r9b, -5
	jb	.Lsp_BB3_81
	xor	ebp, ebp
	cmp	bl, -16
	sete	bpl
	or	ebp, 8
	shl	ebp, 4
	cmp	bl, -12
	mov	r9d, 191
	mov	ebx, 143
	cmove	r9d, ebx
	movzx	ebx, byte ptr [r10 + 1]
	cmp	ebp, ebx
	ja	.Lsp_BB3_81
	cmp	r9d, ebx
	jb	.Lsp_BB3_81
	cmp	byte ptr [r10 + 2], -65
	jg	.Lsp_BB3_81
	mov	r9d, 4
	mov	r12d, 3
.Lsp_BB3_58:
	xor	ebx, ebx
.Lsp_BB3_59:
	cmp	byte ptr [r10 + r12], -65
	jg	.Lsp_BB3_81
	movzx	ebp, byte ptr [r10]
	mov	byte ptr [rsp + 12], bpl
	movzx	ebp, byte ptr [r10 + 1]
	mov	byte ptr [rsp + 13], bpl
	cmp	r11b, 30
	jb	.Lsp_BB3_63
	movzx	r11d, byte ptr [r10 + 2]
	mov	byte ptr [rsp + 14], r11b
	test	bl, bl
	jne	.Lsp_BB3_63
	movzx	r10d, byte ptr [r10 + 3]
	mov	byte ptr [rsp + 15], r10b
.Lsp_BB3_63:
	mov	r10d, r9d
	add	rax, r10
	mov	qword ptr [rdi + 8], rax
	xor	r12d, r12d
	jmp	.Lsp_BB3_40
.Lsp_BB3_64:
	mov	rdi, qword ptr [rsp + 16]
	mov	rax, qword ptr [rdi + 8]
	mov	rcx, qword ptr [rdi + 16]
	sub	rcx, rax
	cmp	rcx, 2
	jb	.Lsp_BB3_83
	mov	rcx, qword ptr [rdi]
	cmp	byte ptr [rcx + rax], 92
	jne	.Lsp_BB3_83
	cmp	byte ptr [rcx + rax + 1], 117
	jne	.Lsp_BB3_83
	add	rax, 2
	mov	qword ptr [rdi + 8], rax
	lea	rsi, [rsp + 44]
	call	.Lsp_hex4
	test	eax, eax
	jne	.Lsp_BB3_87
	mov	eax, dword ptr [rsp + 44]
	lea	ecx, [rax - 57344]
	cmp	ecx, -1025
	jbe	.Lsp_BB3_86
	shl	ebx, 10
	add	ebx, eax
	add	ebx, -56613888
	mov	dword ptr [rsp + 28], ebx
	mov	rdi, qword ptr [rsp + 16]
	mov	rcx, rbp
	mov	r8d, r12d
	mov	rdx, r13
	mov	rsi, qword ptr [rsp + 48]
	mov	r13, qword ptr [rsp + 32]
	xor	r12d, r12d
.Lsp_BB3_70:
	mov	eax, ebx
	shr	eax, 18
	or	al, -16
	mov	byte ptr [rsp + 12], al
	mov	eax, ebx
	shr	eax, 12
	and	al, 63
	or	al, -128
	mov	byte ptr [rsp + 13], al
	mov	eax, ebx
	shr	eax, 6
	and	al, 63
	or	al, -128
	mov	byte ptr [rsp + 14], al
	and	bl, 63
	or	bl, -128
	mov	byte ptr [rsp + 15], bl
	mov	r9d, 4
	jmp	.Lsp_BB3_40
.Lsp_BB3_71:
	cmp	ebx, 2047
	mov	r13, qword ptr [rsp + 32]
	mov	r12d, 0
	ja	.Lsp_BB3_73
	mov	eax, ebx
	shr	eax, 6
	or	al, -64
	mov	byte ptr [rsp + 12], al
	and	bl, 63
	or	bl, -128
	mov	byte ptr [rsp + 13], bl
	mov	r9d, 2
	jmp	.Lsp_BB3_40
.Lsp_BB3_73:
	cmp	ebx, 65535
	ja	.Lsp_BB3_70
	mov	eax, ebx
	shr	eax, 12
	or	al, -32
	mov	byte ptr [rsp + 12], al
	mov	eax, ebx
	shr	eax, 6
	and	al, 63
	or	al, -128
	mov	byte ptr [rsp + 13], al
	and	bl, 63
	or	bl, -128
	mov	byte ptr [rsp + 14], bl
	mov	r9d, 3
	jmp	.Lsp_BB3_40
.Lsp_BB3_75:
	mov	eax, 1
	cmp	qword ptr [rdi + 48], 0
	jne	.Lsp_BB3_88
	mov	qword ptr [rdi + 48], 22
	jmp	.Lsp_BB3_88
.Lsp_BB3_78:
	cmp	qword ptr [rdi + 48], 0
	jne	.Lsp_BB3_87
	mov	qword ptr [rdi + 48], 22
	jmp	.Lsp_BB3_87
.Lsp_BB3_77:
	inc	rax
	mov	qword ptr [rdi + 8], rax
	xor	eax, eax
	neg	r14d
	mov	edx, 0
	sbb	rdx, rdx
	or	rdx, r15
	mov	qword ptr [rcx], rdx
	jmp	.Lsp_BB3_88
.Lsp_BB3_81:
	cmp	qword ptr [rdi + 48], 0
	jne	.Lsp_BB3_87
	mov	qword ptr [rdi + 48], 84
	jmp	.Lsp_BB3_87
.Lsp_BB3_43:
	cmp	qword ptr [rdi + 48], 0
	jne	.Lsp_BB3_87
	mov	qword ptr [rdi + 48], 28
	jmp	.Lsp_BB3_87
.Lsp_BB3_83:
	cmp	qword ptr [rdi + 48], 0
	jne	.Lsp_BB3_87
.Lsp_BB3_84:
	mov	rax, qword ptr [rsp + 16]
	mov	qword ptr [rax + 48], 22
.Lsp_BB3_87:
	mov	eax, 1
.Lsp_BB3_88:
	add	rsp, 56
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	ret
.Lsp_BB3_86:
	mov	rax, qword ptr [rsp + 16]
	cmp	qword ptr [rax + 48], 0
	jne	.Lsp_BB3_87
	jmp	.Lsp_BB3_84
.Lsp_func_end3:
.Lsp_hex4:
	mov	rax, qword ptr [rdi + 8]
	mov	rcx, qword ptr [rdi + 16]
	sub	rcx, rax
	cmp	rcx, 4
	jae	.Lsp_BB4_1
	mov	eax, 1
	cmp	qword ptr [rdi + 48], 0
	je	.Lsp_BB4_7
	ret
.Lsp_BB4_1:
	push	rbp
	push	r14
	push	rbx
	mov	r9, qword ptr [rdi]
	movzx	edx, byte ptr [r9 + rax]
	lea	r10d, [rdx - 48]
	mov	ecx, -48
	mov	r8d, -48
	cmp	r10b, 10
	jb	.Lsp_BB4_9
	lea	r10d, [rdx - 97]
	mov	r8d, -87
	cmp	r10b, 6
	jb	.Lsp_BB4_9
	lea	r10d, [rdx - 65]
	mov	r8d, -55
	cmp	r10b, 6
	jae	.Lsp_BB4_4
.Lsp_BB4_9:
	movzx	r10d, byte ptr [r9 + rax + 1]
	lea	r11d, [r10 - 48]
	cmp	r11b, 10
	jb	.Lsp_BB4_12
	lea	r11d, [r10 - 97]
	mov	ecx, -87
	cmp	r11b, 6
	jb	.Lsp_BB4_12
	lea	r11d, [r10 - 65]
	mov	ecx, -55
	cmp	r11b, 5
	ja	.Lsp_BB4_4
.Lsp_BB4_12:
	movzx	r11d, byte ptr [r9 + rax + 2]
	lea	r14d, [r11 - 48]
	mov	ebx, -48
	mov	ebp, -48
	cmp	r14b, 10
	jb	.Lsp_BB4_15
	lea	r14d, [r11 - 97]
	mov	ebp, -87
	cmp	r14b, 6
	jb	.Lsp_BB4_15
	lea	r14d, [r11 - 65]
	mov	ebp, -55
	cmp	r14b, 5
	ja	.Lsp_BB4_4
.Lsp_BB4_15:
	movzx	r9d, byte ptr [r9 + rax + 3]
	lea	r14d, [r9 - 48]
	cmp	r14b, 10
	jb	.Lsp_BB4_18
	lea	r14d, [r9 - 97]
	mov	ebx, -87
	cmp	r14b, 6
	jb	.Lsp_BB4_18
	lea	r14d, [r9 - 65]
	mov	ebx, -55
	cmp	r14b, 5
	ja	.Lsp_BB4_4
.Lsp_BB4_18:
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
.Lsp_BB4_19:
	pop	rbx
	pop	r14
	pop	rbp
	ret
.Lsp_BB4_4:
	mov	eax, 1
	cmp	qword ptr [rdi + 48], 0
	jne	.Lsp_BB4_19
	mov	qword ptr [rdi + 48], 22
	pop	rbx
	pop	r14
	pop	rbp
	ret
.Lsp_BB4_7:
	mov	qword ptr [rdi + 48], 22
	ret
.Lsp_func_end4:
.Lsp_other:
	push	r14
	push	rbx
	sub	rsp, 312
	mov	rbx, rsi
	mov	r14, rdi
	mov	rax, qword ptr [rdi + 8]
	sub	rax, rsi
	mov	qword ptr [rsp], rsi
	mov	qword ptr [rsp + 8], 0
	mov	qword ptr [rsp + 16], rax
	xorps	xmm0, xmm0
	movups	xmmword ptr [rsp + 24], xmm0
	movups	xmmword ptr [rsp + 40], xmm0
	mov	rdi, rsp
	xor	esi, esi
	call	.Lsp_skip
	test	eax, eax
	je	.Lsp_BB5_2
	mov	rax, qword ptr [rsp + 48]
	mov	qword ptr [r14 + 24], rax
	xor	ebx, ebx
	jmp	.Lsp_BB5_3
.Lsp_BB5_2:
	add	rbx, qword ptr [rsp + 8]
.Lsp_BB5_3:
	mov	rax, rbx
	add	rsp, 312
	pop	rbx
	pop	r14
	ret
.Lsp_func_end5:
.Lsp_skip:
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
	jae	.Lsp_BB6_5
	mov	rax, qword ptr [rdi]
	movabs	rdx, 4294977024
.Lsp_BB6_2:
	movzx	r8d, byte ptr [rax + r9]
	cmp	r8, 32
	ja	.Lsp_BB6_5
	bt	rdx, r8
	jae	.Lsp_BB6_5
	inc	r9
	mov	qword ptr [rdi + 8], r9
	cmp	rcx, r9
	jne	.Lsp_BB6_2
	jmp	.Lsp_BB6_13
.Lsp_BB6_5:
	mov	rax, rcx
	sub	rax, r9
	jbe	.Lsp_BB6_13
	mov	r8, qword ptr [rdi]
	movzx	r14d, byte ptr [r8 + r9]
	cmp	r14d, 90
	jg	.Lsp_BB6_10
	cmp	r14d, 34
	je	.Lsp_BB6_26
	cmp	r14d, 45
	jne	.Lsp_BB6_17
	lea	r11, [r9 + 1]
	mov	qword ptr [rdi + 8], r11
	mov	sil, 1
	cmp	r11, rcx
	jae	.Lsp_BB6_13
	jmp	.Lsp_BB6_19
.Lsp_BB6_10:
	cmp	r14d, 123
	je	.Lsp_BB6_12
	cmp	r14d, 91
	jne	.Lsp_BB6_17
.Lsp_BB6_12:
	xor	ebp, ebp
	cmp	r14d, 123
	sete	al
	cmp	esi, 127
	jl	.Lsp_BB6_21
.Lsp_BB6_13:
	mov	eax, 1
.Lsp_BB6_14:
	cmp	qword ptr [rdi + 48], 0
	jne	.Lsp_BB6_16
	mov	qword ptr [rdi + 48], 22
.Lsp_BB6_16:
	add	rsp, 8
	pop	rbx
	pop	r12
	pop	r13
	pop	r14
	pop	r15
	pop	rbp
	ret
.Lsp_BB6_17:
	lea	edx, [r14 - 48]
	cmp	dl, 10
	jae	.Lsp_BB6_58
	xor	esi, esi
	mov	r11, r9
	cmp	r11, rcx
	jae	.Lsp_BB6_13
.Lsp_BB6_19:
	movzx	eax, byte ptr [r8 + r11]
	cmp	al, 48
	jne	.Lsp_BB6_65
	inc	r11
	mov	qword ptr [rdi + 8], r11
	mov	r10b, 1
	mov	al, 1
	mov	edx, 1
	cmp	r11, rcx
	jb	.Lsp_BB6_71
	jmp	.Lsp_BB6_89
.Lsp_BB6_21:
	mov	bpl, al
	shl	ebp, 5
	or	ebp, 93
	inc	r9
	mov	qword ptr [rdi + 8], r9
	movabs	r15, 4294977024
	cmp	r9, rcx
	jae	.Lsp_BB6_27
.Lsp_BB6_22:
	movzx	eax, byte ptr [r8 + r9]
	cmp	rax, 32
	ja	.Lsp_BB6_27
	bt	r15, rax
	jae	.Lsp_BB6_27
	inc	r9
	mov	qword ptr [rdi + 8], r9
	cmp	rcx, r9
	jne	.Lsp_BB6_22
	mov	r9, rcx
	jmp	.Lsp_BB6_31
.Lsp_BB6_26:
	mov	rcx, rsp
	xor	esi, esi
	xor	edx, edx
	xor	r8d, r8d
	call	.Lsp_string
	jmp	.Lsp_BB6_16
.Lsp_BB6_27:
	cmp	r9, rcx
	jae	.Lsp_BB6_31
	movzx	eax, byte ptr [r8 + r9]
	cmp	ebp, eax
	jne	.Lsp_BB6_31
	inc	r9
.Lsp_BB6_30:
	mov	qword ptr [rdi + 8], r9
	xor	eax, eax
	jmp	.Lsp_BB6_16
.Lsp_BB6_31:
	inc	esi
	mov	rbx, rsp
	mov	r12, rdi
.Lsp_BB6_32:
	cmp	r14d, 123
	jne	.Lsp_BB6_48
	cmp	r9, rcx
	jae	.Lsp_BB6_37
.Lsp_BB6_34:
	movzx	eax, byte ptr [r8 + r9]
	cmp	rax, 32
	ja	.Lsp_BB6_37
	bt	r15, rax
	jae	.Lsp_BB6_37
	inc	r9
	mov	qword ptr [rdi + 8], r9
	cmp	rcx, r9
	jne	.Lsp_BB6_34
	jmp	.Lsp_BB6_13
.Lsp_BB6_37:
	cmp	r9, rcx
	jae	.Lsp_BB6_13
	cmp	byte ptr [r8 + r9], 34
	jne	.Lsp_BB6_13
	mov	r13d, esi
	xor	esi, esi
	xor	edx, edx
	mov	rcx, rbx
	xor	r8d, r8d
	call	.Lsp_string
	mov	ecx, eax
	mov	eax, 1
	test	ecx, ecx
	jne	.Lsp_BB6_16
	mov	rdi, r12
	mov	rcx, qword ptr [r12 + 8]
	mov	rdx, qword ptr [r12 + 16]
	cmp	rcx, rdx
	mov	esi, r13d
	jae	.Lsp_BB6_45
	mov	r8, qword ptr [rdi]
.Lsp_BB6_42:
	movzx	r9d, byte ptr [r8 + rcx]
	cmp	r9, 32
	ja	.Lsp_BB6_45
	bt	r15, r9
	jae	.Lsp_BB6_45
	inc	rcx
	mov	qword ptr [rdi + 8], rcx
	cmp	rdx, rcx
	jne	.Lsp_BB6_42
	jmp	.Lsp_BB6_14
.Lsp_BB6_45:
	cmp	rcx, rdx
	jae	.Lsp_BB6_14
	mov	rdx, qword ptr [rdi]
	cmp	byte ptr [rdx + rcx], 58
	jne	.Lsp_BB6_14
	inc	rcx
	mov	qword ptr [rdi + 8], rcx
.Lsp_BB6_48:
	mov	r13d, esi
	call	.Lsp_skip
	mov	ecx, eax
	mov	eax, 1
	test	ecx, ecx
	jne	.Lsp_BB6_16
	mov	rdi, r12
	mov	r9, qword ptr [r12 + 8]
	mov	rcx, qword ptr [r12 + 16]
	cmp	r9, rcx
	jae	.Lsp_BB6_54
	mov	rdx, qword ptr [rdi]
	mov	esi, r13d
.Lsp_BB6_51:
	movzx	r8d, byte ptr [rdx + r9]
	cmp	r8, 32
	ja	.Lsp_BB6_55
	bt	r15, r8
	jae	.Lsp_BB6_55
	inc	r9
	mov	qword ptr [rdi + 8], r9
	cmp	rcx, r9
	jne	.Lsp_BB6_51
	jmp	.Lsp_BB6_145
.Lsp_BB6_54:
	mov	esi, r13d
.Lsp_BB6_55:
	cmp	r9, rcx
	jae	.Lsp_BB6_144
	mov	r8, qword ptr [rdi]
	movzx	edx, byte ptr [r8 + r9]
	inc	r9
	mov	qword ptr [rdi + 8], r9
	cmp	ebp, edx
	je	.Lsp_BB6_146
	cmp	dl, 44
	je	.Lsp_BB6_32
	jmp	.Lsp_BB6_14
.Lsp_BB6_58:
	cmp	r14d, 102
	je	.Lsp_BB6_82
	cmp	r14d, 110
	je	.Lsp_BB6_77
	cmp	r14d, 116
	jne	.Lsp_BB6_13
	cmp	rax, 3
	jbe	.Lsp_BB6_13
	cmp	byte ptr [r8 + r9 + 1], 114
	jne	.Lsp_BB6_13
	cmp	byte ptr [r8 + r9 + 2], 117
	jne	.Lsp_BB6_13
	cmp	byte ptr [r8 + r9 + 3], 101
	jne	.Lsp_BB6_13
	jmp	.Lsp_BB6_81
.Lsp_BB6_65:
	add	al, -49
	cmp	al, 8
	ja	.Lsp_BB6_13
	xor	ebx, ebx
	movabs	r14, -3689348814741910323
	mov	ebp, 1
	xor	r10d, r10d
.Lsp_BB6_67:
	movzx	eax, byte ptr [r8 + r11]
	add	eax, -48
	cmp	eax, 9
	ja	.Lsp_BB6_70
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
	jne	.Lsp_BB6_67
	mov	r11, rcx
.Lsp_BB6_70:
	test	ebx, ebx
	sete	al
	dec	r10
	shr	r10, 63
	mov	edx, 1
	cmp	r11, rcx
	jae	.Lsp_BB6_89
.Lsp_BB6_71:
	cmp	byte ptr [r8 + r11], 46
	jne	.Lsp_BB6_89
	inc	r11
	mov	qword ptr [rdi + 8], r11
	cmp	r11, rcx
	jae	.Lsp_BB6_13
	movzx	edx, byte ptr [r8 + r11]
	add	dl, -48
	cmp	dl, 9
	ja	.Lsp_BB6_13
.Lsp_BB6_74:
	movzx	edx, byte ptr [r8 + r11]
	add	dl, -48
	cmp	dl, 9
	ja	.Lsp_BB6_88
	inc	r11
	mov	qword ptr [rdi + 8], r11
	cmp	rcx, r11
	jne	.Lsp_BB6_74
	xor	edx, edx
	test	al, al
	jne	.Lsp_BB6_102
	jmp	.Lsp_BB6_103
.Lsp_BB6_77:
	cmp	rax, 3
	jbe	.Lsp_BB6_13
	cmp	byte ptr [r8 + r9 + 1], 117
	jne	.Lsp_BB6_13
	cmp	byte ptr [r8 + r9 + 2], 108
	jne	.Lsp_BB6_13
	cmp	byte ptr [r8 + r9 + 3], 108
	jne	.Lsp_BB6_13
.Lsp_BB6_81:
	add	r9, 4
	jmp	.Lsp_BB6_30
.Lsp_BB6_82:
	cmp	rax, 4
	jbe	.Lsp_BB6_13
	cmp	byte ptr [r8 + r9 + 1], 97
	jne	.Lsp_BB6_13
	cmp	byte ptr [r8 + r9 + 2], 108
	jne	.Lsp_BB6_13
	cmp	byte ptr [r8 + r9 + 3], 115
	jne	.Lsp_BB6_13
	cmp	byte ptr [r8 + r9 + 4], 101
	jne	.Lsp_BB6_13
	add	r9, 5
	jmp	.Lsp_BB6_30
.Lsp_BB6_88:
	xor	edx, edx
.Lsp_BB6_89:
	cmp	r11, rcx
	jae	.Lsp_BB6_99
	movzx	ebx, byte ptr [r8 + r11]
	and	bl, -33
	cmp	bl, 69
	jne	.Lsp_BB6_100
	lea	rbx, [r11 + 1]
	mov	qword ptr [rdi + 8], rbx
	cmp	rbx, rcx
	jae	.Lsp_BB6_95
	movzx	edx, byte ptr [r8 + rbx]
	cmp	edx, 45
	je	.Lsp_BB6_94
	cmp	edx, 43
	jne	.Lsp_BB6_95
.Lsp_BB6_94:
	add	r11, 2
	mov	qword ptr [rdi + 8], r11
	mov	rbx, r11
.Lsp_BB6_95:
	cmp	rbx, rcx
	jae	.Lsp_BB6_13
	movzx	edx, byte ptr [r8 + rbx]
	add	dl, -48
	cmp	dl, 9
	ja	.Lsp_BB6_13
.Lsp_BB6_97:
	movzx	r11d, byte ptr [r8 + rbx]
	add	r11b, -48
	xor	edx, edx
	cmp	r11b, 9
	ja	.Lsp_BB6_147
	inc	rbx
	mov	qword ptr [rdi + 8], rbx
	cmp	rcx, rbx
	jne	.Lsp_BB6_97
	jmp	.Lsp_BB6_101
.Lsp_BB6_99:
	mov	rcx, r11
	test	al, al
	jne	.Lsp_BB6_102
	jmp	.Lsp_BB6_103
.Lsp_BB6_100:
	mov	rcx, r11
.Lsp_BB6_101:
	test	al, al
	je	.Lsp_BB6_103
.Lsp_BB6_102:
	and	sil, r10b
	not	sil
	test	sil, dl
	jne	.Lsp_BB6_146
.Lsp_BB6_103:
	mov	r10, rcx
	sub	r10, r9
	xor	r15d, r15d
	cmp	byte ptr [r8 + r9], 45
	sete	r15b
	cmp	r10, r15
	jbe	.Lsp_BB6_146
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
	jmp	.Lsp_BB6_108
.Lsp_BB6_105:
	cmp	r12d, 1
	adc	rsi, -1
	xor	eax, eax
	cmp	r9, r14
	je	.Lsp_BB6_16
	inc	r15
.Lsp_BB6_107:
	movzx	r12d, bpl
	inc	r11
	dec	r14
.Lsp_BB6_108:
	movzx	r13d, byte ptr [r11]
	lea	ebp, [r13 - 58]
	cmp	bpl, -11
	ja	.Lsp_BB6_112
	cmp	r13b, 46
	jne	.Lsp_BB6_118
	cmp	r9, r14
	je	.Lsp_BB6_124
	inc	r15
	mov	bpl, 1
	jmp	.Lsp_BB6_107
.Lsp_BB6_112:
	test	r12d, r12d
	setne	bpl
	test	eax, eax
	jne	.Lsp_BB6_114
	cmp	r13b, 48
	je	.Lsp_BB6_105
.Lsp_BB6_114:
	xor	r12d, 1
	add	rsi, r12
	cmp	r9, r14
	je	.Lsp_BB6_127
	inc	r15
	mov	eax, 1
	jmp	.Lsp_BB6_107
.Lsp_BB6_118:
	test	eax, eax
	je	.Lsp_BB6_146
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
	jae	.Lsp_BB6_126
	add	r11, r15
	xor	r9d, r9d
	jmp	.Lsp_BB6_122
.Lsp_BB6_121:
	inc	rbx
	inc	r11
	cmp	rbx, r10
	jae	.Lsp_BB6_126
.Lsp_BB6_122:
	cmp	r9, 999999999
	jg	.Lsp_BB6_121
	lea	r9, [r9 + 4*r9]
	movzx	r14d, byte ptr [r11]
	lea	r9, [r14 + 2*r9]
	add	r9, -48
	jmp	.Lsp_BB6_121
.Lsp_BB6_124:
	xor	ebx, ebx
	test	eax, eax
	jne	.Lsp_BB6_127
	jmp	.Lsp_BB6_146
.Lsp_BB6_126:
	mov	rbx, r9
	neg	rbx
	cmp	al, 45
	cmovne	rbx, r9
.Lsp_BB6_127:
	add	rsi, rbx
	cmp	rsi, 309
	jne	.Lsp_BB6_138
	xor	eax, eax
	lea	rsi, [rip + .Lsp_LIMIT]
	xor	r9d, r9d
	jmp	.Lsp_BB6_131
.Lsp_BB6_129:
	cmp	r10d, 46
	jne	.Lsp_BB6_140
.Lsp_BB6_130:
	inc	rdx
	cmp	rcx, rdx
	je	.Lsp_BB6_140
.Lsp_BB6_131:
	movzx	r10d, byte ptr [r8 + rdx]
	lea	r11d, [r10 - 58]
	cmp	r11b, -11
	jbe	.Lsp_BB6_129
	test	r9d, r9d
	jne	.Lsp_BB6_134
	xor	r9d, r9d
	cmp	r10b, 48
	je	.Lsp_BB6_130
.Lsp_BB6_134:
	mov	r9d, 48
	cmp	rax, 308
	ja	.Lsp_BB6_136
	movsx	r9d, byte ptr [rax + rsi]
.Lsp_BB6_136:
	cmp	r9d, r10d
	jne	.Lsp_BB6_149
	inc	rax
	mov	r9d, 1
	jmp	.Lsp_BB6_130
.Lsp_BB6_138:
	jg	.Lsp_BB6_150
.Lsp_BB6_146:
	xor	eax, eax
	jmp	.Lsp_BB6_16
.Lsp_BB6_140:
	cmp	rax, 308
	ja	.Lsp_BB6_150
.Lsp_BB6_141:
	cmp	byte ptr [rax + rsi], 48
	jne	.Lsp_BB6_146
	inc	rax
	cmp	rax, 309
	jne	.Lsp_BB6_141
	jmp	.Lsp_BB6_150
.Lsp_BB6_144:
	mov	rcx, r9
.Lsp_BB6_145:
	inc	rcx
	mov	qword ptr [rdi + 8], rcx
	jmp	.Lsp_BB6_14
.Lsp_BB6_147:
	mov	rcx, rbx
	test	al, al
	jne	.Lsp_BB6_102
	jmp	.Lsp_BB6_103
.Lsp_BB6_149:
	jge	.Lsp_BB6_146
.Lsp_BB6_150:
	mov	eax, 1
	cmp	qword ptr [rdi + 48], 0
	jne	.Lsp_BB6_16
	mov	qword ptr [rdi + 48], 34
	jmp	.Lsp_BB6_16
.Lsp_func_end6:
.Lsp_LIMIT:
	.asciz	"179769313486231580793728971405303415079934132710037826936173778980444968292764750946649017977587207096330286416692887910946555547851940402630657488671505820681908902000708383676273854845817711531764475730270069855571366959622842914819860834936475292719074168444365510704342711559699508093042880177904174497792"
tx_json_spans_end:
