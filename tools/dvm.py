# -*- coding: utf-8 -*-
"""Mini Dalvik 解释器：直接执行 baksmali 出来的 smali（真跑编译产物）。

只实现 HudFrame 用到的指令子集（65 种）和外部类桩。
设计目标：忠实执行 smali 语义，不靠人理解业务重写。
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")


# ============================================================================
# 异常
# ============================================================================
class DvmThrow(Exception):
    def __init__(self, obj):
        self.obj = obj  # 抛出的"对象"（简化为字符串或占位）


# ============================================================================
# 内置对象
# ============================================================================
class JsonObj:
    """JSONObject 的简化实现，底层是 dict，能持有 JsonObj/JsonArr/str/int 等。"""
    def __init__(self, d=None):
        self.d = d if isinstance(d, dict) else {}

    def get(self, k, default=None):
        return self.d.get(k, default)


class JsonArr:
    def __init__(self, lst=None):
        self.lst = lst if isinstance(lst, list) else []


class Sb:
    """StringBuilder"""
    def __init__(self, s=""):
        self.parts = [s] if s else []

    def append(self, x):
        self.parts.append(to_str(x))
        return self

    def insert(self, idx, c):
        s = self.tostr()
        self.parts = [s[:idx] + to_str(c) + s[idx:]]
        return self

    def tostr(self):
        return "".join(self.parts)


class JObject:
    """普通 new-instance 对象（如 Throwable）"""
    def __init__(self, cls):
        self.cls = cls


def to_str(x):
    if x is None:
        return "null"
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, str):
        return x
    if isinstance(x, (int,)):
        return str(x)
    if isinstance(x, Sb):
        return x.tostr()
    return str(x)


def to_int(x):
    if x is None:
        return 0
    if isinstance(x, bool):
        return 1 if x else 0
    if isinstance(x, int):
        return x
    if isinstance(x, str):
        try:
            return int(x)
        except Exception:
            return 0
    return 0


def is_zero(v):
    """if-eqz 语义：对象引用判 null，int 判 ==0。字符串/对象（非 None）算非零。"""
    if v is None:
        return True
    if isinstance(v, bool):
        return v is False
    if isinstance(v, int):
        return v == 0
    return False


# ============================================================================
# 解析
# ============================================================================
class Method:
    def __init__(self, name, sig):
        self.name = name
        self.sig = sig
        self.regs = 0
        self.instrs = []   # list of (opcode, operands_str)
        self.labels = {}   # label -> idx
        self.trys = []     # (start_idx, end_idx, handler_idx, type)


class Clazz:
    def __init__(self, name):
        self.name = name
        self.methods = {}   # name+sig -> Method
        self.fields = {}    # name:type -> None


def parse_smali(path):
    text = io.open(path, encoding="utf-8", errors="replace").read().replace("\r\n", "\n")
    lines = text.split("\n")
    cls = Clazz(None)

    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        if ln.startswith(".class"):
            m = re.search(r"(L[^;]+;)", ln)
            if m:
                cls.name = m.group(1)
        elif ln.startswith(".field"):
            m = re.search(r"(\w+):(\S+)", ln)
            if m:
                cls.fields[m.group(1) + ":" + m.group(2)] = None
        elif ln.startswith(".method"):
            m = re.match(r"\.method\s+(.+?)\s+(\w+|<\w+>)(\([^)]*\)\S+)", ln)
            if not m:
                m = re.match(r"\.method\s+(.+?)\s+(\S+?)(\([^)]*\)\S+)$", ln)
            name = m.group(2)
            sig = m.group(3)
            meth = Method(name, sig)
            i += 1
            # 收集到 .end method
            # 先收集原始行 + 标签 + .catch + .registers
            raw = []
            while i < len(lines) and not lines[i].strip().startswith(".end method"):
                raw.append(lines[i])
                i += 1
            _build_method(meth, raw)
            cls.methods[name + sig] = meth
        i += 1
    return cls


def _strip_inline_comment(s):
    """去掉行尾注释：只在字符串外、且 # 位于行首或空白之后才截断。"""
    out = []
    in_str = False
    esc = False
    for i, ch in enumerate(s):
        if in_str:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            continue
        if ch == "#" and (i == 0 or s[i - 1].isspace()):
            break
        out.append(ch)
    return "".join(out).rstrip()


