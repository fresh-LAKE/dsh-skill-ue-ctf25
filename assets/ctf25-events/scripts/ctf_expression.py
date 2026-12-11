"""Encode Fusion 2.5 expressions made from observed built-in calculation tokens."""
from __future__ import annotations

from decimal import Decimal
import math
import re
import struct

# Keep token codes separate from parsing so a new verified function is a table entry.
OPERATORS = {"+": 2, "-": 4, "*": 6, "/": 8, "mod": 10, "pow": 12,
             "and": 14, "or": 16, "xor": 18}
FUNCTIONS = {
    # name: (opcode, argument types, result type); n = number, s = string
    "Random": (1, "n", "n"), "Str$": (4, "n", "s"), "Val": (5, "s", "n"),
    "Sin": (10, "n", "n"), "Cos": (11, "n", "n"), "Tan": (12, "n", "n"),
    "Sqr": (13, "n", "n"), "Log": (14, "n", "n"), "Ln": (15, "n", "n"),
    "Exp": (18, "n", "n"), "Left$": (19, "sn", "s"), "Right$": (20, "sn", "s"),
    "Mid$": (21, "snn", "s"), "Len": (22, "s", "n"),
    "Abs": (29, "n", "n"), "Ceil": (30, "n", "n"), "Floor": (31, "n", "n"),
    "Min": (40, "nn", "n"), "Max": (41, "nn", "n"), "Round": (48, "n", "n"),
    "RRandom": (65, "nn", "n"),
}
FUNCTION_NAMES = {name.casefold(): name for name in FUNCTIONS}
FUNCTION_CODES = {code: name for name, (code, _, _) in FUNCTIONS.items()}
OPERATOR_NAMES = {code: name for name, code in OPERATORS.items()}
PUNCTUATION = {"(": -1, ")": -2, ",": -3}
PUNCTUATION_CODES = {code: text for text, code in PUNCTUATION.items()}
LEXER = re.compile(
    r'(?P<space>\s+)|(?P<number>[0-9]+(?:\.[0-9]*)?|\.[0-9]+)'
    r'|(?P<alterable>(?i:Alterable[ \t]+Value[ \t]+[A-Z]+))(?=\s*\()'
    r'|(?P<string>"[^"\x00\r\n]*")|(?P<name>[A-Za-z_][A-Za-z_0-9]*\$?)'
    r'|(?P<symbol>[-+*/(),])|(?P<invalid>.)', re.DOTALL
)


def token(object_type, opcode, data=b""):
    return struct.pack("<hhH", object_type, opcode, 6 + len(data)) + data


class UnmappedExpression(ValueError):
    """Expression syntax needs an encoding or object-binding rule."""


class UnquotedObjectName(ValueError):
    """An expression object argument is missing its required quotes."""


class ExpressionParser:
    def __init__(self, text, resolve_object):
        self.tokens = [item for item in LEXER.finditer(text) if item.lastgroup != "space"]
        self.end = len(text)
        self.index = 0
        self.parts = []
        self.resolve_object = resolve_object

    @property
    def current(self):
        return self.tokens[self.index] if self.index < len(self.tokens) else None

    def peek(self):
        return self.current.group().casefold() if self.current else ""

    def fail(self, message, error=ValueError):
        column = self.current.start() if self.current else self.end
        raise error(f"expression column {column + 1}: {message}")

    def consume(self, spelling):
        if self.peek() != spelling:
            self.fail(f"expected {spelling!r}")
        self.index += 1

    def punctuation(self, spelling):
        self.consume(spelling)
        self.parts.append(token(-1, PUNCTUATION[spelling]))

    def expression(self, depth=0):
        if depth >= 64:
            self.fail("expression nesting exceeds 63 levels")
        result = self.operand(depth)
        while self.peek() in OPERATORS:
            op = self.peek()
            self.index += 1
            self.parts.append(token(0, OPERATORS[op]))
            rhs = self.operand(depth)
            if result != rhs or (result == "s" and op != "+"):
                self.fail(f"{op!r} requires two numbers, or two strings for '+'")
        return result

    def alterable_value(self, letters, depth):
        self.index += 1
        self.consume("(")
        item = self.current
        if item is None or item.lastgroup != "string":
            self.fail("expected a quoted, exact object name", UnquotedObjectName)
        if not item.group()[1:-1].strip():
            self.fail("expected a nonempty object name")
        if self.resolve_object is None:
            self.fail("object references require object bindings", UnmappedExpression)
        object_id = self.resolve_object(item.group()[1:-1])
        self.index += 1
        if letters is None:
            self.consume(",")
            self.parts.append(token(2, 30, struct.pack("<HH", object_id, 0)))
            if self.expression(depth + 1) != "n":
                self.fail("AltValN index needs a numeric expression")
            self.punctuation(")")
        else:
            slot = 0
            for letter in letters:
                slot = slot * 26 + ord(letter) - ord("a") + 1
                if slot > 100:
                    self.fail("use AltValN for variable index 100 or higher")
            self.consume(")")
            self.parts.append(token(2, 16, struct.pack("<HHH", object_id, 0, slot - 1)))
        return "n"

    def operand(self, depth):
        item = self.current
        if item is None:
            self.fail("expected a literal, function, or '('")
        spelling = self.peek()
        if spelling == "(":
            self.punctuation("(")
            result = self.expression(depth + 1)
            self.punctuation(")")
            return result
        if spelling in ("+", "-") or item.lastgroup == "number":
            sign = ""
            if spelling in ("+", "-"):
                sign = spelling
                self.index += 1
                item = self.current
                if item is None or item.lastgroup != "number":
                    self.fail("a unary sign needs a numeric literal; use (0 - expression) for negation")
            literal = sign + item.group()
            try:
                if "." in literal:
                    value = float(literal)
                    if not math.isfinite(value):
                        self.fail("decimal is outside the supported range")
                    self.parts.append(token(-1, 23, struct.pack("<df", value, value)))
                else:
                    self.parts.append(token(-1, 0, struct.pack("<i", int(literal))))
            except (OverflowError, struct.error):
                self.fail("numeric literal is outside Fusion's supported storage range")
            self.index += 1
            return "n"
        if item.lastgroup == "string":
            self.parts.append(token(-1, 3, item.group()[1:-1].encode("utf-16-le") + b"\0\0"))
            self.index += 1
            return "s"
        if spelling == "altvaln" or item.lastgroup == "alterable":
            letters = spelling.split()[-1] if item.lastgroup == "alterable" else None
            return self.alterable_value(letters, depth)
        if spelling not in FUNCTION_NAMES:
            if item.lastgroup in ("name", "invalid"):
                self.fail(f"unrecognized calculation token {item.group()!r}", UnmappedExpression)
            self.fail("expected a literal, function, or '('")
        name = FUNCTION_NAMES[spelling]
        code, arguments, result = FUNCTIONS[name]
        self.index += 1
        self.consume("(")  # The function token itself opens its argument list.
        self.parts.append(token(-1, code))
        for i, expected in enumerate(arguments):
            if i:
                self.punctuation(",")
            if self.expression(depth + 1) != expected:
                self.fail(f"{name} argument {i + 1} needs a {'number' if expected == 'n' else 'string'}")
        self.punctuation(")")
        return result


