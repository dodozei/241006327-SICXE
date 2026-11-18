"""
test_littab.py - Developmental Tests for SIC/XE Literal Table (LITTAB)

Tests are written BEFORE the implementation (TDD / test-first).
All tests are expected to FAIL until src/littab.py is created.

Design assumptions for LiteralTable:
  - A literal is identified by its full spelling, e.g. "=C'EOF'" or "=X'05'".
  - Identical spellings are stored only once (deduplication).
  - Each entry records: name, length (bytes), address (None until allocated).
  - get_pending() returns all entries whose address has not been assigned yet.
  - assign_address(name, address) sets the address for the named literal entry.
  - Allocated entries are excluded from get_pending().
  - Length is computed from the literal spelling:
      =C'...' -> len(content) bytes
      =X'...' -> len(content) // 2 bytes
"""

import sys
import os

# Add src to module path so the tests run from both the repo root and the
# test/ directory without needing an installed package.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

try:
    from littab import LiteralTable, LiteralEntry
except ImportError:
    LiteralTable = None
    LiteralEntry = None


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
    print("DEVELOPMENTAL TEST SUITE: SIC/XE LITERAL TABLE (LITTAB)")
    print("=" * 65)

    # ------------------------------------------------------------------
    # Guard: module must be importable before any test can run
    # ------------------------------------------------------------------
    if LiteralTable is None:
        print("\n  [FAIL] Cannot import LiteralTable from src/littab.py")
        print("         All tests will be skipped until the module is created.")
        print(f"\n{'=' * 65}")
        print("FINAL RESULT: 0 PASSED, 1 FAILED (import error)")
        print("=" * 65)
        sys.exit(1)

    # ------------------------------------------------------------------
    # Test 1: Adding a character literal  =C'EOF'
    # ------------------------------------------------------------------
    print("\n--- Test 1: Adding a Character Literal (=C'EOF') ---")

    lt1 = LiteralTable()
    entry = lt1.add("=C'EOF'")

    assert_test(entry is not None, "add() returns a LiteralEntry object")
    assert_test(isinstance(entry, LiteralEntry), "returned object is a LiteralEntry instance")
    assert_test(entry.name == "=C'EOF'", f"entry.name is \"=C'EOF'\" (got {entry.name!r})")
    assert_test(len(lt1) == 1, f"table size is 1 after adding one literal (got {len(lt1)})")

    # ------------------------------------------------------------------
    # Test 2: Adding a hexadecimal literal  =X'05'
    # ------------------------------------------------------------------
    print("\n--- Test 2: Adding a Hexadecimal Literal (=X'05') ---")

    lt2 = LiteralTable()
    entry2 = lt2.add("=X'05'")

    assert_test(entry2 is not None, "add() returns a LiteralEntry for hex literal")
    assert_test(entry2.name == "=X'05'", f"entry.name is \"=X'05'\" (got {entry2.name!r})")
    assert_test(len(lt2) == 1, f"table size is 1 after adding one hex literal (got {len(lt2)})")

    # ------------------------------------------------------------------
    # Test 3: Duplicate literal is not added a second time
    # ------------------------------------------------------------------
    print("\n--- Test 3: Duplicate Literal Reuse (identical spelling) ---")

    lt3 = LiteralTable()
    lt3.add("=C'EOF'")
    second = lt3.add("=C'EOF'")   # Same spelling — must NOT create a new entry

    assert_test(len(lt3) == 1,
                f"table size remains 1 after duplicate add (got {len(lt3)})")
    assert_test(second is not None,
                "second add() call still returns an entry (not None)")
    assert_test(second.name == "=C'EOF'",
                "returned entry for duplicate has the correct name")

    # ------------------------------------------------------------------
    # Test 4: Literal length calculation
    # ------------------------------------------------------------------
    print("\n--- Test 4: Literal Length Calculation ---")

    lt4 = LiteralTable()
    eof_entry   = lt4.add("=C'EOF'")    # 3 chars -> 3 bytes
    x05_entry   = lt4.add("=X'05'")     # 1 hex pair -> 1 byte
    f1a0_entry  = lt4.add("=X'F1A0'")   # 2 hex pairs -> 2 bytes

    assert_test(eof_entry.length == 3,
                f"=C'EOF' length is 3 bytes (got {eof_entry.length})")
    assert_test(x05_entry.length == 1,
                f"=X'05' length is 1 byte (got {x05_entry.length})")
    assert_test(f1a0_entry.length == 2,
                f"=X'F1A0' length is 2 bytes (got {f1a0_entry.length})")

    # ------------------------------------------------------------------
    # Test 5: Retrieving a literal by name
    # ------------------------------------------------------------------
    print("\n--- Test 5: Retrieving a Literal by Name ---")

    lt5 = LiteralTable()
    lt5.add("=C'EOF'")
    lt5.add("=X'05'")

    found = lt5.get("=C'EOF'")
    assert_test(found is not None, "get() returns an entry for a known literal")
    assert_test(found.name == "=C'EOF'",
                f"retrieved entry has correct name (got {found.name!r})")

    not_found = lt5.get("=C'MISSING'")
    assert_test(not_found is None, "get() returns None for an unknown literal")

    # ------------------------------------------------------------------
    # Test 6: All entries are initially pending (address is None)
    # ------------------------------------------------------------------
    print("\n--- Test 6: Pending (Unallocated) Literals ---")

    lt6 = LiteralTable()
    lt6.add("=C'EOF'")
    lt6.add("=X'05'")
    lt6.add("=X'F1A0'")

    pending = lt6.get_pending()
    assert_test(isinstance(pending, list),
                "get_pending() returns a list")
    assert_test(len(pending) == 3,
                f"all 3 added literals are initially pending (got {len(pending)})")
    pending_names = [e.name for e in pending]
    assert_test("=C'EOF'" in pending_names,
                "=C'EOF' appears in pending list")
    assert_test("=X'05'" in pending_names,
                "=X'05' appears in pending list")
    assert_test("=X'F1A0'" in pending_names,
                "=X'F1A0' appears in pending list")

    # ------------------------------------------------------------------
    # Test 7: Assigning an address to a literal
    # ------------------------------------------------------------------
    print("\n--- Test 7: Assigning an Address to a Literal ---")

    lt7 = LiteralTable()
    lt7.add("=C'EOF'")

    lt7.assign_address("=C'EOF'", 0x2000)

    allocated = lt7.get("=C'EOF'")
    assert_test(allocated is not None,
                "get() still returns the entry after address assignment")
    assert_test(allocated.address == 0x2000,
                f"entry.address is 0x2000 after assignment (got {allocated.address!r})")

    # ------------------------------------------------------------------
    # Test 8: Allocated literal is removed from pending list
    # ------------------------------------------------------------------
    print("\n--- Test 8: Allocated Literal is No Longer Pending ---")

    lt8 = LiteralTable()
    lt8.add("=C'EOF'")
    lt8.add("=X'05'")

    lt8.assign_address("=C'EOF'", 0x1050)

    pending8 = lt8.get_pending()
    pending_names8 = [e.name for e in pending8]

    assert_test("=X'05'" in pending_names8,
                "=X'05' remains in pending list (not yet allocated)")
    assert_test("=C'EOF'" not in pending_names8,
                "=C'EOF' is NOT in pending list after address is assigned")
    assert_test(len(pending8) == 1,
                f"only 1 literal is pending after one allocation (got {len(pending8)})")

    # ------------------------------------------------------------------
    # Test 9: Malformed literals raise ValueError
    # ------------------------------------------------------------------
    print("\n--- Test 9: Malformed Literals Raise ValueError ---")

    # =Z'FF' — unsupported prefix
    lt9a = LiteralTable()
    caught = False
    try:
        lt9a.add("=Z'FF'")
    except ValueError:
        caught = True
    assert_test(caught, "=Z'FF' (unsupported prefix) raises ValueError",
                "no exception raised")

    # =X'F' — odd number of hex digits
    lt9b = LiteralTable()
    caught = False
    try:
        lt9b.add("=X'F'")
    except ValueError:
        caught = True
    assert_test(caught, "=X'F' (odd hex digit count) raises ValueError",
                "no exception raised")

    # C'EOF' — missing leading '='
    lt9c = LiteralTable()
    caught = False
    try:
        lt9c.add("C'EOF'")
    except ValueError:
        caught = True
    assert_test(caught, "C'EOF' (missing '=') raises ValueError",
                "no exception raised")

    # =X'G1' — non-hex character
    lt9d = LiteralTable()
    caught = False
    try:
        lt9d.add("=X'G1'")
    except ValueError:
        caught = True
    assert_test(caught, "=X'G1' (invalid hex character) raises ValueError",
                "no exception raised")

    # Table must remain empty after each failed add
    assert_test(len(lt9a) == 0,
                "table remains empty after rejected =Z'FF' add")
    assert_test(len(lt9b) == 0,
                "table remains empty after rejected =X'F' add")
    assert_test(len(lt9c) == 0,
                "table remains empty after rejected C'EOF' add")
    assert_test(len(lt9d) == 0,
                "table remains empty after rejected =X'G1' add")

    # ------------------------------------------------------------------
    # Test 10: assign_address() validation
    # ------------------------------------------------------------------
    print("\n--- Test 10: assign_address() Validation ---")

    lt10 = LiteralTable()
    lt10.add("=C'EOF'")

    # Unknown literal raises KeyError
    caught_key = False
    try:
        lt10.assign_address("=X'FF'", 0x1000)
    except KeyError:
        caught_key = True
    assert_test(caught_key,
                "assign_address() raises KeyError for unknown literal",
                "no KeyError raised")

    # Negative address raises ValueError
    caught_neg = False
    try:
        lt10.assign_address("=C'EOF'", -1)
    except ValueError:
        caught_neg = True
    assert_test(caught_neg,
                "assign_address() raises ValueError for negative address",
                "no ValueError raised")

    # Non-integer address raises TypeError
    caught_type = False
    try:
        lt10.assign_address("=C'EOF'", "1000")
    except TypeError:
        caught_type = True
    assert_test(caught_type,
                "assign_address() raises TypeError for non-integer address",
                "no TypeError raised")

    # After failed assignments, the entry must still be unallocated
    still_pending = lt10.get_pending()
    assert_test(len(still_pending) == 1,
                "entry remains pending after rejected assign_address() calls")

    # Valid assignment: address is stored as an integer
    lt10.assign_address("=C'EOF'", 0x3000)
    allocated10 = lt10.get("=C'EOF'")
    assert_test(isinstance(allocated10.address, int),
                f"assigned address is stored as int (got {type(allocated10.address).__name__})")
    assert_test(allocated10.address == 0x3000,
                f"assigned address value is correct (got {allocated10.address!r})")

    # ------------------------------------------------------------------
    # Test 11: Duplicate add() returns the same object (identity)
    # ------------------------------------------------------------------
    print("\n--- Test 11: Duplicate add() Returns Same Object ---")

    lt11 = LiteralTable()
    first_add  = lt11.add("=C'EOF'")
    second_add = lt11.add("=C'EOF'")

    assert_test(first_add is second_add,
                "duplicate add() returns the exact same LiteralEntry object (is)",
                f"first_add is {id(first_add)}, second_add is {id(second_add)}")

    # ------------------------------------------------------------------
    # Test 12: Empty table returns empty list from get_pending()
    # ------------------------------------------------------------------
    print("\n--- Test 12: Empty Table Behaviour ---")

    lt12 = LiteralTable()
    pending12 = lt12.get_pending()

    assert_test(isinstance(pending12, list),
                "get_pending() on empty table returns a list")
    assert_test(len(pending12) == 0,
                f"get_pending() on empty table returns [] (got {pending12})")
    assert_test(len(lt12) == 0,
                "len() of empty table is 0")

    # ------------------------------------------------------------------
    # Test 13: 'in' operator (__contains__)
    # ------------------------------------------------------------------
    print("\n--- Test 13: 'in' Operator ---")

    lt13 = LiteralTable()
    lt13.add("=C'EOF'")

    assert_test("=C'EOF'" in lt13,
                "\"=C'EOF'\" in littab returns True after add()")
    assert_test("=X'05'" not in lt13,
                "\"=X'05'\" not in littab returns True when not added")

    # ------------------------------------------------------------------
    # Test 14: get_all() returns all entries
    # ------------------------------------------------------------------
    print("\n--- Test 14: get_all() Returns All Entries ---")

    lt14 = LiteralTable()
    lt14.add("=C'EOF'")
    lt14.add("=X'05'")
    lt14.add("=X'F1A0'")

    all14 = lt14.get_all()
    assert_test(isinstance(all14, dict),
                "get_all() returns a dict")
    assert_test(len(all14) == 3,
                f"get_all() dict has 3 entries (got {len(all14)})")
    assert_test("=C'EOF'" in all14,
                "=C'EOF' is a key in get_all()")
    assert_test("=X'05'" in all14,
                "=X'05' is a key in get_all()")
    assert_test("=X'F1A0'" in all14,
                "=X'F1A0' is a key in get_all()")
    assert_test(isinstance(all14["=C'EOF'"], LiteralEntry),
                "get_all() values are LiteralEntry instances")

    # Confirm it is a copy: mutating the returned dict does not affect the table
    del all14["=C'EOF'"]
    assert_test(len(lt14) == 3,
                "get_all() returns a copy (deleting from copy does not shrink the table)")

    # ------------------------------------------------------------------
    # Test 15: Single-character literal =C'A' has length 1
    # ------------------------------------------------------------------
    print("\n--- Test 15: Single-Character Literal =C'A' ---")

    lt15 = LiteralTable()
    entry15 = lt15.add("=C'A'")

    assert_test(entry15.length == 1,
                f"=C'A' length is 1 byte (got {entry15.length})")
    assert_test(entry15.address is None,
                "=C'A' address is None before allocation")

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    print("\n" + "=" * 65)
    print(f"FINAL RESULT: {total_passed} PASSED, {total_failed} FAILED")
    print("=" * 65)

    if total_failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    run_tests()
