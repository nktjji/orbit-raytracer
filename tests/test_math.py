from math import sqrt
from random import Random
from unittest import TestCase

from orbit.camera import Camera
from orbit.geometry import Hit
from orbit.materials import Diffuse, Glass, Metal
from orbit.math3d import Ray, Vec3, random_unit, reflect, refract


class VectorTests(TestCase):
    def test_components(self):
        a, b = Vec3(1, 2, 3), Vec3(3, -1, 0)
        self.assertEqual(a + b, Vec3(4, 1, 3))
        self.assertEqual(a - b, Vec3(-2, 3, 3))
        self.assertEqual(a.tint(b), Vec3(3, -2, 0))
        self.assertEqual(a.dot(b), 1)
        self.assertEqual(2 * a / 2, a)

    def test_cross_product(self):
        x, y = Vec3(1, 0, 0), Vec3(0, 1, 0)
        self.assertEqual(x.cross(y), Vec3(0, 0, 1))
        self.assertEqual(x.cross(y), -y.cross(x))

    def test_normalization(self):
        v = Vec3(0, 3, 4)
        self.assertEqual(v.length(), 5)
        self.assertAlmostEqual(v.unit().length(), 1)
        rng = Random(23)
        for _ in range(50):
            self.assertAlmostEqual(random_unit(rng).length(), 1)

    def test_ray_parameter(self):
        ray = Ray(Vec3(1, 0, 2), Vec3(-2, 0, 1))
        self.assertEqual(ray.at(0), ray.origin)
        self.assertEqual(ray.at(2), Vec3(-3, 0, 4))


class OpticsTests(TestCase):
    up = Vec3(0, 1, 0)
    white = Vec3(1, 1, 1)
    origin = Vec3(0, 0, 0)

    def test_reflection(self):
        direction = Vec3(1, -1, 0).unit()
        expected = Vec3(1, 1, 0).unit()
        self.assertEqual(reflect(direction, self.up), expected)
        mirror = Metal(self.white)
        hit = Hit(1, self.origin, self.up, True, mirror)
        ray = mirror.scatter(Ray(self.up, direction), hit, Random(5))
        self.assertLess((ray.direction - expected).length(), 1e-12)

    def test_diffuse_scattering_stays_above_surface(self):
        matte = Diffuse(self.white)
        hit = Hit(1, self.origin, self.up, True, matte)
        rng = Random(4)
        for _ in range(64):
            ray = matte.scatter(Ray(self.up, -self.up), hit, rng)
            self.assertAlmostEqual(ray.direction.length(), 1)
            self.assertGreaterEqual(ray.direction.dot(self.up), 0)

    def test_refraction_at_normal_incidence(self):
        self.assertEqual(refract(-self.up, self.up, 1 / 1.5), -self.up)

    def test_snell_law(self):
        # Entering glass at 30 degrees from the normal.
        direction = Vec3(0.5, -sqrt(0.75), 0)
        transmitted = refract(direction, self.up, 1 / 1.5)
        self.assertAlmostEqual(transmitted.x, 1 / 3)
        self.assertAlmostEqual(transmitted.length(), 1)
        self.assertLess(transmitted.y, 0)

    def test_total_internal_reflection(self):
        direction = Vec3(sqrt(0.75), -0.5, 0)
        self.assertIsNone(refract(direction, self.up, 1.5))
        glass = Glass(self.white)
        hit = Hit(1, self.origin, self.up, False, glass)
        ray = glass.scatter(Ray(self.up, direction), hit, Random(10))
        self.assertEqual(ray.direction, reflect(direction, self.up))


class CameraTests(TestCase):
    def test_pinhole_orientation(self):
        camera = Camera(Vec3(0, 0, 0), Vec3(0, 0, -1), 2, 90, 0)
        rng = Random(0)
        self.assertEqual(camera.ray(0.5, 0.5, rng).direction, Vec3(0, 0, -1))
        top_right = camera.ray(1, 0, rng).direction
        self.assertAlmostEqual(top_right.x / -top_right.z, 2)
        self.assertAlmostEqual(top_right.y / -top_right.z, 1)

    def test_lens_rays_meet_on_focus_plane(self):
        camera = Camera(Vec3(0, 0, 0), Vec3(0, 0, -1), 1, 90, 0.8, 3)
        rng = Random(22)
        origins = []
        for _ in range(12):
            ray = camera.ray(0.75, 0.25, rng)
            origins.append(ray.origin)
            point = ray.at(-3 / ray.direction.z)
            self.assertLess((point - Vec3(1.5, 1.5, -3)).length(), 1e-10)
            self.assertLessEqual(ray.origin.length(), 0.4)
        self.assertNotEqual(origins[0], origins[1])
