"""
parser.py - SIC/XE Assembly Source Code Parser

This module parses SIC/XE assembly source lines into structured records
for Pass 1 and Pass 2 of the assembler.

Design Features:
- Preserves original line numbers, line text, labels, operations, and operands.
- Recognizes all 9 SIC/XE directives from directives.py.
- Validates instructions against OPTAB from optable.py.
- Validates register operands against REGTAB from regsetertable.py.
- Identifies extended Format 4 instructions (+INSTRUCTION).
- Detects addressing modes: Immediate (#), Indirect (@), Indexed (,X), Simple.
- Robustly handles blank lines, full-line comments (.), and inline comments.
- Detects unknown operations, malformed lines, and invalid syntax without crashing.
"""

import re
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

# Safe imports for both package-level and direct module execution
try:
    from src.optable import OPTAB
    from src.regsetertable import REGTAB
    from src.directives import DIRECTIVES, is_directive, get_directive_info
except ImportError:
    from optable import OPTAB
    from regsetertable import REGTAB
    from directives import DIRECTIVES, is_directive, get_directive_info


@dataclass
class ParsedLine:
    """
    Structured representation of a single parsed line of SIC/XE source code.
    Designed to provide all necessary metadata for Pass 1 and Pass 2.
    """
    line_num: int
    original_text: str
    label: Optional[str] = None
    operation: Optional[str] = None
    base_mnemonic: Optional[str] = None
    operand: Optional[str] = None
    comment: Optional[str] = None

    # Line classification
    is_empty: bool = False
    is_comment: bool = False
    is_instruction: bool = False
    is_directive: bool = False
    is_extended: bool = False

    # Addressing mode flags
    addressing_mode: str = "NONE"  # 'SIMPLE', 'IMMEDIATE', 'INDIRECT', 'INDEXED', 'NONE'
    has_index: bool = False        # True if indexed (,X) is present
    is_literal: bool = False       # True if operand is a literal (starts with =)

    # Error tracking
    errors: List[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """Returns True if the line parsed without any syntax or semantic errors."""
        return len(self.errors) == 0

    def to_dict(self) -> Dict[str, Any]:
        """Convenience dictionary representation for inspection and debugging."""
        return {
            "line_num": self.line_num,
            "label": self.label,
            "operation": self.operation,
            "base_mnemonic": self.base_mnemonic,
            "operand": self.operand,
            "comment": self.comment,
            "is_instruction": self.is_instruction,
            "is_directive": self.is_directive,
            "is_extended": self.is_extended,
            "addressing_mode": self.addressing_mode,
            "has_index": self.has_index,
            "is_literal": self.is_literal,
            "is_valid": self.is_valid,
            "errors": self.errors,
        }


def _split_inline_comment(line: str) -> tuple[str, Optional[str]]:
    """
    Separates the code portion from an inline comment starting with '.'.
    Correctly ignores '.' characters that appear inside quoted literals, e.g. C'A.B'.
    """
    in_quote = False
    for i, char in enumerate(line):
        if char == "'":
            in_quote = not in_quote
        elif char == "." and not in_quote:
            comment_text = line[i:].rstrip("\r\n")
            code_text = line[:i]
            return code_text, comment_text
    return line, None


def _tokenize_code(code_str: str) -> List[str]:
    """
    Tokenizes the code portion of a line into whitespace-separated tokens,
    while keeping quoted string constants (e.g. C'HELLO WORLD') as single tokens.
    """
    tokens = []
    current_token = []
    in_quote = False

    for char in code_str:
        if char == "'":
            in_quote = not in_quote
            current_token.append(char)
        elif char.isspace() and not in_quote:
            if current_token:
                tokens.append("".join(current_token))
                current_token = []
        else:
            current_token.append(char)

    if current_token:
        tokens.append("".join(current_token))

    return tokens


def _analyze_addressing(operand: Optional[str], inst_size: Optional[int] = None) -> tuple[str, bool, bool, List[str]]:
    """
    Analyzes the operand to detect SIC/XE addressing modes:
    - Immediate: starts with '#'
    - Indirect: starts with '@'
    - Indexed: ends with ',X' or ', X' (for memory-referencing instructions)
    - Literal: starts with '='
    - Simple: standard symbol or value

    Args:
        operand: Normalized operand string.
        inst_size: Instruction size from OPTAB (Format 2 = 2 bytes, Format 3 = 3 bytes, etc.).

    Returns:
        (addressing_mode, has_index, is_literal, errors)
    """
    if not operand:
        return "NONE", False, False, []

    errors = []
    trimmed = operand.strip()

    # Format 2 instructions (size == 2) operate exclusively on registers, never memory.
    # Therefore, a trailing ',X' designates Register X, NOT indexed memory addressing.
    if inst_size == 2:
        if trimmed.startswith("#") or trimmed.startswith("@"):
            errors.append(f"Format 2 instruction does not support immediate or indirect addressing: '{operand}'")
        if trimmed.startswith("="):
            errors.append(f"Format 2 instruction does not support literal operands: '{operand}'")
        return "NONE", False, False, errors

    is_literal = trimmed.startswith("=")
    has_index = False
    addressing_mode = "SIMPLE"

    # Check for indexed addressing (,X or , x)
    # Check if comma X appears at the end, outside of quotes
    indexed_pattern = re.compile(r",\s*[Xx]$")
    if indexed_pattern.search(trimmed):
        has_index = True
        trimmed_without_index = indexed_pattern.sub("", trimmed).strip()
    else:
        trimmed_without_index = trimmed

    # Immediate addressing
    if trimmed.startswith("#"):
        addressing_mode = "IMMEDIATE"
        if has_index:
            errors.append(f"Invalid addressing combination: Immediate addressing cannot be indexed ('{operand}')")
    # Indirect addressing
    elif trimmed.startswith("@"):
        addressing_mode = "INDIRECT"
        if has_index:
            errors.append(f"Invalid addressing combination: Indirect addressing cannot be indexed ('{operand}')")
    # Indexed addressing
    elif has_index:
        addressing_mode = "INDEXED"
    # Literal
    elif is_literal:
        addressing_mode = "SIMPLE"
    else:
        addressing_mode = "SIMPLE"

    # Check for unclosed quote in literals or BYTE operands
    quote_count = operand.count("'")
    if quote_count % 2 != 0:
        errors.append(f"Malformed operand: unclosed quote in '{operand}'")

    return addressing_mode, has_index, is_literal, errors


def _validate_format2_operands(base_mnemonic: str, expected_op: str, operand: str) -> List[str]:
    """
    Validates Format 2 instruction operands against REGTAB based on OPTAB operand schema.

    Args:
        base_mnemonic: The uppercase instruction mnemonic (e.g. 'CLEAR', 'COMPR').
        expected_op: The expected operand descriptor from OPTAB (e.g. 'r', 'r,r', 'n').
        operand: The normalized operand string from the source line.

    Returns:
        List of error strings, empty if all operands are valid.
    """
    errors = []
    clean_op = operand.strip()

    if expected_op == "r":
        # Single register expected (e.g. CLEAR, TIXR)
        if "," in clean_op:
            errors.append(
                f"Instruction '{base_mnemonic}' expects a single register, but found multiple: '{operand}'."
            )
        else:
            reg = clean_op.upper()
            if reg not in REGTAB:
                errors.append(f"Invalid register '{clean_op}' for instruction '{base_mnemonic}'.")

    elif expected_op in ("r,r", "rr"):
        # Two registers expected (e.g. ADDR, COMPR, DIVR, MULR, RMO, SUBR)
        parts = [p.strip() for p in clean_op.split(",") if p.strip()]
        if len(parts) != 2:
            errors.append(
                f"Instruction '{base_mnemonic}' expects 2 register operands (r1, r2), but found: '{operand}'."
            )
        else:
            r1, r2 = parts[0], parts[1]
            if r1.upper() not in REGTAB:
                errors.append(f"Invalid register '{r1}' for instruction '{base_mnemonic}'.")
            if r2.upper() not in REGTAB:
                errors.append(f"Invalid register '{r2}' for instruction '{base_mnemonic}'.")

    elif expected_op in ("r,n", "rn"):
        # Register and numeric shift count (e.g. SHIFTL, SHIFTR)
        parts = [p.strip() for p in clean_op.split(",") if p.strip()]
        if len(parts) != 2:
            errors.append(
                f"Instruction '{base_mnemonic}' expects register and shift count (r, n), but found: '{operand}'."
            )
        else:
            r1, n = parts[0], parts[1]
            if r1.upper() not in REGTAB:
                errors.append(f"Invalid register '{r1}' for instruction '{base_mnemonic}'.")
            try:
                shift_count = int(n)
                if shift_count < 1 or shift_count > 16:
                    errors.append(
                        f"Invalid shift count '{n}' for instruction '{base_mnemonic}'. Permitted range: 1 through 16."
                    )
            except ValueError:
                errors.append(
                    f"Invalid shift count '{n}' for instruction '{base_mnemonic}'. Expected integer in range 1 through 16."
                )

    elif expected_op == "n":
        # Numeric operand (e.g. SVC)
        try:
            svc_code = int(clean_op)
            if svc_code < 0 or svc_code > 15:
                errors.append(
                    f"Invalid SVC code '{clean_op}' for instruction '{base_mnemonic}'. Permitted range: 0 through 15."
                )
        except ValueError:
            errors.append(
                f"Invalid operand '{clean_op}' for instruction '{base_mnemonic}'. Expected integer in range 0 through 15."
            )

    return errors


def _validate_byte_operand(operand: str) -> List[str]:
    """
    Validates a BYTE directive operand.

    Supported forms:
    - C'...' : Character constant (any characters, preserves spaces).
    - X'...' : Hexadecimal constant (must contain an even number of valid hex digits).

    Rejects unsupported prefixes (e.g. Z'...') and malformed constants.
    """
    errors = []
    trimmed = operand.strip()

    # If quotes are unbalanced, _analyze_addressing already flagged an unclosed quote error
    if trimmed.count("'") % 2 != 0:
        return errors

    # Check for prefix'content' structure
    match = re.fullmatch(r"([A-Za-z])'(.*)'", trimmed)
    if not match:
        errors.append(
            f"Invalid BYTE constant format: '{operand}'. Expected C'...' or X'...'."
        )
        return errors

    prefix = match.group(1).upper()
    content = match.group(2)

    if prefix not in ("C", "X"):
        errors.append(
            f"Unsupported constant type '{match.group(1)}' in BYTE operand '{operand}'. "
            "Supported types are C (character) or X (hexadecimal)."
        )
        return errors

    if prefix == "X":
        if len(content) == 0:
            errors.append(f"Invalid BYTE hexadecimal constant '{operand}': content cannot be empty.")
        elif len(content) % 2 != 0:
            errors.append(
                f"Invalid BYTE hexadecimal constant '{operand}': must contain an even number of hex digits (found {len(content)})."
            )
        elif not re.fullmatch(r"[0-9A-Fa-f]+", content):
            errors.append(
                f"Invalid BYTE hexadecimal constant '{operand}': contains invalid hexadecimal character(s)."
            )

    elif prefix == "C":
        if len(content) == 0:
            errors.append(f"Invalid BYTE character constant '{operand}': content cannot be empty.")

    return errors


def _validate_label(label: str, errors: List[str]) -> None:
    """
    Validates a SIC/XE label token and appends any errors to the provided list.

    Rules (applied in order):
      A. Syntax: must match ^[A-Za-z][A-Za-z0-9]*$ — starts with a letter,
         followed only by letters or digits.  No maximum length is imposed.
      B. Reserved directives: label (case-insensitive) must not match any
         assembler directive recognised by the directives table.
      C. Reserved mnemonics: label (case-insensitive) must not match any
         instruction in OPTAB.

    Args:
        label:  The raw label token extracted from column 0 of the source line.
        errors: Mutable list to which error strings are appended.
                Each error string contains the word 'label' (lowercase) so that
                callers can detect label errors with a simple substring check.
    """
    # A. Syntax check
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]*', label):
        errors.append(
            f"Invalid label '{label}': a label must start with a letter and "
            "contain only letters and digits."
        )
        return  # skip reserved-name checks — string is not a legal identifier

    upper_label = label.upper()

    # B. Reserved directive names
    if is_directive(upper_label):
        errors.append(
            f"Invalid label '{label}': '{label}' is a reserved directive name "
            "and cannot be used as a label."
        )

    # C. Reserved instruction mnemonics
    if upper_label in OPTAB:
        errors.append(
            f"Invalid label '{label}': '{label}' is a reserved instruction mnemonic "
            "and cannot be used as a label."
        )


