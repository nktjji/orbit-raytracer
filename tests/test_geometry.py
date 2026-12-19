from math import inf
from random import Random
from unittest import TestCase

from orbit.geometry import BVH, Box, Group, Sphere
from orbit.materials import Diffuse
from orbit.math3d import Ray, Vec3, random_unit
from orbit.scenes import orbit_spheres


class SphereTests(TestCase):
    def setUp(self):
        self.material = Diffuse(Vec3(0.2, 0.4, 0.6))
        self.sphere = Sphere(Vec3(0, 0, -3), 1.0, self.material)
        self.origin = Vec3(0, 0, 0)
        self.forward = Ray(self.origin, Vec3(0, 0, -1))

    def test_nearest_root_and_limit(self):
        hit = self.sphere.hit(self.forward)
        self.assertEqual(hit.t, 2)
        self.assertTrue(hit.front)
        self.assertEqual(hit.normal, Vec3(0, 0, 1))
        self.assertIsNone(self.sphere.hit(self.forward, 1.99))

    def test_inside_exit(self):
        ray = Ray(self.sphere.center, Vec3(1, 0, 0))
        hit = self.sphere.hit(ray)
        self.assertFalse(hit.front)
        self.assertEqual(hit.t, 1)
        self.assertEqual(hit.normal, -ray.direction)

    def test_ignore_self_intersection_at_origin(self):
        on_surface = Vec3(0, 0, -2)
        self.assertIsNone(self.sphere.hit(Ray(on_surface, Vec3(0, 0, 1))))
        through = self.sphere.hit(Ray(on_surface, Vec3(0, 0, -1)))
        self.assertEqual(through.t, 2)

    def test_miss_and_tangent(self):
        self.assertIsNone(self.sphere.hit(Ray(self.origin, Vec3(1, 0, 0))))
        ray = Ray(Vec3(1, 0, 0), Vec3(0, 0, -1))
        self.assertEqual(self.sphere.hit(ray).t, 3)

    def test_non_unit_direction(self):
        ray = Ray(self.origin, Vec3(0, 0, -2))
        self.assertEqual(self.sphere.hit(ray).t, 1)

    def test_closest_object_wins_in_both_orders(self):
        far = Sphere(Vec3(0, 0, -6), 1.0, self.material)
        for spheres in ([far, self.sphere], [self.sphere, far]):
            self.assertEqual(Group(spheres).hit(self.forward).t, 2)


class AccelerationTests(TestCase):
    def test_slab_parallel_ray(self):
        box = Box(Vec3(-1, -1, -1), Vec3(1, 1, 1))
        direction = Vec3(0, 0, -1)
        self.assertTrue(box.intersects(Ray(Vec3(1, 0, 3), direction), inf))
        self.assertFalse(box.intersects(Ray(Vec3(2, 0, 3), direction), inf))
        self.assertFalse(box.intersects(Ray(Vec3(0, 0, 3), direction), 1))
        self.assertFalse(box.intersects(Ray(Vec3(0, 0, 3), -direction), inf))

    def test_bvh_matches_brute_force(self):
        spheres = orbit_spheres()
        fast, reference = BVH(spheres), Group(spheres)
        rng = Random(99)
        for _ in range(240):
            origin = Vec3(rng.uniform(-6, 6), rng.uniform(0, 2), rng.uniform(-5, 8))
            ray = Ray(origin, random_unit(rng))
            self.assertEqual(fast.hit(ray), reference.hit(ray))

    def test_scene_layout(self):
        spheres = orbit_spheres()
        self.assertEqual(len(spheres), 125)
        for index, a in enumerate(spheres):
            for b in spheres[:index]:
                self.assertGreaterEqual((a.center - b.center).length(), a.radius + b.radius)
