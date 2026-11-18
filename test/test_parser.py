"""
test_parser.py - Developmental Tests for SIC/XE Source Code Parser
"""

import sys
import os

# Add src to Python search path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from parser import parse_line, parse_source, ParsedLine


def run_tests():
    total_passed = 0
    total_failed = 0

    def assert_test(condition, test_name, details=""):
        nonlocal total_passed, total_failed
        if condition:
            print(f"  [PASS] {test_name}")
            total_passed += 1
        else:
            print(f"  [FAIL] {test_name} - {details}")
            total_failed += 1

    print("=" * 70)
    print("DEVELOPMENTAL TEST SUITE: SIC/XE SOURCE CODE PARSER")
    print("=" * 70)

    # -------------------------------------------------------------
    # 1. Labels vs No Labels
    # -------------------------------------------------------------
    print("\n--- Test Group 1: Lines With and Without Labels ---")
    line1 = parse_line("COPY    START   1000", line_num=1)
    assert_test(line1.label == "COPY" and line1.operation == "START" and line1.operand == "1000",
                "Line with label parsed correctly (COPY START 1000)", f"Got: {line1.to_dict()}")

    line2 = parse_line("        FIRST   STL     RETADR", line_num=2)
    # Starts with whitespace -> no label, operation is FIRST (or invalid) unless properly formatted
    # Standard format: no label has leading whitespace
    line2_nolabel = parse_line("        STL     RETADR", line_num=2)
    assert_test(line2_nolabel.label is None and line2_nolabel.operation == "STL" and line2_nolabel.operand == "RETADR",
                "Line without label parsed correctly (        STL     RETADR)")

    line3_rsub = parse_line("        RSUB", line_num=3)
    assert_test(line3_rsub.label is None and line3_rsub.operation == "RSUB" and line3_rsub.operand is None,
                "Instruction without operand (RSUB)")

    # -------------------------------------------------------------
    # 2. Extended Format 4 Instructions (+INSTRUCTION)
    # -------------------------------------------------------------
    print("\n--- Test Group 2: Extended Instructions (+JSUB, +STX) ---")
    ext1 = parse_line("CLOOP   +JSUB   RDREC", line_num=4)
    assert_test(ext1.is_extended and ext1.base_mnemonic == "JSUB" and ext1.is_instruction,
                "Extended instruction detected: +JSUB")
    assert_test(ext1.label == "CLOOP" and ext1.operand == "RDREC",
                "Label and operand extracted correctly for +JSUB")

    ext2 = parse_line("        +STX    LENGTH", line_num=5)
    assert_test(ext2.is_extended and ext2.base_mnemonic == "STX" and ext2.label is None,
                "Extended instruction without label: +STX")

    # -------------------------------------------------------------
    # 3. Addressing Modes Preservation (#, @, ,X)
    # -------------------------------------------------------------
    print("\n--- Test Group 3: Addressing Modes Detection ---")
    # Immediate (#)
    imm = parse_line("        COMP    #0", line_num=6)
    assert_test(imm.addressing_mode == "IMMEDIATE" and imm.operand == "#0" and not imm.has_index,
                "Immediate addressing detected (#0)")

    # Indirect (@)
    ind = parse_line("        +STX    @RETADR", line_num=7)
    assert_test(ind.addressing_mode == "INDIRECT" and ind.operand == "@RETADR" and not ind.has_index,
                "Indirect addressing detected (@RETADR)")

    # Indexed (,X) without space
    idx1 = parse_line("        LDCH    BUFFER,X", line_num=8)
    assert_test(idx1.addressing_mode == "INDEXED" and idx1.has_index and idx1.operand == "BUFFER,X",
                "Indexed addressing detected (BUFFER,X)")

    # Indexed (,X) with space
    idx2 = parse_line("        STCH    BUFFER, X", line_num=9)
    assert_test(idx2.addressing_mode == "INDEXED" and idx2.has_index and idx2.operand == "BUFFER,X",
                "Indexed addressing normalized with space (BUFFER, X -> BUFFER,X)")

    # Simple / Direct
    sim = parse_line("        LDA     FIVE", line_num=10)
    assert_test(sim.addressing_mode == "SIMPLE" and sim.operand == "FIVE",
                "Simple direct addressing detected (LDA FIVE)")

    # Literals (=)
    lit = parse_line("        LDA     =C'EOF'", line_num=11)
    assert_test(lit.is_literal and lit.operand == "=C'EOF'",
                "Literal operand detected (=C'EOF')")

    # Format 2 Register Instructions with Register X (Regression: Must NOT be indexed!)
    f2_compr_space = parse_line("        COMPR   A, X")
    assert_test(f2_compr_space.operand == "A,X" and not f2_compr_space.has_index and f2_compr_space.addressing_mode != "INDEXED",
                "COMPR A, X is NOT indexed (has_index=False, addressing_mode!=INDEXED)")

    f2_compr_nospace = parse_line("        COMPR   A,X")
    assert_test(f2_compr_nospace.operand == "A,X" and not f2_compr_nospace.has_index and f2_compr_nospace.addressing_mode == "NONE",
                "COMPR A,X has addressing_mode='NONE'")

    f2_rmo = parse_line("        RMO     S, X")
    assert_test(f2_rmo.operand == "S,X" and not f2_rmo.has_index and f2_rmo.addressing_mode == "NONE",
                "RMO S, X is NOT indexed (has_index=False)")

    f2_clear = parse_line("        CLEAR   X")
    assert_test(f2_clear.operand == "X" and not f2_clear.has_index and f2_clear.addressing_mode == "NONE",
                "CLEAR X is NOT indexed (addressing_mode='NONE')")

    f2_tixr = parse_line("        TIXR    T")
    assert_test(f2_tixr.operand == "T" and not f2_tixr.has_index and f2_tixr.addressing_mode == "NONE",
                "TIXR T has addressing_mode='NONE'")

    # -------------------------------------------------------------
    # 4. Assembler Directives Recognition (All 9)
    # -------------------------------------------------------------
    print("\n--- Test Group 4: All 9 Assembler Directives ---")
    directives_samples = [
        ("COPY    START   1000", "START"),
        ("        END     FIRST", "END"),
        ("EOF     BYTE    C'EOF'", "BYTE"),
        ("FIVE    WORD    5", "WORD"),
        ("BUFFER  RESB    4096", "RESB"),
        ("MAXLEN  RESW    1", "RESW"),
        ("        BASE    LENGTH", "BASE"),
        ("        NOBASE", "NOBASE"),
        ("        LTORG", "LTORG"),
    ]
    for src, expected_dir in directives_samples:
        p = parse_line(src)
        assert_test(p.is_directive and p.base_mnemonic == expected_dir and not p.is_instruction,
                    f"Directive recognized: {expected_dir} (is_directive={p.is_directive})")

    # -------------------------------------------------------------
    # 5. Comments and Blank Lines Handling
    # -------------------------------------------------------------
    print("\n--- Test Group 5: Comments and Blank Lines ---")
    full_comment = parse_line(". This is a full comment line", line_num=12)
    assert_test(full_comment.is_comment and full_comment.comment == ". This is a full comment line",
                "Full line comment parsed correctly")

    empty_line = parse_line("    \t    \n", line_num=13)
    assert_test(empty_line.is_empty and empty_line.label is None,
                "Blank line with spaces and tabs detected as empty")

    inline_comment = parse_line("        LDA     LENGTH          . load record length", line_num=14)
    assert_test(inline_comment.operand == "LENGTH" and inline_comment.comment == ". load record length",
                "Inline comment stripped from operand and preserved")

    dot_in_quotes = parse_line("DOTBYTE BYTE    C'A.B'", line_num=15)
    assert_test(dot_in_quotes.operand == "C'A.B'" and dot_in_quotes.comment is None,
                "Period inside quoted literal (C'A.B') NOT treated as comment")

    # -------------------------------------------------------------
    # 6. Unknown Operations and Malformed Lines
    # -------------------------------------------------------------
    print("\n--- Test Group 6: Error Detection and Malformed Lines ---")
    # Unknown operation
    unk = parse_line("        BOGUSOP VALUE", line_num=16)
    assert_test(not unk.is_valid and any("Unknown operation" in e for e in unk.errors),
                "Detected unknown operation (BOGUSOP)")

    # Extended directive (+START is invalid)
    ext_dir = parse_line("PROG    +START  1000", line_num=17)
    assert_test(not ext_dir.is_valid and any("cannot be used with extended" in e for e in ext_dir.errors),
                "Rejected extended directive (+START)")

    # Extended Format 2 (+CLEAR is invalid in SIC/XE)
    ext_fmt2 = parse_line("        +CLEAR  A", line_num=18)
    assert_test(not ext_fmt2.is_valid and any("cannot be extended" in e for e in ext_fmt2.errors),
                "Rejected extended Format 2 instruction (+CLEAR)")

    # Missing operand for instruction that requires one
    miss_op = parse_line("        LDA", line_num=19)
    assert_test(not miss_op.is_valid and any("requires an operand" in e for e in miss_op.errors),
                "Detected missing operand for LDA")

    # RSUB with illegal operand
    rsub_err = parse_line("        RSUB    EXTRA", line_num=20)
    assert_test(not rsub_err.is_valid and any("does not take an operand" in e for e in rsub_err.errors),
                "Detected illegal operand on RSUB")

    # Invalid addressing: Immediate + Indexed (#3,X)
    bad_addr = parse_line("        LDA     #3,X", line_num=21)
    assert_test(not bad_addr.is_valid and any("Immediate addressing cannot be indexed" in e for e in bad_addr.errors),
                "Detected invalid addressing mode combination (#3,X)")

    # Unclosed quote
    unclosed = parse_line("        BYTE    C'UNCLOSED", line_num=22)
    assert_test(not unclosed.is_valid and any("unclosed quote" in e for e in unclosed.errors),
                "Detected unclosed quote in BYTE operand")

    # -------------------------------------------------------------
    # 7. Complete Program Parsing Test
    # -------------------------------------------------------------
    print("\n--- Test Group 7: Full Program Parsing ---")
    sample_program = """\
. Program: COPYFILE
COPY    START   1000
FIRST   STL     RETADR          . Save return address
CLOOP   +JSUB   RDREC
        LDA     LENGTH
        COMP    #0              . Check for EOF (length 0)
        JEQ     ENDFIL
        +STX    @LENGTH
        LDCH    BUFFER,X
        CLEAR   X
        RSUB
RETADR  RESW    1
LENGTH  RESW    1
BUFFER  RESB    4096
EOF     BYTE    C'EOF'
        BASE    LENGTH
        NOBASE
        LTORG
ENDFIL  END     FIRST
"""
    parsed_lines = parse_source(sample_program)
    assert_test(len(parsed_lines) == 19, f"Full program parsed all 19 lines (got {len(parsed_lines)})")

    valid_lines = [p for p in parsed_lines if p.is_valid]
    assert_test(len(valid_lines) == 19, "All 19 lines in standard sample program are valid without errors")

    directives_count = sum(1 for p in parsed_lines if p.is_directive)
    instructions_count = sum(1 for p in parsed_lines if p.is_instruction)
    comment_count = sum(1 for p in parsed_lines if p.is_comment)

    assert_test(directives_count == 9, f"Found 9 directives in program (got {directives_count})")
    assert_test(instructions_count == 9, f"Found 9 instructions in program (got {instructions_count})")
    assert_test(comment_count == 1, f"Found 1 full-line comment in program (got {comment_count})")

    # -------------------------------------------------------------
    # Summary
    # -------------------------------------------------------------
    print("\n" + "=" * 70)
    print(f"FINAL RESULT: {total_passed} PASSED, {total_failed} FAILED")
    print("=" * 70)

    if total_failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    run_tests()