def _build_method(meth, raw):
    # 第一遍：收集标签、.registers、.catch、指令
    instrs = []
    labels = {}
    trys = []
    regs = 0
    for r in raw:
        s = _strip_inline_comment(r.strip())
        if not s or s.startswith("#"):
            continue
        if s.startswith(".registers"):
            regs = int(s.split()[1])
            continue
        if s.startswith(".locals"):
            continue
        if s.startswith(".param") or s.startswith(".line") or s.startswith(".prologue") \
           or s.startswith(".packed-switch") or s.startswith(".array-data") \
           or s.startswith(".end packed-switch") or s.startswith(".end array-data"):
            # 数据段单独处理（下面从 raw 里找）
            instrs.append(("DATA", s))
            continue
        if s.startswith(".catch"):
            trys.append(s)
            continue
        if s.startswith(":"):
            # 标签（可能是 :label 独立一行，或 :label 后跟指令）
            lab = s.split()[0]
            labels[lab] = len(instrs)
            continue
        # 指令
        instrs.append(s)
    meth.regs = regs
    meth.labels = labels
    # 处理 packed-switch / array-data 数据段：把它们从 instrs 里剔除并解析
    clean = []
    data_blocks = {}
    k = 0
    while k < len(instrs):
        ins = instrs[k]
        if isinstance(ins, tuple) and ins[0] == "DATA":
            k += 1
            continue
        clean.append(ins)
        k += 1
    # 重新计算 labels（因为剔除了 DATA 行，索引变了）—— 重新扫描 raw 更稳
    # 简化：labels 在含 DATA 的情况下会错位。这里重建：
    instrs2 = []
    labels2 = {}
    for r in raw:
        s = _strip_inline_comment(r.strip())
        if not s or s.startswith("#"):
            continue
        # 所有以 . 开头的（.registers/.locals/.catch/.line/.packed-switch/.end packed-switch/.array-data 等）都跳过
        if s.startswith("."):
            continue
        if s.startswith(":"):
            labels2[s.split()[0]] = len(instrs2)
            continue
        instrs2.append(s)
    meth.instrs = instrs2
    meth.labels = labels2
    # 解析 try 区间（用 labels2 索引）
    for t in trys:
        m = re.match(r"\.catch\s+(\S+)\s+\{:(:\S+)\s+\.\.\s+(:\S+)\}\s+(:\S+)".replace("::", ":"), t)
        if not m:
            # 更宽松
            m = re.match(r"\.catch\s+(\S+)\s+\{(\S+)\s+\.\.\s+(\S+)\}\s+(\S+)", t)
        if m:
            typ = m.group(1)
            st = meth.labels.get(m.group(2), 0)
            en = meth.labels.get(m.group(3), len(instrs2))
            hd = meth.labels.get(m.group(4), -1)
            meth.trys.append((st, en, hd, typ))
    # 解析 packed-switch 数据块
    meth.switches = {}
    for idx, r in enumerate(raw):
        s = _strip_inline_comment(r.strip())
        if s.startswith(".packed-switch"):
            first = int(s.split()[1], 0)
            # 后续 :label 行
            targets = []
            j = idx + 1
            while j < len(raw) and raw[j].strip().startswith(":"):
                targets.append(raw[j].strip().split()[0])
                j += 1
            meth.switches[first] = targets
    return meth


# ============================================================================
# 执行引擎
# ============================================================================
def reg_idx(tok, base):
    """vN -> N, pN -> base+N"""
    tok = tok.strip()
    if tok.startswith("v"):
        return int(tok[1:])
    if tok.startswith("p"):
        return base + int(tok[1:])
    raise ValueError("bad reg %r" % tok)


def parse_lit(tok):
    tok = tok.strip()
    neg = tok.startswith("-")
    if neg:
        tok = tok[1:]
    if tok.startswith("0x") or tok.startswith("0X"):
        v = int(tok, 16)
    else:
        v = int(tok, 10)
    return -v if neg else v


