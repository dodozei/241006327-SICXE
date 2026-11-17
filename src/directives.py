"""
directives.py - SIC/XE Assembler Directives

This module defines and organizes all assembler directives (pseudo-instructions)
for the SIC/XE assembler.

Directives are commands for the assembler itself during the translation process.
They do not correspond to machine instructions executed by the CPU, which is why
they are kept strictly separate from the machine instruction table (OPTAB).
"""

# Dictionary of all 9 required SIC/XE assembler directives with clear metadata
DIRECTIVES = {
    # -------------------------------------------------------------------------
    # 1. Program Demarcation Directives
    # -------------------------------------------------------------------------
    "START": {
        "category": "Program Control",
        "has_operand": True,
        "description": "Specifies the program name and initial starting memory address (sets LOCCTR).",
    },
    "END": {
        "category": "Program Control",
        "has_operand": True,  # Operand is optional (first executable instruction label)
        "description": "Marks the end of the source program and optionally indicates execution start.",
    },

    # -------------------------------------------------------------------------
    # 2. Data and Storage Definition Directives
    # -------------------------------------------------------------------------
    "BYTE": {
        "category": "Data Definition",
        "has_operand": True,
        "description": "Generates raw byte constant(s) in character (C'...') or hex (X'...') format.",
    },
    "WORD": {
        "category": "Data Definition",
        "has_operand": True,
        "description": "Generates a one-word integer constant (1 word = 3 bytes in SIC/XE).",
    },
    "RESB": {
        "category": "Storage Reservation",
        "has_operand": True,
        "description": "Reserves the specified number of bytes in memory without initializing them.",
    },
    "RESW": {
        "category": "Storage Reservation",
        "has_operand": True,
        "description": "Reserves the specified number of words in memory (number of words * 3 bytes).",
    },

    # -------------------------------------------------------------------------
    # 3. Addressing Control Directives (Base Register)
    # -------------------------------------------------------------------------
    "BASE": {
        "category": "Addressing Control",
        "has_operand": True,
        "description": "Informs the assembler that Register B holds the address of the named symbol.",
    },
    "NOBASE": {
        "category": "Addressing Control",
        "has_operand": False,
        "description": "Cancels the effect of a preceding BASE directive (releases Register B).",
    },

    # -------------------------------------------------------------------------
    # 4. Literal Management Directives
    # -------------------------------------------------------------------------
    "LTORG": {
        "category": "Literal Management",
        "has_operand": False,
        "description": "Directs the assembler to place all unallocated literals in a literal pool here.",
    },
}

# Set of all valid uppercase directive names for fast O(1) lookup
DIRECTIVE_NAMES = set(DIRECTIVES.keys())


def is_directive(mnemonic: str) -> bool:
    """
    Check if a given string is a recognized SIC/XE assembler directive.
    Matches are case-insensitive.
    
    Args:
        mnemonic: The mnemonic or operation string to test.
        
    Returns:
        True if recognized as a directive, False otherwise.
    """
    if not isinstance(mnemonic, str):
        return False
    return mnemonic.strip().upper() in DIRECTIVE_NAMES


def get_directive_info(mnemonic: str):
    """
    Retrieve metadata for a recognized directive.
    
    Args:
        mnemonic: The directive name.
        
    Returns:
        dict containing directive metadata if valid, or None if unrecognized.
    """
    if not isinstance(mnemonic, str):
        return None
    return DIRECTIVES.get(mnemonic.strip().upper())
