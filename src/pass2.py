"""
pass2.py - SIC/XE Assembler Pass 2 (Stage 1)

This module implements the second pass of the SIC/XE two-pass assembler.

Key Responsibilities in Stage 1:
- Consumes the Pass1Result from Pass 1.
- Encodes Format 1 instructions into 1-byte object code (opcode only).
- Encodes Format 2 instructions into 2-byte object code:
    * Single register ("r"): opcode + r1 + 0
    * Two registers ("r,r"): opcode + r1 + r2
    * Register and shift count ("r,n"): opcode + r1 + (n - 1)
    * Numeric operand ("n"): opcode + n + 0
- Preserves line numbers and assigned memory addresses (LOCCTR) in generated records.
- Skips comments, blank lines, and non-generating directives (START, END, LTORG, BASE, NOBASE, RESB, RESW).
- Reports invalid or unsupported instructions through the errors list.
"""

from dataclasses import dataclass, field
import re
from typing import Optional, List, Dict, Any

try:
    from src.optable import OPTAB
    from src.regsetertable import REGTAB
    from src.pass1 import Pass1Result, IntermediateRecord
    from src.expression import evaluate_expression, ExpressionError
except ImportError:
    from optable import OPTAB
    from regsetertable import REGTAB
    from pass1 import Pass1Result, IntermediateRecord
    from expression import evaluate_expression, ExpressionError


@dataclass
class Pass2Record:
    """
    Represents an assembled source line with its generated object code.
    """
    line_num: int
    locctr: int
    object_code: str
    intermediate_record: IntermediateRecord
    is_relocatable_word: bool = False

    def get_hex_locctr(self, width: int = 5) -> str:
        """Returns the LOCCTR formatted as an uppercase hexadecimal string."""
        return f"{self.locctr:0{width}X}"

    def to_dict(self) -> Dict[str, Any]:
        """Convenience dictionary representation."""
        return {
            "line_num": self.line_num,
            "locctr": self.locctr,
            "hex_locctr": self.get_hex_locctr(),
            "object_code": self.object_code,
        }


@dataclass
class Pass2Result:
    """
    Structured result returned by Pass 2 of the assembler.
    """
    records: List[Pass2Record] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    pass1_result: Optional[Pass1Result] = None
    object_program: List[str] = field(default_factory=list)

    @property
    def is_success(self) -> bool:
        """True if Pass 2 completed without syntax, encoding, or reference errors."""
        return len(self.errors) == 0

    @property
    def object_codes(self) -> List[str]:
        """Returns the list of generated object code strings in order."""
        return [r.object_code for r in self.records]

    def get_object_program(self, delimiter: str = "\n") -> str:
        """Returns the object program records joined by the delimiter."""
        return delimiter.join(self.object_program)


def _encode_format1(mnemonic: str, opcode_str: str) -> str:
    """
    Encodes a Format 1 instruction (1 byte: 8-bit opcode).
    
    Args:
        mnemonic: The uppercase instruction mnemonic.
        opcode_str: The 2-hex-digit opcode from OPTAB.
        
    Returns:
        2-character uppercase hexadecimal string.
    """
    return f"{int(opcode_str, 16):02X}"


