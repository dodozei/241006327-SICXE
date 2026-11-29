# SICXE
12th project 
Adham Zeiad 241006327
# SIC/XE Two-Pass Assembler

A Python implementation of a two-pass assembler for the SIC/XE instruction set architecture.

## Project Overview

This project implements a SIC/XE assembler that translates assembly language source programs into machine object code using a traditional two-pass assembly process.

The assembler processes source files, builds a symbol table and literal table, resolves addresses, generates instruction object code, and produces an object program containing Header, Text, Modification, and End records.

## Features

- SIC/XE instruction support for Formats 1, 2, 3, and 4.
- Two-pass assembly process.
- Symbol table (SYMTAB) management.
- Literal table (LITTAB) management.
- Immediate, indirect, simple, and indexed addressing.
- PC-relative and base-relative addressing.
- Extended format 4 instructions.
- BYTE and WORD constants.
- Expression evaluation with arithmetic operators and relocation checks.
- Literal handling for character and hexadecimal constants.
- Object program generation using H, T, M, and E records.
- Error detection and diagnostic messages.

## Project Structure

```text
SICXE/
│
├── src/
│   ├── directives.py
│   ├── expression.py
│   ├── littab.py
│   ├── main.py
│   ├── optable.py
│   ├── parser.py
│   ├── pass1.py
│   ├── pass2.py
│   ├── regsetertable.py
│   └── symtab.py
│
├── test/
│   ├── actual/
│   │   ├── basic.asm
│   │   ├── addressing.asm
│   │   └── literals.asm
│   │
│   ├── invalid_program.asm
│   ├── valid_program.asm
│   └── test_pass1.py
│
├── screenshot/
│
├── README.md
└── .gitignore
```

## Architecture

### Pass 1

Pass 1 processes the assembly source code and:

- Assigns memory addresses using the location counter (LOCCTR).
- Processes assembler directives.
- Builds the symbol table.
- Builds the literal table.
- Allocates addresses to literals.
- Calculates the program length.
- Detects errors such as duplicate symbols and invalid statements.
- Generates intermediate records for Pass 2.

### Pass 2

Pass 2 uses the intermediate records and symbol table to:

- Resolve symbols and forward references.
- Evaluate expressions.
- Encode instructions into machine object code.
- Generate object code for BYTE and WORD directives.
- Generate modification records for relocatable address fields.
- Organize object code into text records.
- Generate the final object program.

## Supported Object Program Records

| Record | Description |
|---|---|
| H | Header record containing the program name, starting address, and program length. |
| T | Text record containing generated object code. |
| M | Modification record identifying address fields that require relocation. |
| E | End record containing the execution start address. |

Text records are limited to a maximum of 30 bytes.

## Requirements

- Python 3
- No external assembler library is required.

## Running the Assembler

Run commands from the project root directory.

### Basic usage

```bash
python -m src.main test/actual/basic.asm
```

### Specify an output file

```bash
python -m src.main test/actual/basic.asm -o output.obj
```

### Run the sample programs

```bash
python -m src.main test/actual/basic.asm
python -m src.main test/actual/addressing.asm
python -m src.main test/actual/literals.asm
```

The assembler generates an object file alongside the source file by default.

For example:

```text
test/actual/basic.asm
test/actual/basic.obj
```

## Testing

Developmental test files are located in the `test/` directory.

Run the Pass 1 test script using:

```bash
python test/test_pass1.py
```

Run the invalid-input example using:

```bash
python -m src.main test/invalid_program.asm
```

The assembler reports errors when it encounters invalid assembly source code, rather than treating an unsuccessful assembly as successful.

The final sample programs are located in:

```text
test/actual/
```

- `basic.asm` — basic instructions and data directives.
- `addressing.asm` — addressing modes, base-relative addressing, and format 4.
- `literals.asm` — literal handling.


## Project Scope

The implementation focuses on assembling a single SIC/XE program using one location counter and generating its object program.

Features outside the assigned project scope, including control sections and external symbol definitions, are not included.
