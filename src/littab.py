"""
littab.py - SIC/XE Assembler Literal Table (LITTAB)

This module implements the Literal Table (LITTAB) used in Pass 1 and Pass 2
of the SIC/XE assembler.

Key Responsibilities:
- Stores every unique literal operand (e.g. =C'EOF', =X'05') encountered in source.
- Deduplicates literals by their exact spelling; identical text is stored only once.
- Computes the byte length of each literal from its spelling.
- Tracks whether each literal has been assigned a memory address (allocated).
- Provides retrieval by name and enumeration of pending (unallocated) literals.

Literal length rules:
    =C'...' : one byte per character in the content string.
    =X'...' : one byte per pair of hexadecimal digits (len(content) // 2).

Malformed literals (bad prefix, odd hex digit count, non-hex content) raise
ValueError so callers know immediately that the source contains a bad constant.
"""

import re
from dataclasses import dataclass, field
from typing import Optional, Dict, List


# ---------------------------------------------------------------------------
# LiteralEntry
# ---------------------------------------------------------------------------

@dataclass
class LiteralEntry:
    """
    Represents a single literal constant held in the Literal Table.

    Attributes:
        name:    Full literal spelling as it appears in source, e.g. ``=C'EOF'``.
        length:  Number of bytes this literal occupies in the object program.
        address: Memory address assigned to the literal; ``None`` until allocated
                 (e.g. at an LTORG or END directive during Pass 1).
    """
    name: str
    length: int
    address: Optional[int] = field(default=None)

    def is_allocated(self) -> bool:
        """Returns True if a memory address has been assigned to this literal."""
        return self.address is not None

    def get_hex_address(self, width: int = 4) -> Optional[str]:
        """Returns the address as an uppercase hex string, or None if unallocated."""
        if self.address is None:
            return None
        return f"{self.address:0{width}X}"

    def to_dict(self) -> dict:
        """Convenience dictionary for inspection and debugging."""
        return {
            "name": self.name,
            "length": self.length,
            "address": self.address,
            "hex_address": self.get_hex_address(),
            "is_allocated": self.is_allocated(),
        }


# ---------------------------------------------------------------------------
# Length calculation helper
# ---------------------------------------------------------------------------

def _compute_length(name: str) -> int:
    """
    Computes the byte length of a literal from its spelling.

    Supported forms:
        =C'...' — one byte per character.
        =X'...' — one byte per pair of hex digits; digit count must be even and nonzero.

    Args:
        name: Full literal spelling including the leading ``=``.

    Returns:
        Integer byte count.

    Raises:
        ValueError: If the literal is malformed (bad prefix, unbalanced quotes,
                    odd or empty hex content, or non-hexadecimal characters).
    """
    # Must start with '='
    if not name.startswith("="):
        raise ValueError(
            f"Invalid literal '{name}': must begin with '='."
        )

    body = name[1:]  # strip the leading '='

    # Expect  <prefix>'<content>'
    match = re.fullmatch(r"([A-Za-z])'(.*)'", body)
    if not match:
        raise ValueError(
            f"Invalid literal '{name}': expected =C'...' or =X'...' form."
        )

    prefix = match.group(1).upper()
    content = match.group(2)

    if prefix == "C":
        if len(content) == 0:
            raise ValueError(
                f"Invalid literal '{name}': character constant content cannot be empty."
            )
        return len(content)

    if prefix == "X":
        if len(content) == 0:
            raise ValueError(
                f"Invalid literal '{name}': hexadecimal constant content cannot be empty."
            )
        if len(content) % 2 != 0:
            raise ValueError(
                f"Invalid literal '{name}': hexadecimal content must have an even number "
                f"of digits (found {len(content)})."
            )
        if not re.fullmatch(r"[0-9A-Fa-f]+", content):
            raise ValueError(
                f"Invalid literal '{name}': hexadecimal content contains non-hex characters."
            )
        return len(content) // 2

    raise ValueError(
        f"Invalid literal '{name}': unsupported prefix '{match.group(1)}'. "
        "Supported prefixes are C (character) and X (hexadecimal)."
    )


# ---------------------------------------------------------------------------
# LiteralTable
# ---------------------------------------------------------------------------

class LiteralTable:
    """
    Manages all literal constants for the SIC/XE Assembler.

    Literals are keyed by their exact source spelling so that two occurrences
    of ``=C'EOF'`` share a single ``LiteralEntry`` and a single memory location.
    """

    def __init__(self) -> None:
        # Preserves insertion order (Python 3.7+); key = exact literal spelling.
        self._literals: Dict[str, LiteralEntry] = {}

    # ------------------------------------------------------------------
    # Mutation
    # ------------------------------------------------------------------

    def add(self, name: str) -> LiteralEntry:
        """
        Adds a literal to the table and returns its entry.

        If a literal with the same spelling already exists, the existing entry
        is returned without creating a duplicate.

        Args:
            name: Full literal spelling, e.g. ``=C'EOF'`` or ``=X'05'``.

        Returns:
            The ``LiteralEntry`` for this literal (new or pre-existing).

        Raises:
            ValueError: If the literal spelling is malformed.
        """
        if name in self._literals:
            return self._literals[name]

        length = _compute_length(name)   # raises ValueError for bad literals
        entry = LiteralEntry(name=name, length=length)
        self._literals[name] = entry
        return entry

    def assign_address(self, name: str, address: int) -> None:
        """
        Assigns a memory address to an existing literal.

        Args:
            name:    Exact literal spelling used when the entry was created.
            address: Non-negative integer memory address.

        Raises:
            KeyError:  If the literal is not in the table.
            TypeError: If ``address`` is not an integer.
            ValueError: If ``address`` is negative.
        """
        if name not in self._literals:
            raise KeyError(
                f"Cannot assign address: literal '{name}' is not in the table."
            )
        if not isinstance(address, int):
            raise TypeError(
                f"Address must be an integer, got {type(address).__name__}."
            )
        if address < 0:
            raise ValueError(
                f"Address cannot be negative (got {address}) for literal '{name}'."
            )
        self._literals[name].address = address

    # ------------------------------------------------------------------
    # Query
    # ------------------------------------------------------------------

    def get(self, name: str) -> Optional[LiteralEntry]:
        """
        Retrieves a literal entry by its exact spelling.

        Args:
            name: Full literal spelling to look up.

        Returns:
            The ``LiteralEntry`` if found, ``None`` otherwise.
        """
        return self._literals.get(name)

    def get_pending(self) -> List[LiteralEntry]:
        """
        Returns all literal entries that have not yet been assigned an address.

        Returns:
            List of ``LiteralEntry`` objects whose ``address`` is ``None``,
            in insertion order.
        """
        return [entry for entry in self._literals.values() if entry.address is None]

    def get_all(self) -> Dict[str, LiteralEntry]:
        """Returns a shallow copy of the internal dictionary (all literals)."""
        return dict(self._literals)

    # ------------------------------------------------------------------
    # Python built-ins
    # ------------------------------------------------------------------

    def __len__(self) -> int:
        """Returns the number of unique literals stored in the table."""
        return len(self._literals)

    def __contains__(self, name: str) -> bool:
        """Allows ``'=C\\\'EOF\\'' in littab`` syntax."""
        return name in self._literals

    def __repr__(self) -> str:
        items = [
            f"{e.name!r}(len={e.length}, addr={e.get_hex_address()!r})"
            for e in self._literals.values()
        ]
        return f"LiteralTable([{', '.join(items)}])"
