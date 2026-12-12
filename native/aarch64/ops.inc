# The assembler writes offsets in this order. The compiler assigns indices
# from the very same list. Keep EQ through REM in the order of operators.
.irp op,EQ,NE,LT,GT,LE,GE,ADD,SUB,MUL,QUOT,REM
    op_id \op
.endr
.irp op,PUSH,POP,SWAP,TEST,JNZ,JZ,IF_FALSE,JMP,NEG,NOT,EXTREMA,MIN,MAX
    op_id \op
.endr
.irp op,ENTER,FRAME,LEAVE,LOCAL,ARG,LOAD,STORE,GUARD,INDEX,VOTE,WATCH
    op_id \op
.endr
.irp op,LOOP,INC,START,TIO,TEQUAL,TERROR,TDIE,TSTART
    op_id \op
.endr
.irp op,TBASE,TPTR,TPOP4,TPOP3,TPOP2,TPOP1,TADD,TSUB,TMUL,TNEG,TREAD,TWRITE,TU8,TGET,TPUT,TSET,TOK,TZERO,TEXIT,TFS,TPOP5,TNEGATIVE,TAND,TDIVNZ,TDIVOK,TINT,TCOPY,TNET,PAIR,FINISH,JOIN,END
    op_id \op
.endr
