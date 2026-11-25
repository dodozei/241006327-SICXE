"""
pass1.py - SIC/XE Assembler Pass 1 (Stage 1)

This module implements the first pass of the SIC/XE two-pass assembler.

Key Responsibilities in Stage 1:
- Processes the START directive to set program name and initial LOCCTR (in hex).
- Defaults starting address to 0 if START is omitted.
- Assigns memory addresses to instructions based on OPTAB size:
    * Format 1: 1 byte (e.g. FIX, FLOAT, NORM)
    * Format 2: 2 bytes (e.g. CLEAR, COMPR, TIXR)
    * Format 3: 3 bytes (e.g. LDA, STA, RSUB)
    * Format 4: 4 bytes (when is_extended is True, e.g. +JSUB)
- Inserts labels into the Symbol Table (SYMTAB) and records duplicate errors.
- Generates IntermediateRecord objects pairing each active line with its LOCCTR.
- Processes the END directive and computes the total program length.
- Skips comments and empty lines.
"""

import re
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

try:
    from src.parser import ParsedLine
    from src.optable import OPTAB
    from src.symtab import SymbolTable, DuplicateSymbolError
    from src.littab import LiteralTable, LiteralEntry
except ImportError:
    from parser import ParsedLine
    from optable import OPTAB
    from symtab import SymbolTable, DuplicateSymbolError
    from littab import LiteralTable, LiteralEntry


MAX_ADDR = 0xFFFFF      # Maximum valid SIC/XE byte address (20-bit address: 1,048,575)
MAX_LOCCTR = 0x100000   # Maximum value LOCCTR can reach (when last allocated byte is 0xFFFFF)
WORD_MIN = -8_388_608   # Minimum 24-bit signed integer value (-2^23)
WORD_MAX = 8_388_607    # Maximum 24-bit signed integer value (2^23 - 1)


@dataclass
class IntermediateRecord:
    """
    Represents an annotated source line or generated literal with its assigned memory address (LOCCTR).
    """
    line_num: int
    locctr: int
    parsed_line: Optional[ParsedLine] = None
    literal_entry: Optional[LiteralEntry] = None

    @property
    def is_literal(self) -> bool:
        """Returns True if this record represents a generated literal constant."""
        return self.literal_entry is not None

    def get_hex_locctr(self, width: int = 5) -> str:
        """Returns the assigned address formatted as an uppercase hexadecimal string."""
        return f"{self.locctr:0{width}X}"

    def to_dict(self) -> Dict[str, Any]:
        """Convenience dictionary representation for debugging."""
        if self.is_literal:
            return {
                "line_num": self.line_num,
                "locctr": self.locctr,
                "hex_locctr": self.get_hex_locctr(),
                "label": "*",
                "operation": self.literal_entry.name,
                "operand": None,
            }
        return {
            "line_num": self.line_num,
            "locctr": self.locctr,
            "hex_locctr": self.get_hex_locctr(),
            "label": self.parsed_line.label if self.parsed_line else None,
            "operation": self.parsed_line.operation if self.parsed_line else None,
            "operand": self.parsed_line.operand if self.parsed_line else None,
        }


@dataclass
class Pass1Result:
    """
    Structured result returned by Pass 1 of the assembler.
    """
    symtab: SymbolTable
    littab: LiteralTable
    intermediate_records: List[IntermediateRecord]
    program_name: Optional[str] = None
    start_address: int = 0
    program_length: int = 0
    errors: List[str] = field(default_factory=list)

    @property
    def is_success(self) -> bool:
        """True if Pass 1 completed without syntax, symbol, or allocation errors."""
        return len(self.errors) == 0


