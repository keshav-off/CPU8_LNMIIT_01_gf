# TCPU-8 testbench
 
The cocotb testbench drives the TCPU-8 Tiny Tapeout wrapper for RTL and gate-level simulation. For general cocotb guidance, see the [Tiny Tapeout testing guide](https://tinytapeout.com/hdl/testing/).
 
For the design description see [docs/design.md](../docs/design.md), and for what each test checks see [docs/verification.md](../docs/verification.md). The test plan is in `TCPU8_Test_Plan.xlsx`.
 
## Prerequisites
 
Install Icarus Verilog (12.0 is used in CI), GTKWave and Python 3.9 or newer. Then install the Python packages from `requirements.txt`:
 
```
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```
 
## Folder layout
 
```
test/
  Makefile                  cocotb + Icarus flow (RTL and gate level)
  tb.v                      Verilog top used by cocotb, dumps the waveform
  testcases/
    tcpu8_test.py           RTL tests: 16 features, 86 sub-features
    test_cpu8_gl.py         pin-only tests for the gate-level simulation
    test_cpu8_timing.py     timing stress sweeps (post-PnR netlist with SDF delays, local only)
  timing_results            stress testing results 
  waveforms/
    rtl_waveforms/          one picture per RTL sub-feature test
    gls_waveforms/          one picture per gate-level test
  TCPU8_Test_Plan.xlsx      test plan
  requirements.txt          Python packages
```
 
## Pin mapping
 
| Wrapper pin | Meaning |
| --- | --- |
| `ui_in[7:0]` | `prog_data`, instruction byte |
| `uio_in[0]` | `run` |
| `uio_in[1]` | `prog_load`, rising-edge strobe |
| `uo_out[7:0]` | `out_data`, output register |
 
## RTL simulation
 
Run from this directory:
 
```
make clean
make
python -m cocotb_tools.check_results results.xml
```
 
The Makefile selects the test module with `COCOTB_TEST_MODULES` (`testcases.tcpu8_test` for RTL). Each feature is one cocotb test and each sub-feature is a function inside it. The log shows every sub-feature by name, and a failing one is reported with its name and the values it expected.
 
To run the pin-only test in RTL:
 
```
make clean
make COCOTB_TEST_MODULES=testcases.test_cpu8_gl
```
 
## Gate-level simulation
 
First harden the design. The Tiny Tapeout flow writes the powered netlist to `runs/wokwi/final/pnl/<top_module>.pnl.v`. The top module name is in `info.yaml`. From this directory, copy the netlist and run the test:
 
```
cp ../runs/wokwi/final/pnl/tt_um_CPU8_LNMIIT.pnl.v gate_level_netlist.v
make clean
make GATES=yes PDK_ROOT=/path/to/pdk
python -m cocotb_tools.check_results results.xml
```
 
In the `gds` workflow the netlist is copied in automatically and the module `testcases.test_cpu8_gl` is run. A gate-level netlist does not keep the RTL hierarchy, so this test checks the top-level pins only (`uo_out`) and never reads `pc`, `acc`, `ir` or `halted`.
 
## Timing stress test (SDF)
 
`testcases/test_cpu8_timing.py` changes `run`, `prog_load`, `prog_data` and `rst_n` at many moments around the clock edge on the post-PnR netlist with real delays. It is run locally only. Copy the netlist as above, then:
 
```
rm -rf sim_build
make GATES=yes COCOTB_TEST_MODULES=testcases.test_cpu8_timing \
  SDF=$(realpath ../runs/wokwi/final/sdf/max_ss_125C_3v00/tt_um_CPU8_LNMIIT__max_ss_125C_3v00.sdf)
```
 
Use the `min_ff_n40C_3v60` SDF for the fast corner. The results and their meaning are in [docs/verification.md](../docs/verification.md#timing-stress-test-post-pnr-netlist-with-sdf-delays). Delete `sim_build` whenever the SDF or compile flags change.
 
## View the waveform
 
The simulator writes `tb.fst`. Open it with GTKWave:
 
```
gtkwave tb.fst
```
 
Or use Surfer:
 
```
surfer tb.fst
```
 
## Timing notes for writing tests
 
- `run`, `prog_load` and `rst_n` go through two-flop synchronizers, so they act two clock edges late. The first instruction commits on the 3rd edge after `run` goes high, and two more instructions still run after `run` goes low.
- Change inputs right after a falling clock edge and read results on the next falling edge. Then the values have settled and no extra clock waits are needed.
- Hold `rst_n` low for at least 3 clocks. Load a word by holding `prog_load` high for at least 3 clocks and low for at least 3 clocks, with `prog_data` stable the whole time.
- The helper `run_edges(n)` raises `run` for n clocks and waits for the delay to drain, so exactly n instructions commit.
- `out_data` changes only when a STORE executes.
- On old Icarus versions (10.x), single-bit writes like `dut.uio_in[1].value = 1` fail. Write the whole vector: `dut.uio_in.value = 0b10`.
- Opcode 110 is XOR in this design. In the specification it was OUT.
 
