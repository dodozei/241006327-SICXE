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
from typing import Optional, List, Dict, Any

try:
    from src.optable import OPTAB
    from src.regsetertable import REGTAB
    from src.pass1 import Pass1Result, IntermediateRecord
except ImportError:
    from optable import OPTAB
    from regsetertable import REGTAB
    from pass1 import Pass1Result, IntermediateRecord


@dataclass
class Pass2Record:
    """
    Represents an assembled source line with its generated object code.
    """
    line_num: int
    locctr: int
    object_code: str
    intermediate_record: IntermediateRecord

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

    @property
    def is_success(self) -> bool:
        """True if Pass 2 completed without syntax, encoding, or reference errors."""
        return len(self.errors) == 0

    @property
    def object_codes(self) -> List[str]:
        """Returns the list of generated object code strings in order."""
        return [r.object_code for r in self.records]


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

    for rec in pass1_result.intermediate_records:
        # Skip generated literal records (handled in later stage)
        if rec.is_literal:
            continue

        line = rec.parsed_line
        if line is None:
            continue

        # Skip comments and blank lines
        if line.is_empty or line.is_comment:
            continue

        # Skip directives that do not generate object code
        # (START, END, LTORG, BASE, NOBASE, RESB, RESW)
        if line.is_directive:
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

            if line.is_extended:
                # Format 4 instruction (deferred to later stage)
                continue

            if inst_size == 1:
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

            elif inst_size == 3:
                # Format 3 instruction (deferred to later stage)
                continue
            else:
                errors.append(
                    f"Unsupported instruction size {inst_size} for '{mnemonic}' on line {rec.line_num}."
                )
                continue

    return Pass2Result(
        records=records,
        errors=errors,
        pass1_result=pass1_result,
    )