def _encode_format2(
    mnemonic: str,
    opcode_str: str,
    expected_op: Optional[str],
    operand_str: Optional[str],
    errors: List[str],
    line_num: int,
) -> Optional[str]:
    """
    Encodes a Format 2 instruction (2 bytes: opcode byte + operand byte).
    
    Operand Schemas:
        - "r"   : Single register (e.g. CLEAR X, TIXR T) -> opcode + r1 + 0
        - "r,r" : Two registers (e.g. COMPR A,S) -> opcode + r1 + r2
        - "r,n" : Register and shift count (e.g. SHIFTL A,2) -> opcode + r1 + (n - 1)
        - "n"   : Numeric operand (e.g. SVC 3) -> opcode + n + 0
    """
    op_hex = f"{int(opcode_str, 16):02X}"

    if operand_str is None:
        errors.append(f"Format 2 instruction '{mnemonic}' on line {line_num} requires an operand.")
        return None

    clean_op = operand_str.strip()

    if expected_op == "r":
        # Single register expected (e.g. CLEAR, TIXR)
        reg = clean_op.upper()
        if reg not in REGTAB:
            errors.append(
                f"Invalid register '{clean_op}' for instruction '{mnemonic}' on line {line_num}."
            )
            return None
        return f"{op_hex}{REGTAB[reg]}0"

    elif expected_op in ("r,r", "rr"):
        # Two registers expected (e.g. ADDR, COMPR, DIVR, MULR, RMO, SUBR)
        parts = [p.strip().upper() for p in clean_op.split(",") if p.strip()]
        if len(parts) != 2:
            errors.append(
                f"Instruction '{mnemonic}' on line {line_num} expects 2 registers (r1,r2), found '{operand_str}'."
            )
            return None
        r1, r2 = parts[0], parts[1]
        if r1 not in REGTAB:
            errors.append(
                f"Invalid register '{parts[0]}' for instruction '{mnemonic}' on line {line_num}."
            )
            return None
        if r2 not in REGTAB:
            errors.append(
                f"Invalid register '{parts[1]}' for instruction '{mnemonic}' on line {line_num}."
            )
            return None
        return f"{op_hex}{REGTAB[r1]}{REGTAB[r2]}"

    elif expected_op in ("r,n", "rn"):
        # Register and shift count (1..16), e.g. SHIFTL, SHIFTR
        parts = [p.strip() for p in clean_op.split(",") if p.strip()]
        if len(parts) != 2:
            errors.append(
                f"Instruction '{mnemonic}' on line {line_num} expects register and count (r,n), found '{operand_str}'."
            )
            return None
        r1 = parts[0].upper()
        if r1 not in REGTAB:
            errors.append(
                f"Invalid register '{parts[0]}' for instruction '{mnemonic}' on line {line_num}."
            )
            return None
        try:
            shift_count = int(parts[1])
            if not (1 <= shift_count <= 16):
                errors.append(
                    f"Invalid shift count {shift_count} for instruction '{mnemonic}' on line {line_num}. Permitted range: 1 through 16."
                )
                return None
            return f"{op_hex}{REGTAB[r1]}{(shift_count - 1):X}"
        except ValueError:
            errors.append(
                f"Invalid shift count '{parts[1]}' for instruction '{mnemonic}' on line {line_num}. Expected integer in range 1 through 16."
            )
            return None

    elif expected_op == "n":
        # Numeric operand (0..15), e.g. SVC
        try:
            svc_code = int(clean_op)
            if not (0 <= svc_code <= 15):
                errors.append(
                    f"Invalid SVC code {svc_code} for instruction '{mnemonic}' on line {line_num}. Permitted range: 0 through 15."
                )
                return None
            return f"{op_hex}{svc_code:X}0"
        except ValueError:
            errors.append(
                f"Invalid numeric operand '{clean_op}' for instruction '{mnemonic}' on line {line_num}. Expected integer in range 0 through 15."
            )
            return None

    else:
        errors.append(
            f"Unsupported operand schema '{expected_op}' for Format 2 instruction '{mnemonic}' on line {line_num}."
        )
        return None


