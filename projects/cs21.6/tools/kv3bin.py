"""Moved to create/s2/kv3bin.py (20 Dec 2026). This shim keeps `import kv3bin` working here: it loads that file under this name."""
import importlib.util as _u, os as _o, sys as _s
_spec = _u.spec_from_file_location(__name__, _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..', '..', '..', 'create', 's2', 'kv3bin.py')); _m = _u.module_from_spec(_spec); _spec.loader.exec_module(_m); _s.modules[__name__] = _m
