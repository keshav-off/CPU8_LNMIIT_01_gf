# SPDX-License-Identifier: Apache-2.0
"""
TCPU-8 timing stress test (edge-case sweeps).

Purpose
-------
Change one input at many moments close to the rising clock edge and check that the
chip always ends in a LEGAL state. Run it on the post-PnR netlist with SDF delays
(see test/README.md). It also runs in RTL, where it only proves the test itself.

Pins only (the gate-level netlist is flat):
    ui_in = prog_data, uio_in[1] = prog_load, uio_in[0] = run, uo_out = out_data

How an offset is defined
------------------------
offset d (ns) is the time of the input change relative to a rising edge of the clk PIN.
d < 0 : change BEFORE the edge,  d > 0 : change AFTER the edge.
The clock reaches the flops later than the pin (clock tree), and the input reaches the
flop D pin later than the input pin (input buffer), so the real window is not at d = 0.
That is why the default sweep is wide.

Sweeps (one cocotb test each)
-----------------------------
 sweep_run       run goes high and low at offset d. The capture edge may move by one
                 clock; any shift of +0/+1 clock on either run edge is legal. Anything else is ILLEGAL.
 sweep_prog_load prog_load rising edge, and falling edge, at offset d. Exactly one word must be
                 written (not zero, not two).
 sweep_prog_data prog_data (NOT synchronized) changes at offset d around the write edge.
                 Far from the edge the result must be clean; inside the window any value is
                 reported (old word, new word, mix of both, or X).
 sweep_rst_release rst_n released at offset d. The CPU must start clean afterwards.

Settings (environment variables)
--------------------------------
 CLK_NS      clock period in ns            (default 33)
 SWEEP_MIN   first offset in ns            (default -4)
 SWEEP_MAX   last offset in ns             (default 4)
 SWEEP_STEP  step in ns                    (default 0.1)
 DATA_MIN/MAX prog_data sweep range in ns   (default -8 / 4, its path is longer)
 DATA_GUARD  prog_data: d <= -guard must give the new word        (default 5)
 DATA_GUARD_POS prog_data: d >= +guard must give the old word     (default 1)
 STRICT_X    1 = a result with X also fails the test (default 0: X is only reported)

Results are logged as windows and saved to timing_results/<sweep>.csv
"""

import csv
import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

PERIOD_NS = float(os.environ.get("CLK_NS", "33"))
PER_PS = int(round(PERIOD_NS * 1000))
HALF_PS = PER_PS // 2
SWEEP_MIN = float(os.environ.get("SWEEP_MIN", "-4"))
SWEEP_MAX = float(os.environ.get("SWEEP_MAX", "4"))
SWEEP_STEP = float(os.environ.get("SWEEP_STEP", "0.1"))
DATA_MIN = float(os.environ.get("DATA_MIN", "-8"))      # prog_data has a longer path: sweep further back
DATA_MAX = float(os.environ.get("DATA_MAX", "4"))
DATA_GUARD = float(os.environ.get("DATA_GUARD", "5"))   # d <= -guard must give the NEW word
DATA_GUARD_POS = float(os.environ.get("DATA_GUARD_POS", "1"))  # d >= +guard must give the OLD word
STRICT_X = os.environ.get("STRICT_X", "0") == "1"


def LOAD(i): return 0x00 | i
def ADD(i):  return 0x20 | i
STORE = 0x60
HALT = 0xE0
LAT = 2                      # synchronizer stages on run / prog_load / rst_n

# program used by the run and reset sweeps: out shows ACC after every second instruction
PROG_Q = [ADD(1), STORE] * 4
# program for the load and data sweeps: word 0 is the word that gets overwritten
PROG_PRE = [LOAD(1), STORE]


# ---------------------------------------------------------------- helpers
def drive(dut, run=0, load=0, data=None):
    dut.uio_in.value = (load << 1) | run
    if data is not None:
        dut.ui_in.value = data


async def step(dut, n=1):
    """n rising edges, then return on the falling edge."""
    for _ in range(n):
        await RisingEdge(dut.clk)
        await FallingEdge(dut.clk)


async def reset(dut, edges=LAT + 1):
    drive(dut, run=0, load=0)
    dut.rst_n.value = 0
    await step(dut, edges)
    dut.rst_n.value = 1
    await step(dut, LAT)


async def load_prog(dut, prog, hold=LAT + 1, gap=LAT + 1):
    for word in prog + [HALT] * (8 - len(prog)):
        drive(dut, run=0, load=1, data=word)
        await step(dut, hold)
        drive(dut, run=0, load=0)
        await step(dut, gap)


