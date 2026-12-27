import argparse
from gem5.components.boards.simple_board import SimpleBoard
from gem5.components.cachehierarchies.ruby.mesi_two_level_cache_hierarchy import (
    MESITwoLevelCacheHierarchy,
)
from gem5.components.memory.single_channel import SingleChannelDDR3_1600
from gem5.components.processors.simple_processor import SimpleProcessor
from gem5.components.processors.cpu_types import CPUTypes
from gem5.isas import ISA
from gem5.resources.resource import BinaryResource
from gem5.simulate.simulator import Simulator

p = argparse.ArgumentParser()
p.add_argument("binary")
p.add_argument("args", nargs="*")
p.add_argument("--cores", type=int, default=4)
a = p.parse_args()

cache = MESITwoLevelCacheHierarchy(
    l1d_size="32KiB", l1d_assoc=8,
    l1i_size="32KiB", l1i_assoc=8,
    l2_size="256KiB", l2_assoc=8,
    num_l2_banks=a.cores,
)
memory = SingleChannelDDR3_1600(size="512MiB")
proc = SimpleProcessor(cpu_type=CPUTypes.TIMING, isa=ISA.X86, num_cores=a.cores, clk_freq="1GHz")
board = SimpleBoard(clk_freq="1GHz", processor=proc, memory=memory, cache_hierarchy=cache)
board.set_se_binary_workload(BinaryResource(local_path=a.binary), arguments=a.args)

sim = Simulator(board=board)
sim.run()
print(f"Exiting @ tick {sim.get_current_tick()} because {sim.get_last_exit_event_cause()}")
