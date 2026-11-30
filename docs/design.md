# TCPU-8 design description

TCPU-8 is an 8-bit accumulator CPU that executes one instruction per clock edge. This page describes the RTL: the blocks, how they connect, the instruction set, the input timing and the reset behaviour. The user-facing datasheet is [info.md](info.md), the tests are in [verification.md](verification.md), and the layout results are in [gds.md](gds.md).

## Overview

| Item | Value |
| --- | --- |
| Data width | 8 bits (one accumulator, ACC) |
| Instruction | 1 byte: opcode in bits 7:5, operand in bits 4:0 |
| Program memory | 8 words x 8 bits, built from flip-flops, loaded through the pins |
| Program counter | 3 bits, wraps from 7 to 0 |
| Execution | single cycle: fetch, decode, execute and write-back in one clock edge |
| Flags | none. JZ looks at ACC directly |
| Reset | synchronous, active low |
| Inputs `run`, `prog_load`, `rst_n` | pass through two-flop synchronizers |
| Top module | `tt_um_CPU8_LNMIIT` (wrapper) around `TCPU_8` (CPU) |

## Block diagram

```mermaid
flowchart LR
  PD["ui_in<br/>prog_data"]
  RUN["uio_in 0<br/>run"]
  PL["uio_in 1<br/>prog_load"]
  RST["rst_n"]
  SYNC["input synchronizers<br/>2 flops on each of<br/>run, prog_load, rst_n"]
  LOAD["program_loader<br/>edge detect, load address"]
  MEM["program_memory<br/>8 x 8 flip-flops"]
  PC["program_counter<br/>3 bits"]
  DEC["decoding_unit"]
  ALU["alu"]
  EXE["execution_unit<br/>exec, halted"]
  REG["ACC, IR, OUT<br/>registers"]
  OUT["uo_out<br/>out_data"]

  RUN --> SYNC
  PL --> SYNC
  RST --> SYNC
  SYNC -- "run, prog_load" --> LOAD
  SYNC -- "run" --> EXE
  PD -- "prog_data" --> MEM
  LOAD -- "load address, write enable" --> MEM
  PC -- "pc" --> MEM
  MEM -- "instruction" --> DEC
  DEC -- "opcode, imm" --> ALU
  DEC -- "opcode, target" --> PC
  DEC -- "halt" --> EXE
  DEC -- "opcode = STORE" --> REG
  EXE -- "exec" --> PC
  EXE -- "exec" --> REG
  REG -- "acc" --> ALU
  ALU -- "next acc" --> REG
  REG -- "acc = 0" --> PC
  REG --> OUT
```

The synchronized `rst_n` also goes to the program counter, the ACC, IR and OUT registers, the halted flag and the load address. It is left out of the drawing to keep it readable. The program memory has no reset.

## Modules

| File | Module | What it does |
| --- | --- | --- |
| `src/tt_um_CPU8_LNMIIT.v` | `tt_um_CPU8_LNMIIT` | Tiny Tapeout wrapper. Maps `ui_in` to `prog_data`, `uio_in[0]` to `run`, `uio_in[1]` to `prog_load` and `out_data` to `uo_out`. The `uio` pins are inputs only. |
| `src/TCPU_8.v` | `TCPU_8` | CPU top level. Holds the input synchronizers and the ACC, IR and OUT registers, and connects the blocks. |
| `src/program_loader.v` | `program_loader` | Detects a rising edge of `prog_load` while `run = 0` and gives a one-clock write pulse. Keeps the 3-bit load address, which goes up after each write and wraps from 7 to 0. |
| `src/program_memory.v` | `program_memory` | 8 x 8 flip-flop array. Written at the load address, read combinationally at the PC. No reset, so the program stays in memory through a reset. |
| `src/decoding_unit.v` | `decoding_unit` | Splits the instruction into opcode, zero-extended 5-bit immediate and 3-bit jump target. Purely combinational. |
| `src/alu.v` | `alu` | Works out the next ACC value with a case on the opcode: LOAD, ADD, SUB, XOR. Every other opcode keeps ACC. The case synthesizes to a multiplexer. |
| `src/execution_unit.v` | `execution_unit` | `exec = run and not halted`. Holds the halted flag, which is set by HALT and cleared only by reset. |
| `src/program_counter.v` | `program_counter` | 3-bit PC. Next value is PC + 1, the target for JMP, the target for JZ when ACC is 0, or PC itself for HALT. Updates only when `exec` is high. |

## Block Diagrams:
- Program Counter:
  <img width="986" height="536" alt="program_counter_block_diagram" src="https://github.com/user-attachments/assets/a61f8c4a-3e65-4463-9393-d0d11dd70da7" />

- Program Memory:
<img width="965" height="804" alt="program_memory_block_diagram" src="https://github.com/user-attachments/assets/b2a7ede7-69ba-4638-9618-3a066ddc9208" />

- Program Loader:
<img width="995" height="373" alt="program_loader_block_diagram" src="https://github.com/user-attachments/assets/5b6fbc61-58c8-46e2-988d-7998253f2521" />

- Execution Block:
<img width="995" height="675" alt="execution_block_diagram" src="https://github.com/user-attachments/assets/ebeaad6d-317f-45ec-9b64-f023f41620e9" />

