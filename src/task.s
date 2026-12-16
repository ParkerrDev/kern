# A separate, explicitly effectful entry form. No task can be used as
# a proof premise, a mathematical function or a strict release.
.ifdef BASE_LOOPS
    .set MIRROR_FRAME,1
.endif
.ifdef MIRROR_FRAME
    .set LEAF_ONLY,1
.endif
.ifdef LEAF_ONLY
    .set HEAD_TEST,1
.endif
.ifdef FRAME_ONLY
    .set HEAD_TEST,1
.endif
.ifndef HEAD_TEST
.ifndef SCALAR_ONLY
    .ifndef FIXED_SHIFT
        .ifndef FIXED_STREAM
            .set TASK_SCAN,1
        .endif
        .set TASK_SHIFT,1
    .endif
    .set TASK_VECTOR,1
.endif
.endif
.equ T_BUF,300
.equ T_WORDS,301
.equ T_VAR,302
.equ T_PROC,303
.equ T_WHILE,304
.equ T_RETURN,305
.equ T_ARGC,306
.equ T_ARG,307
.equ T_OPEN,308
.equ T_READ,309
.equ T_WRITE,310
.equ T_CLOSE,311
.equ T_NUMBER,312
.equ T_BYTE,313
.equ T_IS,314
.equ T_DIR,315
.equ T_ENTRIES,316
.equ T_META,317
.equ T_TARGET,318
.equ T_SAY,319
.equ T_FAIL,320
.equ T_WARN,321
.equ T_TRY,322
.equ T_ERRNO,323
.equ T_BIT,324
.equ T_PUT,325
.equ T_NET,326
.equ T_SECRET,327
.equ T_BEARER,328
.equ T_COPYBYTES,329
.equ T_FINDBYTE,330
.equ T_RFINDBYTE,331
.equ T_COUNTBYTE,332
.equ T_FINDBYTES,333
.equ T_DIRMETA,334
.equ T_CHILDDIR,335
.equ T_SHL,336
.equ T_SHR,337
.equ T_USHR,338
.equ T_I64,339
.equ T_U64,340
.equ T_BOR,341
.equ T_BXOR,342
.equ T_BNOT,343
.equ T_WRAP_ADD,344
.equ T_WRAP_SUB,345
.equ T_WRAP_MUL,346
.equ T_LOAD64,347
.equ T_STORE64,348
.equ T_F32,349
.equ T_F64,350
.equ T_RAW32,351
.equ T_RAW64,352
.equ T_BITS,353
.equ T_FINITE,354
.equ T_NAN,355
.equ T_SQRT,356
.equ T_PUTNUM,357
.equ T_WORKERS,358
.equ T_ORDERED,359
.equ T_POOL,360
.equ T_OFFER,361
.equ T_POLL,362
.equ T_CMPBYTES,363
.equ T_SUM64,364
.equ T_WRAP_SUM64,365
.equ T_GET32,366
.equ T_COUNT32,367
.equ T_PUT32,368
.equ T_RESET32,369
.equ T_MAP32,370
.equ T_PARSE64,371
.equ T_BITCAST_I64,372
.equ T_BITCAST_U64,373
.equ T_PARSE64S,374
.equ T_LOAD32,375
.equ T_STORE32,376
.equ T_PUT32S,377
.equ T_RADIX64,378
.equ T_SADBYTES,379
.equ T_UTF8,380
.equ T_SPAWN,381
.equ T_REAP,382
.equ T_KILL,383
.equ T_WAITFDS,384
.equ T_MONOTONIC,385
.equ T_GETENV,386
.equ T_CREATE,387
.equ T_SEEK,388
.equ T_SYNC,389
.equ T_LOCK,390
.equ T_RESIZE,391
.equ T_RENAME,392
.equ T_UNLINK,393
.equ T_MKDIR,394
.equ T_JSON,395
.equ T_JSONMAP,396
.equ T_JSONWRITE,397
.equ T_GET32S,398
.equ T_COPYROWS,399
.equ T_DROPBEFORE,400
.equ T_CHILDMETA,401
.equ T_SUMJOBS,402
.equ T_PIPEPOOL,403
.equ T_WRITEBATCH,404
.equ T_GLOBAL,405
.equ T_RECORD,406
.equ T_DISKMETA,407
.equ T_CHILDDISK,408
.equ T_CLAIMPAIR,409
.equ T_FINDRUN,410
.equ T_ZSTDSEQ,411
.equ T_XXHSTRIPES,412
.equ T_HUFFREAD,413
.equ T_DIRRECORD,414
.equ T_SEARCHDIR,415
.equ T_WORDSPANS,429
.equ T_CRCBYTES,430
.equ T_FINDPAIR,416
.equ UWORD,2
.equ F32,3
.equ F64,4
.equ T_KIND,24
.equ T_USED,32
.equ T_SORT,40
.equ T_LINE,48
.equ T_PARAMS,56
.equ T_STORAGE,64
.equ T_PERMISSION,72
.equ T_LOANS,80
# Only procedures have signatures. A scalar and its immutable staged
# value use that slot for reciprocal links. Only storage can have loans,
# so the let can also carry its pending block depth.
.equ T_UPDATE,T_PARAMS
.equ T_DUE,T_LOANS
# Only storage can have loans. In a procedure the two halves record
# whether it can search and how many calls use the feature byte.
.equ T_SEARCH,T_LOANS
.equ T_DISPATCHES,T_LOANS+4
.equ T_SHORT_LIMIT,4
# A local let cannot be a storage loan. Clear the private state pointer
# before exporting the symbol so it never appears to be a borrow.
.equ T_STATE,T_PERMISSION
.equ T_INDEX,88
.equ T_SIZE,T_INDEX+IDX_SIZE
.section .rodata
task_name: .asciz "v_task"
borrow_name: .asciz "v_borrow"
# Dispatch by the first source byte. Each group ends with a zero tag.
# Spelling and token stay together, so declaration order is immaterial.
.macro keyword token,spelling
    .byte \token-ID,.Lend\@-.Lword\@
.Lword\@: .asciz "\spelling"
.Lend\@:
    .if .Lend\@-.Lword\@ < 3
        .error "keyword lookup requires at least two letters"
    .endif