def _encode_format3_4(
    line: Any,
    rec: IntermediateRecord,
    optab_info: Dict[str, Any],
    symtab: Any,
    littab: Any,
    base_address: Optional[int],
    errors: List[str],
) -> Optional[str]:
    """
    Encodes a Format 3 (3-byte) or Format 4 (4-byte) instruction.

    Bit layout:
        Format 3 (24 bits): [op: 6] [n: 1] [i: 1] [x: 1] [b: 1] [p: 1] [e: 1=0] [disp: 12]
        Format 4 (32 bits): [op: 6] [n: 1] [i: 1] [x: 1] [b: 1=0] [p: 1=0] [e: 1=1] [addr: 20]
    """
    mnemonic = line.base_mnemonic.upper() if line.base_mnemonic else ""
    opcode_int = int(optab_info["opcode"], 16) & 0xFC

    # 1. RSUB special case (no operand)
    if mnemonic == "RSUB" and line.operand is None:
        first_byte = opcode_int | 0x03
        return f"{first_byte:02X}0000"

    # 2. Determine n and i flags based on addressing mode
    addr_mode = line.addressing_mode
    if addr_mode == "IMMEDIATE":
        n, i = 0, 1
    elif addr_mode == "INDIRECT":
        n, i = 1, 0
    else:  # SIMPLE, INDEXED, or default
        n, i = 1, 1

    first_byte = opcode_int | (n << 1) | i

    # 3. Determine x flag (indexed addressing)
    x = 1 if line.has_index else 0
    if x == 1 and (n == 0 or i == 0):
        errors.append(
            f"Indexed addressing cannot be used with immediate or indirect addressing on line {rec.line_num}."
        )
        return None

    # 4. Determine Format 4 vs Format 3
    is_format4 = line.is_extended or optab_info.get("size") == 4
    e = 1 if is_format4 else 0

    # 5. Resolve operand target address or immediate numeric value
    if line.operand is None:
        errors.append(f"Instruction '{line.operation}' on line {rec.line_num} requires an operand.")
        return None

    op_str = line.operand.strip()
    is_numeric_constant = False
    numeric_val = 0
    target_address = 0

    if line.is_literal:
        lit_entry = littab.get(op_str)
        if lit_entry is None or lit_entry.address is None:
            errors.append(f"Literal '{op_str}' on line {rec.line_num} was not allocated.")
            return None
        target_address = lit_entry.address
    else:
        clean_op = op_str
        if addr_mode == "IMMEDIATE" and clean_op.startswith("#"):
            clean_op = clean_op[1:].strip()
        elif addr_mode == "INDIRECT" and clean_op.startswith("@"):
            clean_op = clean_op[1:].strip()

        if x == 1:
            clean_op = re.sub(r",\s*[Xx]$", "", clean_op).strip()

        if addr_mode == "IMMEDIATE" and re.fullmatch(r"[+-]?\d+", clean_op):
            is_numeric_constant = True
            numeric_val = int(clean_op, 10)
        else:
            looked_up = symtab.lookup(clean_op)
            if looked_up is not None:
                target_address = looked_up
            elif re.fullmatch(r"\d+", clean_op):
                target_address = int(clean_op, 10)
            else:
                errors.append(f"Undefined symbol '{clean_op}' on line {rec.line_num}.")
                return None

    # 6. Format 4 Encoding
    if is_format4:
        if is_numeric_constant:
            if not (0 <= numeric_val <= 0xFFFFF):
                errors.append(
                    f"Immediate value {numeric_val} on line {rec.line_num} exceeds 20-bit address range."
                )
                return None
            target_addr_field = numeric_val & 0xFFFFF
        else:
            if not (0 <= target_address <= 0xFFFFF):
                errors.append(
                    f"Target address 0x{target_address:X} on line {rec.line_num} exceeds 20-bit address range."
                )
                return None
            target_addr_field = target_address & 0xFFFFF

        # Flags: x, b=0, p=0, e=1
        flags_nibble = (x << 3) | 1
        rest_24 = (flags_nibble << 20) | target_addr_field
        return f"{first_byte:02X}{rest_24:06X}"

    # 7. Format 3 Encoding
    if is_numeric_constant:
        # Direct addressing for numeric immediate constants (b=0, p=0)
        if 0 <= numeric_val <= 4095 or -2048 <= numeric_val <= 2047:
            disp = numeric_val & 0x0FFF
            b, p = 0, 0
        else:
            errors.append(
                f"Immediate value {numeric_val} on line {rec.line_num} cannot fit in 12-bit displacement; "
                "use extended format (+)."
            )
            return None
    else:
        # Address calculation:
        # 1. Try PC-relative: PC = rec.locctr + 3
        pc = rec.locctr + 3
        disp_pc = target_address - pc

        if -2048 <= disp_pc <= 2047:
            p, b = 1, 0
            disp = disp_pc & 0x0FFF
        elif base_address is not None:
            # 2. Try Base-relative
            disp_b = target_address - base_address
            if 0 <= disp_b <= 4095:
                p, b = 0, 1
                disp = disp_b & 0x0FFF
            else:
                errors.append(
                    f"Relative addressing out of range on line {rec.line_num}: "
                    f"Target 0x{target_address:05X} (PC disp={disp_pc}, BASE disp={disp_b}); "
                    "use extended format (+)."
                )
                return None
        else:
            errors.append(
                f"Relative addressing out of range on line {rec.line_num}: "
                f"Target 0x{target_address:05X} (PC disp={disp_pc}) and BASE register is not active; "
                "use extended format (+) or define BASE."
            )
            return None

    flags_nibble = (x << 3) | (b << 2) | (p << 1) | 0
    rest_16 = (flags_nibble << 12) | disp
    return f"{first_byte:02X}{rest_16:04X}"


