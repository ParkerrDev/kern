# Complete ELF64 cubin and literal SM89 instructions. No host object code.
# Assemble with as, extract .rodata with objcopy. All offsets are local.
.section .rodata
base:
    .ascii "\177ELF"
    .byte 2,1,1,0x41,8
    .zero 7
    .short 2,190
    .long 1
    .quad 0,programs-base,sections-base
    .long 0x06005904
    .short 64,56,3,64,10,1
names:
    .byte 0
sn: .asciz ".shstrtab"
st: .asciz ".strtab"
sy: .asciz ".symtab"
tk: .asciz ".note.nv.tkinfo"
cu: .asciz ".note.nv.cuinfo"
gi: .asciz ".nv.info"
fi: .asciz ".nv.info.vector_add"
cb: .asciz ".nv.constant0.vector_add"
tx: .asciz ".text.vector_add"
names_end:
strings:
    .byte 0
code_symbol: .asciz ".text.vector_add"
bank_symbol: .asciz ".nv.constant0.vector_add"
entry_symbol: .asciz "vector_add"
strings_end:
.balign 8
symbols:
    .zero 24
    .long code_symbol-strings
    .byte 3,0
    .short 8
    .quad 0,0
    .long bank_symbol-strings
    .byte 3,0
    .short 7
    .quad 0,0
    .long entry_symbol-strings
    .byte 0x12,0x10
    .short 8
    .quad 0,code_end-code
symbols_end:
tool:
    .long 12,tool_end-tool_desc,2000
    .asciz "NVIDIA Corp"
tool_desc:
    .long 2,0,1,tool_version-tool_names,tool_branch-tool_names,tool_opts-tool_names
tool_names:
    .byte 0
    .asciz "Kern"
tool_version: .asciz "0.1.0"
tool_branch: .asciz "native"
tool_opts: .asciz "sm_89"
.balign 4
tool_end:
info:
    .long 12,8,1000
    .asciz "NVIDIA Corp"
    .short 2,89
    .long 135
info_end:
global_info:
    .long 0x00082f04,3,12            # registers
    .long 0x00081104,3,0             # no frame
    .long 0x00081204,3,0             # no stack
global_info_end:
.macro param index,loc,size
    .long 0x000c1704,0
    .short \index,\loc
    .long 0x1f000+(\size/4)*0x100000
.endm
function_info:
    .long 0x00043704,135             # CUDA API version
    .long 0x00080a04,2,0x1c0160      # constant bank, base offset and size
    .long 0x001c1903
    param 3,24,4
    param 2,16,8
    param 1,8,8
    param 0,0,8
    .long 0x00ff1b03
    .long 0x00081c04,tail_exit-code,store_exit-code
    .long 0x000c1004,256,1,1         # required block shape
function_info_end:
bank:
    .zero 0x17c
bank_end:
.balign 128
# r8 = block.x * blockDim.x + thread.x
# r9 = word stride. Address pairs r2:r3, r4:r5, r6:r7 stay disjoint
# from both load destinations r10 and r11 and from the result r0.
code:
    .quad 0x00000a0000017a02,0x000fca0000000f00 # MOV R1, c[0][0x28]
    .quad 0x0000000000007919,0x000e280000002100 # S2R R0, SR_TID.X
    .quad 0x0000000000027919,0x000e280000002500 # S2R R2, SR_CTAID.X
    .quad 0x0000000002087a24,0x001fca00078e0200 # IMAD R8, R2, c[0][0], R0
    .quad 0x00005e0008007a0c,0x000fda0003f06070 # ISETP.GE.U32.AND P0, PT, R8, n, PT
tail_exit:
    .quad 0x000000000000094d,0x000fea0003800000 # @P0 EXIT
    .quad 0x0000460000047ab9,0x000fca0000000a00 # ULDC.64 UR4, c[0][0x118]
    .quad 0x0000000400097802,0x000fca0000000f00 # MOV R9, 4
    .quad 0x0000580008027625,0x000fca00078e0009 # IMAD.WIDE.U32 R2, R8, R9, a
    .quad 0x00005a0008047625,0x000fca00078e0009 # IMAD.WIDE.U32 R4, R8, R9, b
    .quad 0x00005c0008067625,0x000fca00078e0009 # IMAD.WIDE.U32 R6, R8, R9, out
    .quad 0x00000004020a7981,0x000e68000c1e1900 # LDG.E R10, [R2.64] (barrier 1)
    .quad 0x00000004040b7981,0x000ea8000c1e1900 # LDG.E R11, [R4.64] (barrier 2)
    .quad 0x0000000b0a007210,0x006fca0007ffe0ff # IADD3 R0, R10, R11, RZ (wait 1,2)
    .quad 0x0000000006007986,0x000fe2000c101904 # STG.E [R6.64], R0
store_exit:
    .quad 0x000000000000794d,0x000fea0003800000 # EXIT
    .quad 0xfffffff000007947,0x000fc0000383ffff # BRA self (unreachable)
    .rept 15
    .quad 0x0000000000007918,0x000fc00000000000 # NOP
    .endr
code_end:
.macro section_row name,kind,flags,addr,link,index,alignment,entsize
    .long \name-names,\kind
    .quad \flags,0,\addr-base,\addr\()_end-\addr
    .long \link,\index
    .quad \alignment,\entsize
.endm
sections:
    .zero 64
    section_row sn,3,0,names,0,0,1,0
    section_row st,3,0,strings,0,0,1,0
    section_row sy,2,0,symbols,2,3,8,24
    section_row cu,7,0x1000000,info,9,0,4,0
    section_row gi,0x70000000,0,global_info,3,0,4,0
    section_row fi,0x70000000,64,function_info,3,8,4,0
    section_row cb,1,66,bank,0,8,4,0
    section_row tx,1,6,code,3,0xc000003,128,0
    section_row tk,7,0x2000000,tool,0,0,4,0
programs:
    .long 6,5
    .quad programs-base,0,0,168,168,8
    .long 1,5
    .quad bank-base,0,0,code_end-bank,code_end-bank,8
    .long 1,5
    .quad programs-base,0,0,168,168,8