.endm
.balign 2
keywords:
    .irp c,a,b,c,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v,w,x,y,z
        .short .Lkeys_\c-keywords
    .endr
.Lkeys_a:
    keyword T_ARG,arg
    keyword T_ARGC,argc
    keyword ASM,asm
    .byte 0
.Lkeys_b:
    keyword T_BEARER,bearer
    keyword T_BIT,bit
    keyword T_BITCAST_I64,bitcast_i64
    keyword T_BITCAST_U64,bitcast_u64
    keyword T_BNOT,bnot
    keyword T_BOR,bor
    keyword BOTH,both
    keyword T_BUF,buf
    keyword T_BXOR,bxor
    keyword T_BYTE,byte
    keyword BYTES,bytes
    .byte 0
.Lkeys_c:
    keyword T_CHILDDIR,childdir
    keyword T_CHILDDISK,childdisk
    keyword T_CHILDMETA,childmeta
    keyword T_CLAIMPAIR,claimpair
    keyword T_CLOSE,close
    keyword T_CMPBYTES,cmpbytes
    keyword T_COPYBYTES,copybytes
    keyword T_COPYROWS,copyrows
    keyword T_COUNT32,count32
    keyword T_COUNTBYTE,countbyte
    keyword T_CRCBYTES,crcbytes
    keyword T_CREATE,create
    .byte 0
.Lkeys_d:
    keyword DEF,def
    keyword T_DIR,dir
    keyword T_DIRMETA,dirmeta
    keyword T_DIRRECORD,dirrecord
    keyword T_DISKMETA,diskmeta
    keyword T_DROPBEFORE,dropbefore
    .byte 0
.Lkeys_e:
    keyword ELSE,else
    keyword ENS,ens
    keyword T_ENTRIES,entries
    keyword ENUM,enum
    keyword T_ERRNO,errno
    .byte 0
.Lkeys_f:
    keyword T_F32,f32
    keyword T_F64,f64
    keyword T_FAIL,fail
    keyword FALSE,false
    keyword T_FINDBYTE,findbyte
    keyword T_FINDBYTES,findbytes
    keyword T_FINDPAIR,findpair
    keyword T_FINDRUN,findrun
    keyword FN,fn
    keyword FOLD,fold
    keyword T_RAW32,from_bits32
    keyword T_RAW64,from_bits64
    .byte 0
.Lkeys_g:
    keyword T_GET32,get32
    keyword T_GET32S,get32s
    keyword T_GETENV,getenv
    .byte 0
.Lkeys_h:
    keyword T_HUFFREAD,huffread
    .byte 0
.Lkeys_i:
    keyword T_I64,i64
    keyword IF,if
    keyword K_IN,in
    keyword INV,inv
    keyword T_IS,is
    keyword T_FINITE,isfinite
    keyword T_NAN,isnan
    .byte 0
.Lkeys_j:
    keyword T_JSON,json
    keyword T_JSONMAP,jsonmap
    keyword T_JSONWRITE,jsonwrite
    .byte 0
.Lkeys_k:
    keyword KEEP,keep
    keyword T_KILL,kill
    .byte 0
.Lkeys_l:
    keyword LAW,law
    keyword LEN_FN,len
    keyword LET,let
    keyword T_LOAD32,load32
    keyword T_LOAD64,load64
    keyword T_LOCK,lock
    .byte 0
.Lkeys_m:
    keyword T_MAP32,map32
    keyword MATCH,match
    keyword T_META,meta
    keyword T_MKDIR,mkdir
    keyword T_MONOTONIC,monotonic
    .byte 0
.Lkeys_n:
    keyword T_NET,net
    keyword NEVER,never
    keyword T_NUMBER,number
    .byte 0
.Lkeys_o:
    keyword T_OFFER,offer
    keyword T_OPEN,open
    keyword T_ORDERED,ordered
    .byte 0
.Lkeys_p:
    keyword T_PARSE64,parse64
    keyword T_PARSE64S,parse64s
    keyword T_PIPEPOOL,pipepool
    keyword T_POLL,poll
    keyword T_POOL,pool
    keyword T_PROC,proc
    keyword PROVE,prove
    keyword T_PUT,put
    keyword T_PUT32,put32
    keyword T_PUT32S,put32s
    keyword T_PUTNUM,putnum
    .byte 0
.Lkeys_q:
    .byte 0
.Lkeys_r:
    keyword T_RADIX64,radix64
    keyword RAW,raw
    keyword T_READ,read
    keyword T_REAP,reap
    keyword T_RENAME,rename
    keyword REQ,req
    keyword T_RESET32,reset32
    keyword T_RESIZE,resize
    keyword T_RETURN,return
    keyword T_RFINDBYTE,rfindbyte
    .byte 0
.Lkeys_s:
    keyword T_SEARCHDIR,searchdir
    keyword T_SADBYTES,sadbytes
    keyword T_SAY,say
    keyword T_SECRET,secret
    keyword T_SEEK,seek
    keyword T_SHL,shl
    keyword T_SHR,shr
    keyword T_SPAWN,spawn
    keyword T_SQRT,sqrt
    keyword T_STORE32,store32
    keyword T_STORE64,store64
    keyword T_SUM64,sum64
    keyword T_SUMJOBS,sumjobs
    keyword T_SYNC,sync
    .byte 0
.Lkeys_t:
    keyword T_TARGET,target
    keyword T_BITS,to_bits
    keyword TRUE,true
    keyword T_TRY,try
    .byte 0
.Lkeys_u:
    keyword T_U64,u64
    keyword T_UNLINK,unlink
    keyword T_USHR,ushr
    keyword T_UTF8,utf8
    .byte 0
.Lkeys_v:
    keyword T_VAR,var
    .byte 0
.Lkeys_w:
    keyword T_WAITFDS,waitfds
    keyword T_WARN,warn
    keyword WATCH,watch
    keyword T_WHILE,while
    keyword T_WORDS,words
    keyword T_WORDSPANS,wordspans
    keyword T_WORKERS,workers
    keyword T_WRAP_ADD,wrap_add
    keyword T_WRAP_MUL,wrap_mul
    keyword T_WRAP_SUB,wrap_sub
    keyword T_WRAP_SUM64,wrap_sum64
    keyword T_WRITE,write
    keyword T_WRITEBATCH,writebatch
    .byte 0