def run_pass1(parsed_lines: List[ParsedLine]) -> Pass1Result:
    """
    Executes Pass 1 on a list of parsed source lines.

    Args:
        parsed_lines: List of ParsedLine objects produced by parser.parse_source().

    Returns:
        Pass1Result containing SYMTAB, LITTAB, intermediate records, and program length.
    """
    symtab = SymbolTable()
    littab = LiteralTable()
    intermediate_records: List[IntermediateRecord] = []
    errors: List[str] = []

    locctr = 0
    start_address = 0
    program_name: Optional[str] = None
    ended = False
    has_start_directive = False
    seen_ordinary_statement = False

    def _allocate_literals(line_num: int) -> None:
        nonlocal locctr
        for entry in littab.get_pending():
            if locctr + entry.length > MAX_LOCCTR:
                errors.append(
                    f"Address overflow on line {line_num}: "
                    f"Literal '{entry.name}' of size {entry.length} at 0x{locctr:05X} "
                    f"exceeds maximum SIC/XE address (0x{MAX_ADDR:05X})."
                )
                break
            littab.assign_address(entry.name, locctr)
            intermediate_records.append(
                IntermediateRecord(line_num=line_num, locctr=locctr, literal_entry=entry)
            )
            locctr += entry.length

    for line in parsed_lines:
        # 1. Skip comments and blank lines
        if line.is_empty or line.is_comment:
            continue

        # Carry forward any syntactic errors detected during parsing
        if not line.is_valid:
            errors.extend(line.errors)

        # Flag any statements appearing after END
        if ended:
            errors.append(f"Unexpected statement after END directive on line {line.line_num}.")
            continue

        # 2. Handle START directive
        if line.is_directive and line.base_mnemonic == "START":
            if has_start_directive:
                errors.append(f"Duplicate START directive on line {line.line_num}.")
                continue
            if seen_ordinary_statement:
                errors.append(
                    f"START directive on line {line.line_num} must appear before ordinary program statements."
                )
                continue

            has_start_directive = True
            start_valid = line.is_valid
            start_addr_val = 0

            if line.operand:
                try:
                    parsed_addr = int(line.operand.strip(), 16)
                    if parsed_addr > MAX_ADDR or parsed_addr < 0:
                        errors.append(
                            f"Starting address 0x{parsed_addr:X} on line {line.line_num} "
                            f"exceeds maximum SIC/XE address (0x{MAX_ADDR:05X})."
                        )
                        start_valid = False
                    else:
                        start_addr_val = parsed_addr
                except ValueError:
                    errors.append(
                        f"Invalid starting address '{line.operand}' on line {line.line_num}."
                    )
                    start_valid = False
            else:
                start_addr_val = 0

            if start_valid:
                start_address = start_addr_val
                locctr = start_address
                program_name = line.label

                # Insert program label into SYMTAB at starting address
                if line.label:
                    try:
                        symtab.insert(line.label, locctr, line.line_num)
                    except DuplicateSymbolError as e:
                        errors.append(str(e))
            else:
                # Invalid START: do not establish invalid start address, do not insert label into SYMTAB
                start_address = 0
                locctr = 0

            intermediate_records.append(
                IntermediateRecord(line_num=line.line_num, locctr=locctr, parsed_line=line)
            )
            continue

        # Non-START line encountered
        seen_ordinary_statement = True

        # 3. Handle END directive
        if line.is_directive and line.base_mnemonic == "END":
            ended = True
            intermediate_records.append(
                IntermediateRecord(line_num=line.line_num, locctr=locctr, parsed_line=line)
            )
            # Allocate any remaining pending literals at END
            _allocate_literals(line.line_num)
            continue

        # 4. Handle LTORG directive
        if line.is_directive and line.base_mnemonic == "LTORG":
            intermediate_records.append(
                IntermediateRecord(line_num=line.line_num, locctr=locctr, parsed_line=line)
            )

            if line.is_valid:
                if line.label:
                    try:
                        symtab.insert(line.label, locctr, line.line_num)
                    except DuplicateSymbolError as e:
                        errors.append(str(e))

                # Allocate all pending literals at LTORG
                _allocate_literals(line.line_num)

            continue

        # 5. Handle Base Register Control Directives: BASE, NOBASE
        if line.is_directive and line.base_mnemonic in ("BASE", "NOBASE"):
            intermediate_records.append(
                IntermediateRecord(line_num=line.line_num, locctr=locctr, parsed_line=line)
            )
            continue

        # 6. Handle Storage & Data Directives: BYTE, WORD, RESB, RESW
        if line.is_directive and line.base_mnemonic in ("BYTE", "WORD", "RESB", "RESW"):
            record_locctr = locctr
            intermediate_records.append(
                IntermediateRecord(line_num=line.line_num, locctr=record_locctr, parsed_line=line)
            )

            if line.is_valid:
                size: Optional[int] = None

                if line.base_mnemonic == "BYTE":
                    # BYTE: C'...' or X'...'; relies on parser validation
                    if line.operand:
                        match = re.fullmatch(r"([CcXx])'(.*)'", line.operand.strip())
                        if match:
                            prefix = match.group(1).upper()
                            content = match.group(2)
                            if prefix == "C":
                                if not content.isascii():
                                    errors.append(
                                        f"Invalid BYTE character constant '{line.operand}' on line {line.line_num}: "
                                        "contains non-ASCII character(s)."
                                    )
                                else:
                                    size = len(content)
                            elif prefix == "X":
                                size = len(content) // 2
                        else:
                            errors.append(
                                f"Invalid BYTE constant format '{line.operand}' on line {line.line_num}."
                            )
                    else:
                        errors.append(f"Missing operand for BYTE directive on line {line.line_num}.")

                elif line.base_mnemonic == "WORD":
                    # WORD: occupies 3 bytes; decimal integers only in range [-8,388,608, 8,388,607]
                    if line.operand is None:
                        errors.append(f"Missing operand for WORD directive on line {line.line_num}.")
                    else:
                        op_str = line.operand.strip()
                        if not re.fullmatch(r"[+-]?\d+", op_str):
                            errors.append(
                                f"Invalid decimal integer '{line.operand}' for WORD directive on line {line.line_num}."
                            )
                        else:
                            try:
                                val = int(op_str, 10)
                                if WORD_MIN <= val <= WORD_MAX:
                                    size = 3
                                else:
                                    errors.append(
                                        f"WORD value {val} on line {line.line_num} out of valid range "
                                        f"({WORD_MIN} through {WORD_MAX})."
                                    )
                            except ValueError:
                                errors.append(
                                    f"Invalid decimal integer '{line.operand}' for WORD directive on line {line.line_num}."
                                )

                elif line.base_mnemonic == "RESB":
                    # RESB: reserves specified bytes; non-negative decimal integers only
                    if line.operand is None:
                        errors.append(f"Missing operand for RESB directive on line {line.line_num}.")
                    else:
                        op_str = line.operand.strip()
                        if not re.fullmatch(r"\+?\d+", op_str):
                            errors.append(
                                f"Invalid operand '{line.operand}' for RESB directive on line {line.line_num}. "
                                "Expected non-negative decimal integer."
                            )
                        else:
                            try:
                                count = int(op_str, 10)
                                if count < 0:
                                    errors.append(
                                        f"Invalid RESB count {count} on line {line.line_num}. Count must be non-negative."
                                    )
                                else:
                                    size = count
                            except ValueError:
                                errors.append(
                                    f"Invalid operand '{line.operand}' for RESB directive on line {line.line_num}."
                                )

                elif line.base_mnemonic == "RESW":
                    # RESW: reserves specified words (each 3 bytes); non-negative decimal integers only
                    if line.operand is None:
                        errors.append(f"Missing operand for RESW directive on line {line.line_num}.")
                    else:
                        op_str = line.operand.strip()
                        if not re.fullmatch(r"\+?\d+", op_str):
                            errors.append(
                                f"Invalid operand '{line.operand}' for RESW directive on line {line.line_num}. "
                                "Expected non-negative decimal integer."
                            )
                        else:
                            try:
                                count = int(op_str, 10)
                                if count < 0:
                                    errors.append(
                                        f"Invalid RESW count {count} on line {line.line_num}. Count must be non-negative."
                                    )
                                else:
                                    size = count * 3
                            except ValueError:
                                errors.append(
                                    f"Invalid operand '{line.operand}' for RESW directive on line {line.line_num}."
                                )

                # If size calculation succeeded:
                if size is not None:
                    if record_locctr + size > MAX_LOCCTR:
                        errors.append(
                            f"Address overflow on line {line.line_num}: "
                            f"Directive {line.base_mnemonic} of size {size} at 0x{record_locctr:05X} "
                            f"exceeds maximum SIC/XE address (0x{MAX_ADDR:05X})."
                        )
                    else:
                        if line.label:
                            try:
                                symtab.insert(line.label, record_locctr, line.line_num)
                            except DuplicateSymbolError as e:
                                errors.append(str(e))
                        locctr += size

            continue

        # 7. Handle Instructions
        if line.is_instruction:
            record_locctr = locctr

            # Keep one intermediate record per instruction line, including invalid instructions
            intermediate_records.append(
                IntermediateRecord(line_num=line.line_num, locctr=record_locctr, parsed_line=line)
            )

            # Only process instruction if line.is_valid is True
            if line.is_valid:
                # 1. Determine instruction size: Format 4 is 4 bytes, otherwise OPTAB size (Formats 1, 2, 3)
                inst_size = 4 if line.is_extended else OPTAB[line.base_mnemonic]["size"]

                
                # 2. Check for address overflow
                if record_locctr + inst_size > MAX_LOCCTR:
                    errors.append(
                        f"Address overflow on line {line.line_num}: "
                        f"Instruction of size {inst_size} at 0x{record_locctr:05X} exceeds maximum SIC/XE address (0x{MAX_ADDR:05X})."
                    )
                else:
                    # 3. Register literal if the instruction uses one
                    literal_valid = True

                    if line.is_literal:
                        try:
                            littab.add(line.operand)
                        except ValueError as e:
                            errors.append(
                                f"Invalid literal '{line.operand}' on line {line.line_num}: {e}"
                            )
                            literal_valid = False

                    # 4. Insert label and advance LOCCTR
                    if literal_valid:
                        if line.label:
                            try:
                                symtab.insert(line.label, record_locctr, line.line_num)
                            except DuplicateSymbolError as e:
                                errors.append(str(e))

                        locctr += inst_size

        elif not line.is_directive:
            # Unknown-operation branch: record intermediate line; do not duplicate error if parser already supplied one in line.errors
            intermediate_records.append(
                IntermediateRecord(line_num=line.line_num, locctr=locctr, parsed_line=line)
            )
            if not line.errors:
                errors.append(
                    f"Unrecognized operation '{line.operation}' on line {line.line_num}."
                )

    # Calculate program length
    program_length = locctr - start_address

    return Pass1Result(
        symtab=symtab,
        littab=littab,
        intermediate_records=intermediate_records,
        program_name=program_name,
        start_address=start_address,
        program_length=program_length,
        errors=errors,
    )
