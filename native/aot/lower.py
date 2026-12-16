"""Lower a validated Metal Lang stream task to ordered, checked Clang input.

Only scalar tasks with statically sized arrays and byte stream I/O are
accepted. The regular Metal Lang compiler checks types, scope and the stream
contract first. Unhandled syntax fails the build instead of copying source
tokens into the intermediate program.
"""
import re

TOKENS = re.compile(r'//[^\n]*|\s+|[a-zA-Z_]\w*|\d+(?:\.\d+f(?:32|64)|u)?|'
                    r'==|!=|<=|>=|&&|\|\||[][(){}:;,=+*/%<>!-]', re.ASCII)
PREC = {op: level for level, ops in enumerate(
    ('||', '&&', '== != < > <= >=', '+ -', '* / %'), 1) for op in ops.split()}
FLOAT = {'f32','f64'}


def tokens(text):
    offset = 0
    for match in TOKENS.finditer(text):
        if match.start() != offset:
            raise ValueError(f'unsupported syntax at byte {offset}')
        offset = match.end()
        value = match.group()
        if value.strip() == '// @vectorize':
            yield '@vectorize'
        elif not value.isspace() and not value.startswith('//'):
            yield value
    if offset != len(text):
        raise ValueError('unexpected trailing input')
    yield '<end>'