.Lkeys_x:
    keyword T_XXHSTRIPES,xxhstripes
    .byte 0
.Lkeys_y:
    .byte 0
.Lkeys_z:
    keyword T_ZSTDSEQ,zstdseq
    .byte 0
.purgem keyword
.bss
task_mode: .quad 0
allow_io: .quad 0
allow_net: .quad 0
t_net_op: .quad 0
t_has_secret: .quad 0
t_current: .quad 0
# Save and restore the two live site counters together at block exits.
t_live_sites:
t_live_searches: .long 0
t_live_dispatches: .long 0
t_repeat_search: .long 0
t_max_dispatches: .long 0
t_root: .quad 0
t_top: .quad 0
t_symbols: .skip 4096*T_SIZE
t_states: .skip 4096
t_state_count: .quad 0
t_loop_floor: .quad 0
.text
# Preserve the lexer cursor in r8. The layout parser also queries
# this table explicitly before admitting a name as a record type.
task_keyword:
    mov r10,[lexeme]
    add r10,2
    movzx eax,byte ptr [r10]
    sub eax,97
    cmp eax,25
    ja .Lidentifier
    cmp byte ptr [r10+1],0
    je .Lidentifier
    # The second byte is nonzero, so the third byte is readable even
    # for a two-letter name. All keyword spellings have at least two bytes.
    movzx edx,word ptr [r10+1]
    movzx r11d,word ptr [keywords+rax*2]
    add r11,offset keywords
.Lkeyword_next:
    cmp byte ptr [r11],0
    je .Lidentifier
    cmp dx,[r11+3]
    jne .Lkeyword_skip
    test dh,dh
    jz .Lkeyword_hit
    lea rdi,[r10+3]
    lea rsi,[r11+5]
    call streq
    je .Lkeyword_hit
.Lkeyword_skip:
    movzx eax,byte ptr [r11+1]
    lea r11,[r11+rax+2]
    jmp .Lkeyword_next
.Lkeyword_hit:
    movzx eax,byte ptr [r11]
    add eax,ID
    ret
.Lidentifier:
    mov eax,ID
    ret

task_policy:
    error "E70 task needs --io and excludes laws, raw code, SMT and strict releases"
task_syntax:
    error "E71 invalid task statement or expression"
task_return:
    error "E72 procedure can reach the end without returning"
task_readonly:
    error "E73 cannot assign to this binding"
str t_unset, "E73 not assigned on every path: "
str t_repeated, "E73 already assigned on a possible path: "
str t_loop_write, "E73 cannot initialize an outer let inside a loop: "
task_map:
    error "E74 map32 storage requires a map operation"
task_map_size:
    error "E75 map32 capacity must be a positive power of two"
task_overlap:
    error "E74 parse64s requires separate source and destination buffers"
task_buffer:
    error "E74 expected a declared byte buffer"
task_size:
    error "E75 invalid capacity or more than 512 MiB of storage"
task_main:
    error "E76 last procedure must be main()"
task_order:
    error "E77 unreachable statement after return or fail"
task_handler:
    error "E78 try needs a checked operation and an error block that returns or fails"
task_net:
    error "E79 task net requires --io --net and a linked network host"
task_import:
    error "E80 task helpers require unrestricted i64 or enum parameters and no pure main"

# Task symbols reuse the count and address fields from pure functions.
# rdi = name, rsi = kind for creation.
t_find:
    mov esi,offset t_root
    jmp name_find
t_add:
    mov rax,[t_top]
    cmp rax,offset t_symbols+4096*T_SIZE
    jb 1f
    mov esi,offset t_root
    jmp name_full
1:
    prepare_name t_root,rax,T_INDEX
    splice_name rax,T_INDEX,IDX_NEW
    mov [rax],r9
    mov [rax+T_KIND],rsi
    mov qword ptr [rax+F_COUNT],0
    mov qword ptr [rax+F_CODE],0
    mov qword ptr [rax+T_USED],0
    mov qword ptr [rax+T_SORT],0
    mov qword ptr [rax+T_PARAMS],0
    mov qword ptr [rax+T_STORAGE],-1
    mov qword ptr [rax+T_PERMISSION],0
    mov qword ptr [rax+T_LOANS],0
    mov rcx,[here]
    mov [rax+T_LINE],rcx
    add qword ptr [t_top],T_SIZE
    ret
t_get_name:
    call name
t_resolve_value:
    call t_resolve
    cmp qword ptr [rax+T_KIND],T_SECRET
    je task_secret
    ret
task_secret:
    error "E82 one opaque secret is allowed in task net and only bearer may consume it"
t_get_any:
    call name
t_resolve:
    mov rdi,rax
    call t_find
    test rax,rax
    jz missing
t_bound_name:
    cmp rax,[t_current]
    je missing
    # Procedure names only denote direct calls or worker callbacks.
    cmp qword ptr [rax+T_KIND],T_PROC
    je t_call_effects
    ret
t_lookup:
    call t_get_name
    mov qword ptr [rax+T_USED],1
    ret
t_unwind:
    mov rax,[t_top]
1:  cmp rax,rdi
    jbe 2f
    sub rax,T_SIZE
    cmp qword ptr [rax+T_KIND],LET
    jne 3f
    mov qword ptr [rax+T_STATE],0
    cmp qword ptr [rax+T_UPDATE],0
    je 3f
    call t_release_update
3:
    call symbol_task
    splice_name rax,T_INDEX,IDX_OLD
    cmp qword ptr [rax+T_USED],0
    jne 1b
    mov rcx,[rax+T_LINE]
    mov [here],rcx
    error "E16 unused binding"
2:  mov [t_top],rdi
    ret

# Bind earlier checked native functions without exporting a mathematical
# definition or an unchecked precondition into the effectful context.
t_helpers:
    save
    cmp qword ptr [entry],0
    jne task_import
    mov ebx,offset funcs
1:  cmp rbx,[current]
    jae 5f
    cmp qword ptr [rbx+F_KIND],FN
    jne 4f
    cmp qword ptr [wasm_target],0
    jne stream_policy
    cmp qword ptr [rbx+F_RAW],0
    jne task_policy
    cmp qword ptr [rbx+F_NARROW],0
    je .Lt_export
    # A checked caller has discharged the precondition. Do not expose
    # this callee to the task, whose arguments have no such proof.
    cmp qword ptr [rbx+F_CALLED],0
    je task_import
    jmp 4f
