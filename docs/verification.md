# Verification
 
This page describes how TCPU-8 is verified: the test plan, the testbench, how to run it and what is checked. The design is described in [design.md](design.md) and the layout results are in [gds.md](gds.md).
 
## Approach
 
1. The specification (TCPU8-SPEC-001) lists the features to verify. Each feature is broken into sub-features and written up as a scenario in the test plan, `test/TCPU8_Test_Plan.xlsx`: test name, objective, steps and coverage group.
2. Every sub-feature is one cocotb test. The tests are grouped by feature: one `@cocotb.test()` function per feature, with one small function per sub-feature inside it. A failing sub-feature is reported by name and the remaining ones still run.
3. The testbench drives the wrapper pins. In RTL simulation it also reads the internal registers (`pc`, `acc`, `ir`, `out_r`, `halted`, the load address and the memory) to check the results. For the lock-step and random tests it compares the design against a small Python reference model of the specification.
4. After hardening, the same design is simulated at gate level with a second, smaller test that looks at the output pins only.
## Test plan and tests
 
16 features, 86 sub-features, all in `test/testcases/tcpu8_test.py`.
 
| # | Feature | Test function | Sub-features | Tests |
| --- | --- | --- | --- | --- |
| 1 | Reset | `feature_01_reset` | 7 | `test_reset_values`, `test_reset_keeps_program`, `test_reset_clears_load_addr`, `test_reset_clears_halt`, `test_reset_clears_output`, `test_reset_during_load`, `test_reset_priority_over_load` |
| 2 | Program loading | `feature_02_program_loading` | 10 | `test_load_edge_detect`, `test_load_sequential`, `test_load_wrap`, `test_load_min_pulse`, `test_load_data_patterns`, `test_load_blocked_running`, `test_load_run_coincide`, `test_load_across_reset_release`, `test_load_while_halted`, `test_load_while_paused` |
| 3 | LOAD instruction | `feature_03_load_instruction` | 3 | `test_load_imm`, `test_load_clears_upper_bits`, `test_load_no_side_effects` |
| 4 | ADD instruction | `feature_04_add_instruction` | 6 | `test_add`, `test_add_zero`, `test_add_max_imm`, `test_add_wrap`, `test_add_wrap_to_zero`, `test_add_keeps_output` |
| 5 | SUB instruction | `feature_05_sub_instruction` | 4 | `test_sub`, `test_sub_wrap`, `test_sub_to_zero`, `test_sub_max_imm` |
| 6 | STORE instruction and output | `feature_06_store_and_output` | 6 | `test_store`, `test_store_output_hold`, `test_store_repeat_same_value`, `test_store_zero`, `test_output_changes_only_at_store`, `test_store_hold_in_pause` |
| 7 | XOR instruction (replaces OUT) | `feature_07_xor_instruction` | 8 | `test_xor`, `test_xor_zero_imm`, `test_xor_all_ones_imm`, `test_xor_reversible`, `test_xor_upper_bits`, `test_xor_equality_jz`, `test_xor_then_store`, `test_opcode_110_not_out` |
| 8 | JMP instruction | `feature_08_jmp_instruction` | 5 | `test_jmp_all_targets`, `test_jmp_self`, `test_jmp_forward`, `test_jmp_backward`, `test_jmp_to_last_word` |
| 9 | JZ instruction | `feature_09_jz_instruction` | 6 | `test_jz_taken`, `test_jz_not_taken`, `test_jz_sees_previous_result`, `test_jz_after_load_zero`, `test_jz_after_wrap_to_zero`, `test_jz_keeps_acc` |
| 10 | HALT instruction | `feature_10_halt_instruction` | 5 | `test_halt_freeze`, `test_halt_sticky`, `test_halt_first_word`, `test_halt_last_word`, `test_halt_keeps_output` |
| 11 | Run control (pause and resume) | `feature_11_run_control` | 5 | `test_pause`, `test_resume`, `test_idle_after_reset`, `test_single_step`, `test_pause_on_jump` |
| 12 | Program counter | `feature_12_program_counter` | 3 | `test_pc_increment`, `test_pc_wrap`, `test_pc_jump_at_last_word` |
| 13 | Single-cycle execution and IR | `feature_13_single_cycle_and_ir` | 3 | `test_single_cycle_vs_model`, `test_ir_content`, `test_ir_hold` |
| 14 | Ignored operand fields | `feature_14_ignored_operand_fields` | 4 | `test_ignored_jmp_bits`, `test_ignored_jz_bits`, `test_ignored_store_operand`, `test_ignored_halt_operand` |
| 15 | Cross-feature scenarios | `feature_15_cross_feature` | 5 | `test_countdown_program`, `test_all_opcodes_program`, `test_reload_after_halt`, `test_pause_load_resume`, `test_random_programs` |
| 16 | Input synchronizers | `feature_16_input_synchronizers` | 6 | `test_run_latency`, `test_run_stop_latency`, `test_reset_latency`, `test_short_reset_pulse`, `test_prog_load_latency`, `test_prog_data_must_be_held` |
 
