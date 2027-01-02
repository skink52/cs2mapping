import numpy as np


class TriangleMesh:
    def __init__(self, scene, vertices, indices=None): v = np.asarray(vertices, np.float32); scene.add(v if indices is None else v[np.asarray(indices)])