.Lt_export:
    mov rcx,[rbx+F_COUNT]
2:  test rcx,rcx
    jz 3f
    dec rcx
    cmp qword ptr [rbx+F_TYPES+rcx*8],ENUM_BASE
    jae 2b
    cmp qword ptr [rbx+F_TYPES+rcx*8],0
    jne task_import
    jmp 2b
3:  mov rdi,[rbx]
    mov esi,T_PROC
    call t_add
    mov rcx,[rbx+F_CALLED]
    mov [rax+T_USED],rcx
    mov rcx,[rbx+F_CODE]
    mov [rax+F_CODE],rcx
    lea rcx,[rbx+F_TYPES]
    mov [rax+T_PARAMS],rcx
    mov rcx,[rbx+F_RET]
    mov [rax+T_SORT],rcx
    mov rcx,[rbx+F_COUNT]
    mov [rax+F_COUNT],rcx
4:  mov rbx,[rbx+F_NEXT]
    jmp 1b
5:  done

task_parse:
    cmp qword ptr [allow_io],1
    jne task_policy
    cmp qword ptr [mode],2
    je task_policy
    mov rax,[strict_mode]
    or rax,[lawsfile]
    or rax,[allow_raw]
    or rax,[laws_only]
    jnz task_policy
    mov qword ptr [task_mode],1
    mov qword ptr [t_outstanding],0
    mov qword ptr [t_state_count],0
    mov qword ptr [t_loop_floor],offset t_states
    mov qword ptr [t_top],offset t_symbols
    mov qword ptr [ghost],0
    call t_helpers
    mov rax,[t_top]
    mov [symbols_imports],rax
    cmp qword ptr [current],offset funcs
    je 1f
    call map_here
1:
    call next
    mov qword ptr [t_status],2
    cmp qword ptr [tok],T_NET
    jne 4f
    cmp qword ptr [allow_net],1
    jne task_net
    call next
    jmp 3f
4:  cmp qword ptr [allow_net],0
    jne task_net
    cmp qword ptr [tok],40
    jne 3f
    call next
    cmp qword ptr [tok],NUM
    jne task_syntax
    mov rax,[lexeme]
    cmp word ptr [rax],49
    jne task_syntax
    dec qword ptr [t_status]
    call next
    want 41
3:  call task_init
    want 123
.Lt_decl:
    mov r12,[tok]
    cmp r12,T_PROC
    je .Lt_layout
    cmp r12,T_SECRET
    jne .Lt_storage
    cmp qword ptr [allow_net],1
    jne task_secret
    inc qword ptr [t_has_secret]
    cmp qword ptr [t_has_secret],1
    jne task_secret
    call next
    call name
    mov rdi,rax
    mov esi,T_SECRET
    call t_add
    want 59
    jmp .Lt_decl
.Lt_storage:
    cmp r12,T_MAP32
    jne 9f
    cmp qword ptr [wasm_target],0
    jne stream_policy
    jmp 1f
9:
    cmp r12,T_BUF
    jb task_syntax
    cmp r12,T_VAR
    ja task_syntax
1:  call next
    call name
    mov rdi,rax
    mov rsi,r12
    call t_add
    mov rbx,rax
    mov rcx,[t_storage_bits]
    mov [rbx+T_STORAGE],rcx
    add qword ptr [t_storage_bits],2
    cmp r12,T_MAP32
    je 8f
    cmp r12,T_BUF
    jne 7f
    cmp qword ptr [tok],58
    jne 8f
    call next
    call name
    mov rdi,rax
    call find_layout
    test rax,rax
    jz 6f
    mov r12d,T_RECORD
    mov [rbx+T_KIND],r12
    mov [rbx+T_SORT],rax
    jmp 8f
6:  error "E26 expected a declared layout after buf name and colon"
7:  call t_annotation
    mov [rbx+T_SORT],rax
8:  mov rcx,[t_bytes]
    add rcx,7
    and rcx,-8
    mov [rbx+F_CODE],rcx
    mov eax,8
    cmp r12,T_VAR
    jne 1f
    mov qword ptr [rbx+T_KIND],T_GLOBAL
    jmp 2f
1:  want 91
    cmp qword ptr [tok],NUM
    jne task_size
    mov qword ptr [ghost],1
    xor edi,edi
    call number
    mov qword ptr [ghost],0
    mov r13,[rax+LO]
    test r13,r13
    jz task_size
    cmp r13,536870912
    ja task_size
    mov [rbx+F_COUNT],r13
    want 93
    call t_extent
    cmp r12,T_MAP32
    jne 3f
    # Two header words, then one packed entry per slot.
    lea rcx,[rax-1]
    test rax,rcx
    jnz task_map_size
    lea rax,[rax*8+16]
    jmp 2f
3:  cmp r12,T_WORDS
    jne 2f
    shl rax,3
2:  add rax,[rbx+F_CODE]
    cmp rax,536870912
    ja task_size
    mov [t_bytes],rax
    want 59
    jmp .Lt_decl
.Lt_layout:
    call t_align_input
.Lt_functions:
    call t_procedure
    cmp qword ptr [t_main],0
    jne 1f
    cmp qword ptr [tok],T_PROC
    je .Lt_functions
    jmp task_main
1:  cmp qword ptr [tok],125
    jne task_main
    call next
    cmp qword ptr [tok],0
    jne task_syntax
    cmp qword ptr [batch_code],0
    je 1f
    cmp qword ptr [group_modes],1
    jne batch_policy
1:  mov rax,[pool_seen]
    cmp qword ptr [claim_code],0
    je 1f
    test eax,9
    jz claim_policy
1:  test eax,eax
    je 2f
    # Sum groups can run without packets. If the task uses either
    # packet operation it must still provide both producer and drain.
    cmp eax,8
    je 2f
    test eax,8
    jz 3f
    and eax,7
    or eax,1
3:  cmp eax,7
    jne pool_policy
2:  mov edi,offset t_symbols
    call t_unwind
    ret