The spreadsheet `test/TCPU8_Test_Plan.xlsx` lists features 1 to 15. Feature 16 was added after it was written, when the input synchronizers were put into the design.
 
## How the tests are written
 
- **Pins.** `ui_in` = `prog_data`, `uio_in[0]` = `run`, `uio_in[1]` = `prog_load`, `uo_out` = `out_data`.
- **Clock.** The inputs change right after a falling clock edge and the state is read on the next falling edge, after the registers have settled. No extra clock waits are needed.
- **Edge counts.** `run`, `prog_load` and `rst_n` act two clock edges late (see [design.md](design.md#input-timing-and-the-synchronizers)). The helper `run_edges(n)` sets `run` for n clocks and then waits for the delay to drain, so exactly n instructions commit and the numbers in the test plan (for example "after edge 2, 6 and 10") count instructions.
- **Loading.** The helper `write_word` follows the loading procedure: `prog_load` is high for 3 clocks and low for 3 clocks, with `prog_data` stable the whole time. `fresh(prog)` resets the CPU and loads a program (padded with HALT to 8 words).
- **Reference model.** Three tests (`test_single_step`, `test_single_cycle_vs_model`, `test_random_programs`) run the design and the Python model in lock step and compare `pc`, `acc`, `ir`, `out_r`, `halted`, `out_data` and the load address after every edge. The model includes the synchronizer delay. `test_random_programs` runs 1000 random programs of 64 edges each with random `run`, `prog_load`, `prog_data` and `rst_n`, with a fixed seed.
- **Outside the specified procedure.** Two tests deliberately break the rules to document what the RTL does: `test_short_reset_pulse` (`rst_n` low for one clock instead of at least 3) and `test_prog_data_must_be_held` (`prog_data` changed while `prog_load` is high, which stores the data present at the write edge).
## Run the RTL tests
 
From the repository root:
 
```
cd test
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
make clean
make
python -m cocotb_tools.check_results results.xml
```
 
`COCOTB_TEST_MODULES` in `test/Makefile` selects the test module (`testcases.tcpu8_test` for RTL). Icarus Verilog 12 is used. More detail is in [test/README.md](../test/README.md).
 
## Gate-level simulation
 
After hardening, the netlist is simulated with the GF180 cell models. A netlist is flattened, so the internal registers do not exist any more and a gate-level test can only look at the pins. For this reason there is a second test module, `test/testcases/test_cpu8_gl.py`. It checks the output pins only: a program ends with STORE, which copies ACC to `uo_out`, and the test reads `uo_out`.
 
| Test | What it checks |
| --- | --- |
| `test_reset_clears_output` | The output is 0x09 after LOAD 9 and STORE, and 0x00 after a reset. |
| `test_countdown_and_load_edge_detect` | The countdown program outputs 3, 2, 1 at the right edges and then holds. `prog_load` is held for 5 clocks per word, so one word must be written per pulse. |
| `test_alu_operations` | LOAD, ADD, SUB and XOR results, including wrap-around, seen through STORE. |
| `test_jmp` | A jump skips the word in between. |
| `test_jz_taken_and_not_taken` | JZ jumps when ACC is 0 and does not when it is not. |
| `test_halt_stops_cpu` | Nothing after a HALT runs. |
| `test_pause_holds_output` | The output does not change while `run` is low. |
| `test_inputs_are_synchronized` | STORE (the second instruction) does not show on the output before the 4th clock after `run` goes high. |
| `test_load_blocked_while_running` | A load attempt while `run` is high does not change word 0. |
 
To run it in RTL first:
 
```
cd test
make COCOTB_TEST_MODULES=testcases.test_cpu8_gl
```
 
In CI the `gds` workflow copies the netlist in and runs the gate-level test. To run it by hand, copy `runs/wokwi/final/pnl/tt_um_CPU8_LNMIIT.pnl.v` to `test/gate_level_netlist.v` and run `make GATES=yes PDK_ROOT=/path/to/pdk`.
 
## Timing stress test (post-PnR netlist with SDF delays)
 
The gate-level test above uses zero delays, so it changes inputs at a safe moment. The timing stress test runs the post-PnR netlist with the real delays from the hardening flow (SDF files in `runs/wokwi/final/sdf/`) and changes one input at many moments around the rising clock edge. It runs locally only; the CI gate-level test is unchanged.
 
### What it does
 
`test/testcases/test_cpu8_timing.py` uses the chip pins only. For each offset d (from -4 to +4 ns in 0.1 ns steps, relative to a rising edge of the clock pin; `prog_data` is swept from -8 to +4 ns) it changes one input, runs a short program, and classifies the result. The clock period is 33 ns.
 
| Sweep | Input changed at offset d | Result must be |
| --- | --- | --- |
| `sweep_run` | `run` high and low | the same instruction trace, with the start or stop moved by 0 or 1 clock (any other trace is ILLEGAL) |
| `sweep_prog_load` | rising edge, then falling edge of `prog_load` | exactly one word written: not zero, not two |
| `sweep_prog_data` | `prog_data` around the write edge | new word far before the edge, old word after it; a mix of both only inside a narrow window |
| `sweep_rst_release` | release of `rst_n` | a clean start (same result as after a fresh reset) |
 
Results are logged as windows and saved to `test/timing_results/<sweep>.csv`.
 
### How to run
 
```
cd test
cp ../runs/wokwi/final/pnl/tt_um_CPU8_LNMIIT.pnl.v gate_level_netlist.v
export PDK_ROOT=/path/to/pdk
rm -rf sim_build
make GATES=yes COCOTB_TEST_MODULES=testcases.test_cpu8_timing \
  SDF=$(realpath ../runs/wokwi/final/sdf/max_ss_125C_3v00/tt_um_CPU8_LNMIIT__max_ss_125C_3v00.sdf)
```
 
Use the `min_ff_n40C_3v60` SDF for the fast corner. Delete `sim_build` when the SDF or flags change. `SWEEP_STEP`, `SWEEP_MIN`, `SWEEP_MAX` and `CLK_NS` change the sweep (see the header of the test file).
 
### Results
 
All four sweeps pass in both corners: no illegal outcome and no X on `uo_out`. The offset is the input change relative to the clock edge (negative = before the edge).
 
| Sweep | Slow corner (ss, 125 C, 3.0 V) | Fast corner (ff, -40 C, 3.6 V) |
| --- | --- | --- |
| `run` | seen one clock earlier up to -1.2 ns; one clock later from -1.1 ns | boundary at about -0.25 ns |
| `prog_load` rise and fall | exactly one write at every offset | exactly one write at every offset |
| `prog_data` | new word up to -3.9 ns, mix from -3.8 to -3.3 ns, old word from -3.2 ns | new word up to -1.0 ns, one mixed word at -0.9 ns, old word from -0.8 ns |
| `rst_n` release | clean start at every offset | clean start at every offset |
 
What the results show:
 
- `run`, `prog_load` and `rst_n` go through two-flop synchronizers. A change right at the clock edge only decides whether the CPU sees it one clock earlier or later. State is never corrupted, and no word is written twice or lost.
- `prog_data` has no synchronizer, so bits that change inside the window are captured one by one and give a mixed word. The window is about 0.6 ns wide in the slow corner and 0.1 ns in the fast corner. The specification keeps `prog_data` stable for the whole time `prog_load` is high (at least 3 clocks, about 99 ns), so the margin is large.
- The boundaries are before the clock edge in both corners, so a change just after the edge is always captured on the next edge. This agrees with the positive hold slack in the timing report (+0.19 ns at 33 ns).
- The window moves with the corner by about 2.5 ns for `prog_data` and about 1 ns for `run`. This is the delay spread between the two corners.
### Limits
 
- Icarus ignores some timing arcs of the cell models: the select arc of 71 `mux2` cells and the `A1`/`A2` arcs of 15 XOR/XNOR cells (the simulator prints `Unable to match ModPath`). Internal read-path delays are therefore slightly optimistic. The inputs tested here reach their flops through matched arcs.
- No X appeared, even where a flop setup or hold check would be violated. The simulator most likely does not use the setup and hold values from the SDF, so the sweeps show where each signal is captured, not simulated metastability. The setup and hold margins come from static timing analysis (setup +0.47 ns, hold +0.19 ns at 33 ns, see [gds.md](gds.md)).
## Results
 
| Test set | Result |
| --- | --- |
| RTL simulation, 16 features, 86 sub-features | all pass |
| Gate-level pin-only test, 1 test function, 9 sub-features | pass |
| Timing stress sweeps on the post-PnR netlist with SDF delays (ss and ff corner), 4 sweeps | all pass, no illegal outcome, no X |
 
## Waveforms
 
Waveform screenshots are in `test/waveforms/`: `rtl_waveforms/` has one picture per sub-feature test and `gls_waveforms/` has one per gate-level test. A run also writes `tb.fst` in `test/`, which opens in GTKWave (`gtkwave tb.fst`) or Surfer (`surfer tb.fst`).
 
## CI workflows
 
- `test` runs the RTL test suite on every push, checks `results.xml` and uploads it, so a failed cocotb test fails the workflow.
- `gds` runs the Tiny Tapeout GF180 hardening flow, the precheck and the gate-level test.
- `docs` builds the documentation page from `docs/info.md`.
- `fpga` is the FPGA build workflow from the Tiny Tapeout template.
 
