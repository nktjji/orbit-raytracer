# Orbit · Python ray tracer

A CPU renderer that traces light through a field of glass, polished metal and matte spheres. The geometry, camera, materials, acceleration structure and image writers use only the Python standard library.

![A clear glass sphere between a warm red matte sphere and a gold mirror, surrounded by smaller spheres](images/orbit.png)

*Orbit, 896 × 504 pixels · 100 camera rays per pixel · up to 10 ray segments per path*

[Original PPM](images/orbit.ppm) · [Scene definition](orbit/scenes.py) · [Руководство на русском](GUIDE.ru.md)

## Run it

Use Python 3.10 or later. Run the following in the project directory. There are no packages to install.

```bash
python main.py --preview
```

Open `render.png` to see the result. The renderer always writes a plain-text PPM file, `render.ppm` by default. The optional PNG contains the same RGB bytes, packed using `struct` and compressed with `zlib`. Use `python3` or `py` if that is how your system starts Python.

The default preview is 320 × 180 with four samples per pixel. To reproduce the image above, run the more expensive command below.

```bash
python main.py --scene orbit --width 896 --samples 100 --depth 10 --seed 42 --preview -o images/orbit.ppm
```

## From intersections to light

The same camera and three spheres produce each of these views. The mask isolates the objects. The normal view encodes a surface's orientation as RGB. The last view follows reflected and transmitted light through the scene.

| Object mask | Surface normals | Materials and shadows |
|:---:|:---:|:---:|
| ![Three white silhouettes](images/mask.png) | ![Normals mapped to RGB](images/normals.png) | ![Diffuse, glass and metal](images/trio.png) |

```bash
python main.py --scene trio --view mask --preview -o images/mask.ppm
python main.py --scene trio --view normals --preview -o images/normals.ppm
python main.py --scene trio --samples 36 --depth 10 --preview -o images/trio.ppm
```

For a first check of the pixel order, try `python main.py --scene gradient --width 256 --preview`. The [reference gradient](images/gradient.png) goes from black at the top left to yellow at the bottom right.

## How a pixel gets its color

1. **Camera.** A sample picks a position inside a pixel. A ray starts on a circular lens and points at the corresponding spot on the focus plane. A zero aperture turns the camera into a pinhole.
2. **Intersection.** A point along the ray is $P(t) = O + tD$. Substitution into $\lVert P(t)-C\rVert^2 = r^2$ gives a quadratic. The closest positive root above a small tolerance wins. The second root matters when a ray starts inside glass.
3. **Light transport.** A diffuse surface samples a direction about its normal and sends a shadow ray toward the sun. A metal reflects the incoming direction with adjustable roughness. Glass uses Snell's law, total internal reflection and Schlick's approximation to choose a path.
4. **Sampling.** A miss returns the sky color. A path stops at its depth limit. The renderer averages samples in linear RGB, then clamps the result and applies square-root gamma correction. Square sample counts use a jittered grid.

## Controls

| Option | Effect |
|---|---|
| `--scene` | `gradient`, `sky`, `sphere`, `trio` or `orbit` (default) |
| `--view` | `beauty`, `mask` or `normals` for 3D scenes |
| `--width` | Width in pixels. The aspect ratio is 16:9, except for the square gradient. |
| `--samples`, `--depth` | Camera rays per pixel and maximum segments per path |
| `--fov`, `--focus`, `--aperture` | Vertical angle in degrees, focus distance and lens diameter in world units |
| `--workers`, `--backend` | One worker runs serially. Multiple workers use `process` by default, or `thread`. |
| `--linear` | Disable the bounding volume hierarchy and test every sphere |
| `--seed` | Control sampling noise independently of the scene layout |
| `-o`, `--preview` | Choose the PPM path and optionally add a PNG next to it |

## Performance

Orbit contains 125 spheres and a separate, very large sphere for the ground. A bounding volume hierarchy (BVH) recursively groups objects by their spatial extent. If a ray misses a group's box, all the spheres inside can be skipped.

```bash
python benchmark.py --width 128 --workers 4 --repeats 3
```

Median of three runs on CPython 3.12.16, Linux x86-64, nine logical CPUs visible. The test uses a 128 × 72 frame, two samples per pixel, a depth limit of six and seed 42. The timer includes scene construction and worker startup and excludes file output.

| Intersection method | Execution | Median time | Speedup over linear |
|---|---|---:|---:|
| Test all spheres | Serial | 4.183 s | 1.00× |
| BVH | Serial | 0.817 s | 5.12× |
| BVH | 4 threads | 0.891 s | 4.69× |
| BVH | 4 processes | **0.271 s** | **15.45×** |

In this run, four threads took slightly longer than serial BVH traversal. Four processes cut the BVH time by about two thirds. This CPU-bound workload benefits from separate interpreters on this CPython build. Results vary with CPU and process startup costs.

Each image row has its own random stream. Changing the worker count or scheduling order leaves the pixels unchanged. The benchmark checks every result against the serial reference and stops on a mismatch.

## Tests and source

```bash
python -m unittest discover -v
```

The tests cover intersections from inside and outside a sphere, total internal reflection, convergence at the focus plane, BVH traversal, deterministic parallel rendering, CLI errors and the two image formats.

| Module | Responsibility |
|---|---|
| [math3d.py](orbit/math3d.py) | Vectors, rays, reflection and refraction |
| [camera.py](orbit/camera.py) | Perspective projection and the thin lens |
| [geometry.py](orbit/geometry.py) | Spheres, nearest hits, boxes and the BVH |
| [materials.py](orbit/materials.py) | Scattering behavior of each material |
| [scenes.py](orbit/scenes.py) | Sphere placement, colors and camera presets |
| [render.py](orbit/render.py) | Lighting, recursive paths, sampling and workers |
| [output.py](orbit/output.py) | P3 serialization and optional PNG encoding |

## Lessons from the implementation

- Orienting the normal against the incoming ray lets the same refraction function handle entering and leaving glass.
- Averaging before gamma correction preserves the contribution of bright samples.
- A simple brute-force renderer provides a reference for testing acceleration and parallel execution.

The scene uses only spheres. The sky and sun are analytic approximations. Glass refracts camera paths, but direct shadow rays treat glass as opaque, so the renderer does not resolve focused caustics. Low sample counts leave visible noise.

Inspired by Peter Shirley, Trevor David Black and Steve Hollasch's [Ray Tracing in One Weekend](https://raytracing.github.io/books/RayTracingInOneWeekend.html).
This is my first project. I used AI while working on the code and this README. I would really appreciate honest feedback on what I could improve.