- ALU:
<img width="817" height="1054" alt="alu_block_diagram" src="https://github.com/user-attachments/assets/5904afae-09e1-4483-b357-704777e7e0b3" />

- Decoding Block:
  <img width="931" height="706" alt="decoding_block_diagram" src="https://github.com/user-attachments/assets/ac2c5c02-ec51-4a03-9dd1-e0e6f7546a36" />


## Instruction set

| Opcode | Instruction | Operation | PC |
| --- | --- | --- | --- |
| 000 | LOAD imm | ACC = imm (5 bits, zero-extended) | PC + 1 |
| 001 | ADD imm | ACC = ACC + imm, modulo 256 | PC + 1 |
| 010 | SUB imm | ACC = ACC - imm, modulo 256 | PC + 1 |
| 011 | STORE | OUT = ACC | PC + 1 |
| 100 | JMP addr | none | addr (bits 2:0) |
| 101 | JZ addr | none | addr if ACC = 0, otherwise PC + 1 |
| 110 | XOR imm | ACC = ACC xor imm | PC + 1 |
| 111 | HALT | none | PC stays, halted flag set |

- JZ tests the value ACC had before the current edge, which is the result of the previous instruction. `SUB 1` followed by `JZ` tests the result of the SUB.
- JMP and JZ ignore operand bits 4:3. STORE and HALT ignore the whole operand.
- `out_data` changes only when a STORE commits, and on reset.
- Opcode 110 is XOR. The original specification had an OUT instruction here that did the same as STORE, so it was replaced with XOR. This is a documented deviation from the specification. XOR can flip bits (the immediate only reaches bits 4:0) and, together with JZ, compares ACC with a constant: `XOR k` leaves 0 only if ACC was equal to k.

## What happens on one clock edge

While `exec` is high, every edge commits one whole instruction: the instruction at the current PC is read, decoded and executed, and the new ACC, IR, OUT and PC values are written together. No instruction takes more than one edge. When `exec` is low (`run` low or halted) nothing changes.

## Input timing and the synchronizers

`run`, `prog_load` and `rst_n` each go through two flip-flops before they are used. This makes the CPU safe when these inputs are not aligned with the clock, and it means the inputs act two clock edges late:

- After `run` goes high, the first instruction commits on the 3rd rising edge.
- After `run` goes low, two more instructions still commit, then the CPU pauses.
- After `rst_n` goes low, the registers are cleared on the 3rd rising edge. The release is two edges late as well.
- After `prog_load` goes high, the word is written on the 3rd rising edge. `prog_data` has no synchronizer, so it has to stay stable while `prog_load` is high.

Counting edges in this design means counting edges after the synchronizers. A `run` pulse that is high for n clocks commits exactly n instructions.

### Loading a program

1. Hold `rst_n` low for at least 3 clocks with `run = 0`, then release it. Keep `run` low.
2. For each of the 8 words: put the word on `prog_data`, raise `prog_load` and hold it high for at least 3 clocks with `prog_data` stable, then lower it and keep it low for at least 3 clocks.
3. Raise `run` only after `prog_load` has been low for at least 3 clocks following the last word.

A `prog_load` pulse that is high for several clocks writes exactly one word. After 8 words the load address wraps to 0, and a 9th word replaces word 0. A pulse while `run = 1` is ignored. Pulses are written in order, so a program shorter than 8 words must be filled up with HALT (0xE0).

## State and reset

| Register | Bits | Reset value |
| --- | --- | --- |
| PC | 3 | 0 |
| ACC | 8 | 0 |
| IR (last committed instruction, for observation only) | 8 | 0 |
| OUT (`out_r`) | 8 | 0 |
| halted | 1 | 0 |
| load address | 3 | 0 |
| previous `prog_load` sample (edge detector) | 1 | follows `prog_load`, also during reset |
| program memory | 64 | not reset |

Reset has priority over every other action, including a load pulse that arrives while `rst_n` is low. Because the memory is not reset, a program can be run again after a reset without loading it again. IR has no fanout, so synthesis removes it. It is there so a testbench can see the last committed instruction.

## Flip-flop count

| Part | Flip-flops |
| --- | --- |
| PC | 3 |
| ACC | 8 |
| OUT | 8 |
| halted | 1 |
| load address | 3 |
| previous `prog_load` sample | 1 |
| program memory | 64 |
| **State registers** | **88** |
| Input synchronizers (3 inputs x 2 flops) | 6 |
| **Without the synthesis copy** | **94** |
| Copy of the PC made by synthesis | 3 |
| **After synthesis (hardened design)** | **97** |

The RTL has 96 state flip-flops, of which IR (8) is removed because nothing reads it. The 3 extra flip-flops come from the synthesis tool: it merges the PC into the memory read port as a read-address register and keeps the original PC for the next-PC logic, so the netlist contains a 3-flop copy of the PC. Without that merge the count would be 94. The hardened design reports 97 sequential cells.

## Coding rules followed

Snake_case names, one module per file, a header comment on each module, `is_` prefix for internal wires and `ir_` prefix for internal registers, named blocks, no latches (all case statements assign a default), no combinational loops and no asynchronous reset. The linter in the hardening flow reports 0 errors and 0 warnings.
