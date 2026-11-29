"""
expression.py - SIC/XE Expression Evaluator

This module provides a standalone expression evaluator for the SIC/XE assembler,
supporting arithmetic expressions, symbols, constants, the special current-location
symbol '*', and absolute vs. relative relocation classification.

Key Specifications:
1. Operators: +, -, *, /, and parentheses for grouping.
   Precedence:
     1. Parentheses ()
     2. Multiplication (*) and Division (/)
     3. Addition (+) and Subtraction (-)
2. Terms:
   - Decimal integer constants (e.g. 5, 100, -10).
   - User-defined symbols (looked up in SYMTAB, default relative).
   - Special term '*', representing the current LOCCTR (always relative).
3. Relocation Tracking:
   - Absolute terms contribute 0 to the relocation balance.
   - Relative terms contribute +1.
   - Subtracting a relative term contributes -1.
   - Balance = 0 -> ABSOLUTE.
   - Balance = 1 -> RELATIVE.
   - Any other balance is invalid.
   - Multiplication and division are only allowed between two ABSOLUTE expressions.
"""

from dataclasses import dataclass
from typing import Optional, List, Dict, Union, Any, Callable
import re


class ExpressionError(Exception):
    """Base exception for all expression evaluation errors."""
    pass


class UndefinedSymbolError(ExpressionError):
    """Raised when a symbol referenced in an expression is not found in SYMTAB."""
    pass


class InvalidRelocationError(ExpressionError):
    """Raised when an expression produces an invalid relocation balance."""
    pass


class MalformedExpressionError(ExpressionError):
    """Raised when expression syntax is invalid, unbalanced, or unexpected."""
    pass


@dataclass(frozen=True)
class EvaluationResult:
    """
    Result of evaluating an expression.

    Attributes:
        value: The evaluated integer result.
        relocation: Relocation classification ('ABSOLUTE' or 'RELATIVE').
    """
    value: int
    relocation: str  # 'ABSOLUTE' or 'RELATIVE'

    def is_absolute(self) -> bool:
        return self.relocation == "ABSOLUTE"

    def is_relative(self) -> bool:
        return self.relocation == "RELATIVE"


@dataclass(frozen=True)
class _InternalValue:
    """
    Internal representation carrying the intermediate integer value and
    relocation balance (net count of relocatable terms).
    """
    value: int
    balance: int  # 0 for absolute, +1 for relative


@dataclass(frozen=True)
class _Token:
    """Represents a lexical token in an expression."""
    type: str  # 'NUMBER', 'SYMBOL', 'STAR', 'PLUS', 'MINUS', 'MUL', 'DIV', 'LPAREN', 'RPAREN', 'EOF'
    value: str
    position: int


def _tokenize(expr: str) -> List[_Token]:
    """
    Tokenizes the input expression string into a list of _Token instances.
    """
    tokens: List[_Token] = []
    i = 0
    n = len(expr)

    while i < n:
        c = expr[i]

        if c.isspace():
            i += 1
            continue

        if c == '+':
            tokens.append(_Token('PLUS', '+', i))
            i += 1
        elif c == '-':
            tokens.append(_Token('MINUS', '-', i))
            i += 1
        elif c == '*':
            # Distinguish '*' as current location vs multiplication
            # '*' is the current location term if it appears at the start of an expression
            # or immediately following an operator or open parenthesis.
            is_term = False
            if not tokens:
                is_term = True
            else:
                prev = tokens[-1].type
                if prev in ('PLUS', 'MINUS', 'MUL', 'DIV', 'LPAREN'):
                    is_term = True

            if is_term:
                tokens.append(_Token('STAR', '*', i))
            else:
                tokens.append(_Token('MUL', '*', i))
            i += 1
        elif c == '/':
            tokens.append(_Token('DIV', '/', i))
            i += 1
        elif c == '(':
            tokens.append(_Token('LPAREN', '(', i))
            i += 1
        elif c == ')':
            tokens.append(_Token('RPAREN', ')', i))
            i += 1
        elif c.isdigit():
            start = i
            while i < n and expr[i].isdigit():
                i += 1
            tokens.append(_Token('NUMBER', expr[start:i], start))
        elif c.isalpha() or c == '_':
            start = i
            while i < n and (expr[i].isalnum() or expr[i] == '_'):
                i += 1
            tokens.append(_Token('SYMBOL', expr[start:i], start))
        else:
            raise MalformedExpressionError(
                f"Invalid character '{c}' at position {i} in expression: '{expr}'."
            )

    tokens.append(_Token('EOF', '', n))
    return tokens


