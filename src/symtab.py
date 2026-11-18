"""
symtab.py - SIC/XE Assembler Symbol Table (SYMTAB)

This module implements the Symbol Table (SYMTAB) used in Pass 1 and Pass 2
of the SIC/XE assembler.

Key Responsibilities:
- Stores user-defined labels and their corresponding memory addresses.
- Enforces uniqueness: Rejects duplicate label definitions with clear line numbers.
- Stores addresses consistently as integers for exact arithmetic.
- Provides lookup and existence checking for symbol resolution in Pass 2.
"""

from dataclasses import dataclass
from typing import Optional, Dict, List, Any


class DuplicateSymbolError(Exception):
    """
    Exception raised when a label is defined more than once in the source code.
    Identifies the duplicate symbol name, the current line number, and the original definition line.
    """
    def __init__(self, symbol: str, line_num: int, original_line_num: int, address: int):
        self.symbol = symbol
        self.line_num = line_num
        self.original_line_num = original_line_num
        self.address = address
        formatted_addr = f"{address:04X}"
        super().__init__(
            f"Duplicate symbol error on line {line_num}: Symbol '{symbol}' was already "
            f"defined on line {original_line_num} with address 0x{formatted_addr}."
        )


@dataclass
class SymbolEntry:
    """
    Represents a single symbol entry in the symbol table.
    
    Attributes:
        name: The symbol identifier (normalized to uppercase).
        address: Memory address stored internally as an integer.
        line_num: Source code line number where the symbol was defined.
    """
    name: str
    address: int
    line_num: int

    def get_hex_address(self, width: int = 4) -> str:
        """Returns the memory address formatted as an uppercase hexadecimal string."""
        return f"{self.address:0{width}X}"

    def to_dict(self) -> Dict[str, Any]:
        """Returns dictionary representation of the entry."""
        return {
            "name": self.name,
            "address": self.address,
            "hex_address": self.get_hex_address(),
            "line_num": self.line_num,
        }


class SymbolTable:
    """
    Manages user-defined symbols and their memory addresses for the SIC/XE Assembler.
    """

    def __init__(self):
        # Maps uppercase symbol name -> SymbolEntry
        self._symbols: Dict[str, SymbolEntry] = {}

    def insert(self, name: str, address: int | str, line_num: int) -> SymbolEntry:
        """
        Inserts a new symbol into the symbol table.

        Args:
            name: The symbol/label name (string).
            address: Memory address (int or hex string like '1000' or '0x1000').
            line_num: Source line number where the label was defined.

        Returns:
            The created SymbolEntry.

        Raises:
            ValueError: If the symbol name is empty or address is invalid.
            DuplicateSymbolError: If the symbol has already been inserted.
        """
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Invalid symbol name on line {line_num}: Symbol name cannot be empty.")

        symbol_name = name.strip().upper()

        # Normalize address to integer
        if isinstance(address, str):
            clean_addr = address.strip()
            # Handle standard hex strings (e.g. '1000' or '0x1000')
            int_address = int(clean_addr, 16)
        elif isinstance(address, int):
            int_address = address
        else:
            raise ValueError(f"Invalid address type for symbol '{symbol_name}' on line {line_num}: {type(address)}")

        if int_address < 0:
            raise ValueError(f"Address cannot be negative for symbol '{symbol_name}' on line {line_num}: {int_address}")

        # Check for duplicate symbol
        if symbol_name in self._symbols:
            existing = self._symbols[symbol_name]
            raise DuplicateSymbolError(
                symbol=symbol_name,
                line_num=line_num,
                original_line_num=existing.line_num,
                address=existing.address,
            )

        entry = SymbolEntry(name=symbol_name, address=int_address, line_num=line_num)
        self._symbols[symbol_name] = entry
        return entry

    def lookup(self, name: str) -> Optional[int]:
        """
        Looks up a symbol's memory address.

        Args:
            name: The symbol to look up (case-insensitive).

        Returns:
            The integer memory address if found, or None if the symbol does not exist.
        """
        if not isinstance(name, str):
            return None
        symbol_name = name.strip().upper()
        entry = self._symbols.get(symbol_name)
        return entry.address if entry else None

    def get_entry(self, name: str) -> Optional[SymbolEntry]:
        """
        Retrieves the complete SymbolEntry object for a symbol.

        Args:
            name: The symbol name to retrieve.

        Returns:
            SymbolEntry if found, or None.
        """
        if not isinstance(name, str):
            return None
        return self._symbols.get(name.strip().upper())

    def exists(self, name: str) -> bool:
        """
        Checks whether a symbol exists in the symbol table.

        Args:
            name: The symbol name to test (case-insensitive).

        Returns:
            True if the symbol exists, False otherwise.
        """
        if not isinstance(name, str):
            return False
        return name.strip().upper() in self._symbols

    def __contains__(self, name: str) -> bool:
        """Allows Python 'in' syntax: 'LABEL' in symtab."""
        return self.exists(name)

    def get_all(self) -> Dict[str, SymbolEntry]:
        """
        Returns a shallow copy of all stored symbols and their SymbolEntry objects.
        """
        return dict(self._symbols)

    def get_all_addresses(self) -> Dict[str, int]:
        """
        Returns a dictionary mapping symbol names to their integer addresses.
        """
        return {name: entry.address for name, entry in self._symbols.items()}

    def get_all_hex_addresses(self, width: int = 4) -> Dict[str, str]:
        """
        Returns a dictionary mapping symbol names to their formatted hexadecimal addresses.
        """
        return {name: entry.get_hex_address(width) for name, entry in self._symbols.items()}

    def __len__(self) -> int:
        """Returns the total number of symbols in the table."""
        return len(self._symbols)

    def __repr__(self) -> str:
        items = [f"{k}: 0x{v.get_hex_address()}" for k, v in self._symbols.items()]
        return f"SymbolTable({', '.join(items)})"