# Large reads from page-backed files can otherwise split every source
# page between two destination pages. Align one large byte buffer for
# ordinary optimized x86 tasks. The runtime mapping starts on a page.
# No procedure has been emitted, so all references see the new offsets.
t_align_input:
    cmp qword ptr [t_bytes],65536
    jb .Linput_return
    cmp qword ptr [t_opt],0
    je .Linput_return
    mov rax,[arm_target]
    or rax,[wasm_target]
    or rax,[stream_mode]
    or rax,[allow_net]
    jnz .Linput_return
    # Look for read(single token, buffer, ...). This is only a layout
    # hint. Use the real scanner and reuse one token of scratch space.
    .irp field,cursor,tok,lexeme,line,here,last_line,heap
    push [\field]
    .endr
.Linput_scan:
    # Most source bytes need no token. Let the lexer consume comments
    # and strings, including any text resembling a read inside them.
    # The source arena has four bytes of padding for the word test.
    mov r8,[cursor]
.Linput_seek:
    movzx eax,byte ptr [r8]
    test eax,eax
    jz .Linput_restore
    cmp al,34
    je .Linput_lex
    cmp al,35
    je .Linput_lex
    cmp word ptr [r8],0x2f2f
    je .Linput_lex
    cmp al,10
    jne 1f
    inc qword ptr [line]
1:  cmp dword ptr [r8],0x64616572    # read
    jne .Linput_advance
    # Ignore a suffix of a longer name. The first proc token already
    # precedes the scan, so the preceding byte is always in the arena.
    mov al,[r8-1]
    cmp al,95
    je .Linput_advance
    lea ecx,[rax-48]
    cmp cl,9
    jbe .Linput_advance
    or al,32
    sub al,97
    cmp al,25
    ja .Linput_lex
.Linput_advance:
    inc r8
    jmp .Linput_seek
.Linput_lex:
    mov [cursor],r8
    call .Linput_token
.Linput_check:
    cmp qword ptr [tok],0
    je .Linput_restore
    cmp qword ptr [tok],T_READ
    jne .Linput_scan
    call .Linput_token
    cmp qword ptr [tok],40
    jne .Linput_check
    call .Linput_token
    call .Linput_token
    cmp qword ptr [tok],44
    jne .Linput_check
    call .Linput_token
    cmp qword ptr [tok],ID
    jne .Linput_check
    mov rdi,[lexeme]
    call t_find
    test rax,rax
    jz .Linput_scan
    cmp qword ptr [rax+T_KIND],T_BUF
    jne .Linput_scan
    cmp qword ptr [rax+F_COUNT],65536
    jb .Linput_scan
    # Shift the entire suffix by at most 4088 bytes. Keep room for
    # the optional private dispatch byte even at the storage limit.
    mov edx,[rax+F_CODE]
    neg edx
    and edx,4095
    jz .Linput_restore
    mov rcx,[t_bytes]
    add rcx,rdx
    cmp rcx,536870912
    jae .Linput_restore
    mov [t_bytes],rcx
.Linput_move:
    add [rax+F_CODE],rdx
    add rax,T_SIZE
    cmp rax,[t_top]
    jb .Linput_move
.Linput_restore:
    .irp field,heap,last_line,here,line,lexeme,tok,cursor
    pop [\field]
    .endr
.Linput_return:
    ret
.Linput_token:
    mov rax,[rsp+8]
    mov [heap],rax
    jmp next

t_procedure:
    save
    call map_here
    call next
    call name
    mov rdi,rax
    mov esi,T_PROC
    call t_add
    mov rbx,rax
    mov [t_current],rax
    mov rax,[code_end]
    mov [rbx+F_CODE],rax
    mov qword ptr [framesize],0
    mov r12,[t_top]
    call t_signature
    want 40
    cmp qword ptr [tok],41
    je 2f
1:  inc qword ptr [rbx+F_COUNT]
    cmp qword ptr [rbx+F_COUNT],32
    ja large
    call name
    mov rdi,rax
    mov esi,LET
    call t_add
    mov r14,rax
    call t_annotation
    mov [r14+T_SORT],rax
    mov rcx,[rbx+F_COUNT]
    mov rdx,[rbx+T_PARAMS]
    mov [rdx+rcx*8-8],rax
    cmp qword ptr [tok],44
    jne 2f
    call next
    jmp 1b
2:  want 41
    call t_annotation
    mov [rbx+T_SORT],rax
    mov rdi,[rbx]
    mov esi,offset main_name
    call streq
    jne 3f
    mov rax,[rbx+F_COUNT]
    or rax,[rbx+T_SORT]
    jne task_main
    mov rax,[rbx+F_CODE]
    mov [t_main],rax
    mov qword ptr [rbx+T_USED],1
3:  mov rcx,[rbx+F_COUNT]
    mov rdx,r12
4:  test rcx,rcx
    jz 5f
    lea rax,[rcx*8+8]
    mov [rdx+F_CODE],rax
    add rdx,T_SIZE
    dec rcx
    jmp 4b
5:  call t_prologue
    mov r13,rax
    cmp qword ptr [t_main],0
    je 6f
    cmp qword ptr [t_status],1
    jne 6f
    call t_interrupt
6:
    call t_classify
    call t_bank_enter
    call t_block
    mov qword ptr [t_mirrors],0
    test eax,eax
    jz task_return
    mov rdi,r13
    call t_frame
    mov rdi,r12
    call t_unwind
    done

# Return 1 if no path can reach the next statement, 0 otherwise.
t_block:
    save
    mov rbp,[t_live_sites]
    mov r14,[t_state_count]
    call t_clear_bounds
    inc qword ptr [nesting]
    cmp qword ptr [nesting],128
    ja large
    mov r12,[t_top]
    want 123
    xor r13d,r13d
1:  cmp qword ptr [tok],125
    je 2f
    test r13,r13
    jnz task_order
    call t_statement
    mov r13,rax
    jmp 1b
2:  call next
    call t_clear_bounds
    mov rdi,r12
    call t_unwind
    dec qword ptr [nesting]
    mov [t_state_count],r14
    # An arm that always exits cannot reach an enclosing back edge.
    # Its calls still count towards the procedure summary.
    test r13,r13
    jz 3f
    mov [t_live_sites],rbp
3:  mov rax,r13
    done

