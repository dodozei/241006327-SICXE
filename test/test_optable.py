"""
test_optable.py - Developmental Tests for SIC/XE Operation Table (OPTAB)
"""

import sys
import os

# Add src to module path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from optable import OPTAB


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

    print("=" * 65)
    print("DEVELOPMENTAL TEST SUITE: SIC/XE OPTAB")
    print("=" * 65)

    # -------------------------------------------------------------
    # 1. Total Instruction Count Verification
    # -------------------------------------------------------------
    print("\n--- Test 1: Total Instruction Count in OPTAB ---")
    assert_test(len(OPTAB) == 43, f"OPTAB contains 43 instructions (got {len(OPTAB)})")

    # -------------------------------------------------------------
    # 2. Format 2 Instruction Verification
    # -------------------------------------------------------------
    print("\n--- Test 2: Format 2 Instructions Verification ---")
    expected_format2 = {
        "ADDR":   {"opcode": "90", "size": 2, "operand": "r,r"},
        "COMPR":  {"opcode": "A0", "size": 2, "operand": "r,r"},
        "DIVR":   {"opcode": "9C", "size": 2, "operand": "r,r"},
        "MULR":   {"opcode": "98", "size": 2, "operand": "r,r"},
        "RMO":    {"opcode": "AC", "size": 2, "operand": "r,r"},
        "SUBR":   {"opcode": "94", "size": 2, "operand": "r,r"},
        "TIXR":   {"opcode": "B8", "size": 2, "operand": "r"},
        "CLEAR":  {"opcode": "B4", "size": 2, "operand": "r"},
        "SHIFTL": {"opcode": "A4", "size": 2, "operand": "r,n"},
        "SHIFTR": {"opcode": "A8", "size": 2, "operand": "r,n"},
        "SVC":    {"opcode": "B0", "size": 2, "operand": "n"},
    }

    for mnemonic, expected_info in expected_format2.items():
        assert_test(mnemonic in OPTAB, f"Mnemonic '{mnemonic}' present in OPTAB")
        actual_info = OPTAB.get(mnemonic, {})
        assert_test(actual_info.get("opcode") == expected_info["opcode"],
                    f"  {mnemonic} opcode is {expected_info['opcode']} (got {actual_info.get('opcode')})")
        assert_test(actual_info.get("size") == 2,
                    f"  {mnemonic} size is 2 (got {actual_info.get('size')})")
        assert_test(actual_info.get("operand") == expected_info["operand"],
                    f"  {mnemonic} operand is '{expected_info['operand']}' (got {actual_info.get('operand')})")

    # -------------------------------------------------------------
    # 3. Format 3/4 Instructions Spot Check
    # -------------------------------------------------------------
    print("\n--- Test 3: Existing Format 3/4 Instructions Intact ---")
    sample_format3 = {
        "ADD":  {"opcode": "18", "size": 3, "operand": "m"},
        "LDA":  {"opcode": "00", "size": 3, "operand": "m"},
        "STA":  {"opcode": "0C", "size": 3, "operand": "m"},
        "RSUB": {"opcode": "4C", "size": 3, "operand": None},
    }
    for mnemonic, expected_info in sample_format3.items():
        assert_test(mnemonic in OPTAB, f"Existing instruction '{mnemonic}' intact in OPTAB")
        actual_info = OPTAB.get(mnemonic, {})
        assert_test(actual_info.get("opcode") == expected_info["opcode"] and actual_info.get("size") == 3,
                    f"  {mnemonic} maintains opcode {expected_info['opcode']} and size 3")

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