class _Parser:
    """
    Recursive-descent parser for arithmetic expressions with relocation tracking.
    """

    def __init__(
        self,
        tokens: List[_Token],
        symbol_lookup: Optional[Union[Dict[str, int], Any, Callable[[str], Optional[int]]]],
        locctr: int,
        symbol_relocation: Optional[Callable[[str], str]] = None,
    ):
        self.tokens = tokens
        self.pos = 0
        self.symbol_lookup = symbol_lookup
        self.locctr = locctr
        self.symbol_relocation = symbol_relocation

    @property
    def current(self) -> _Token:
        return self.tokens[self.pos]

    def _consume(self, expected_type: str) -> _Token:
        token = self.current
        if token.type != expected_type:
            raise MalformedExpressionError(
                f"Expected {expected_type} but found '{token.value}' at position {token.position}."
            )
        self.pos += 1
        return token

    def parse(self) -> _InternalValue:
        """Parses the full expression and ensures all tokens are consumed."""
        if self.current.type == 'EOF':
            raise MalformedExpressionError("Empty expression cannot be evaluated.")
        result = self._parse_expr()
        if self.current.type != 'EOF':
            raise MalformedExpressionError(
                f"Unexpected token '{self.current.value}' at position {self.current.position}."
            )
        return result

    def _parse_expr(self) -> _InternalValue:
        """
        Parses addition and subtraction:
        expr = term (( '+' | '-' ) term)*
        """
        result = self._parse_term()

        while self.current.type in ('PLUS', 'MINUS'):
            op = self.current.type
            self.pos += 1
            rhs = self._parse_term()

            if op == 'PLUS':
                # (A + B): value is sum, balance is sum of balances
                result = _InternalValue(
                    value=result.value + rhs.value,
                    balance=result.balance + rhs.balance,
                )
            else:  # MINUS
                # (A - B): value is diff, balance is result.balance - rhs.balance
                result = _InternalValue(
                    value=result.value - rhs.value,
                    balance=result.balance - rhs.balance,
                )

        return result

    def _parse_term(self) -> _InternalValue:
        """
        Parses multiplication and division:
        term = factor (( '*' | '/' ) factor)*
        """
        result = self._parse_factor()

        while self.current.type in ('MUL', 'DIV'):
            op = self.current.type
            self.pos += 1
            rhs = self._parse_factor()

            # Rule: Multiplication and division are only allowed when BOTH operands are absolute
            if result.balance != 0 or rhs.balance != 0:
                op_name = "Multiplication" if op == 'MUL' else "Division"
                raise InvalidRelocationError(
                    f"{op_name} is only allowed between absolute expressions; "
                    f"relative operands cannot be multiplied or divided."
                )

            if op == 'MUL':
                result = _InternalValue(
                    value=result.value * rhs.value,
                    balance=0,
                )
            else:  # DIV
                if rhs.value == 0:
                    raise ExpressionError("Division by zero in expression.")
                # Truncate toward zero integer division without using float conversions
                a = result.value
                b = rhs.value
                sign = -1 if (a < 0) ^ (b < 0) else 1
                div_val = sign * (abs(a) // abs(b))
                result = _InternalValue(
                    value=div_val,
                    balance=0,
                )

        return result

    def _parse_factor(self) -> _InternalValue:
        """
        Parses primary factors and unary operators:
        factor = ( '+' | '-' )? primary
        """
        # Handle optional unary prefix (+ or -)
        if self.current.type == 'PLUS':
            self.pos += 1
            return self._parse_primary()
        elif self.current.type == 'MINUS':
            self.pos += 1
            primary = self._parse_primary()
            # Negating a relative term makes its balance negative (-balance)
            return _InternalValue(value=-primary.value, balance=-primary.balance)

        return self._parse_primary()

    def _parse_primary(self) -> _InternalValue:
        """
        Parses primary terms:
        primary = NUMBER | SYMBOL | STAR | '(' expr ')'
        """
        token = self.current

        if token.type == 'NUMBER':
            self.pos += 1
            val = int(token.value, 10)
            return _InternalValue(value=val, balance=0)

        elif token.type == 'STAR':
            self.pos += 1
            # Current location counter '*' is relative
            return _InternalValue(value=self.locctr, balance=1)

        elif token.type == 'SYMBOL':
            self.pos += 1
            sym_name = token.value.strip().upper()
            addr = self._resolve_symbol(sym_name)
            if addr is None:
                raise UndefinedSymbolError(
                    f"Undefined symbol '{token.value}' in expression."
                )

            # Determine whether symbol is absolute or relative
            # By standard SIC/XE convention, programmer labels are relative unless marked absolute
            is_rel = True
            if self.symbol_relocation is not None:
                is_rel = (self.symbol_relocation(sym_name) == "RELATIVE")

            balance = 1 if is_rel else 0
            return _InternalValue(value=addr, balance=balance)

        elif token.type == 'LPAREN':
            self.pos += 1
            result = self._parse_expr()
            if self.current.type != 'RPAREN':
                raise MalformedExpressionError(
                    "Unbalanced parentheses: missing closing ')'."
                )
            self.pos += 1
            return result

        elif token.type == 'RPAREN':
            raise MalformedExpressionError(
                f"Unbalanced parentheses: unexpected ')' at position {token.position}."
            )

        else:
            raise MalformedExpressionError(
                f"Unexpected token '{token.value}' at position {token.position}."
            )

    def _resolve_symbol(self, name: str) -> Optional[int]:
        """Resolves a symbol using either a SymbolTable instance, dict, or callable."""
        if self.symbol_lookup is None:
            return None

        # Check for SymbolTable instance (from symtab.py) with lookup() method
        if hasattr(self.symbol_lookup, "lookup"):
            return self.symbol_lookup.lookup(name)

        # Check for callable
        if callable(self.symbol_lookup):
            return self.symbol_lookup(name)

        # Check for dictionary
        if isinstance(self.symbol_lookup, dict):
            # Check uppercase first, then original
            if name in self.symbol_lookup:
                val = self.symbol_lookup[name]
                return val.address if hasattr(val, "address") else val
            upper_map = {k.upper(): v for k, v in self.symbol_lookup.items()}
            if name in upper_map:
                val = upper_map[name]
                return val.address if hasattr(val, "address") else val

        return None


def evaluate_expression(
    expr: str,
    symtab: Optional[Union[Dict[str, int], Any, Callable[[str], Optional[int]]]] = None,
    locctr: int = 0,
    symbol_relocation: Optional[Callable[[str], str]] = None,
) -> EvaluationResult:
    """
    Evaluates a SIC/XE expression and classifies its relocation status.

    Args:
        expr: The expression string to evaluate (e.g. 'BUFFER + 3', 'MAXLEN - 1', '* + 5').
        symtab: Symbol table instance (e.g. SymbolTable), dictionary, or lookup function.
        locctr: Current LOCCTR value, used when the special term '*' is present.
        symbol_relocation: Optional callable mapping symbol name -> 'ABSOLUTE' | 'RELATIVE'.
                           Defaults to assuming all user symbols are RELATIVE.

    Returns:
        EvaluationResult containing the evaluated integer value and 'ABSOLUTE' | 'RELATIVE'.

    Raises:
        UndefinedSymbolError: If an undefined symbol is referenced.
        InvalidRelocationError: If the expression produces an illegal relocation balance
                                (e.g. REL + REL, -REL, or multiplying relative terms).
        MalformedExpressionError: If syntax is invalid or parentheses are unbalanced.
        ExpressionError: On arithmetic errors such as division by zero.
    """
    if not isinstance(expr, str) or not expr.strip():
        raise MalformedExpressionError("Expression cannot be empty.")

    clean_expr = expr.strip()
    tokens = _tokenize(clean_expr)
    parser = _Parser(tokens, symtab, locctr, symbol_relocation)
    internal = parser.parse()

    # Relocation balance rules:
    # 0  -> ABSOLUTE
    # +1 -> RELATIVE
    # Anything else -> ILLEGAL
    if internal.balance == 0:
        relocation = "ABSOLUTE"
    elif internal.balance == 1:
        relocation = "RELATIVE"
    else:
        raise InvalidRelocationError(
            f"Illegal relocation combination in expression '{expr}': "
            f"relocation balance is {internal.balance} (only 0 for ABSOLUTE "
            f"or +1 for RELATIVE are valid)."
        )

    return EvaluationResult(value=internal.value, relocation=relocation)
