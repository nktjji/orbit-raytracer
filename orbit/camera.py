"""Perspective projection and a circular thin lens."""

from math import cos, pi, radians, sin, sqrt, tan
from random import Random

from .math3d import Ray, Vec3


class Camera:
    def __init__(self, eye: Vec3, target: Vec3, aspect: float,
                 fov: float, aperture: float, focus: float | None = None):
        # The target plane stands perpendicular to the viewing direction.
        forward = (target - eye).unit()
        right = forward.cross(Vec3(0, 1, 0)).unit()
        up = right.cross(forward)
        distance = (target - eye).length() if focus is None else focus
        height = 2 * distance * tan(radians(fov) / 2)
        self.eye = eye
        self.center = forward * distance
        self.horizontal = right * (height * aspect)
        self.vertical = up * height
        self.lens_radius = aperture / 2
        self.right = right
        self.up = up

    def ray(self, u: float, v: float, rng: Random) -> Ray:
        # Image coordinates increase rightward and downward from the top left.
        direction = self.center + self.horizontal * (u - 0.5) + self.vertical * (0.5 - v)
        if self.lens_radius == 0:
            return Ray(self.eye, direction.unit())

        # sqrt keeps samples uniform in area even near the edge of the disk.
        radius = self.lens_radius * sqrt(rng.random())
        angle = 2 * pi * rng.random()
        offset = self.right * (radius * cos(angle)) + self.up * (radius * sin(angle))
        return Ray(self.eye + offset, (direction - offset).unit())