WORD_MIN = -8_388_608
WORD_MAX = 8_388_607


def _encode_byte(operand_str: str, errors: List[str], line_num: int) -> Optional[str]:
    """
    Encodes a BYTE directive operand (C'...' or X'...').
    """
    clean_op = operand_str.strip()
    match = re.fullmatch(r"([A-Za-z])'(.*)'", clean_op)
    if not match:
        errors.append(f"Malformed BYTE constant '{operand_str}' on line {line_num}.")
        return None

    prefix = match.group(1).upper()
    content = match.group(2)

    if prefix == "C":
        if not content.isascii():
            errors.append(f"Non-ASCII character in BYTE constant '{operand_str}' on line {line_num}.")
            return None
        return "".join(f"{ord(c):02X}" for c in content)
    elif prefix == "X":
        if not re.fullmatch(r"[0-9A-Fa-f]*", content) or len(content) % 2 != 0:
            errors.append(f"Invalid hexadecimal digits in BYTE constant '{operand_str}' on line {line_num}.")
            return None
        return content.upper()
    else:
        errors.append(f"Unsupported BYTE prefix '{prefix}' in '{operand_str}' on line {line_num}.")
        return None


def _encode_word(
    operand_str: str,
    symtab: Any,
    locctr: int,
    errors: List[str],
    line_num: int,
) -> tuple[Optional[str], bool]:
    """
    Evaluates a WORD directive operand using the expression evaluator and encodes
    it as exactly 3 bytes (6 uppercase hex digits, big-endian).

    Returns:
        tuple (object_code, is_relative) where is_relative is True if an M record
        is required (relocation == 'RELATIVE').
    """
    clean_op = operand_str.strip()
    if not clean_op:
        errors.append(f"Missing operand for WORD directive on line {line_num}.")
        return None, False

    try:
        eval_res = evaluate_expression(clean_op, symtab=symtab, locctr=locctr)
    except ExpressionError as e:
        errors.append(f"Expression error for WORD directive on line {line_num}: {e}")
        return None, False
    except Exception as e:
        errors.append(f"Failed to evaluate WORD expression '{operand_str}' on line {line_num}: {e}")
        return None, False

    val = eval_res.value
    if not (WORD_MIN <= val <= WORD_MAX):
        errors.append(
            f"WORD value {val} on line {line_num} out of valid 24-bit range ({WORD_MIN}..{WORD_MAX})."
        )
        return None, False

    obj_code = f"{(val & 0xFFFFFF):06X}"
    is_relative = eval_res.is_relative()
    return obj_code, is_relative


