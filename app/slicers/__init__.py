"""Slicer adapters. Add a new slicer by subclassing base.SlicerAdapter and listing it here."""
from .base import SlicerAdapter, NotWritable, SLOTS  # noqa: F401
from .orcalike import OrcaAdapter, BambuAdapter
from .prusa import PrusaAdapter, SuperSlicerAdapter
from .cura import CuraAdapter

ADAPTERS = {a.id: a for a in (OrcaAdapter, BambuAdapter, PrusaAdapter, SuperSlicerAdapter, CuraAdapter)}


def make(slicer_id, root=None, test=False):
    cls = ADAPTERS[slicer_id]
    a = cls(root=root, test=test)
    a.load()
    return a


def detect(roots=None):
    """Info for every known slicer, found or not. roots: {id: folder} overrides (tests)."""
    out = []
    for sid, cls in ADAPTERS.items():
        a = cls(root=(roots or {}).get(sid))
        out.append(a.info())
    return out
