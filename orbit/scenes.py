"""Scene layouts in world units. The positive y axis points up."""

from dataclasses import dataclass
from random import Random

from .geometry import BVH, Group, Sphere, World
from .materials import Diffuse, Glass, Metal
from .math3d import Vec3

SCENES = ("gradient", "sky", "sphere", "trio", "orbit")


@dataclass(slots=True)
class Scene:
    world: World
    eye: Vec3
    target: Vec3
    fov: float
    aperture: float


def orbit_spheres() -> list[Sphere]:
    """Place three focal objects and fill the surrounding field without overlap."""
    spheres = [
        Sphere(Vec3(0, 1.15, 0), 1.15, Glass(Vec3(0.90, 0.99, 1.0))),
        Sphere(Vec3(-2.22, 0.85, 0.35), 0.85, Diffuse(Vec3(0.84, 0.155, 0.048))),
        Sphere(Vec3(2.18, 0.91, -0.62), 0.91, Metal(Vec3(1.0, 0.53, 0.12), 0.02)),
        Sphere(Vec3(1.34, 0.46, 1.22), 0.46, Diffuse(Vec3(0.019, 0.46, 0.51))),
        Sphere(Vec3(-1.19, 0.34, 1.23), 0.34, Metal(Vec3(0.90, 0.95, 1.0))),
    ]
    colors = [
        Vec3(0.90, 0.19, 0.05), Vec3(0.014, 0.40, 0.47), Vec3(0.04, 0.16, 0.34),
        Vec3(0.97, 0.60, 0.13), Vec3(0.69, 0.83, 0.85), Vec3(0.82, 0.25, 0.18),
    ]
    # The layout is fixed, independent of the random seed used for sampling.
    rng = Random(82)
    for _ in range(500):
        if len(spheres) == 125:
            break
        x, z = rng.uniform(-9, 9), rng.uniform(-12, 4)
        radius = rng.uniform(0.10, 0.37) if z < 2 else rng.uniform(0.09, 0.24)
        if z > 0 and abs(x) < 1.7 and z < 2.8:
            continue
        center = Vec3(x, radius, z)
        if any((center - s.center).length() < radius + s.radius + 0.09 for s in spheres):
            continue
        choice = rng.random()
        if choice < 0.55:
            material = Diffuse(rng.choice(colors))
        elif choice < 0.85:
            tint = rng.choice([Vec3(0.85, 0.92, 0.99), Vec3(0.95, 0.50, 0.19)])
            material = Metal(tint, rng.uniform(0, 0.13))
        else:
            material = Glass(Vec3(0.92, 1.0, 1.0))
        spheres.append(Sphere(center, radius, material))
    return spheres


def make_scene(name: str, accelerate: bool = True) -> Scene:
    ground = Sphere(Vec3(0, -10000, 0), 10000, Diffuse(Vec3(0.16, 0.21, 0.27)))
    if name == "orbit":
        spheres = orbit_spheres()
        eye, target = Vec3(0.65, 1.55, 8.85), Vec3(0, 0.95, 0)
        fov, aperture = 27.0, 0.125
    elif name == "trio":
        spheres = [
            Sphere(Vec3(-1.28, 0.62, 0), 0.62, Diffuse(Vec3(0.80, 0.14, 0.065))),
            Sphere(Vec3(0, 0.66, 0), 0.66, Glass(Vec3(0.96, 1, 1))),
            Sphere(Vec3(1.28, 0.62, 0), 0.62, Metal(Vec3(0.96, 0.65, 0.29), 0.04)),
        ]
        eye, target = Vec3(0, 1.25, 4.7), Vec3(0, 0.62, 0)
        fov, aperture = 29.0, 0.0
    elif name in ("sphere", "sky", "gradient"):
        spheres = []
        if name == "sphere":
            spheres.append(Sphere(Vec3(0, 0, 0), 1, Diffuse(Vec3(0.85, 0.18, 0.06))))
        ground = None
        eye, target = Vec3(0, 0, 4), Vec3(0, 0, 0)
        fov, aperture = 42.0, 0.0
    else:
        raise ValueError(f"Unknown scene: {name}")
    objects = BVH(spheres) if accelerate and spheres else Group(spheres)
    return Scene(World(objects, ground), eye, target, fov, aperture)