def _encode_literal(literal_name: str, errors: List[str], line_num: int) -> Optional[str]:
    """
    Encodes a literal constant from its spelling (e.g. =C'EOF' or =X'05').
    """
    if not literal_name.startswith("="):
        errors.append(f"Invalid literal format '{literal_name}' on line {line_num}.")
        return None

    body = literal_name[1:].strip()
    match = re.fullmatch(r"([A-Za-z])'(.*)'", body)
    if not match:
        errors.append(f"Malformed literal constant '{literal_name}' on line {line_num}.")
        return None

    prefix = match.group(1).upper()
    content = match.group(2)

    if prefix == "C":
        if not content.isascii():
            errors.append(f"Non-ASCII character in literal constant '{literal_name}' on line {line_num}.")
            return None
        return "".join(f"{ord(c):02X}" for c in content)
    elif prefix == "X":
        if not re.fullmatch(r"[0-9A-Fa-f]*", content) or len(content) % 2 != 0:
            errors.append(f"Invalid hexadecimal literal constant '{literal_name}' on line {line_num}.")
            return None
        return content.upper()
    else:
        errors.append(f"Unsupported literal prefix '{prefix}' in '{literal_name}' on line {line_num}.")
        return None


def run_pass2(pass1_result: Pass1Result) -> Pass2Result:
    """
    Executes Pass 2 of the SIC/XE assembler on a Pass1Result.

    Args:
        pass1_result: Result object from run_pass1().

    Returns:
        Pass2Result containing generated object code records and any detected errors.
    """
    records: List[Pass2Record] = []
    errors: List[str] = list(pass1_result.errors)
    base_address: Optional[int] = None

    for rec in pass1_result.intermediate_records:
        # Handle generated literal records
        if rec.is_literal:
            if rec.literal_entry:
                obj_code = _encode_literal(rec.literal_entry.name, errors, rec.line_num)
                if obj_code is not None:
                    records.append(
                        Pass2Record(
                            line_num=rec.line_num,
                            locctr=rec.locctr,
                            object_code=obj_code,
                            intermediate_record=rec,
                        )
                    )
            continue

        line = rec.parsed_line
        if line is None:
            continue

        # Skip comments and blank lines
        if line.is_empty or line.is_comment:
            continue

        # Handle directives
        if line.is_directive:
            # BASE activates base-relative addressing
            if line.base_mnemonic == "BASE":
                if line.operand:
                    clean_op = line.operand.strip()
                    val = pass1_result.symtab.lookup(clean_op)
                    if val is not None:
                        base_address = val
                    else:
                        try:
                            base_address = (
                                int(clean_op, 16) if clean_op.startswith("0x") else int(clean_op, 10)
                            )
                        except ValueError:
                            errors.append(
                                f"Undefined symbol '{clean_op}' for BASE directive on line {rec.line_num}."
                            )
            # NOBASE disables base-relative addressing
            elif line.base_mnemonic == "NOBASE":
                base_address = None
            # BYTE generates raw byte constant(s)
            elif line.base_mnemonic == "BYTE":
                if line.is_valid and line.operand:
                    obj_code = _encode_byte(line.operand, errors, rec.line_num)
                    if obj_code is not None:
                        records.append(
                            Pass2Record(
                                line_num=rec.line_num,
                                locctr=rec.locctr,
                                object_code=obj_code,
                                intermediate_record=rec,
                            )
                        )
            # WORD generates 3-byte integer constant
            elif line.base_mnemonic == "WORD":
                if line.is_valid and line.operand:
                    obj_code, is_rel = _encode_word(
                        operand_str=line.operand,
                        symtab=pass1_result.symtab,
                        locctr=rec.locctr,
                        errors=errors,
                        line_num=rec.line_num,
                    )
                    if obj_code is not None:
                        records.append(
                            Pass2Record(
                                line_num=rec.line_num,
                                locctr=rec.locctr,
                                object_code=obj_code,
                                intermediate_record=rec,
                                is_relocatable_word=is_rel,
                            )
                        )
            continue

        # Handle Instructions
        if line.is_instruction:
            if not line.is_valid:
                errors.append(
                    f"Cannot generate object code for invalid instruction on line {rec.line_num}."
                )
                continue

            mnemonic = line.base_mnemonic.upper() if line.base_mnemonic else ""
            if mnemonic not in OPTAB:
                errors.append(
                    f"Unknown instruction '{line.operation}' on line {rec.line_num}."
                )
                continue

            optab_info = OPTAB[mnemonic]
            opcode_str = optab_info.get("opcode")
            inst_size = optab_info.get("size")

            if line.is_extended or inst_size in (3, 4):
                obj_code = _encode_format3_4(
                    line=line,
                    rec=rec,
                    optab_info=optab_info,
                    symtab=pass1_result.symtab,
                    littab=pass1_result.littab,
                    base_address=base_address,
                    errors=errors,
                )
                if obj_code is not None:
                    records.append(
                        Pass2Record(
                            line_num=rec.line_num,
                            locctr=rec.locctr,
                            object_code=obj_code,
                            intermediate_record=rec,
                        )
                    )

            elif inst_size == 1:
                # Format 1 instruction (1 byte)
                obj_code = _encode_format1(mnemonic, opcode_str)
                records.append(
                    Pass2Record(
                        line_num=rec.line_num,
                        locctr=rec.locctr,
                        object_code=obj_code,
                        intermediate_record=rec,
                    )
                )

            elif inst_size == 2:
                # Format 2 instruction (2 bytes)
                expected_op = optab_info.get("operand")
                obj_code = _encode_format2(
                    mnemonic=mnemonic,
                    opcode_str=opcode_str,
                    expected_op=expected_op,
                    operand_str=line.operand,
                    errors=errors,
                    line_num=rec.line_num,
                )
                if obj_code is not None:
                    records.append(
                        Pass2Record(
                            line_num=rec.line_num,
                            locctr=rec.locctr,
                            object_code=obj_code,
                            intermediate_record=rec,
                        )
                    )

            else:
                errors.append(
                    f"Unsupported instruction size {inst_size} for '{mnemonic}' on line {rec.line_num}."
                )
                continue

    # Generate object program records if there were no errors
    object_program: List[str] = []
    if len(errors) == 0:
        object_program = generate_object_program(pass1_result, records)

    return Pass2Result(
        records=records,
        errors=errors,
        pass1_result=pass1_result,
        object_program=object_program,
    )


