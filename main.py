"""Command-line entry point for Orbit."""

import argparse
import os
from pathlib import Path
from time import perf_counter

from orbit.output import write_ppm, write_preview
from orbit.render import Settings, VIEWS, render
from orbit.scenes import SCENES


def arguments():
    parser = argparse.ArgumentParser(description="Orbit | Pure Python CPU ray tracer",
                                     formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--scene", choices=SCENES, default="orbit", help="scene to render")
    parser.add_argument("--view", choices=VIEWS, default="beauty", help="shading or debug output")
    parser.add_argument("--width", type=int, default=320, help="image width in pixels")
    parser.add_argument("--samples", type=int, default=4, help="camera rays per pixel")
    parser.add_argument("--depth", type=int, default=6, help="maximum ray segments per path")
    parser.add_argument("--seed", type=int, default=42, help="random sampling seed")
    parser.add_argument("--fov", type=float, help="vertical field of view in degrees")
    parser.add_argument("--aperture", type=float, help="lens diameter, zero for pinhole")
    parser.add_argument("--focus", type=float, help="focus distance in scene units")
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1),
                        help="parallel workers, use 1 to run serially")
    parser.add_argument("--backend", choices=("process", "thread"), default="process",
                        help="execution model for multiple workers")
    parser.add_argument("--linear", action="store_true", help="test every sphere without BVH")
    parser.add_argument("-o", "--output", type=Path, default=Path("render.ppm"),
                        help="destination .ppm path")
    parser.add_argument("--preview", action="store_true", help="also save a .png for display")
    args = parser.parse_args()
    if not 1 <= args.workers <= 61:
        parser.error("choose between 1 and 61 workers")
    if args.output.suffix.lower() != ".ppm":
        parser.error("use an output filename ending in .ppm")
    try:
        settings = Settings(
            scene=args.scene, width=args.width, samples=args.samples, depth=args.depth,
            seed=args.seed, view=args.view, fov=args.fov, aperture=args.aperture,
            focus=args.focus, bvh=not args.linear,
        )
    except ValueError as error:
        parser.error(str(error))
    return args, settings


def main():
    args, settings = arguments()
    print(f"{settings.scene} | {settings.width} x {settings.height} | {settings.view}", flush=True)

    def report(row, height):
        if row % max(1, height // 10) == 0 or row == height:
            print(f"\rRendering {row / height:5.1%}", end="", flush=True)

    start = perf_counter()
    rows = render(settings, args.workers, args.backend, report)
    print(f" | {perf_counter() - start:.2f} seconds")
    write_ppm(args.output, rows)
    print(f"Saved {args.output}")
    if args.preview:
        preview = args.output.with_suffix(".png")
        write_preview(preview, rows)
        print(f"Saved {preview}")


if __name__ == "__main__":
    main()
