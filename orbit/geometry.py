"""Ray intersections and a binary bounding volume hierarchy (BVH)."""

from dataclasses import dataclass
from math import inf, sqrt

from .materials import Material
from .math3d import Ray, Vec3

# Ignore the tiny self-intersections caused by floating-point roundoff.
EPSILON = 0.0001


@dataclass(slots=True)
class Hit:
    t: float
    point: Vec3
    normal: Vec3
    front: bool
    material: Material


@dataclass(slots=True)
class Sphere:
    center: Vec3
    radius: float
    material: Material

    def hit(self, ray: Ray, limit: float = inf) -> Hit | None:
        # Substitute origin + t * direction into |point - center|^2 = radius^2.
        offset = self.center - ray.origin
        a = ray.direction.dot(ray.direction)
        h = offset.dot(ray.direction)
        c = offset.dot(offset) - self.radius * self.radius
        discriminant = h * h - a * c
        if discriminant < 0:
            return None

        root = sqrt(discriminant)
        t = (h - root) / a
        if not EPSILON < t < limit:
            # The near root may be behind the ray, e.g. inside glass.
            t = (h + root) / a
            if not EPSILON < t < limit:
                return None

        point = ray.at(t)
        outward = (point - self.center) / self.radius
        front = ray.direction.dot(outward) < 0
        return Hit(t, point, outward if front else -outward, front, self.material)


@dataclass(slots=True)
class Group:
    """The reference implementation checks every sphere in this group."""
    spheres: list[Sphere]

    def hit(self, ray: Ray, limit: float = inf) -> Hit | None:
        nearest = None
        for sphere in self.spheres:
            candidate = sphere.hit(ray, limit)
            if candidate is not None:
                nearest = candidate
                limit = candidate.t
        return nearest


@dataclass(slots=True)
class Box:
    low: Vec3
    high: Vec3

    @classmethod
    def around(cls, spheres: list[Sphere]) -> "Box":
        def lower(axis):
            return min(getattr(s.center, axis) - s.radius for s in spheres)

        def upper(axis):
            return max(getattr(s.center, axis) + s.radius for s in spheres)

        return cls(Vec3(*(lower(k) for k in "xyz")), Vec3(*(upper(k) for k in "xyz")))

    def intersects(self, ray: Ray, limit: float) -> bool:
        # The ray must be inside all three axis intervals at the same time.
        start = EPSILON
        p, d = ray.origin, ray.direction
        for low, high, origin, direction in (
            (self.low.x, self.high.x, p.x, d.x),
            (self.low.y, self.high.y, p.y, d.y),
            (self.low.z, self.high.z, p.z, d.z),
        ):
            if direction == 0:
                if origin < low or origin > high:
                    return False
                continue
            near = (low - origin) / direction
            far = (high - origin) / direction
            if near > far:
                near, far = far, near
            if near > start:
                start = near
            if far < limit:
                limit = far
            if start > limit:
                return False
        return True


class BVH:
    """Split at the median of the widest axis. Each leaf holds up to four spheres."""

    def __init__(self, spheres: list[Sphere]):
        self.box = Box.around(spheres)
        if len(spheres) <= 4:
            self.leaf = Group(spheres)
            return
        self.leaf = None
        span = self.box.high - self.box.low
        axis = max("xyz", key=lambda k: getattr(span, k))
        ordered = sorted(spheres, key=lambda s: getattr(s.center, axis))
        middle = len(ordered) // 2
        self.left = BVH(ordered[:middle])
        self.right = BVH(ordered[middle:])

    def hit(self, ray: Ray, limit: float = inf) -> Hit | None:
        if not self.box.intersects(ray, limit):
            return None
        if self.leaf is not None:
            return self.leaf.hit(ray, limit)
        first = self.left.hit(ray, limit)
        second = self.right.hit(ray, first.t if first else limit)
        return second if second else first


@dataclass(slots=True)
class World:
    objects: Group | BVH
    ground: Sphere | None = None

    def hit(self, ray: Ray) -> Hit | None:
        # Keep the very large ground sphere out of the smaller objects' boxes.
        floor = self.ground.hit(ray) if self.ground else None
        nearest = self.objects.hit(ray, floor.t if floor else inf)
        return nearest if nearest else floor