def parse_line(raw_line: str, line_num: int = 1) -> ParsedLine:
    """
    Parses a single line of SIC/XE source code into a structured ParsedLine.

    Args:
        raw_line: The raw text line as read from the source file.
        line_num: The 1-based line number for error reporting and auditing.

    Returns:
        ParsedLine object containing tokenized fields, flags, and any detected errors.
    """
    clean_line = raw_line.rstrip("\r\n")

    # 1. Blank / Empty line
    if not clean_line.strip():
        return ParsedLine(
            line_num=line_num,
            original_text=raw_line,
            is_empty=True,
            comment=None,
        )

    # 2. Full-line comment (starts with '.' as the first non-whitespace character)
    if clean_line.lstrip().startswith("."):
        return ParsedLine(
            line_num=line_num,
            original_text=raw_line,
            is_comment=True,
            comment=clean_line.strip(),
        )

    # 3. Separate code from any inline comment
    code_part, inline_comment = _split_inline_comment(clean_line)

    # If line only contained whitespace before the comment
    if not code_part.strip():
        return ParsedLine(
            line_num=line_num,
            original_text=raw_line,
            is_comment=True,
            comment=inline_comment,
        )

    # 4. Tokenize the code portion
    tokens = _tokenize_code(code_part)
    if not tokens:
        return ParsedLine(
            line_num=line_num,
            original_text=raw_line,
            is_empty=True,
            comment=inline_comment,
        )

    # 5. Determine label existence based on leading whitespace
    # Standard SIC/XE convention:
    # - If line starts with whitespace (space/tab), there is NO label.
    # - If line starts with non-whitespace, token[0] IS the label.
    has_label = not raw_line[0].isspace()

    label: Optional[str] = None
    operation_token: Optional[str] = None
    operand_tokens: List[str] = []
    errors: List[str] = []

    if has_label:
        label = tokens[0]
        _validate_label(label, errors)
        if len(tokens) >= 2:
            operation_token = tokens[1]
            operand_tokens = tokens[2:]
        else:
            errors.append(f"Malformed line: Label '{label}' found with no operation.")
    else:
        operation_token = tokens[0]
        operand_tokens = tokens[1:]

    # 6. Reconstruct operand
    # Support comma-separated operands with spaces (e.g. 'BUFFER, X' or 'A, S')
    operand: Optional[str] = None
    if operand_tokens:
        joined_operand = " ".join(operand_tokens)
        # Normalize commas with spacing like 'BUFFER, X' to 'BUFFER,X'
        normalized_operand = re.sub(r"\s*,\s*", ",", joined_operand).strip()

        # If there are multiple tokens not joined by a comma or inside quotes,
        # flag unexpected extra tokens
        if len(operand_tokens) > 1 and "," not in joined_operand and not (joined_operand.startswith("C'") or joined_operand.startswith("X'")):
            errors.append(f"Malformed line: unexpected extra token(s): '{' '.join(operand_tokens[1:])}'")

        operand = normalized_operand

    # 7. Validate operation and classify (Instruction vs Directive)
    is_extended = False
    is_instruction = False
    is_directive_flag = False
    base_mnemonic = None
    inst_size: Optional[int] = None

    if operation_token:
        # Check extended Format 4 prefix (+)
        if operation_token.startswith("+"):
            is_extended = True
            base_mnemonic = operation_token[1:].upper()

            # Directives cannot be extended
            if is_directive(base_mnemonic):
                errors.append(f"Directive '{base_mnemonic}' cannot be used with extended '+' format.")
            elif base_mnemonic in OPTAB:
                # Format 1 or Format 2 instructions cannot be extended in SIC/XE
                inst_info = OPTAB[base_mnemonic]
                if inst_info.get("size") != 3:
                    errors.append(
                        f"Instruction '{base_mnemonic}' is Format {inst_info.get('size')} and cannot be extended (+)."
                    )
                else:
                    is_instruction = True
                    inst_size = 4
            else:
                errors.append(f"Unknown extended operation: '{operation_token}'.")
        else:
            base_mnemonic = operation_token.upper()

            if base_mnemonic in OPTAB:
                is_instruction = True
                inst_size = OPTAB[base_mnemonic].get("size")
            elif is_directive(base_mnemonic):
                is_directive_flag = True
            else:
                errors.append(f"Unknown operation: '{operation_token}'.")

    # 8. Check operand addressing modes
    addr_mode, has_index, is_literal, addr_errors = _analyze_addressing(operand, inst_size=inst_size)
    errors.extend(addr_errors)

    # 9. Verify operand presence against table expectations
    if is_instruction and base_mnemonic in OPTAB:
        inst_info = OPTAB[base_mnemonic]
        expected_op = inst_info.get("operand")
        inst_size = inst_info.get("size")

        # RSUB has expected operand of None
        if expected_op is None and operand is not None:
            errors.append(f"Instruction '{base_mnemonic}' does not take an operand, but found '{operand}'.")
        elif expected_op is not None and operand is None:
            errors.append(f"Instruction '{base_mnemonic}' requires an operand, but none was provided.")
        elif inst_size == 2 and operand is not None and expected_op is not None:
            # Validate Format 2 operands against REGTAB
            f2_errors = _validate_format2_operands(base_mnemonic, expected_op, operand)
            errors.extend(f2_errors)

    elif is_directive_flag and base_mnemonic:
        dir_info = get_directive_info(base_mnemonic)
        if dir_info:
            has_op = dir_info.get("has_operand", False)
            if base_mnemonic in ("NOBASE", "LTORG") and operand is not None:
                errors.append(f"Directive '{base_mnemonic}' does not accept an operand, but found '{operand}'.")
            elif has_op and operand is None and base_mnemonic != "END":
                # END directive can optionally have no operand
                errors.append(f"Directive '{base_mnemonic}' requires an operand.")
            elif base_mnemonic == "BYTE" and operand is not None:
                byte_errors = _validate_byte_operand(operand)
                errors.extend(byte_errors)

    return ParsedLine(
        line_num=line_num,
        original_text=raw_line,
        label=label,
        operation=operation_token,
        base_mnemonic=base_mnemonic,
        operand=operand,
        comment=inline_comment,
        is_empty=False,
        is_comment=False,
        is_instruction=is_instruction,
        is_directive=is_directive_flag,
        is_extended=is_extended,
        addressing_mode=addr_mode,
        has_index=has_index,
        is_literal=is_literal,
        errors=errors,
    )


def parse_source(source_text: str) -> List[ParsedLine]:
    """
    Parses full SIC/XE source code provided as a multiline string.

    Args:
        source_text: Multiline string containing assembly source.

    Returns:
        List of ParsedLine objects, one per source line.
    """
    lines = source_text.splitlines(keepends=True)
    return [parse_line(line, line_num=i + 1) for i, line in enumerate(lines)]


def parse_file(filepath: str) -> List[ParsedLine]:
    """
    Reads an assembly source file line-by-line and returns structured parsed lines.

    Args:
        filepath: Absolute or relative path to the assembly source file.

    Returns:
        List of ParsedLine objects.
    """
    parsed_lines = []
    with open(filepath, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f, start=1):
            parsed_lines.append(parse_line(line, line_num=idx))
    return parsed_lines