def encode_expression(text, kind, resolve_object=None):
    """Compile expression text as a numeric (n) or string (s) parameter body."""
    if not isinstance(text, str) or len(text.encode("utf-16-le")) > 32766:
        raise ValueError("expression must be text of at most 16383 UTF-16 code units")
    parser = ExpressionParser(text, resolve_object)
    result = parser.expression()
    if parser.current is not None:
        parser.fail(f"unexpected token {parser.current.group()!r}")
    if result != kind:
        raise ValueError(f"expected a {'numeric' if kind == 'n' else 'string'} expression")
    # Comparison records replace the initial zero word with their own operator.
    body = b"\0\0" + b"".join(parser.parts) + b"\0" * 4
    if len(body) > 32767:
        raise ValueError("encoded expression exceeds the event record size limit")
    return body


def decode_expression(body, kind, objects=None):
    """Return readable text only for the subset that recompiles to identical bytes."""
    if len(body) < 6 or body[:2] != b"\0\0" or body[-4:] != b"\0" * 4:
        return None
    parts = []
    offset = 2
    end = len(body) - 4
    objects = objects or {}
    ids = {name: object_id for object_id, name in objects.items()}
    try:
        while offset < end:
            if offset + 6 > end:
                return None
            object_type, opcode, size = struct.unpack_from("<hhH", body, offset)
            if size < 6 or offset + size > end:
                return None
            data = body[offset + 6:offset + size]
            if object_type == 0 and size == 6 and opcode in OPERATOR_NAMES:
                parts.append(f" {OPERATOR_NAMES[opcode]} ")
            elif object_type == 2 and (opcode, size) in ((30, 10), (16, 12)):
                object_id, auxiliary = struct.unpack_from("<HH", data)
                name = objects.get(object_id)
                if name is None or auxiliary != 0:
                    return None
                if opcode == 30:
                    parts.append(f'AltValN("{name}", ')
                else:
                    slot, = struct.unpack_from("<H", data, 4)
                    if slot >= 100:
                        return None
                    letters = ""
                    slot += 1
                    while slot:
                        slot, letter = divmod(slot - 1, 26)
                        letters = chr(ord("A") + letter) + letters
                    parts.append(f'Alterable Value {letters}("{name}")')
            elif object_type != -1:
                return None
            elif opcode == 0 and size == 10:
                parts.append(str(struct.unpack("<i", data)[0]))
            elif opcode == 23 and size == 18:
                value = struct.unpack_from("<d", data)[0]
                if not math.isfinite(value):
                    return None
                literal = format(Decimal(repr(value)), "f")
                parts.append(literal if "." in literal else literal + ".0")
            elif opcode == 3 and len(data) >= 2 and data[-2:] == b"\0\0":
                parts.append('"' + data[:-2].decode("utf-16-le") + '"')
            elif size == 6 and opcode in PUNCTUATION_CODES:
                parts.append(PUNCTUATION_CODES[opcode] + (" " if opcode == -3 else ""))
            elif size == 6 and opcode in FUNCTION_CODES:
                parts.append(FUNCTION_CODES[opcode] + "(")
            else:
                return None
            offset += size
        text = "".join(parts)
        return text if encode_expression(text, kind, ids.__getitem__) == body else None
    except (KeyError, ValueError, struct.error):
        return None
