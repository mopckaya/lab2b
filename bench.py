
from pathlib import Path
from time import perf_counter
import tracemalloc

path = Path("repeat.log")
block = Path("events.log").read_text(encoding="utf-8") + "\n"


def measure(mode: str):
    tracemalloc.start()
    start = perf_counter()
    with path.open(encoding="utf-8") as src:
        lines = src if mode == "stream" else src.readlines()
        count = sum(1 for line in lines if line.strip())
    seconds = perf_counter() - start
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return count, round(seconds, 4), round(peak / 1024**2, 3)


for copies in (100, 1000, 5000):
    with path.open("w", encoding="utf-8") as dst:
        for _ in range(copies):
            dst.write(block)
    for mode in ("stream", "list"):
        for trial in range(1, 4):
            print(copies, mode, trial, *measure(mode))
