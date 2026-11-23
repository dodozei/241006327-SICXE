"""
test_pass1.py - Focused Developmental Tests for SIC/XE Pass 1 (Stage 1)

Verifies:
1. Case 1: START directive with hex address and Format 1 instruction (size 1).
2. Case 2: Format 2 instructions (size 2).
3. Case 3: Format 3 (size 3) and extended Format 4 (size 4) instructions.
4. Case 4: Default starting address 0 (when START absent), SYMTAB label insertion,
           duplicate symbol detection, and program length calculation.
"""

import sys
import os

# Ensure src is in module path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from parser import parse_source
from pass1 import run_pass1, IntermediateRecord, Pass1Result


def run_tests():
    total_passed = 0
    total_failed = 0

    def assert_test(condition, test_name, details=""):
        nonlocal total_passed, total_failed
        if condition:
            print(f"  [PASS] {test_name}")
            total_passed += 1
        else:
            print(f"  [FAIL] {test_name}" + (f" - {details}" if details else ""))
            total_failed += 1

    print("=" * 65)
    print("DEVELOPMENTAL TEST SUITE: SIC/XE PASS 1 (STAGE 1)")
    print("=" * 65)

    # -------------------------------------------------------------
    # Case 1: START Directive & Format 1 Instructions (Size 1)
    # -------------------------------------------------------------
    print("\n--- Case 1: START (Hex Address) & Format 1 (Size 1) ---")
    src1 = """\
PROG1   START   1000
        FIX
        FLOAT
        HIO
        END     PROG1
"""
    p1 = run_pass1(parse_source(src1))
    assert_test(p1.is_success, "Pass 1 succeeded with no errors")
    assert_test(p1.program_name == "PROG1", f"Program name is 'PROG1' (got {p1.program_name})")
    assert_test(p1.start_address == 0x1000, f"Starting address is 0x1000 (got {hex(p1.start_address)})")
    
    # Check intermediate records LOCCTR
    # Line 1: START @ 0x1000
    # Line 2: FIX @ 0x1000 (size 1) -> advances to 0x1001
    # Line 3: FLOAT @ 0x1001 (size 1) -> advances to 0x1002
    # Line 4: HIO @ 0x1002 (size 1) -> advances to 0x1003
    # Line 5: END @ 0x1003
    recs1 = p1.intermediate_records
    assert_test(len(recs1) == 5, f"5 intermediate records created (got {len(recs1)})")
    assert_test(recs1[0].locctr == 0x1000, f"START address is 0x1000 (got {recs1[0].get_hex_locctr()})")
    assert_test(recs1[1].locctr == 0x1000, f"FIX assigned address 0x1000 (got {recs1[1].get_hex_locctr()})")
    assert_test(recs1[2].locctr == 0x1001, f"FLOAT assigned address 0x1001 (got {recs1[2].get_hex_locctr()})")
    assert_test(recs1[3].locctr == 0x1002, f"HIO assigned address 0x1002 (got {recs1[3].get_hex_locctr()})")
    assert_test(recs1[4].locctr == 0x1003, f"END assigned address 0x1003 (got {recs1[4].get_hex_locctr()})")
    assert_test(p1.program_length == 3, f"Program length is 3 bytes (got {p1.program_length})")

    # -------------------------------------------------------------
    # Case 2: Format 2 Instructions (Size 2)
    # -------------------------------------------------------------
    print("\n--- Case 2: Format 2 Instructions (Size 2) ---")
    src2 = """\
PROG2   START   2000
        CLEAR   X
        COMPR   A,S
        TIXR    T
        END
"""
    p2 = run_pass1(parse_source(src2))
    assert_test(p2.is_success, "Pass 1 succeeded with no errors")
    recs2 = p2.intermediate_records
    # CLEAR X @ 0x2000 (size 2) -> 0x2002
    # COMPR A,S @ 0x2002 (size 2) -> 0x2004
    # TIXR T @ 0x2004 (size 2) -> 0x2006
    # END @ 0x2006
    assert_test(recs2[1].locctr == 0x2000, f"CLEAR X assigned address 0x2000 (got {recs2[1].get_hex_locctr()})")
    assert_test(recs2[2].locctr == 0x2002, f"COMPR A,S assigned address 0x2002 (got {recs2[2].get_hex_locctr()})")
    assert_test(recs2[3].locctr == 0x2004, f"TIXR T assigned address 0x2004 (got {recs2[3].get_hex_locctr()})")
    assert_test(recs2[4].locctr == 0x2006, f"END assigned address 0x2006 (got {recs2[4].get_hex_locctr()})")
    assert_test(p2.program_length == 6, f"Program length is 6 bytes (got {p2.program_length})")

    # -------------------------------------------------------------
    # Case 3: Format 3 (Size 3) & Format 4 Extended (Size 4)
    # -------------------------------------------------------------
    print("\n--- Case 3: Format 3 (Size 3) & Format 4 (Size 4) ---")
    src3 = """\
PROG3   START   0
        LDA     ALPHA
        +JSUB   BETA
        STA     GAMMA
        END
"""
    p3 = run_pass1(parse_source(src3))
    assert_test(p3.is_success, "Pass 1 succeeded with no errors")
    recs3 = p3.intermediate_records
    # LDA ALPHA @ 0x0000 (size 3) -> 0x0003
    # +JSUB BETA @ 0x0003 (size 4) -> 0x0007
    # STA GAMMA @ 0x0007 (size 3) -> 0x000A
    # END @ 0x000A (10)
    assert_test(recs3[1].locctr == 0, f"LDA assigned address 0x0000 (got {recs3[1].get_hex_locctr()})")
    assert_test(recs3[2].locctr == 3, f"+JSUB assigned address 0x0003 (got {recs3[2].get_hex_locctr()})")
    assert_test(recs3[3].locctr == 7, f"STA assigned address 0x0007 (got {recs3[3].get_hex_locctr()})")
    assert_test(recs3[4].locctr == 10, f"END assigned address 0x000A (got {recs3[4].get_hex_locctr()})")
    assert_test(p3.program_length == 10, f"Program length is 10 bytes (got {p3.program_length})")

    # -------------------------------------------------------------
    # Case 4: Default Start 0, SYMTAB Insertion, Duplicate Label
    # -------------------------------------------------------------
    print("\n--- Case 4: Default Start 0, SYMTAB, Duplicate Label ---")
    src4 = """\
. Comment line before start
FIRST   LDA     ALPHA
SECOND  CLEAR   X
FIRST   STA     BETA
        END
"""
    p4 = run_pass1(parse_source(src4))
    # Starting address defaults to 0
    assert_test(p4.start_address == 0, f"Default start address is 0 (got {p4.start_address})")
    assert_test(p4.program_name is None, "Program name is None when START absent")
    
    # SYMTAB should have FIRST at 0, SECOND at 3
    assert_test(p4.symtab.lookup("FIRST") == 0, f"FIRST in SYMTAB at 0 (got {p4.symtab.lookup('FIRST')})")
    assert_test(p4.symtab.lookup("SECOND") == 3, f"SECOND in SYMTAB at 3 (got {p4.symtab.lookup('SECOND')})")
    
    # Duplicate label error should be recorded
    assert_test(not p4.is_success, "Pass 1 flags duplicate symbol error")
    assert_test(any("duplicate symbol" in e.lower() for e in p4.errors),
                "Errors list identifies duplicate symbol error")
    
    # Total program length: FIRST(3) + SECOND(2) + STA(3) = 8 bytes
    assert_test(p4.program_length == 8, f"Program length is 8 bytes (got {p4.program_length})")

    # -------------------------------------------------------------
    # Summary
    # -------------------------------------------------------------
    print("\n" + "=" * 65)
    print(f"FINAL RESULT: {total_passed} PASSED, {total_failed} FAILED")
    print("=" * 65)

    if total_failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    run_tests()
