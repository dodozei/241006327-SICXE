"""
test_symtab.py - Developmental Tests for SIC/XE Symbol Table (SYMTAB)
"""

import sys
import os

# Add src to module path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from symtab import SymbolTable, SymbolEntry, DuplicateSymbolError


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
    print("DEVELOPMENTAL TEST SUITE: SIC/XE SYMBOL TABLE (SYMTAB)")
    print("=" * 65)

    symtab = SymbolTable()

    # -------------------------------------------------------------
    # 1. Inserting a Symbol
    # -------------------------------------------------------------
    print("\n--- Test 1: Inserting a Symbol ---")
    entry = symtab.insert("FIRST", address=0x1000, line_num=2)
    assert_test(entry.name == "FIRST", "Symbol name matches inserted name ('FIRST')")
    assert_test(entry.address == 4096, "Symbol address stored internally as integer (0x1000 = 4096)")
    assert_test(entry.line_num == 2, "Symbol source line number recorded (2)")
    assert_test(entry.get_hex_address() == "1000", "Hex address formatted correctly ('1000')")
    assert_test(len(symtab) == 1, "Table size is 1 after insertion")

    # -------------------------------------------------------------
    # 2. Looking Up an Existing Symbol
    # -------------------------------------------------------------
    print("\n--- Test 2: Looking Up an Existing Symbol ---")
    # Lookup using exact case
    addr = symtab.lookup("FIRST")
    assert_test(addr == 0x1000, f"Lookup 'FIRST' returned 0x1000 (got {addr})")

    # Lookup is case-insensitive
    addr_lower = symtab.lookup("first")
    assert_test(addr_lower == 0x1000, "Lookup 'first' (lowercase) is case-insensitive")

    # Full entry lookup
    full_entry = symtab.get_entry("FIRST")
    assert_test(full_entry is not None and full_entry.line_num == 2, "get_entry retrieves complete SymbolEntry")

    # Check existence methods
    assert_test(symtab.exists("FIRST"), "exists('FIRST') returns True")
    assert_test("FIRST" in symtab, "Python 'in' operator ('FIRST' in symtab) returns True")

    # -------------------------------------------------------------
    # 3. Looking Up a Nonexistent Symbol
    # -------------------------------------------------------------
    print("\n--- Test 3: Looking Up a Nonexistent Symbol ---")
    non_existent = symtab.lookup("NONEXISTENT")
    assert_test(non_existent is None, "lookup('NONEXISTENT') returns None")

    assert_test(not symtab.exists("NONEXISTENT"), "exists('NONEXISTENT') returns False")
    assert_test("NONEXISTENT" not in symtab, "'NONEXISTENT' not in symtab returns True")
    assert_test(symtab.get_entry("NONEXISTENT") is None, "get_entry('NONEXISTENT') returns None")

    # -------------------------------------------------------------
    # 4. Detecting Duplicate Symbols
    # -------------------------------------------------------------
    print("\n--- Test 4: Detecting Duplicate Symbols ---")
    caught_duplicate = False
    error_message = ""
    try:
        # Attempt to insert 'FIRST' again on line 15 with a different address
        symtab.insert("FIRST", address=0x1030, line_num=15)
    except DuplicateSymbolError as e:
        caught_duplicate = True
        error_message = str(e)
        assert_test(e.symbol == "FIRST", "Exception identifies duplicate symbol name")
        assert_test(e.line_num == 15, "Exception identifies new duplicate line number (15)")
        assert_test(e.original_line_num == 2, "Exception identifies original line number (2)")
        assert_test(e.address == 0x1000, "Exception includes original symbol address (0x1000)")

    assert_test(caught_duplicate, "Inserting duplicate symbol raised DuplicateSymbolError")
    print(f"    Sample error message: {error_message}")

    # Case-insensitive duplicate detection (e.g. 'first')
    caught_lower_dup = False
    try:
        symtab.insert("first", address=0x2000, line_num=20)
    except DuplicateSymbolError:
        caught_lower_dup = True
    assert_test(caught_lower_dup, "Inserting lowercase duplicate ('first') is also rejected")

    # Table size must remain 1 after rejected insertions
    assert_test(len(symtab) == 1, "Table size remains 1 after duplicate rejections")

    # -------------------------------------------------------------
    # 5. Storing Multiple Symbols with Different Addresses
    # -------------------------------------------------------------
    print("\n--- Test 5: Storing Multiple Symbols with Different Addresses ---")
    # Insert multiple symbols using both integer and hex string inputs
    symtab.insert("CLOOP", address=0x1003, line_num=4)
    symtab.insert("ENDFIL", address="1015", line_num=8)      # Passed as hex string "1015"
    symtab.insert("RETADR", address="0x1033", line_num=12)   # Passed as "0x1033"
    symtab.insert("LENGTH", address=0x1036, line_num=13)
    symtab.insert("BUFFER", address=0x1039, line_num=14)

    assert_test(len(symtab) == 6, f"Table contains 6 symbols (got {len(symtab)})")

    # Verify each address
    expected_addresses = {
        "FIRST": 0x1000,
        "CLOOP": 0x1003,
        "ENDFIL": 0x1015,
        "RETADR": 0x1033,
        "LENGTH": 0x1036,
        "BUFFER": 0x1039,
    }

    all_addresses_correct = True
    for sym_name, expected_addr in expected_addresses.items():
        actual_addr = symtab.lookup(sym_name)
        if actual_addr != expected_addr:
            all_addresses_correct = False
            print(f"    Mismatch for {sym_name}: expected {hex(expected_addr)}, got {hex(actual_addr) if actual_addr else None}")

    assert_test(all_addresses_correct, "All 6 symbols resolve to their correct integer addresses")

    # Test retrieval of all symbols
    all_symbols = symtab.get_all()
    assert_test(set(all_symbols.keys()) == set(expected_addresses.keys()), "get_all() retrieves all stored symbols")

    all_hex = symtab.get_all_hex_addresses()
    assert_test(all_hex["ENDFIL"] == "1015", f"Hex address for ENDFIL is '1015' (got {all_hex['ENDFIL']})")
    assert_test(all_hex["BUFFER"] == "1039", f"Hex address for BUFFER is '1039' (got {all_hex['BUFFER']})")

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
