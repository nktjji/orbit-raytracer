"""Path tracing and deterministic sampling, one image row at a time."""

from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from math import exp, isfinite, isqrt, sqrt
from random import Random
from typing import Callable

from .camera import Camera
from .geometry import Hit, World
from .materials import Diffuse
from .math3d import Ray, Vec3, random_unit
from .scenes import SCENES, make_scene

BLACK = Vec3(0, 0, 0)
WHITE = Vec3(1, 1, 1)
SUN = Vec3(-0.72, 0.84, 0.57).unit()
SUN_COLOR = Vec3(1.13, 0.91, 0.72)
RIM = Vec3(1.0, 0.27, -0.53).unit()
HORIZON = Vec3(1.15, 0.85, 0.58)
ZENITH = Vec3(0.042, 0.18, 0.39)
VIEWS = ("beauty", "normals", "mask")


@dataclass(frozen=True, slots=True)
class Settings:
    scene: str = "orbit"
    width: int = 320
    samples: int = 4
    depth: int = 6
    seed: int = 42
    view: str = "beauty"
    fov: float | None = None
    aperture: float | None = None
    focus: float | None = None
    bvh: bool = True

    def __post_init__(self):
        if self.scene not in SCENES or self.view not in VIEWS:
            raise ValueError("unknown scene or view")
        if self.width < 2 or self.samples < 1 or not 1 <= self.depth <= 100:
            raise ValueError("width must be >= 2, samples >= 1 and depth between 1 and 100")
        if self.fov is not None and not 0 < self.fov < 180:
            raise ValueError("fov must be between 0 and 180 degrees, exclusive")
        if self.focus is not None and (not isfinite(self.focus) or self.focus <= 0):
            raise ValueError("focus must be positive and finite")
        if self.aperture is not None and (not isfinite(self.aperture) or self.aperture < 0):
            raise ValueError("aperture must be nonnegative and finite")

    @property
    def height(self) -> int:
        return self.width if self.scene == "gradient" else round(self.width * 9 / 16)


def sky(direction: Vec3, highlights: bool = True) -> Vec3:
    """An analytic sky with warm haze at the horizon and two highlights."""
    height = max(direction.y, 0)
    haze = exp(-16 * height)
    color = ZENITH * (1 - haze) + HORIZON * haze
    color += Vec3(0.26, 0.64, 1.0) * (0.24 * exp(-((height - 0.14) / 0.16) ** 2))
    color += Vec3(0.30, 0.19, 0.09) * height
    if highlights:
        color += SUN_COLOR * (6 * max(0.0, direction.dot(SUN)) ** 160)
        color += Vec3(2.0, 2.2, 2.6) * max(0.0, direction.dot(RIM)) ** 100
    return color


def sunlight(hit: Hit, world: World, rng: Random) -> Vec3:
    # Sample a small spread of directions to soften the edge of a shadow.
    direction = (SUN + random_unit(rng) * 0.085).unit()
    cosine = hit.normal.dot(direction)
    if cosine <= 0 or world.hit(Ray(hit.point, direction)) is not None:
        return BLACK
    return SUN_COLOR * cosine


def trace(ray: Ray, world: World, rng: Random, remaining: int,
          highlights: bool = True) -> Vec3:
    if remaining == 0:
        return BLACK
    hit = world.hit(ray)
    if hit is None:
        return sky(ray.direction, highlights)

    material = hit.material
    scattered = material.scatter(ray, hit, rng)
    if scattered is None:
        return BLACK
    # Diffuse surfaces sample the sun explicitly. The bright spots are for
    # camera rays and specular paths, avoiding bright outliers on matte objects.
    diffuse = isinstance(material, Diffuse)
    direct = sunlight(hit, world, rng) if diffuse else BLACK
    indirect = trace(scattered, world, rng, remaining - 1, highlights=not diffuse)
    return material.color.tint(direct + indirect)


def diagnostic(ray: Ray, world: World, view: str) -> Vec3:
    if view == "mask":
        # Separate the objects from both the floor and the background.
        return WHITE if world.objects.hit(ray) else BLACK
    hit = world.hit(ray)
    if hit is None:
        return sky(ray.direction)
    # Map each signed normal component from [-1, 1] to [0, 1].
    return (hit.normal + WHITE) * 0.5


def channel(value: float, gamma: bool) -> int:
    value = max(0.0, min(1.0, value))
    if gamma:
        value = sqrt(value)
    return round(255 * value)


class Renderer:
    def __init__(self, settings: Settings):
        self.settings = settings
        scene = make_scene(settings.scene, settings.bvh)
        self.world = scene.world
        fov = scene.fov if settings.fov is None else settings.fov
        aperture = scene.aperture if settings.aperture is None else settings.aperture
        self.camera = Camera(scene.eye, scene.target, settings.width / settings.height,
                             fov, aperture, settings.focus)
        side = isqrt(settings.samples)
        self.grid = side if side * side == settings.samples else 0

    def offset(self, sample: int, rng: Random) -> tuple[float, float]:
        # Square sample counts get one jittered sample per grid cell.
        if self.grid == 1:
            return 0.5, 0.5
        if self.grid:
            return ((sample % self.grid + rng.random()) / self.grid,
                    (sample // self.grid + rng.random()) / self.grid)
        return rng.random(), rng.random()

    def row(self, y: int) -> bytes:
        cfg = self.settings
        # The random stream belongs to the row, independent of worker order.
        rng = Random(cfg.seed * 1000003 + y)
        pixels = bytearray()
        for x in range(cfg.width):
            if cfg.scene == "gradient":
                pixels.extend((255 * x // (cfg.width - 1), 255 * y // (cfg.height - 1), 0))
                continue

            total = BLACK
            for sample in range(cfg.samples):
                dx, dy = self.offset(sample, rng)
                ray = self.camera.ray((x + dx) / cfg.width, (y + dy) / cfg.height, rng)
                if cfg.view == "beauty":
                    total = total + trace(ray, self.world, rng, cfg.depth)
                else:
                    total = total + diagnostic(ray, self.world, cfg.view)
            color = total / cfg.samples
            pixels.extend(channel(v, cfg.view == "beauty") for v in (color.x, color.y, color.z))
        return bytes(pixels)


def render(settings: Settings, workers: int = 1, backend: str = "process",
           progress: Callable[[int, int], None] | None = None) -> list[bytes]:
    if backend not in ("process", "thread") or workers < 1:
        raise ValueError("choose a process or thread backend and at least one worker")
    renderer = Renderer(settings)
    height = settings.height

    def collect(rows):
        result = []
        for number, row in enumerate(rows, 1):
            result.append(row)
            if progress:
                progress(number, height)
        return result

    # Both map variants return rows in image order even if tasks finish out of order.
    if workers == 1 or settings.scene == "gradient":
        return collect(map(renderer.row, range(height)))
    executor = ThreadPoolExecutor if backend == "thread" else ProcessPoolExecutor
    chunk = max(1, height // (workers * 12))
    with executor(max_workers=workers) as pool:
        return collect(pool.map(renderer.row, range(height), chunksize=chunk))
