"""Stable, useful source locations without embedding build-machine paths in RAM."""
from pathlib import Path


def remap_paths(root: Path, *, library_sources=None, application_sources=None):
    mappings = [(root, '.'), (root / '.sources/rust', 'rust')]
    if library_sources is not None:
        out = Path(library_sources)
        mappings += [(out / 'core-src', 'rust/core'), (out / 'core', 'rust/core'),
                     (out / 'alloc-src', 'rust/alloc'), (out / 'src', 'coco/std')]
    if application_sources is not None:
        mappings.append((Path(application_sources), 'app'))
    # rustc uses the last matching prefix. Specific roots follow the broad root.
    return ['--remap-path-prefix=' + str(source) + '=' + label for source, label in mappings]