class Dvm:
    def __init__(self):
        self.classes = {}
        self.static = {}       # "Lcls;->name:T" -> value
        self.now = 0
        self.events = []       # NaviInfoManager 调用
        self.logs = []         # Link 日志
        self._ret = None
        self._pending_exc = None
        self.trace = False
        self.depth = 0

    def load(self, path):
        c = parse_smali(path)
        self.classes[c.name] = c
        return c

    # -------- 入口 --------
    def call_static(self, clsname, mname, sig, args):
        cls = self.classes.get(clsname)
        if cls is None:
            return self.call_builtin_static(clsname, mname, sig, args)
        meth = cls.methods.get(mname + sig)
        if meth is None:
            return self.call_builtin_static(clsname, mname, sig, args)
        return self.exec_method(clsname, meth, args)

    def exec_method(self, clsname, meth, args):
        regs = [None] * meth.regs
        base = meth.regs - len(args)
        for k, a in enumerate(args):
            regs[base + k] = a
        self._ret = None
        self._pending_exc = None
        pc = 0
        instrs = meth.instrs
        self.depth += 1
        if self.depth > 60:
            self.depth -= 1
            raise DvmThrow("stack overflow")
        try:
            while pc < len(instrs):
                cur = pc
                try:
                    nxt, done = self._exec_one(clsname, meth, instrs[cur], regs, base)
                except DvmThrow as e:
                    h = self._find_handler(meth, cur)
                    if h is None:
                        raise
                    pc = h
                    self._pending_exc = e.obj
                    continue
                if done:
                    return self._ret
                pc = (cur + 1) if nxt is None else nxt
            return self._ret
        finally:
            self.depth -= 1

    def _find_handler(self, meth, pc):
        for st, en, hd, typ in meth.trys:
            if st <= pc < en and hd >= 0:
                return hd
        return None

    def _exec_one(self, clsname, meth, ins, regs, base):
        """执行一条指令。返回 (next_pc_delta_marker, done)。"""
        # 为简单，返回 (None, 'goto') 之类；这里用特殊：返回 (next_pc, done)
        # 但 goto 需要跳到 label，所以放在下面处理
        pc_placeholder = None
        if self.trace:
            print("    EXEC[%s] %s" % (meth.name, ins))
        words = ins.split(None, 1)
        op = words[0]
        arg = words[1] if len(words) > 1 else ""

        # ---- 常量 ----
        if op in ("const/4", "const/16", "const", "const/high16"):
            m = re.match(r"([^\s,]+),\s*(.+)$", arg)
            regs[reg_idx(m.group(1), base)] = parse_lit(m.group(2))
            return self._next(ins, meth), False
        if op == "const-string":
            m = re.match(r'([^\s,]+),\s*"(.*)"$', arg)
            regs[reg_idx(m.group(1), base)] = unescape(m.group(2))
            return self._next(ins, meth), False
        if op in ("const-wide/16", "const-wide/32", "const-wide", "const-wide/high16"):
            m = re.match(r"([^\s,]+),\s*(.+)$", arg)
            regs[reg_idx(m.group(1), base)] = parse_lit(m.group(2))
            return self._next(ins, meth), False

        # ---- move ----
        if op in ("move", "move-object", "move-wide", "move/from16", "move-object/from16"):
            m = re.match(r"([^\s,]+),\s*([^\s,]+)$", arg)
            regs[reg_idx(m.group(1), base)] = regs[reg_idx(m.group(2), base)]
            return self._next(ins, meth), False
        if op in ("move-result", "move-result-object", "move-result-wide"):
            regs[reg_idx(arg, base)] = self._ret
            return self._next(ins, meth), False
        if op == "move-exception":
            regs[reg_idx(arg, base)] = self._pending_exc
            return self._next(ins, meth), False

        # ---- 字段 ----
        m = re.match(r"([^\s,]+),\s*(L[^;]+);->(\w+):([^\s,]+)$", arg)
        if op in ("sget", "sget-object", "sget-wide", "sget-boolean"):
            key = m.group(2) + ";->" + m.group(3) + ":" + m.group(4)
            regs[reg_idx(m.group(1), base)] = self.static.get(key, default_for(m.group(4)))
            return self._next(ins, meth), False
        if op in ("sput", "sput-object", "sput-wide", "sput-boolean"):
            key = m.group(2) + ";->" + m.group(3) + ":" + m.group(4)
            self.static[key] = regs[reg_idx(m.group(1), base)]
            return self._next(ins, meth), False

        # ---- invoke ----
        if op.startswith("invoke-"):
            m = re.match(r"\{([^}]*)\}, (L[^;]+);->(\S+?)(\([^)]*\)\S+)$", arg)
            reglist = [x.strip() for x in m.group(1).split(",") if x.strip()]
            vals = [regs[reg_idx(x, base)] for x in reglist]
            target_cls = m.group(2) + ";"
            tname = m.group(3)
            tsig = m.group(4)
            if op == "invoke-static":
                self._ret = self.call_static(target_cls, tname, tsig, vals)
            elif op == "invoke-direct":
                # 构造：<init>
                if tname.strip() == "<init>":
                    obj = vals[0]
                    self._init_obj(obj, tsig, vals[1:])
                    self._ret = None
                else:
                    self._ret = self.call_static(target_cls, tname, tsig, vals)
            else:  # invoke-virtual / super
                obj = vals[0]
                self._ret = self.call_virtual(obj, target_cls, tname, tsig, vals[1:])
            return self._next(ins, meth), False

        # ---- new ----
        if op == "new-instance":
            m = re.match(r"([^\s,]+),\s*(L[^;]+;)$", arg)
            regs[reg_idx(m.group(1), base)] = self.new_obj(m.group(2))
            return self._next(ins, meth), False
        if op == "new-array":
            m = re.match(r"([^\s,]+),\s*([^\s,]+),\s*([^\s,]+)$", arg)
            n = to_int(regs[reg_idx(m.group(2), base)])
            regs[reg_idx(m.group(1), base)] = [0] * n
            return self._next(ins, meth), False
        if op == "array-length":
            m = re.match(r"([^\s,]+),\s*([^\s,]+)$", arg)
            arr = regs[reg_idx(m.group(2), base)]
            regs[reg_idx(m.group(1), base)] = len(arr) if arr else 0
            return self._next(ins, meth), False
        if op in ("aget", "aget-object", "aget-byte", "aget-boolean"):
            m = re.match(r"([^\s,]+),\s*([^\s,]+),\s*([^\s,]+)$", arg)
            arr = regs[reg_idx(m.group(2), base)]
            idx = to_int(regs[reg_idx(m.group(3), base)])
            regs[reg_idx(m.group(1), base)] = arr[idx] if arr else 0
            return self._next(ins, meth), False
        if op in ("aput", "aput-object", "aput-byte", "aput-boolean"):
            m = re.match(r"([^\s,]+),\s*([^\s,]+),\s*([^\s,]+)$", arg)
            val = regs[reg_idx(m.group(1), base)]
            arr = regs[reg_idx(m.group(2), base)]
            idx = to_int(regs[reg_idx(m.group(3), base)])
            if arr is not None and 0 <= idx < len(arr):
                arr[idx] = val
            return self._next(ins, meth), False

        # ---- 算术/int 运算 ----
        r = self._arith(op, arg, regs, base)
        if r is not None:
            return self._next(ins, meth), False
        # ---- 比较/跳转 ----
        if op in ("if-eq", "if-ne", "if-lt", "if-le", "if-gt", "if-ge",
                  "if-eqz", "if-nez", "if-ltz", "if-gez", "if-gtz", "if-lez"):
            tgt = self._branch(op, arg, regs, base, meth)
            return tgt, False  # tgt 可能是 None（不跳=下一条）或具体 pc
        if op == "cmp-long":
            m = re.match(r"([^\s,]+),\s*([^\s,]+),\s*([^\s,]+)$", arg)
            a = to_int(regs[reg_idx(m.group(2), base)])
            b = to_int(regs[reg_idx(m.group(3), base)])
            regs[reg_idx(m.group(1), base)] = (a > b) - (a < b)
            return None, False
        if op == "goto" or op == "goto/16" or op == "goto/32":
            return meth.labels[arg.strip()], False
        if op == "packed-switch":
            m = re.match(r"([^\s,]+),\s*(:\S+)$", arg)
            key = to_int(regs[reg_idx(m.group(1), base)])
            data_label = m.group(2)
            first = int(data_label.replace(":pswitch_data_", "0x") if False else 0)
            # 用 meth.switches：需要知道 first_key。我们在解析时按出现顺序存
            # 这里用第一个 switch（HudFrame 只有 shape 一个）
            sw = list(meth.switches.items())
            first_key, targets = sw[0]
            idx = key - first_key
            if 0 <= idx < len(targets):
                return meth.labels[targets[idx]], False
            return self._next(ins, meth), False

        # ---- return ----
        if op == "return-void":
            self._ret = None
            return None, True
        if op == "return":
            self._ret = to_int(regs[reg_idx(arg, base)])
            return None, True
        if op == "return-object":
            self._ret = regs[reg_idx(arg, base)]
            return None, True

        # ---- 类型 ----
        if op == "int-to-byte":
            m = re.match(r"([^\s,]+),\s*([^\s,]+)$", arg)
            v = to_int(regs[reg_idx(m.group(2), base)]) & 0xFF
            if v >= 128:
                v -= 256
            regs[reg_idx(m.group(1), base)] = v
            return self._next(ins, meth), False
        if op == "check-cast":
            return self._next(ins, meth), False
        if op == "instance-of":
            m = re.match(r"([^\s,]+),\s*([^\s,]+),\s*(L[^;]+;)$", arg)
            o = regs[reg_idx(m.group(2), base)]
            target = m.group(3)
            if target == "Lorg/json/JSONObject;":
                r = isinstance(o, JsonObj)
            elif target == "Lorg/json/JSONArray;":
                r = isinstance(o, JsonArr)
            elif target == "Ljava/lang/String;":
                r = isinstance(o, str)
            elif target == "Ljava/lang/StringBuilder;":
                r = isinstance(o, Sb)
            elif target == "Ljava/lang/Integer;":
                r = isinstance(o, int) and not isinstance(o, bool)
            elif target == "Ljava/lang/Throwable;":
                r = isinstance(o, JObject) and "Throwable" in o.cls
            else:
                r = o is not None
            regs[reg_idx(m.group(1), base)] = 1 if r else 0
            return self._next(ins, meth), False
        if op == "nop":
            return self._next(ins, meth), False

        raise RuntimeError("未支持指令: %r" % ins)

    def _next(self, ins, meth):
        # 用当前 pc 推算？这里不能直接知道。改为：exec_method 里用 cur+1 作为默认 next。
        # 为兼容，本函数返回 None 表示"下一条"，由 exec_method 处理。
        return None

    def _arith(self, op, arg, regs, base):
        parts = [p.strip() for p in arg.split(",")]
        LIT8 = ("add-int/lit8", "sub-int/lit8", "mul-int/lit8", "div-int/lit8",
                "rem-int/lit8", "and-int/lit8", "or-int/lit8", "xor-int/lit8",
                "shl-int/lit8", "shr-int/lit8", "and-int/lit16", "or-int/lit16")
        ARITH_OPS = set(LIT8) | {
            "sub-int", "add-int", "mul-int", "and-int", "or-int", "xor-int",
            "shl-int", "shr-int", "div-int", "rem-int",
            "add-int/2addr", "sub-int/2addr", "mul-int/2addr", "div-int/2addr",
            "rem-int/2addr", "and-int/2addr", "or-int/2addr", "xor-int/2addr",
            "shl-int/2addr", "shr-int/2addr", "add-long/2addr", "sub-long/2addr",
            "neg-int", "not-int", "int-to-long", "long-to-int"}
        if op not in ARITH_OPS:
            return None
        if op in LIT8:
            if len(parts) != 3:
                return None
            d = reg_idx(parts[0], base)
            v = to_int(regs[reg_idx(parts[1], base)])
            lit = parse_lit(parts[2])
            if op.startswith("add"):
                regs[d] = v + lit
            elif op.startswith("sub"):
                regs[d] = v - lit
            elif op.startswith("mul"):
                regs[d] = v * lit
            elif op.startswith("div"):
                regs[d] = (v // lit) if lit else 0
            elif op.startswith("rem"):
                regs[d] = (v % lit) if lit else 0
            elif op.startswith("and"):
                regs[d] = v & lit
            elif op.startswith("or"):
                regs[d] = v | lit
            elif op.startswith("xor"):
                regs[d] = v ^ lit
            elif op.startswith("shl"):
                regs[d] = v << lit
            elif op.startswith("shr"):
                regs[d] = v >> lit
            return True
        # 3 操作数（sub-int vA, vB, vC 等）
        if op in ("sub-int", "add-int", "mul-int", "and-int", "or-int", "xor-int",
                  "shl-int", "shr-int", "div-int", "rem-int"):
            if len(parts) != 3:
                return None
            d = reg_idx(parts[0], base)
            a = to_int(regs[reg_idx(parts[1], base)])
            b = to_int(regs[reg_idx(parts[2], base)])
            if op == "sub-int": regs[d] = a - b
            elif op == "add-int": regs[d] = a + b
            elif op == "mul-int": regs[d] = a * b
            elif op == "and-int": regs[d] = a & b
            elif op == "or-int": regs[d] = a | b
            elif op == "xor-int": regs[d] = a ^ b
            elif op == "shl-int": regs[d] = a << b
            elif op == "shr-int": regs[d] = a >> b
            elif op == "div-int": regs[d] = (a // b) if b else 0
            elif op == "rem-int": regs[d] = (a % b) if b else 0
            return True
        # 2 操作数 /2addr
        if len(parts) != 2:
            return None
        a = reg_idx(parts[0], base)
        b = reg_idx(parts[1], base)
        if op == "add-int/2addr": regs[a] = to_int(regs[a]) + to_int(regs[b]); return True
        if op == "sub-int/2addr": regs[a] = to_int(regs[a]) - to_int(regs[b]); return True
        if op == "mul-int/2addr": regs[a] = to_int(regs[a]) * to_int(regs[b]); return True
        if op == "div-int/2addr":
            bb = to_int(regs[b]); regs[a] = (to_int(regs[a]) // bb) if bb else 0; return True
        if op == "rem-int/2addr":
            bb = to_int(regs[b]); regs[a] = (to_int(regs[a]) % bb) if bb else 0; return True
        if op == "and-int/2addr": regs[a] = to_int(regs[a]) & to_int(regs[b]); return True
        if op == "or-int/2addr": regs[a] = to_int(regs[a]) | to_int(regs[b]); return True
        if op == "xor-int/2addr": regs[a] = to_int(regs[a]) ^ to_int(regs[b]); return True
        if op == "shl-int/2addr": regs[a] = to_int(regs[a]) << to_int(regs[b]); return True
        if op == "shr-int/2addr": regs[a] = to_int(regs[a]) >> to_int(regs[b]); return True
        if op == "add-long/2addr": regs[a] = to_int(regs[a]) + to_int(regs[b]); return True
        if op == "sub-long/2addr": regs[a] = to_int(regs[a]) - to_int(regs[b]); return True
        if op == "neg-int": regs[a] = -to_int(regs[b]); return True
        if op == "not-int": regs[a] = ~to_int(regs[b]); return True
        if op == "int-to-long": regs[a] = to_int(regs[b]); return True
        if op == "long-to-int": regs[a] = to_int(regs[b]); return True
        return None

    def _branch(self, op, arg, regs, base, meth):
        # 2 寄存器 + label
        m = re.match(r"([^\s,]+),\s*([^\s,]+),\s*(:\S+)$", arg)
        if m and op in ("if-eq", "if-ne", "if-lt", "if-le", "if-gt", "if-ge"):
            a = to_int(regs[reg_idx(m.group(1), base)])
            b = to_int(regs[reg_idx(m.group(2), base)])
            tgt = meth.labels[m.group(3)]
            cond = {"if-eq": a == b, "if-ne": a != b, "if-lt": a < b,
                    "if-le": a <= b, "if-gt": a > b, "if-ge": a >= b}[op]
            return tgt if cond else None
        # 1 寄存器 + label
        m = re.match(r"([^\s,]+),\s*(:\S+)$", arg)
        if m and op in ("if-eqz", "if-nez", "if-ltz", "if-gez", "if-gtz", "if-lez"):
            v = regs[reg_idx(m.group(1), base)]
            tgt = meth.labels[m.group(2)]
            if op == "if-eqz":
                cond = is_zero(v)
            elif op == "if-nez":
                cond = not is_zero(v)
            else:
                iv = to_int(v)
                cond = {"if-ltz": iv < 0, "if-gez": iv >= 0,
                        "if-gtz": iv > 0, "if-lez": iv <= 0}[op]
            return tgt if cond else None
        if op == "cmp-long":
            m = re.match(r"([^\s,]+),\s*([^\s,]+),\s*([^\s,]+)$", arg)
            a = to_int(regs[reg_idx(m.group(2), base)])
            b = to_int(regs[reg_idx(m.group(3), base)])
            regs[reg_idx(m.group(1), base)] = (a > b) - (a < b)
            return self._next(arg, meth)
        return None

    def new_obj(self, cls):
        if cls == "Ljava/lang/StringBuilder;":
            return Sb()
        if cls == "Lorg/json/JSONObject;":
            return JsonObj()
        if cls == "Lorg/json/JSONArray;":
            return JsonArr()
        return JObject(cls)

    def _init_obj(self, obj, sig, args):
        # 构造函数
        if isinstance(obj, Sb):
            if args:
                obj.parts = [to_str(args[0])]
            return
        if isinstance(obj, JsonObj):
            if args and isinstance(args[0], str):
                import json
                try:
                    d = json.loads(args[0])
                    obj.d = d
                except Exception:
                    raise DvmThrow("JSONObject parse err")
            return
        if isinstance(obj, JsonArr):
            if args and isinstance(args[0], str):
                import json
                try:
                    obj.lst = json.loads(args[0])
                except Exception:
                    raise DvmThrow("JSONArray parse err")
            return

    def call_virtual(self, obj, cls, mname, sig, args):
        # NaviInfoManager 单例：记录所有调用（这就是"最终发帧"）
        if isinstance(obj, NaviSingleton):
            self.events.append((self.now, mname, [self._dump(a) for a in args]))
            return None
        # 内置类型
        if isinstance(obj, Sb):
            if mname == "append":
                return obj.append(args[0])
            if mname == "toString":
                return obj.tostr()
            if mname == "insert":
                return obj.insert(to_int(args[0]), args[1])
            if mname == "<init>":
                return None
        if isinstance(obj, JsonObj):
            return self._json_obj_op(obj, mname, sig, args)
        if isinstance(obj, JsonArr):
            return self._json_arr_op(obj, mname, sig, args)
        if isinstance(obj, str):
            return self._str_op(obj, mname, args)
        if isinstance(obj, JObject):
            if mname == "getClass":
                return ClsRef(obj.cls)
        if isinstance(obj, ClsRef):
            if mname == "getSimpleName":
                return obj.name
        if obj is None:
            raise DvmThrow("NPE on %s" % mname)
        if mname == "toString":
            return to_str(obj)
        raise RuntimeError("未支持 virtual: %s.%s on %r" % (cls, mname, type(obj)))

    def _str_op(self, s, mname, args):
        if mname == "contains":
            return 1 if to_str(args[0]) in s else 0
        if mname == "length":
            return len(s)
        if mname == "equals":
            return 1 if (isinstance(args[0], str) and args[0] == s) else 0
        if mname == "charAt":
            return ord(s[to_int(args[0])]) if 0 <= to_int(args[0]) < len(s) else 0
        if mname == "toString":
            return s
        if mname == "isEmpty":
            return 1 if len(s) == 0 else 0
        raise RuntimeError("未支持 String.%s" % mname)

    def _json_obj_op(self, obj, mname, sig, args):
        if mname == "<init>":
            return None
        if mname == "optInt":
            k = to_str(args[0])
            default = to_int(args[1]) if len(args) > 1 else 0
            v = obj.d.get(k, None)
            try:
                return int(v) if v is not None else default
            except Exception:
                return default
        if mname == "optString":
            k = to_str(args[0])
            default = to_str(args[1]) if len(args) > 1 else ""
            v = obj.d.get(k, None)
            if v is None:
                return default
            return to_str(v)
        if mname == "optJSONObject":
            v = obj.d.get(to_str(args[0]), None)
            if isinstance(v, dict):
                return JsonObj(v)
            return None
        if mname == "optJSONArray":
            v = obj.d.get(to_str(args[0]), None)
            if isinstance(v, list):
                return JsonArr(v)
            return None
        if mname == "opt":
            v = obj.d.get(to_str(args[0]), None)
            if isinstance(v, dict):
                return JsonObj(v)
            if isinstance(v, list):
                return JsonArr(v)
            return v
        if mname == "toString":
            import json
            return json.dumps(obj.d)
        if mname == "has":
            return 1 if to_str(args[0]) in obj.d else 0
        raise RuntimeError("未支持 JSONObject.%s" % mname)

    def _json_arr_op(self, obj, mname, sig, args):
        if mname == "<init>":
            return None
        if mname == "length":
            return len(obj.lst)
        if mname == "optJSONObject":
            v = obj.lst[to_int(args[0])] if 0 <= to_int(args[0]) < len(obj.lst) else None
            if isinstance(v, dict):
                return JsonObj(v)
            return None
        if mname == "optInt":
            v = obj.lst[to_int(args[0])] if 0 <= to_int(args[0]) < len(obj.lst) else None
            try:
                return int(v) if v is not None else 0
            except Exception:
                return 0
        if mname == "optString":
            v = obj.lst[to_int(args[0])] if 0 <= to_int(args[0]) < len(obj.lst) else None
            return to_str(v) if v is not None else (to_str(args[1]) if len(args) > 1 else "")
        if mname == "opt":
            return obj.lst[to_int(args[0])] if 0 <= to_int(args[0]) < len(obj.lst) else None
        if mname == "toString":
            import json
            return json.dumps(obj.lst)
        raise RuntimeError("未支持 JSONArray.%s" % mname)

    def call_builtin_static(self, cls, mname, sig, args):
        if cls == "Landroid/os/SystemClock;":
            if mname == "elapsedRealtime":
                return self.now
        if cls == "Ljava/lang/Integer;":
            if mname == "toHexString":
                return format(to_int(args[0]) & 0xFFFFFFFF, "x")
            if mname == "parseInt":
                try:
                    return int(to_str(args[0]))
                except Exception:
                    raise DvmThrow("parseInt err")
        if cls == "Ljava/lang/String;":
            if mname == "valueOf":
                return to_str(args[0])
        if cls == "Lcn/sinjet/probe/Link;":
            if mname in ("log", "logd", "dump"):
                self.logs.append((self.now, mname, to_str(args[0])))
                return None
            if mname == "truncate":
                s = to_str(args[0]); n = to_int(args[1])
                return s if len(s) <= n else s[:n]
        if cls == "Lcn/sinjet/model/hudnavi/NaviInfoManager;":
            if mname == "getInstance":
                return NaviSingleton()
            self.events.append((self.now, mname, [self._dump(a) for a in args]))
            return None
        if cls == "Lcn/sinjet/prototol/codec/ToDeviceCodec;":
            if mname == "sendTrafficStatus":
                self.events.append((self.now, "sendTrafficStatus", args[0]))
                return None
        if cls == "Ljava/lang/Object;":
            if mname == "<init>":
                return None
        # 兜底：当作无操作
        return None

    def _dump(self, a):
        if isinstance(a, list):
            return list(a)
        return a


class NaviSingleton:
    pass


class ClsRef:
    def __init__(self, name):
        self.name = name.replace("L", "").replace(";", "").split("/")[-1]


def default_for(type_str):
    if type_str.startswith("L") or type_str.startswith("["):
        return None
    if type_str == "Z":
        return 0
    if type_str == "J":
        return 0
    return 0


def unescape(s):
    """smali 字符串里的 \\uXXXX 转义"""
    out = []
    i = 0
    while i < len(s):
        if s[i] == "\\" and i + 5 < len(s) and s[i + 1] in "uU":
            try:
                out.append(chr(int(s[i + 2:i + 6], 16)))
                i += 6
                continue
            except ValueError:
                pass
        if s[i] == "\\" and i + 1 < len(s):
            nxt = s[i + 1]
            mp = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}
            if nxt in mp:
                out.append(mp[nxt])
                i += 2
                continue
        out.append(s[i])
        i += 1
    return "".join(out)
