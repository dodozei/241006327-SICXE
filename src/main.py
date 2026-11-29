"""
main.py - SIC/XE Assembler Driver and CLI

This module coordinates the complete two-pass assembly process:
1. Parses an assembly source file via parser.parse_file().
2. Runs Pass 1 to build SYMTAB, LITTAB, LOCCTR allocation, and intermediate records.
3. If Pass 1 reports errors, prints them and aborts without executing Pass 2.
4. Runs Pass 2 to generate instruction and data object codes and H/T/M/E records.
5. If Pass 2 reports errors, prints them and aborts without writing an object file.
6. Writes the complete object program to a .obj file.
"""

import sys
import argparse
from pathlib import Path

# Safe imports for both direct script execution and package imports
try:
    from src.parser import parse_file
    from src.pass1 import run_pass1, Pass1Result
    from src.pass2 import run_pass2
except ImportError:
    from parser import parse_file
    from pass1 import run_pass1, Pass1Result
    from pass2 import run_pass2


def display_symtab(pass1_result: Pass1Result) -> None:
    """Displays the Symbol Table (SYMTAB) from Pass 1 results."""
    print("========== SYMBOL TABLE ==========")
    print(f"{'Symbol':<12} {'Address'}")
    print("-" * 20)
    for name, entry in pass1_result.symtab.get_all().items():
        print(f"{name:<12} {entry.address:06X}")
    print("==================================")


def display_littab(pass1_result: Pass1Result) -> None:
    """Displays the Literal Table (LITTAB) from Pass 1 results."""
    print("========== LITERAL TABLE ==========")
    all_literals = pass1_result.littab.get_all()
    if not all_literals:
        print("No literals found.")
    else:
        print(f"{'Literal':<16} {'Length':<9} {'Address'}")
        print("-" * 34)
        for name, entry in all_literals.items():
            addr_str = f"{entry.address:06X}" if entry.address is not None else "None"
            print(f"{name:<16} {entry.length:<9} {addr_str}")
    print("==================================")


def display_intermediate_records(pass1_result: Pass1Result) -> None:
    """Displays the LOCCTR and intermediate record information from Pass 1."""
    print("========== LOCCTR / INTERMEDIATE ==========")
    print(f"{'Line':<7} {'Address':<10} {'Label':<10} {'Operation':<12} {'Operand'}")
    print("-" * 50)
    for rec in pass1_result.intermediate_records:
        line_str = str(rec.line_num)
        addr_str = f"{rec.locctr:06X}"
        if rec.is_literal:
            label_str = "*"
            op_str = rec.literal_entry.name if rec.literal_entry else ""
            operand_str = ""
        else:
            p = rec.parsed_line
            label_str = p.label if p and p.label else ""
            op_str = p.operation if p and p.operation else ""
            operand_str = p.operand if p and p.operand else ""

        print(f"{line_str:<7} {addr_str:<10} {label_str:<10} {op_str:<12} {operand_str}")
    print("===========================================")


def assemble(input_file: str, output_file: str | None = None) -> int:
    """
    Assembles a SIC/XE source file into an object file.

    Args:
        input_file: Path to the input assembly source file.
        output_file: Optional path for the output .obj file.
                     Defaults to <input_file>.obj.

    Returns:
        0 on success, 1 on failure.
    """
    src_path = Path(input_file)
    if not src_path.is_file():
        print(f"Error: Input file not found: '{input_file}'", file=sys.stderr)
        return 1

    dest_path = Path(output_file) if output_file else src_path.with_suffix(".obj")

    # 1. Parse source code
    try:
        parsed_lines = parse_file(str(src_path))
    except Exception as e:
        print(f"Error reading source file '{input_file}': {e}", file=sys.stderr)
        return 1

    # 2. Execute Pass 1
    pass1_result = run_pass1(parsed_lines)

    if not pass1_result.is_success:
        print("Pass 1: FAILED", file=sys.stderr)
        # Display available Pass 1 information before exiting
        display_symtab(pass1_result)
        print()
        display_littab(pass1_result)
        print()
        display_intermediate_records(pass1_result)
        print()
        print(f"Pass 1 encountered {len(pass1_result.errors)} error(s):", file=sys.stderr)
        for err in pass1_result.errors:
            print(f"  {err}", file=sys.stderr)
        return 1

    print("Pass 1: SUCCESS")
    print()
    display_symtab(pass1_result)
    print()
    display_littab(pass1_result)
    print()
    display_intermediate_records(pass1_result)
    print()

    # 3. Execute Pass 2
    pass2_result = run_pass2(pass1_result)
    if not pass2_result.is_success:
        print("Pass 2: FAILED", file=sys.stderr)
        print(f"Pass 2 encountered {len(pass2_result.errors)} error(s):", file=sys.stderr)
        for err in pass2_result.errors:
            print(f"  {err}", file=sys.stderr)
        return 1

    print("Pass 2: SUCCESS")
    print()

    # 4. Write generated object program
    try:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        object_program_text = pass2_result.get_object_program(delimiter="\n") + "\n"
        dest_path.write_text(object_program_text, encoding="utf-8")
    except Exception as e:
        print(f"Error writing object file '{dest_path}': {e}", file=sys.stderr)
        return 1

    print(f"Assembly successful. Object program written to: {dest_path}")
    return 0


def main():
    """CLI entry point for the SIC/XE assembler."""
    parser = argparse.ArgumentParser(description="SIC/XE Two-Pass Assembler")
    parser.add_argument("source", help="Path to the SIC/XE assembly source file (.asm)")
    parser.add_argument("-o", "--output", help="Path to the output object file (.obj)", default=None)

    args = parser.parse_args()
    exit_code = assemble(args.source, args.output)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
