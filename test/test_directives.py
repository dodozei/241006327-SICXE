"""
test_directives.py - Verification for SIC/XE Assembler Directives
"""

import sys
import os

# Add src folder to module search path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from directives import DIRECTIVES, DIRECTIVE_NAMES, is_directive, get_directive_info


def test_directives():
    required_nine = [
        "START",
        "END",
        "BYTE",
        "WORD",
        "RESB",
        "RESW",
        "BASE",
        "NOBASE",
        "LTORG",
    ]

    print("=" * 60)
    print("SIC/XE Directives Verification Test")
    print("=" * 60)

    # 1. Verify exact count
    print(f"Total directives defined in table: {len(DIRECTIVES)}")
    assert len(DIRECTIVES) == 9, f"Expected 9 directives, found {len(DIRECTIVES)}"

    # 2. Verify all nine required directives are present and recognized
    print("\nChecking recognition of all 9 required directives:")
    for directive in required_nine:
        info = get_directive_info(directive)
        recognized = is_directive(directive)
        recognized_lower = is_directive(directive.lower())

        assert recognized, f"Directive '{directive}' was NOT recognized!"
        assert recognized_lower, f"Lowercase directive '{directive.lower()}' was NOT recognized!"
        assert info is not None, f"No metadata found for '{directive}'!"

        print(f"  [PASS] {directive:<8} -> Category: {info['category']:<22} | Operand: {str(info['has_operand']):<5}")

    # 3. Verify non-directives (e.g. opcodes or random names) are NOT identified as directives
    print("\nChecking non-directive rejection (e.g. opcodes, random words):")
    non_directives = ["LDA", "ADD", "RSUB", "COMP", "XYZ", "NOT_A_DIRECTIVE"]
    for item in non_directives:
        assert not is_directive(item), f"'{item}' should NOT be recognized as a directive!"
        print(f"  [PASS] Rejected non-directive: {item}")

    print("\n" + "=" * 60)
    print("ALL TESTS PASSED: All 9 directives are recognized and validated!")
    print("=" * 60)


if __name__ == "__main__":
    test_directives()