# One byte per live deferred let. Bit 0 represents a path without a
# write and bit 1 a path with a write. Keep only the live prefix on the
# compiler stack, bounded by the task symbol count and block depth.
.macro t_snapshot
    mov rbx,rsp
    mov rcx,[t_state_count]
    jrcxz .Lempty\@
    sub rsp,rcx
    and rsp,-8
    mov rdi,rsp
    mov esi,offset t_states
    rep movsb
.Lempty\@:
.endm

# Begin the else with the entry state, keeping the then result for the join.
t_swap_states:
    mov rcx,[t_state_count]
    jrcxz 2f
    lea rdi,[rsp+8]
1:  mov dl,[t_states+rcx-1]
    mov sil,[rdi+rcx-1]
    mov [t_states+rcx-1],sil
    mov [rdi+rcx-1],dl
    dec rcx
    jnz 1b
2:  ret

# The saved path continues. Union it with the current path only if the
# latter continues too. The block's exit flag in eax survives the join.
t_join_states:
    mov rcx,[t_state_count]
    lea rsi,[rsp+8]
    test eax,eax
    jnz 3f
    jrcxz 2f
1:  mov dl,[rsi+rcx-1]
    or [t_states+rcx-1],dl
    dec rcx
    jnz 1b
2:  ret
3:  mov edi,offset t_states
    rep movsb
    ret

t_loop_block:
    push [t_loop_floor]
    mov rax,[t_state_count]
    add rax,offset t_states
    mov [t_loop_floor],rax
    call t_block
    pop [t_loop_floor]
    cmp rbp,[t_live_sites]
    je 1f
    mov dword ptr [t_max_dispatches],T_SHORT_LIMIT+1
    cmp ebp,[t_live_searches]
    je 1f
    mov dword ptr [t_repeat_search],1
1:  ret

# Task globals have a fixed offset in the mapping held in R15.
# The 512 MiB storage check bounds every displacement. Only the
# first 128 bytes can use the sign-extended byte form.
.macro t_scalar_access kind,op
    cmp qword ptr [t_opt],0
    je .Lscalar_indirect\@
    mov rax,[arm_target]
    or rax,[wasm_target]
    jnz .Lscalar_indirect\@
    mov rax,[rbx+F_CODE]
    cmp rax,127
    ja .Lscalar_full\@
    shl eax,24
    or eax,0x470049+(\op<<8)       # RAX and [R15+disp8]
    call imm32
    jmp .Lscalar_done\@
.Lscalar_full\@:
    emit 0x49,\op,0x87             # RAX and [R15+disp32]
    call imm32
    jmp .Lscalar_done\@
.Lscalar_indirect\@:
    call t_address
    dual \kind,0x48,\op,0x02
.Lscalar_done\@:
.endm

# The adapter table adds the startup ignorepipe slot after byte.
.equ TB_UNSIGNED_NUMBER,22
.equ TA_UNSIGNED_NUMBER,TB_UNSIGNED_NUMBER+1

# Match the immediate argument lowering for explicit calls.
t_immediate_arg:
.ifndef HEAD_TEST
    call t_int_shape               # fd, LF and offset zero all fit i32
.else
    xor r8d,r8d
.endif
    push [code_end]
    call literal
    pop rdi
    jmp t_opt_argument

t_statement:
    save
    call map_here
.ifdef TASK_VECTOR
    cmp qword ptr [vec_entry],0
    je 1f
    call t_vec_statement
1:
.endif
    mov r12,[tok]
    cmp r12,IF
    je .Lt_if
    cmp r12,T_WHILE
    je .Lt_loop
    cmp r12,T_RETURN
    je .Lt_return
    cmp r12,LET
    je .Lt_local
    cmp r12,T_VAR
    je .Lt_local
    cmp r12,ID
    je .Lt_assign
    cmp r12,T_SAY
    je .Lt_say
    cmp r12,T_FAIL
    je .Lt_say
    cmp r12,T_WARN
    je .Lt_say
    cmp r12,T_TRY
    je .Lt_try
    cmp r12,T_STORE32
    je .Lt_word_store
    cmp r12,T_STORE64
    jne 8f
.Lt_word_store:
    call t_buffer_word
    jmp .Lt_semi
8:  cmp r12,T_PUT32
    je .Lt_builtin
    cmp r12,T_RADIX64
    je .Lt_builtin
    cmp r12,T_PUT32S
    je .Lt_builtin
    cmp r12,T_RESET32
    je .Lt_builtin
    cmp r12,T_COPYROWS
    jne .Lt_other_copy
    call t_copy_rows
    jmp .Lt_semi
.Lt_other_copy:
    cmp r12,T_WRITEBATCH
    je .Lt_builtin
    cmp r12,T_COPYBYTES
    je .Lt_builtin
    cmp r12,T_WRITE
    jb task_syntax
    cmp r12,T_BYTE
    ja task_syntax
.Lt_builtin:
    call t_builtin
    jmp .Lt_semi
.Lt_return:
    call next
    call t_expr
    mov rbx,[t_current]
    call t_expect_sort
    cmp qword ptr [t_outstanding],0
    je 1f
    call t_check_abandon
1:
    want 59
    call t_bank_leave
    web task_return
    dual LEAVE,0xc9,0xc3
    mov eax,1
    done
.Lt_local:
    call next
    call name
    mov r13,rax
    cmp r12,LET
    jne .Lt_init
    cmp qword ptr [tok],59
    je .Lt_defer
    cmp qword ptr [tok],58
    jne .Lt_init
.Lt_defer:
    call t_annotation
    mov r14,rax
    call slot
.ifndef MIRROR_FRAME
    call t_place
.endif
    mov r15,rax
    mov rdi,r13
    mov esi,LET
    call t_add
    mov [rax+F_CODE],r15
    mov [rax+T_SORT],r14
    mov rcx,[t_state_count]
    inc qword ptr [t_state_count]
    add rcx,offset t_states
    mov [rax+T_STATE],rcx
    mov byte ptr [rcx],1
    jmp .Lt_semi
.Lt_init:
    xor ebp,ebp
    cmp qword ptr [tok],ID
    jne 1f
    call t_reserve_update
    mov rbp,rax
1:
    want 61
    push [code_end]
    call t_expr
    mov r14,rax
    call slot
.ifndef MIRROR_FRAME
    call t_place
