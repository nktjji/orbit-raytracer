"""Measure four render strategies and require byte-for-byte identical results."""

import argparse
import os
import platform
from dataclasses import replace
from statistics import median
from time import perf_counter

from orbit.render import Settings, render


def benchmark(width: int, workers: int, repeats: int) -> None:
    base = Settings(width=width, samples=2, depth=6, seed=42)
    modes = [
        ("Linear, serial", replace(base, bvh=False), 1, "process"),
        ("BVH, serial", base, 1, "process"),
        (f"BVH, {workers} threads", base, workers, "thread"),
        (f"BVH, {workers} processes", base, workers, "process"),
    ]
    print(f"{platform.python_implementation()} {platform.python_version()} | "
          f"{platform.system()} {platform.machine()} | {os.cpu_count()} logical CPUs")
    print(f"orbit | {base.width} x {base.height} | {base.samples} spp | "
          f"depth {base.depth} | seed {base.seed} | {repeats} run(s) per mode")
    print("Elapsed seconds include scene setup and worker startup, exclude file I/O.")
    reference = None
    baseline = None
    for name, cfg, count, backend in modes:
        times = []
        for _ in range(repeats):
            start = perf_counter()
            rows = render(cfg, count, backend)
            times.append(perf_counter() - start)
            if reference is None:
                reference = rows
            elif rows != reference:
                raise RuntimeError(f"Pixel mismatch in {name}")
        elapsed = median(times)
        if baseline is None:
            baseline = elapsed
        runs = ", ".join(f"{t:.3f}" for t in times)
        print(f"{name:20}  {elapsed:7.3f} s  {baseline / elapsed:6.2f}x  [{runs}]", flush=True)
    print("All modes produced identical pixels.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=int, default=128)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.width < 2 or not 2 <= args.workers <= 61 or args.repeats < 1:
        parser.error("use width >= 2, workers between 2 and 61 and repeats >= 1")
    benchmark(args.width, args.workers, args.repeats)
