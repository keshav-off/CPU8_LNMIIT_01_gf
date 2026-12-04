![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg) ![](../../workflows/fpga/badge.svg)

# TCPU-8

TCPU-8 is a small, single-cycle 8-bit accumulator CPU for a 1x1 Tiny Tapeout tile in the GF180MCU process. Instructions are one byte, the program lives in an 8-word memory made of flip-flops, and the program is loaded through the pins with `prog_load` pulses. While `run` is high, one instruction finishes on every clock edge.

The CPU has eight instructions: `LOAD`, `ADD`, `SUB`, `STORE`, `JMP`, `JZ`, `XOR` and `HALT`. `STORE` copies the accumulator to the output pins. Opcode `110` is `XOR`; it replaces the `OUT` instruction of the original specification, which did the same thing as `STORE`.

The inputs `run`, `prog_load` and `rst_n` go through two-flop synchronizers, so they do not have to be aligned with the clock.

## At a glance

| | |
| --- | --- |
| Process / tile | GF180MCU (`gf180mcuD`), 1x1 tile |
| Clock | 33 ns period (up to about 30 MHz) |
| Flip-flops | 97 |
| Standard cells | 892, core utilization 35 % |
| Timing at 33 ns | setup +0.47 ns, hold +0.19 ns in the worst corner, no violations |
| Layout checks | Magic DRC 0, LVS 0, antenna 0 |
| RTL tests | 16 features, 86 sub-features, all pass |
| Gate-level test | pin-only test, passes |

## Documentation

| Page | Contents |
| --- | --- |
| [docs/info.md](docs/info.md) | Datasheet: how it works, instruction set, pins, how to load and run a program |
| [docs/design.md](docs/design.md) | RTL design: block diagram, modules, input timing, reset, flip-flop count |
| [docs/verification.md](docs/verification.md) | Test plan, testbench, how to run RTL and gate-level tests, results |
| [docs/gds.md](docs/gds.md) | Hardening results, clock choice, warnings, layout, Tiny Tapeout submission |
| [test/README.md](test/README.md) | How to set up and run the testbench |

## Pin mapping

| Pins | Name | Direction | Meaning |
| --- | --- | --- | --- |
| `ui[7:0]` | `prog_data[7:0]` | input | program word to write |
| `uio[0]` | `run` | input | 1 = execute, 0 = pause or load |
| `uio[1]` | `prog_load` | input | rising edge writes one word |
| `uo[7:0]` | `out_data[7:0]` | output | output register |

The bidirectional pins are inputs only (`uio_oe = 0`). `rst_n` is the standard Tiny Tapeout reset, active low.

## Using the CPU

1. Hold `rst_n` low for at least 3 clocks with `run = 0`, then release it.
2. For each of the 8 words: put the word on `prog_data`, hold `prog_load` high for at least 3 clocks with the word stable, then hold it low for at least 3 clocks. Fill the unused words with `HALT` (0xE0).
3. Raise `run` only after `prog_load` has been low for at least 3 clocks following the last word.

Because of the synchronizers the CPU reacts to `run`, `prog_load` and `rst_n` on the 3rd clock edge after they change. The full procedure and an example program are in [docs/info.md](docs/info.md).

## Clock

The clock period was chosen from three hardening runs:

| Period | Frequency | Worst setup slack | Result |
| --- | --- | --- | --- |
| 27 ns | 37.0 MHz | -1.68 ns | setup violations in the slow corner |
| 30 ns | 33.3 MHz | -0.98 ns | setup violations in the slow corner |
| **33 ns** | **30 MHz** | **+0.47 ns** | **all corners meet setup and hold** |

`CLOCK_PERIOD` in `src/config.json` is 33 and `clock_hz` in `info.yaml` is 30MHz. The details are in [docs/gds.md](docs/gds.md).

## Run the tests

You need Icarus Verilog and Python 3.9 or newer.

```
cd test
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
make clean
make
python -m cocotb_tools.check_results results.xml
```

This runs the RTL tests from `test/testcases/tcpu8_test.py`. To run the pin-only test that is used for the gate-level simulation, in RTL:

```
make COCOTB_TEST_MODULES=testcases.test_cpu8_gl
```

Open the waveform with `gtkwave tb.fst`. See [test/README.md](test/README.md) and [docs/verification.md](docs/verification.md) for details.

## Repository map

* `src/` - RTL and Tiny Tapeout wrapper
  * `tt_um_CPU8_LNMIIT.v` - wrapper (top module), maps the CPU to the Tiny Tapeout pins
  * `TCPU_8.v` - CPU top level: input synchronizers, ACC, IR and OUT registers
  * `program_loader.v` - turns `prog_load` pulses into memory writes
  * `program_memory.v` - 8 x 8 flip-flop program memory
  * `decoding_unit.v` - splits the instruction byte into opcode, immediate and target
  * `alu.v` - LOAD, ADD, SUB and XOR
  * `execution_unit.v` - run enable and halted flag
  * `program_counter.v` - 3-bit PC with JMP, JZ and HALT handling
  * `config.json` - hardening settings (clock period, density)
* `test/` - cocotb testbench
  * `testcases/tcpu8_test.py` - RTL tests (16 features)
  * `testcases/test_cpu8_gl.py` - pin-only tests for the gate-level run
  * `testcases/test_cpu8_timing.py` - timing stress sweeps (post-PnR netlist with SDF delays)
  * `timing_results` - stress testing results
  * `waveforms/` - waveform pictures, `rtl_waveforms/` and `gls_waveforms/`
  * `tb.v`, `Makefile` - simulation top and flow (RTL and gate level)
  * `TCPU8_Test_Plan.xlsx` - test plan
* `docs/` - `info.md`, `design.md`, `verification.md`, `gds.md` and their pictures
* `info.yaml` - project settings: top module, source files, pin names, clock
* `.github/workflows/` - Tiny Tapeout workflows: `gds`, `test`, `docs`, `fpga`

## Workflows:

| Item | Status |
| --- | --- |
| `gds` workflow run (hardening, precheck, gate-level test) | [gds](https://github.com/keshav-off/CPU8_LNMIIT_01_gf/actions/runs/46436757024) |
| `test` workflow run | [test](https://github.com/keshav-off/CPU8_LNMIIT_01_gf/actions/runs/46436757138) |
| `docs` workflow run | [docs](https://github.com/keshav-off/CPU8_LNMIIT_01_gf/actions/runs/46436757077) |

## Team

Amishi and Keshav, LNMIIT.

## Resources

* [Tiny Tapeout](https://tinytapeout.com/)
* [Local hardening guide](https://www.tinytapeout.com/guides/local-hardening/)
* [Digital design lessons](https://tinytapeout.com/digital_design/)