class Lower:
    def __init__(self, source, lanes=4):
        self.lanes = lanes
        self.stream = tokens(source)
        self.token = next(self.stream)
        self.globals = {}
        self.arrays = {}
        self.procs = {}
        self.lines = []
        self.serial = 0

    def take(self, expected=None):
        value = self.token
        if value == '<end>' or expected and expected != value:
            raise ValueError(f'expected {expected}, got {value}')
        self.token = next(self.stream)
        return value

    def accept(self, token):
        if self.token != token:
            return False
        self.take()
        return True

    def name(self):
        value = self.take()
        if not re.fullmatch(r'[a-zA-Z_]\w*', value, re.ASCII):
            raise ValueError(f'expected identifier, got {value}')
        return value

    def annotation(self):
        ty = self.take() if self.accept(':') else 'i64'
        if ty not in ('i64','u64','f32','f64'):
            raise ValueError(f'unsupported type {ty}')
        return ty

    def emit(self, line):
        self.lines.append(line)

    def temp(self, ty, expr=None):
        self.serial += 1
        name = f't{self.serial}'
        init = '' if expr is None else ' = ' + expr
        self.emit(f'{ty} {name}{init};')
        return ty, name

    def check(self, cond):
        self.emit(f'require({cond});')

    def program(self):
        self.take('task')
        self.take('{')
        buffers = ['typedef struct {']
        self.emit('typedef struct { Header io;')
        while self.token in ('var','words','buf'):
            kind, name = self.take(), self.name()
            ty = 'byte' if kind == 'buf' else self.annotation()
            suffix = ''
            if kind != 'var':
                self.take('[')
                n = int(self.take())
                self.take(']')
                if not 0 < n <= 536870912:
                    raise ValueError('invalid array length')
                self.arrays[name] = ty, n
                suffix = f'[{n}]'
            else:
                self.globals[name] = ty
            self.take(';')
            field = f'{ty} g_{name}{suffix};'
            if ty == 'byte':
                buffers.append(field)
            else:
                self.emit(field)
        self.emit('} State;')
        if len(buffers) == 1:
            buffers.append('byte unused;')
        self.lines.extend(buffers + ['} Buffers;'])
        # The two partitions cannot overlap. Separate restricted pointers let
        # LLVM hoist scalar loads across checked writes to arbitrary byte offsets.
        self.emit('typedef struct { State state; Buffers buffers; } Arena;')
        self.emit('_Static_assert(sizeof(Arena)<=536870912, "arena limit");')
        self.emit('const unsigned slop_storage = sizeof(Arena);')
        self.emit('const unsigned metallang_storage = sizeof(Arena);')
        while self.accept('proc'):
            self.procedure()
        self.take('}')
        if self.token != '<end>':
            raise ValueError('expected one task')
        self.emit('int slop_run(void *arena, void *fault) {')
        self.emit('Arena *a=arena; a->state.io.fault=fault;')
        self.emit('i64 status=p_main(&a->state,&a->buffers); return (u64)status<=255 ? (int)status : 2; }')
        return '\n'.join(self.lines) + '\n'

    def procedure(self):
        name = self.name()
        self.locals = {}
        self.take('(')
        args = ['State *restrict s','Buffers *restrict b']
        if self.token != ')':
            while True:
                param = self.name()
                ty = self.annotation()
                self.locals[param] = ty
                args.append(f'{ty} l_{param}')
                if not self.accept(','):
                    break
        self.take(')')
        result = self.annotation()
        self.emit(f'static inline {result} p_{name}({", ".join(args)})')
        self.block()
        self.procs[name] = result

    def block(self):
        self.take('{')
        self.emit('{')
        outer = self.locals.copy()
        while not self.accept('}'):
            self.statement()
        self.locals = outer
        self.emit('}')

    def variable(self, name):
        if name in self.locals:
            return self.locals[name], 'l_' + name
        return self.globals[name], 's->g_' + name

    def statement(self):
        if self.accept('@vectorize'):
            # Scheduling hint only. Clang must still prove the loop independent.
            self.take('while')
            left = self.variable(self.name())[1]
            self.take('<')
            right = self.variable(self.name())[1]
            self.emit(f'#pragma clang loop vectorize_width({self.lanes}) interleave_count(1)')
            self.emit(f'while ({left} < {right})')
            self.block()
            return
        if self.accept('while'):
            self.emit('for (;;) {')
            cond = self.expr()[1]
            self.emit(f'if (!{cond}) break;')
            self.block()
            self.emit('}')
            return
        if self.accept('if'):
            cond = self.expr()[1]
            self.emit(f'if ({cond})')
            self.block()
            if self.accept('else'):
                self.emit('else')
                self.block()
            return
        if self.accept('return'):
            self.emit(f'return {self.expr()[1]};')
        elif self.accept('let') or self.accept('var'):
            name = self.name()
            self.take('=')
            ty, value = self.expr()
            self.locals[name] = ty
            self.emit(f'{ty} l_{name}={value};')
        else:
            name = self.name()
            if self.accept('('):
                _, result = self.call(name)
                if result:
                    self.check(f'{result} == 0')
            elif self.accept('['):
                ty, length = self.arrays[name]
                index = self.expr()[1]
                self.take(']')
                self.take('=')
                value = self.expr()[1]
                self.check(f'(u64){index} < {length}')
                if ty == 'byte':
                    self.check(f'(u64){value} <= 255')
                base = 'b' if ty=='byte' else 's'
                self.emit(f'{base}->g_{name}[{index}]={value};')
            else:
                target = self.variable(name)[1]
                self.take('=')
                self.emit(f'{target}={self.expr()[1]};')
        self.take(';')

    def expr(self, minimum=1):
        left = self.atom()
        while PREC.get(self.token,0) >= minimum:
            op = self.take()
            if op in ('&&','||'):
                left = self.temp('boolean', left[1])
                test = '!' if op == '||' else ''
                self.emit(f'if ({test}{left[1]}) {{')
                right = self.expr(PREC[op]+1)
                self.emit(f'{left[1]}={right[1]}; }}')
            else:
                right = self.expr(PREC[op]+1)
                left = self.binary(op, left, right)
        return left

    def binary(self, op, left, right):
        ty, a = left
        b = right[1]
        if ty != right[0]:
            raise ValueError(f'mixed {ty} and {right[0]}')
        if PREC[op] == 3:
            return self.temp('boolean',f'{a} {op} {b}')
        if ty not in FLOAT:
            if op in ('+','-','*'):
                fn = {'+':'add','-':'sub','*':'mul'}[op]
                out = self.temp(ty)
                self.check(f'!__builtin_{fn}_overflow({a},{b},&{out[1]})')
                return out
            self.check(f'{b} != 0')
            if ty == 'i64':
                self.check(f'{a} != (-9223372036854775807LL-1) || {b} != -1')
        return self.temp(ty,f'{a} {op} {b}')

    def atom(self):
        if self.accept('('):
            result = self.expr()
            self.take(')')
            return result
        if self.accept('-'):
            if self.accept('9223372036854775808'):
                return 'i64','(-9223372036854775807LL-1)'
            ty, a = self.atom()
            if ty in FLOAT:
                return self.temp(ty,f'-{a}')
            return self.binary('-',('i64','0LL'),(ty,a))
        if self.accept('!'):
            return self.temp('boolean','!' + self.atom()[1])
        if self.token[0].isdigit():
            number = self.take()
            if '.' in number:
                ty = number[-3:]
                return ty, number[:-3] + ('f' if ty=='f32' else '')
            if number.endswith('u'):
                return 'u64',str(int(number[:-1])) + 'ULL'
            return 'i64',str(int(number)) + 'LL'
        name = self.name()
        if name in ('true','false'):
            return 'boolean',str(int(name=='true'))
        if self.accept('('):
            return self.call(name)
        if self.accept('['):
            ty, length = self.arrays[name]
            index = self.expr()[1]
            self.take(']')
            self.check(f'(u64){index} < {length}')
            base = 'b' if ty=='byte' else 's'
            return self.temp('i64' if ty=='byte' else ty, f'{base}->g_{name}[{index}]')
        # Capture before lowering the next argument, which can mutate globals.
        return self.temp(*self.variable(name))

    def call(self, name):
        args = []
        if self.token != ')':
            while True:
                if name in ('len','load32','store32','read','write') and len(args) == int(name in ('read','write')):
                    array = self.take()
                    args.append(('array', array))
                else:
                    args.append(self.expr())
                if not self.accept(','):
                    break
        self.take(')')
        if name in self.procs:
            values = ','.join(['s','b'] + [v for _,v in args])
            return self.temp(self.procs[name], f'p_{name}({values})')
        if name in ('len','read','write','load32','store32'):
            return self.memory(name, args)
        ty, a = args[0]
        if name in ('f32','f64','i64','u64'):
            if name == 'i64' and ty in FLOAT:
                self.check(f'{a} >= -0x1p63 && {a} < 0x1p63')
                result = self.temp('i64',f'(i64){a}')
                self.check(f'({ty}){result[1]} == {a}')
                return result
            if (name,ty) in (('u64','i64'),('i64','u64')):
                self.check(f'(u64){a} <= 9223372036854775807ULL')
            return self.temp(name, f'({name}){a}')
        if name == 'sqrt':
            fn = '__builtin_sqrtf' if ty=='f32' else '__builtin_sqrt'
            return self.temp(ty,f'{fn}({a})')
        if name == 'to_bits':
            return self.temp('u64',f'bits{ty[1:]}({a})')
        if name == 'from_bits32':
            self.check(f'{a} <= 4294967295ULL')
            return self.temp('f32',f'__builtin_bit_cast(f32,(unsigned){a})')
        if name == 'from_bits64':
            return self.temp('f64',f'__builtin_bit_cast(f64,(u64){a})')
        if name in ('bit','bor','bxor'):
            op = {'bit':'&','bor':'|','bxor':'^'}[name]
            return self.temp(ty,f'{a} {op} {args[1][1]}')
        if name in ('shr','shl'):
            b = args[1][1]
            self.check(f'(u64){b} < 64')
            if name=='shr':
                return self.temp(ty,f'{a} >> {b}')
            value = self.temp(ty,f'({ty})((u64){a} << {b})')
            self.check(f'({value[1]} >> {b}) == {a}')
            return value
        raise ValueError(f'unsupported builtin {name}')

    def memory(self, name, args):
        stream = name in ('read','write')
        kind, buf = args[int(stream)]
        if kind != 'array':
            raise ValueError('expected static array')
        ty, capacity = self.arrays[buf]
        if name == 'len':
            return 'i64', f'{capacity}LL'
        if ty != 'byte':
            raise ValueError('expected untyped buf')
        at = args[1+int(stream)][1]
        size = args[3][1] if stream else '4'
        self.check(f'(u64){at} <= {capacity} && (u64){size} <= {capacity} - {at}')
        address = f'b->g_{buf}+{at}'
        if stream:
            writing = int(name=='write')
            self.check(f'{args[0][1]} == {writing}')
            action = f'transfer(&s->io,{address},{size},{writing})'
            if not writing:
                return self.temp('i64', action)
            self.emit(action + ';')
        elif name == 'load32':
            _, word = self.temp('unsigned')
            self.emit(f'__builtin_memcpy(&{word},{address},4);')
            return self.temp('i64',word)
        else:
            value = args[2][1]
            self.check(f'(u64){value} <= 4294967295ULL')
            _, word = self.temp('unsigned',f'(unsigned){value}')
            self.emit(f'__builtin_memcpy({address},&{word},4);')
        return None, None