def generate_object_program(
    pass1_result: Pass1Result, records: List[Pass2Record]
) -> List[str]:
    """
    Generates the SIC/XE object program records (Header, Text, Modification, End).

    Args:
        pass1_result: The Pass1Result containing program metadata, start address, length, and SYMTAB.
        records: List of Pass2Record instances holding generated object code and addresses.

    Returns:
        List of object program record strings (H, T..., M..., E).
    """
    obj_records: List[str] = []

    # 1. Header Record (H)
    # H^PROGRAM^START^LENGTH
    prog_name = pass1_result.program_name if pass1_result.program_name else ""
    start_addr = pass1_result.start_address
    prog_len = pass1_result.program_length
    header = f"H^{prog_name:<6.6}^{start_addr:06X}^{prog_len:06X}"
    obj_records.append(header)

    # 2. Text Records (T)
    # T^START^BYTE_COUNT^OBJECT_GROUP^OBJECT_GROUP...
    # Split records when:
    #   - Next object code would exceed 30 bytes
    #   - A memory gap occurs (e.g. from RESB or RESW)
    current_t_start: Optional[int] = None
    current_t_bytes = 0
    current_t_code: List[str] = []

    def flush_t_record():
        nonlocal current_t_start, current_t_bytes, current_t_code
        if current_t_start is not None and current_t_bytes > 0:
            groups_str = "^".join(current_t_code)
            t_line = f"T^{current_t_start:06X}^{current_t_bytes:02X}^{groups_str}"
            obj_records.append(t_line)
            current_t_start = None
            current_t_bytes = 0
            current_t_code = []

    for r in records:
        if not r.object_code:
            continue

        item_locctr = r.locctr
        item_code = r.object_code

        # Check for memory gap
        gap = (current_t_start is not None) and (item_locctr != current_t_start + current_t_bytes)
        if gap:
            flush_t_record()

        cur_loc = item_locctr
        code_slice = item_code

        while code_slice:
            space_left = 30 - current_t_bytes
            if space_left == 0:
                flush_t_record()
                space_left = 30

            take_bytes = min(len(code_slice) // 2, space_left)
            take_hex = code_slice[: take_bytes * 2]

            if current_t_start is None:
                current_t_start = cur_loc

            current_t_code.append(take_hex)
            current_t_bytes += take_bytes
            cur_loc += take_bytes
            code_slice = code_slice[take_bytes * 2 :]

    flush_t_record()

    # 3. Modification Records (M)
    # M^LOCATION^LENGTH^+PROGRAM_NAME
    # - Symbolic Format 4 instructions: length 05 half-bytes (address starts at locctr + 1)
    # - Relocatable WORD statements: length 06 half-bytes (full 3-byte field starts at locctr)
    # Location is byte offset relative to the program origin (start_addr)
    # Program name matches the 6-character header format: prog_name[:6]
    m_prog_name = prog_name[:6]
    for r in records:
        # Check relocatable WORD
        if r.is_relocatable_word:
            mod_offset = r.locctr - start_addr
            mod_line = f"M^{mod_offset:06X}^06^+{m_prog_name}"
            obj_records.append(mod_line)
            continue

        # Check relocatable Format 4 instruction
        irec = r.intermediate_record
        if irec and irec.parsed_line:
            line = irec.parsed_line
            if line.is_instruction and line.is_extended:
                is_numeric = False
                if line.operand:
                    clean_op = line.operand.strip()
                    if line.addressing_mode == "IMMEDIATE" and clean_op.startswith("#"):
                        clean_op = clean_op[1:].strip()
                    if re.fullmatch(r"[+-]?\d+", clean_op):
                        is_numeric = True

                if not is_numeric:
                    mod_offset = r.locctr + 1 - start_addr
                    mod_line = f"M^{mod_offset:06X}^05^+{m_prog_name}"
                    obj_records.append(mod_line)

    # 4. End Record (E)
    # E^EXECUTION_ADDRESS
    # If END has an operand, use its resolved address.
    # Otherwise, use the address of the first executable instruction.
    # Fallback to start_addr if no executable instruction exists.
    exec_start: Optional[int] = None
    for irec in pass1_result.intermediate_records:
        if (
            irec.parsed_line
            and irec.parsed_line.is_directive
            and irec.parsed_line.base_mnemonic == "END"
        ):
            if irec.parsed_line.operand:
                end_sym = irec.parsed_line.operand.strip()
                looked_up = pass1_result.symtab.lookup(end_sym)
                if looked_up is not None:
                    exec_start = looked_up
                elif re.fullmatch(r"\d+", end_sym):
                    exec_start = int(end_sym, 10)
            break

    if exec_start is None:
        # Find first executable instruction (not directive, not literal)
        for irec in pass1_result.intermediate_records:
            if not irec.is_literal and irec.parsed_line and irec.parsed_line.is_instruction:
                exec_start = irec.locctr
                break

    if exec_start is None:
        exec_start = start_addr

    end_record = f"E^{exec_start:06X}"
    obj_records.append(end_record)

    return obj_records
