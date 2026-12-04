# Makefile
# See https://docs.cocotb.org/en/stable/quickstart.html for more info

# defaults
SIM ?= icarus
FST ?= -fst # Use more efficient FST format
TOPLEVEL_LANG ?= verilog
SRC_DIR = $(PWD)/../src
PROJECT_SOURCES = tt_um_CPU8_LNMIIT.v TCPU_8.v alu.v decoding_unit.v execution_unit.v program_counter.v program_loader.v program_memory.v 


ifneq ($(GATES),yes)

# RTL simulation:
SIM_BUILD				= sim_build/rtl
VERILOG_SOURCES += $(addprefix $(SRC_DIR)/,$(PROJECT_SOURCES))
COCOTB_TEST_MODULES = testcases.tcpu8_test
#export PYTHONPATH=$(PWD)/testcases/reset_feature:$(PYTHONPATH)


else

# Gate level simulation:
COMPILE_ARGS    += -DGL_TEST
COMPILE_ARGS    += -DUSE_POWER_PINS
COMPILE_ARGS    += -DSIM
VERILOG_SOURCES += $(PDK_ROOT)/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu7t5v0/verilog/primitives.v
VERILOG_SOURCES += $(PDK_ROOT)/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu7t5v0/verilog/gf180mcu_fd_sc_mcu7t5v0.v

ifeq ($(SDF),)
# normal gate-level run (CI): no real delays
SIM_BUILD       = sim_build/gl
COMPILE_ARGS    += -DFUNCTIONAL
COMPILE_ARGS    += -DUNIT_DELAY=\#1
else
# timing run: real delays from SDF (local only)
SIM_BUILD       = sim_build/gl_sdf
COMPILE_ARGS    += -gspecify
COCOTB_PLUSARGS += +SDF=$(SDF)
endif

# this gets copied in by the GDS action workflow
VERILOG_SOURCES += $(PWD)/gate_level_netlist.v
COCOTB_TEST_MODULES = testcases.test_cpu8_gl

endif

# Allow sharing configuration between design and testbench via `include`:
COMPILE_ARGS 		+= -I$(SRC_DIR)

# Include the testbench sources:
VERILOG_SOURCES += $(PWD)/tb.v
TOPLEVEL = tb

# List test modules to run, separated by commas and without the .py suffix:


# include cocotb's make rules to take care of the simulator setup
include $(shell cocotb-config --makefiles)/Makefile.sim
