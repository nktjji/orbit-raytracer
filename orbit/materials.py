"""Scattering rules. All incident directions and surface normals are unit vectors."""

from dataclasses import dataclass
from random import Random
from typing import TYPE_CHECKING

from .math3d import Ray, Vec3, random_unit, reflect, refract

if TYPE_CHECKING:
    from .geometry import Hit


@dataclass(slots=True)
class Diffuse:
    color: Vec3

    def scatter(self, ray: Ray, hit: "Hit", rng: Random) -> Ray:
        # The sum produces cosine-weighted directions about the normal.
        direction = hit.normal + random_unit(rng)
        if direction.dot(direction) < 1e-16:
            direction = hit.normal
        return Ray(hit.point, direction.unit())


@dataclass(slots=True)
class Metal:
    color: Vec3
    roughness: float = 0.0

    def scatter(self, ray: Ray, hit: "Hit", rng: Random) -> Ray | None:
        direction = reflect(ray.direction, hit.normal)
        if self.roughness > 0:
            direction = direction + random_unit(rng) * self.roughness
        if direction.dot(hit.normal) <= 0:
            return None
        return Ray(hit.point, direction.unit())


@dataclass(slots=True)
class Glass:
    color: Vec3
    index: float = 1.5

    def scatter(self, ray: Ray, hit: "Hit", rng: Random) -> Ray:
        ratio = 1 / self.index if hit.front else self.index
        transmission = refract(ray.direction, hit.normal, ratio)

        # Schlick's approximation increases reflectance at grazing angles.
        cosine = min(-ray.direction.dot(hit.normal), 1.0)
        r0 = ((1 - ratio) / (1 + ratio)) ** 2
        probability = r0 + (1 - r0) * (1 - cosine) ** 5
        if transmission is None or rng.random() < probability:
            return Ray(hit.point, reflect(ray.direction, hit.normal))
        return Ray(hit.point, transmission)


Material = Diffuse | Metal | Glass
