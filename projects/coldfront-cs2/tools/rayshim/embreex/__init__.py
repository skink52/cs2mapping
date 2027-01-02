"""embreex without embree: the few calls the cloud kits use (EmbreeScene().run, TriangleMesh), done by a small BVH in numba, for a PC where the package is not installed.
Put tools/rayshim on PYTHONPATH before a kit's build.py (tools/gen/swap2.py build does it). Threads: RAY_THREADS (default 4). Distances as embree's, in single precision. AI-generated (Claude) for skink52."""