async def fresh(dut, prog):
    await reset(dut)
    await step(dut, 1)
    await load_prog(dut, prog)


async def run_edges(dut, n):
    """run = 1 for n clocks, then run = 0 and wait LAT clocks: exactly n instructions commit."""
    drive(dut, run=1, load=0)
    await step(dut, n)
    drive(dut, run=0, load=0)
    await step(dut, LAT)


def read_out(dut):
    """uo_out as int, or None if it holds X / Z."""
    try:
        return int(dut.uo_out.value)
    except ValueError:
        return None


async def init(dut):
    cocotb.start_soon(Clock(dut.clk, PERIOD_NS, unit="ns").start())
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await FallingEdge(dut.clk)
    await step(dut, 2 + LAT)       # first reset has to go through the synchronizer


def offsets(lo=None, hi=None):
    lo = SWEEP_MIN if lo is None else lo
    hi = SWEEP_MAX if hi is None else hi
    n = int(round((hi - lo) / SWEEP_STEP))
    return [round(lo + i * SWEEP_STEP, 4) for i in range(n + 1)]


def ps(d):
    return int(round(d * 1000))


def fmt(v):
    return "X" if v is None else f"0x{v:02X}"


def report(dut, name, rows, legal):
    """Log the windows (runs of equal outcome), save the CSV, return the failing rows."""
    os.makedirs("timing_results", exist_ok=True)
    with open(f"timing_results/{name}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["offset_ns", "outcome", "detail"])
        for r in rows:
            w.writerow(r)
    dut._log.info(f"=== {name}: offset window (ns) -> outcome ===")
    start = 0
    for i in range(1, len(rows) + 1):
        if i == len(rows) or rows[i][1] != rows[start][1]:
            dut._log.info(f"  {rows[start][0]:+6.2f} .. {rows[i - 1][0]:+6.2f}   {rows[start][1]}")
            start = i
    bad = [r for r in rows if r[1] not in legal]
    xs = [r for r in rows if r[1] == "X"]
    if xs:
        dut._log.warning(f"{name}: {len(xs)} offsets gave X on uo_out "
                         f"({xs[0][0]:+.2f}..{xs[-1][0]:+.2f} ns)")
    return bad


# ---------------------------------------------------------------- 1. run
def predict(commit_from, commit_to, total):
    """uo_out after each clock for PROG_Q if instructions commit on edges commit_from..commit_to."""
    pc = acc = out = 0
    trace = []
    for t in range(total):
        if commit_from <= t <= commit_to:
            ins = PROG_Q[pc]
            op, imm = ins >> 5, ins & 0x1F
            if op == 1:
                acc = (acc + imm) & 0xFF
            elif op == 3:
                out = acc
            pc = (pc + 1) & 7
        trace.append(out)
    return trace


@cocotb.test()
async def sweep_run(dut):
    await init(dut)
    await fresh(dut, PROG_Q)
    width = 4
    total = width + 6
    rows = []
    for d in offsets():
        await reset(dut)
        obs = []

        async def monitor():
            for _ in range(total):
                await RisingEdge(dut.clk)
                await FallingEdge(dut.clk)
                obs.append(read_out(dut))

        mon = cocotb.start_soon(monitor())          # edge number 0 = first rising edge
        await RisingEdge(dut.clk)                   # edge 0
        await Timer(PER_PS + ps(d), "ps")           # edge 1, shifted by d
        drive(dut, run=1)
        await Timer(width * PER_PS, "ps")           # edge 1 + width, shifted by d
        drive(dut, run=0)
        await mon
        if any(v is None for v in obs):
            rows.append((d, "X", " ".join(fmt(v) for v in obs)))
            continue
        # run is captured on edge cr (rise) and cf (fall); a late capture moves it by one clock.
        # The first instruction commits two edges after the capture edge.
        hits = [(cr, cf) for cr in (1, 2) for cf in (1 + width, 2 + width)
                if predict(cr + 2, cf + 1, total) == obs]
        if hits:
            label = "OK start+" + "/".join(sorted({str(h[0] - 1) for h in hits})) \
                    + " stop+" + "/".join(sorted({str(h[1] - 1 - width) for h in hits}))
            rows.append((d, label, ""))
        else:
            rows.append((d, "ILLEGAL", " ".join(fmt(v) for v in obs)))
    bad = report(dut, "sweep_run", rows, legal={r[1] for r in rows if r[1].startswith("OK")})
    assert not [r for r in bad if r[1] == "ILLEGAL" or STRICT_X], f"run sweep failed: {bad[:5]}"


# ---------------------------------------------------------------- 2. prog_load
WORD = LOAD(0x15)


async def load_point(dut, d, edge):
    """Write WORD to address 0 with prog_load rising (edge='rise') or falling (edge='fall') at offset d."""
    await fresh(dut, PROG_PRE)                       # word 0 = LOAD 1, word 1 = STORE
    await reset(dut)
    drive(dut, run=0, load=0, data=WORD)
    await step(dut, 1)                               # now just after a falling edge
    if edge == "rise":
        await Timer(HALF_PS + ps(d), "ps")           # rising edge, shifted by d
        drive(dut, load=1)
        await Timer(6 * PER_PS, "ps")
        drive(dut, load=0)
    else:
        drive(dut, load=1)
        await Timer(HALF_PS + 6 * PER_PS + ps(d), "ps")
        drive(dut, load=0)
    await step(dut, LAT + 3)
    await run_edges(dut, 2)                          # LOAD x ; STORE
    v = read_out(dut)
    if v is None:
        return "X", ""
    if v == 0x15:
        return "OK one write", ""
    if v == 0x01:
        return "NO-WRITE", fmt(v)
    if v == 0x00:
        return "DOUBLE-WRITE", fmt(v)
    return "ILLEGAL", fmt(v)


@cocotb.test()
async def sweep_prog_load(dut):
    await init(dut)
    fails = []
    for edge in ("rise", "fall"):
        rows = []
        for d in offsets():
            label, detail = await load_point(dut, d, edge)
            rows.append((d, label, detail))
        bad = report(dut, f"sweep_prog_load_{edge}", rows, legal={"OK one write"})
        fails += [r for r in bad if r[1] != "X" or STRICT_X]
    assert not fails, f"prog_load sweep failed: {fails[:5]}"


# ---------------------------------------------------------------- 3. prog_data
D_OLD = LOAD(0x15)       # 10101 on the immediate bits
D_NEW = LOAD(0x0A)       # 01010: every immediate bit differs, so a mix shows up


async def data_point(dut, d):
    await fresh(dut, PROG_PRE)
    await reset(dut)
    drive(dut, run=0, load=0, data=D_OLD)
    await step(dut, 1)                               # just after falling edge F0
    drive(dut, load=1)                               # captured on edge 1, word written on edge 3
    await Timer(HALF_PS + 2 * PER_PS + ps(d), "ps")  # write edge, shifted by d
    dut.ui_in.value = D_NEW
    await step(dut, 4)
    drive(dut, load=0)
    await step(dut, LAT + 3)
    await run_edges(dut, 2)
    v = read_out(dut)
    if v is None:
        return "X"
    if v == (D_NEW & 0x1F):
        return "new word"
    if v == (D_OLD & 0x1F):
        return "old word"
    if v == 0x01:
        return "NO-WRITE"
    return f"MIX {fmt(v)}"


@cocotb.test()
async def sweep_prog_data(dut):
    await init(dut)
    rows = []
    for d in offsets(DATA_MIN, DATA_MAX):
        rows.append((d, await data_point(dut, d), ""))
    report(dut, "sweep_prog_data", rows, legal={"new word", "old word"})
    # prog_data is not synchronized: only far from the edge the result must be clean
    wrong = [r for r in rows if (r[0] <= -DATA_GUARD and r[1] != "new word")
             or (r[0] >= DATA_GUARD_POS and r[1] != "old word")]
    assert not wrong, f"prog_data not clean outside -{DATA_GUARD}..+{DATA_GUARD_POS} ns: {wrong[:5]}"


# ---------------------------------------------------------------- 4. rst_n release
async def rst_point(dut, d):
    await fresh(dut, PROG_Q)
    await run_edges(dut, 4)                          # ACC = 2, out = 2, PC = 4
    dut.rst_n.value = 0
    await step(dut, 5)                               # on a falling edge
    await Timer(HALF_PS + ps(d), "ps")               # rising edge, shifted by d
    dut.rst_n.value = 1
    await step(dut, LAT + 3)
    await run_edges(dut, 4)                          # clean start: ADD STORE ADD STORE -> 2
    v = read_out(dut)
    if v is None:
        return "X"
    return "OK clean start" if v == 2 else f"ILLEGAL {fmt(v)}"


@cocotb.test()
async def sweep_rst_release(dut):
    await init(dut)
    rows = []
    for d in offsets():
        rows.append((d, await rst_point(dut, d), ""))
    bad = report(dut, "sweep_rst_release", rows, legal={"OK clean start"})
    assert not [r for r in bad if r[1] != "X" or STRICT_X], f"rst_n sweep failed: {bad[:5]}"
