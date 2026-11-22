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

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

try:
    from src.parser import ParsedLine
    from src.optable import OPTAB
    from src.symtab import SymbolTable, DuplicateSymbolError
    from src.littab import LiteralTable
except ImportError:
    from parser import ParsedLine
    from optable import OPTAB
    from symtab import SymbolTable, DuplicateSymbolError
    from littab import LiteralTable


MAX_ADDR = 0xFFFFF      # Maximum valid SIC/XE byte address (20-bit address: 1,048,575)
MAX_LOCCTR = 0x100000   # Maximum value LOCCTR can reach (when last allocated byte is 0xFFFFF)


@dataclass
class IntermediateRecord:
    """
    Represents an annotated source line with its assigned memory address (LOCCTR).
    """
    line_num: int
    locctr: int
    parsed_line: ParsedLine

    def get_hex_locctr(self, width: int = 5) -> str:
        """Returns the assigned address formatted as an uppercase hexadecimal string."""
        return f"{self.locctr:0{width}X}"

    def to_dict(self) -> Dict[str, Any]:
        """Convenience dictionary representation for debugging."""
        return {
            "line_num": self.line_num,
            "locctr": self.locctr,
            "hex_locctr": self.get_hex_locctr(),
            "label": self.parsed_line.label,
            "operation": self.parsed_line.operation,
            "operand": self.parsed_line.operand,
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
            program_name = line.label

            if line.operand:
                try:
                    start_address = int(line.operand.strip(), 16)
                    if start_address > MAX_ADDR or start_address < 0:
                        errors.append(
                            f"Starting address 0x{start_address:X} on line {line.line_num} "
                            f"exceeds maximum SIC/XE address (0x{MAX_ADDR:05X})."
                        )
                        start_address = 0
                        locctr = 0
                    else:
                        locctr = start_address
                except ValueError:
                    errors.append(
                        f"Invalid starting address '{line.operand}' on line {line.line_num}."
                    )
                    start_address = 0
                    locctr = 0
            else:
                start_address = 0
                locctr = 0

            # Insert program label into SYMTAB at starting address
            if line.label:
                try:
                    symtab.insert(line.label, locctr, line.line_num)
                except DuplicateSymbolError as e:
                    errors.append(str(e))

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
            continue

        # 4. Handle Instructions
        if line.is_instruction:
            record_locctr = locctr

            # Record label into SYMTAB if present
            if line.label:
                try:
                    symtab.insert(line.label, record_locctr, line.line_num)
                except DuplicateSymbolError as e:
                    errors.append(str(e))

            intermediate_records.append(
                IntermediateRecord(line_num=line.line_num, locctr=record_locctr, parsed_line=line)
            )

            # Determine instruction size
            if line.is_extended:
                if line.base_mnemonic in OPTAB:
                    inst_size = 4
                else:
                    errors.append(
                        f"Unrecognized instruction '{line.operation}' on line {line.line_num}."
                    )
                    inst_size = 0
            elif line.base_mnemonic in OPTAB:
                inst_size = OPTAB[line.base_mnemonic]["size"]
            else:
                errors.append(
                    f"Unrecognized instruction '{line.operation}' on line {line.line_num}."
                )
                inst_size = 0

            # Advance LOCCTR only when the overflow check passes
            if inst_size > 0:
                if record_locctr + inst_size > MAX_LOCCTR:
                    errors.append(
                        f"Address overflow on line {line.line_num}: "
                        f"Instruction of size {inst_size} at 0x{record_locctr:05X} exceeds maximum SIC/XE address (0x{MAX_ADDR:05X})."
                    )
                else:
                    locctr += inst_size

        elif not line.is_directive:
            # Neither a directive nor a recognized instruction
            intermediate_records.append(
                IntermediateRecord(line_num=line.line_num, locctr=locctr, parsed_line=line)
            )
            errors.append(
                f"Unrecognized instruction '{line.operation}' on line {line.line_num}."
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