.endif
    mov r15,rax
    pop rdi
    mov rsi,r14
    web task_binding
    call t_bind_write
    mov rdi,r13
    mov rsi,r12
    call t_add
    mov [rax+F_CODE],r15
    mov [rax+T_SORT],r14
    test rbp,rbp
    jz .Lt_semi
    call t_bind_update
    jmp .Lt_semi
.Lt_assign:
    # Contextual introducer. Existing names like borrow() remain valid.
    call name
    cmp qword ptr [tok],ID
    je 1f
    cmp qword ptr [tok],T_VAR
    jne 2f
1:  mov rdi,rax
    mov esi,offset borrow_name
    call streq
    jne task_syntax
    call t_borrow
    done
2:  call t_resolve_value
    mov rbx,rax
    mov r13,[rbx+T_KIND]
    cmp r13,T_PROC
    je .Lt_invoke
    cmp qword ptr [rbx+T_STORAGE],-1
    je 2f
    call t_access_write
2:
    cmp r13,T_MAP32
    je task_map
    cmp r13,T_RECORD
    jne 3f
    call t_record_write
    jmp .Lt_semi
3:  cmp r13,T_BUF
    je .Lt_put
    cmp r13,T_WORDS
    je .Lt_put
    cmp r13,LET
    jne .Lt_write
    mov rcx,[rbx+T_STATE]
    test rcx,rcx
    jz task_readonly
    mov r8d,offset t_loop_write
    cmp rcx,[t_loop_floor]
    jb .Lloan_name
    mov r8d,offset t_repeated
    cmp byte ptr [rcx],1
    jne .Lloan_name
.Lt_write:
    mov r15,[code_end]
    mov rcx,[cursor]
    cmp byte ptr [rcx],'='
    jne .Lt_simple_write
    call t_compound
    jmp 5f
.Lt_simple_write:
    want 61
    cmp qword ptr [rbx+T_UPDATE],0
    je 4f
    call t_writeback
    jmp 5f
4:
    call t_expr
5:
    cmp rax,[rbx+T_SORT]
    jne type_error
    cmp r13,LET
    jne 6f
    mov rcx,[rbx+T_STATE]
    mov byte ptr [rcx],2
6:
    cmp r13,T_GLOBAL
    jne 1f
    web task_set
    t_scalar_access STORE,0x89
    jmp .Lt_semi
1:  mov rax,[rbx+F_CODE]
    mov [update_begin],r15
    mov [update_shape],r8
    mov [update_slot],rax
.ifdef TASK_VECTOR
    cmp qword ptr [vec_entry],0
    je 2f
    call t_vec_assign
    mov rax,[rbx+F_CODE]
2:
.endif
    mov rdi,r15
    mov rsi,[rbx+T_SORT]
    call t_assign_write
    mov rax,[code_end]
    mov [update_end],rax
    jmp .Lt_semi
.Lt_invoke:
    cmp qword ptr [rbx+T_SORT],0
    jne need_int
    mov qword ptr [rbx+T_USED],1
    call t_user
    web task_require_zero
    dual TZERO,0x48,0x85,0xc0,0x0f,0x85
    call t_reject
    jmp .Lt_semi
.Lt_put:
    want 91
    mov r14,[code_end]
    call t_int
    call t_checked_store
    test r14,r14
    jnz 1f
    call push_result
1:  want 93
    want 61
    mov r15,[code_end]
    call t_expr
    call t_expect_sort
    # A positive tagged displacement never names a mirror register.
    cmp r14,10
    jg 1f
    test r14,r14
    jz 1f
    cmp qword ptr [t_opt],0
    je 2f
.ifdef TASK_VECTOR
    cmp qword ptr [vec_entry],0
    je 3f
    call t_vec_store
3:
.endif
    call t_opt_constant_store
    jc .Lt_semi
2:  call t_index_store
    jmp .Lt_semi
1:
.ifdef TASK_SHIFT
    call t_order_store
.else
    call t_put
.endif
    jmp .Lt_semi
.Lt_say:
    cmp qword ptr [stream_mode],0
    jne stream_policy
    call next
    want 40
    xor eax,eax
    cmp r12,T_SAY
    setne al
    inc eax
    cmp qword ptr [tok],STRING
    jne .Lt_integer_line
    call literal
    call push_result
    mov edi,1
    call t_string
    mov r13,rax
    xor eax,eax
    call literal
    call push_result
    mov rax,r13
    call literal
    call push_result
    mov edi,4
    mov esi,5
    call t_io_call
    jmp .Lt_line_end
.Lt_integer_line:
    mov r14,rax
    call t_immediate_arg
    call t_expr
    mov r13d,T_NUMBER-T_ARGC
    test rax,rax
    jz 1f
    cmp rax,UWORD
    jne need_int
    mov r13d,TA_UNSIGNED_NUMBER
1:  call push_result
    mov edi,r13d
    mov esi,2
    call t_io_call
    mov rax,r14
    call t_immediate_arg
    mov eax,10
    call t_immediate_arg
    mov edi,T_BYTE-T_ARGC
    mov esi,2
    call t_io_call
.Lt_line_end:
    want 41
    cmp r12,T_FAIL
    jne .Lt_semi
    dual TEXIT,0xbf,2,0,0,0,0xb8,231,0,0,0,0x0f,5,0x0f,0x0b
    want 59
    mov eax,1
    done
.Lt_semi:
    want 59
.Lt_done:
    xor eax,eax
    done
.Lt_try:
    call next
    xor r13d,r13d
    cmp qword ptr [tok],LET
    jne 1f
    call next
    call name
    mov r13,rax
    want 61
1:  mov r12,[tok]
    cmp r12,T_BEARER
    jne .Lt_regular_attempt
    test r13,r13
    jnz task_secret
    call t_bearer
    jmp 5f
.Lt_regular_attempt:
    cmp r12,T_RADIX64
    je 2f
    cmp r12,T_PUT32S
    je 2f
    cmp r12,T_PUT32
    je 2f
    cmp r12,T_RESET32
    je 2f
    cmp r12,T_GET32S
    je 4f
    cmp r12,T_GET32
    je 4f
    cmp r12,T_SUM64
    je 4f
    cmp r12,T_PARSE64S
    je 4f
    cmp r12,T_PARSE64
    je 4f
    cmp r12,T_NET
    je 3f
    cmp r12,T_WRITE
    jne .Lt_not_write
    # Stream hosts have a different write contract.
    cmp qword ptr [stream_mode],0
    jne task_handler
    jmp 2f
