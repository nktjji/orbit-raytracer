"""Three-dimensional vectors, rays and geometric optics."""

from dataclasses import dataclass
from math import cos, pi, sin, sqrt
from random import Random


@dataclass(slots=True)
class Vec3:
    x: float
    y: float
    z: float

    def __add__(self, other: "Vec3") -> "Vec3":
        return Vec3(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other: "Vec3") -> "Vec3":
        return Vec3(self.x - other.x, self.y - other.y, self.z - other.z)

    def __neg__(self) -> "Vec3":
        return Vec3(-self.x, -self.y, -self.z)

    def __mul__(self, scale: float) -> "Vec3":
        return Vec3(self.x * scale, self.y * scale, self.z * scale)

    __rmul__ = __mul__

    def __truediv__(self, divisor: float) -> "Vec3":
        return self * (1.0 / divisor)

    def tint(self, color: "Vec3") -> "Vec3":
        """Multiply the red, green and blue components independently."""
        return Vec3(self.x * color.x, self.y * color.y, self.z * color.z)

    def dot(self, other: "Vec3") -> float:
        return self.x * other.x + self.y * other.y + self.z * other.z

    def cross(self, other: "Vec3") -> "Vec3":
        return Vec3(self.y * other.z - self.z * other.y,
                    self.z * other.x - self.x * other.z,
                    self.x * other.y - self.y * other.x)

    def length(self) -> float:
        return sqrt(self.dot(self))

    def unit(self) -> "Vec3":
        return self / self.length()


@dataclass(slots=True)
class Ray:
    origin: Vec3
    direction: Vec3

    def at(self, t: float) -> Vec3:
        return self.origin + self.direction * t


def random_unit(rng: Random) -> Vec3:
    """A uniform height and azimuth give equal area on the unit sphere."""
    y = 2 * rng.random() - 1
    angle = 2 * pi * rng.random()
    radius = sqrt(1 - y * y)
    return Vec3(radius * cos(angle), y, radius * sin(angle))


def reflect(direction: Vec3, normal: Vec3) -> Vec3:
    return direction - normal * (2 * direction.dot(normal))


def refract(direction: Vec3, normal: Vec3, ratio: float) -> Vec3 | None:
    """Snell's law for unit vectors. None means total internal reflection."""
    cosine = min(-direction.dot(normal), 1.0)
    tangent = (direction + normal * cosine) * ratio
    remaining = 1 - tangent.dot(tangent)
    if remaining < 0:
        return None
    return tangent - normal * sqrt(remaining)
