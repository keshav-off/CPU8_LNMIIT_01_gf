# Physical implementation (GDS)

This page records how TCPU-8 was hardened for the Tiny Tapeout GF180MCU shuttle, which clock period was chosen and why, and what the flow reported. The datasheet is in [info.md](info.md), the RTL description in [design.md](design.md) and the tests in [verification.md](verification.md).

## Flow

- Process: GF180MCU (`gf180mcuD`), 7-track 5 V standard-cell library `gf180mcu_fd_sc_mcu7t5v0`.
- Tile: 1x1 (die 346.64 x 160.72 um, 55 712 um2).
- Flow: the Tiny Tapeout hardening flow (OpenROAD based). It was run locally with the Tiny Tapeout setup, once for each clock period below, and the `gds` GitHub workflow runs the same flow in CI.
- Timing is checked in three corners: slow (`ss`, 125 C, 3.0 V), typical (`tt`, 25 C, 3.3 V) and fast (`ff`, -40 C, 3.6 V).
- Hardening settings are in `src/config.json` (`CLOCK_PERIOD`, placement density, hold margins). Project settings are in `info.yaml`.

## Choosing the clock period

The design has no pipeline: fetch, decode, execute and write-back all happen in one clock, so the period has to cover the longest path from the program counter through the memory read, the decoder and the ALU back into the registers. We hardened the design at three periods and compared the setup slack. A negative slack means the path is too slow for that period.

| Period | Frequency | Worst setup slack (ss corner) | Setup slack typical / fast | Setup violations | Worst hold slack |
| --- | --- | --- | --- | --- | --- |
| 27 ns | 37.0 MHz | -1.68 ns | +12.81 / +18.86 ns | 4 | +0.19 ns |
| 30 ns | 33.3 MHz | -0.98 ns | +14.72 / +21.28 ns | 3 | +0.19 ns |
| **33 ns** | **30.3 MHz** | **+0.47 ns** | **+16.86 / +23.71 ns** | **0** | **+0.19 ns** |

At 27 ns and 30 ns only the slow corner fails; typical and fast meet timing with a lot of margin. 33 ns is the shortest period we tried where every corner meets setup, so it is the period we use: `CLOCK_PERIOD` is 33 in `src/config.json` and `clock_hz` is 30MHz in `info.yaml`. Hold slack is positive at every period and does not depend on the clock period. The design can be run with any slower clock (for example from a microcontroller or a switch-driven clock) without any timing concern.

The clock is chosen by us as the designer. The inputs `run`, `prog_load` and `rst_n` go through two-flop synchronizers (see [design.md](design.md)), so they can change at any time relative to the clock.

## Results at 33 ns

| Item | Result |
| --- | --- |
| Flow errors | 0 (1 warning type, see below) |
| Lint errors / warnings | 0 / 0 |
| Inferred latches | 0 |
| Flip-flops | 97 |
| Standard cells | 892 (466 logic cells, 348 tap cells, 78 end-cap cells) |
| Standard-cell area | 18 244 um2 (16 374 um2 logic, 1 870 um2 tap and end-cap) |
| Core utilization | 35.1 % (31.5 % for the logic cells alone) |
| Timing repair buffers / clock buffers | 51 / 32 |
| Setup slack (worst corner) | +0.47 ns, 0 violations |
| Hold slack (worst corner) | +0.19 ns, 0 violations |
| Total power (flow estimate) | 3.86 mW |
| Worst IR drop on VPWR | 0.1 mV |
| Magic DRC errors | 0 |
| Routing DRC errors (final) | 0 |
| LVS errors | 0 |
| Antenna violations | 0 |
| Wire length | 16 483 um |

Flip-flop count: 97 = 88 (state registers) + 6 (two flops each on `run`, `prog_load` and `rst_n`) + 3 (a copy of the 3-bit program counter that synthesis creates when it merges the PC into the memory read port). The same breakdown is explained in [design.md](design.md#flip-flop-count).

## Final layout

![Final layout of tt_um_CPU8_LNMIIT at 33 ns](gds_layout.jpg)

Standard cells, including tap and end-cap cells, fill about 35 % of the core area; the rest is filler. The logic sits mostly on the right-hand side of the tile.

## Warnings reported by the flow

The flow finishes with 0 errors. These are the warnings in the 33 ns run log:

| Warning | What it means |
| --- | --- |
| `PNR_SDC_FILE` / `SIGNOFF_SDC_FILE` not defined | No project SDC file is given, so the flow uses its generic fallback constraints (this is the Tiny Tapeout default). |
| VPWR / VGND declared as power pins, ignored | The power pins are not treated as signal pins. Expected. |
| `STA-1140` library already exists (repeated) | The timing libraries are read more than once. Harmless. |
| `RSZ-0020` found 2 floating nets | Two nets have no driver or no load. Reported as 2 floating nets in the metrics; `design__violations` is 0. |
| `DRT-0349` LEF58_ENCLOSURE not supported (Via1 to Via4) | The router skips an enclosure rule it cannot read. Tool limitation. |
| Threshold for long wires not set | The long-wire check is skipped. |
| `VSRC_LOC_FILES` not given | IR-drop analysis uses default supply locations. Only matters when integrating a full chip. |
| 7 input pins without antenna gate information | Reported for the top cell. No antenna violations were found (0 nets, 0 pins). |
| Max slew violations (slow and typical corners) | 60 in total at the worst corner, none in the fast corner. |
| Max capacitance violations (all corners) | 1, and 1 max-fanout violation. |
| KLayout DRC count not reported | KLayout DRC may have been skipped in the local run. Magic DRC is 0; the Tiny Tapeout precheck in the `gds` workflow is the official layout check. |

## Tiny Tapeout submission and CI

| Item | Status |
| --- | --- |
| `gds` workflow run (hardening, precheck, gate-level test) | [gds](https://github.com/keshav-off/CPU8_LNMIIT_01_gf/actions/runs/46436757024) |
| `test` workflow run | [test](https://github.com/keshav-off/CPU8_LNMIIT_01_gf/actions/runs/46436757138) |
| `docs` workflow run | [docs](https://github.com/keshav-off/CPU8_LNMIIT_01_gf/actions/runs/46436757077) |

The numbers on this page come from the local runs. After the final commit, the `gds` run in GitHub Actions should show the same result, because `src/config.json` now uses the same 33 ns period.