.Lt_not_write:
    cmp r12,T_WRITEBATCH
    je 2f
    cmp r12,T_CLOSE
    je 2f
    cmp r12,T_META
    je 2f
    cmp r12,T_DIRMETA
    je 2f
    cmp r12,T_CHILDMETA
    je 2f
    cmp r12,T_DISKMETA
    je 2f
    cmp r12,T_CHILDDISK
    je 2f
    cmp r12,T_ARG
    je 4f
    cmp r12,T_OPEN
    je 4f
    cmp r12,T_READ
    je 4f
    cmp r12,T_CHILDDIR
    je 4f
    cmp r12,T_SEARCHDIR
    je 4f
    cmp r12,T_KILL
    je 2f
    cmp r12,T_SPAWN
    jb 9f
    cmp r12,T_GETENV
    jbe 4f
    # create and seek bind a result. The other file operations do not.
9:  cmp r12,T_CREATE
    jb 9f
    cmp r12,T_SEEK
    jbe 4f
    cmp r12,T_MKDIR
    jbe 2f
    cmp r12,T_JSONWRITE
    jbe 4f
9:  cmp r12,T_DIR
    jb task_handler
    cmp r12,T_TARGET
    ja task_handler
4:  test r13,r13
    jz task_handler
    jmp 3f
2:  test r13,r13
    jnz task_handler
3:  call t_try_builtin
    cmp r12,T_NET
    jne 5f
    # Receive and TLS inspection return lengths. Other operations return status.
    cmp qword ptr [t_net_op],3
    sete al
    cmp qword ptr [t_net_op],10
    sete dl
    or al,dl
    test r13,r13
    setnz dl
    cmp al,dl
    jne task_handler
5:
    call slot
    mov r14,rax
    call store_slot
    web task_catch
    # A valid signed result may be negative. Its status register
    # survives the slot store, which only needs x2 on AArch64.
    cmp r12,T_PARSE64
    je 8f
    cmp r12,T_SUM64
    jne 6f
8:  dual TSUM_DONE,0x85,0xd2,0x0f,0x84
    jmp 7f
6:  dual TNEGATIVE,0x48,0x85,0xc0,0x0f,0x89
7:  call t_hole
    mov r15,rax
    want ELSE
    push [t_errno]
    mov [t_errno],r14
    t_snapshot
    call t_block
    call t_join_states
    mov rsp,rbx
    pop [t_errno]
    web end
    test eax,eax
    jz task_handler
    mov rdi,r15
    call patch
    test r13,r13
    jz .Lt_done
    mov rdi,r13
    mov esi,LET
    call t_add
    mov [rax+F_CODE],r14
    jmp .Lt_done
.Lt_loop:
    # Include a call in the guard as well as in the loop body.
    mov rbp,[t_live_sites]
    web task_loop
    mov r13,[code_end]
    call t_condition
    web task_guard
    mov r14,rax
.ifndef HEAD_TEST
    call t_repeat_guard
    test rax,rax
    jz 1f
    mov r14,rax
.ifdef TASK_VECTOR
    call t_vec_begin
.endif
    call t_loop_block
    call t_repeat_end
    jmp .Lt_done
1:
.endif
.ifdef TASK_SHIFT
    mov qword ptr [order_ready],0
.endif
    call t_loop_block
.ifdef TASK_SHIFT
    call t_order_loop
    test eax,eax
    jnz .Lt_done
.endif
    web task_repeat
    mov rax,r13
    call t_jump
    mov rdi,r14
    call patch
    jmp .Lt_done
.Lt_if:
    # Keep only entry facts. A condition cannot change caller locals.
    .irp n,5,4,3,2,1,0
        push qword ptr [t_bounds+8*\n]
    .endr
    call t_condition
    web task_if
    mov r14,rax
    mov rbp,rdx
    mov r15,r8
    t_snapshot
    call t_block
    cmp qword ptr [tok],ELSE
    je 2f
    call t_join_states
    mov rsp,rbx
    cmp qword ptr [t_mirrors],0
    je .Lt_patch_if
    call t_fold_update
    add rsp,48
    jmp .Lt_done
.Lt_patch_if:
    add rsp,48
    jmp 1f
2:  mov r13,rax
    call t_swap_states
    web else
    # Only a then arm that falls through needs to jump past the else.
    test r13d,r13d
    jnz 3f
    dual JMP,0xe9
    call t_hole
    mov r15,rax
3:  mov rdi,r14
    call patch
    call next
    call t_block
    test r13d,r13d
    jnz 4f
    call t_join_states
4:  lea rsp,[rbx+48]
    mov r14,r15
    test r13d,r13d
    jz 1f
    web end
    test eax,eax
    jz .Lt_done
    web unreachable
    done
1:  mov rdi,r14
    web end
    call patch
    jmp .Lt_done
t_condition:
    mov rax,[code_end]
    mov [choice_start],rax
    # An if guard runs once on this entry. A loop guard also runs on
    # back edges, where none of the entry bounds can be assumed.
    cmp qword ptr [tok],IF
    jne 3f
    cmp qword ptr [t_opt],0
    je 3f
    cmp qword ptr [arm_target],0
    jne 3f
    mov qword ptr [t_shift_counts],0
    jmp 4f
3:  call t_clear_bounds
4:
    call next
    call t_expr
    cmp eax,1
    jne type_error
    cmp qword ptr [wasm_target],0
    jne t_hole
    push rdx
    push r8
    test rdx,rdx
    jz 1f
    # The comparison flags are still live. Replace SETcc and MOVZX with
    # the inverse near branch. Short-circuit joins use the value path.
    movzx eax,byte ptr [rdx+21]
    xor al,0x11
    sub qword ptr [code_end],6
    emit 0x0f
    mov rdi,[code_end]
    mov [rdi],al
    inc qword ptr [code_end]
    jmp 2f
1:
    dual IF_FALSE,0x48,0x85,0xc0,0x0f,0x84
2:  pop r8
    pop rdx
    jmp t_hole

.include "src/task_borrow.s"
.include "src/task_expr.s"
