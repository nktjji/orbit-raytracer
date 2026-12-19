import subprocess
import sys
import zlib
from dataclasses import replace
from pathlib import Path
from random import Random
from struct import unpack
from tempfile import TemporaryDirectory
from unittest import TestCase

from orbit.math3d import Ray, Vec3
from orbit.output import write_ppm, write_preview
from orbit.render import BLACK, WHITE, Renderer, Settings, channel, diagnostic, render, trace
from orbit.scenes import make_scene


class RenderTests(TestCase):
    def test_api_rejects_invalid_settings(self):
        for options in ({"scene": "missing"}, {"samples": -1}, {"view": "unknown"},
                        {"width": 1}, {"focus": 0}, {"fov": 180}, {"aperture": -1}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                Settings(**options)
        with self.assertRaises(ValueError):
            render(Settings(), backend="unknown")

    def test_gradient_exact_values(self):
        rows = render(Settings(scene="gradient", width=4))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0], bytes([0, 0, 0, 85, 0, 0, 170, 0, 0, 255, 0, 0]))
        self.assertEqual(rows[-1][:3], bytes([0, 255, 0]))
        self.assertEqual(rows[-1][-3:], bytes([255, 255, 0]))

    def test_debug_views_and_depth_limit(self):
        world = make_scene("sphere").world
        ray = Ray(Vec3(0, 0, 4), Vec3(0, 0, -1))
        self.assertEqual(diagnostic(ray, world, "mask"), WHITE)
        self.assertEqual(diagnostic(ray, world, "normals"), Vec3(0.5, 0.5, 1))
        self.assertEqual(trace(ray, world, Random(5), 0), BLACK)
        downward = Ray(Vec3(0, 1, 4), Vec3(0, -1, 0))
        self.assertEqual(diagnostic(downward, make_scene("trio").world, "mask"), BLACK)

    def test_channels(self):
        self.assertEqual(channel(0.25, True), 128)
        self.assertEqual(channel(0.25, False), 64)
        self.assertEqual(channel(-1.0, True), 0)
        self.assertEqual(channel(3.0, True), 255)

    def test_sampling_positions(self):
        rng = Random(2)
        camera = Renderer(Settings(scene="sky", samples=1))
        self.assertEqual(camera.offset(0, rng), (0.5, 0.5))
        grid = Renderer(Settings(scene="sky", samples=9))
        offsets = [grid.offset(i, rng) for i in range(9)]
        self.assertEqual(len({(int(3 * x), int(3 * y)) for x, y in offsets}), 9)
        self.assertTrue(all(0 <= x < 1 and 0 <= y < 1 for x, y in offsets))

    def test_parallel_and_serial_are_identical(self):
        cfg = Settings(width=18, samples=2)
        reference = render(cfg)
        self.assertEqual(render(cfg, workers=2, backend="thread"), reference)
        self.assertEqual(render(cfg, workers=2, backend="process"), reference)
        self.assertEqual(render(replace(cfg, bvh=False)), reference)
        self.assertNotEqual(render(replace(cfg, seed=7)), reference)

    def test_dimensions_and_progress(self):
        cfg = Settings(scene="sky", width=16, samples=1)
        log = []
        rows = render(cfg, progress=lambda i, n: log.append((i, n)))
        self.assertEqual(len(rows), 9)
        self.assertTrue(all(len(row) == 48 for row in rows))
        self.assertEqual(log, [(i, 9) for i in range(1, 10)])


class FileTests(TestCase):
    def test_ppm_and_preview_have_the_same_pixels(self):
        rows = render(Settings(scene="trio", width=16, samples=2))
        with TemporaryDirectory() as folder:
            ppm = Path(folder) / "nested" / "test.ppm"
            png = ppm.with_suffix(".png")
            write_ppm(ppm, rows)
            write_preview(png, rows)
            tokens = ppm.read_text("ascii").split()
            self.assertEqual(tokens[:4], ["P3", "16", "9", "255"])
            self.assertEqual(bytes(map(int, tokens[4:])), b"".join(rows))

            data = png.read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(unpack(">II", data[16:24]), (16, 9))
            pos = 8
            while pos < len(data):
                size = int.from_bytes(data[pos:pos + 4], "big")
                tag = data[pos + 4:pos + 8]
                block = data[pos + 8:pos + 8 + size]
                crc = int.from_bytes(data[pos + 8 + size:pos + 12 + size], "big")
                self.assertEqual(crc, zlib.crc32(tag + block))
                if tag == b"IDAT":
                    raw = zlib.decompress(block)
                    self.assertEqual(raw, b"".join(b"\x00" + row for row in rows))
                pos += size + 12
            self.assertEqual(tag, b"IEND")

    def test_cli_writes_both_formats(self):
        script = Path(__file__).resolve().parents[1] / "main.py"
        with TemporaryDirectory() as folder:
            subprocess.run([sys.executable, str(script), "--scene", "gradient", "--width", "4",
                            "--preview"], cwd=folder, capture_output=True, check=True)
            self.assertTrue((Path(folder) / "render.ppm").is_file())
            self.assertTrue((Path(folder) / "render.png").is_file())

    def test_cli_rejects_bad_options(self):
        script = Path(__file__).resolve().parents[1] / "main.py"
        for flag, value in [("--width", "1"), ("--samples", "0"), ("--depth", "0"),
                            ("--focus", "nan"), ("--fov", "180"), ("--aperture", "-2"),
                            ("--workers", "0"), ("--output", "bad.txt")]:
            with self.subTest(flag=flag):
                result = subprocess.run([sys.executable, str(script), flag, value],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)
                self.assertIn("error:", result.stderr)
