"""Apply the existing build_std libm atomic-detector adaptation in build copies."""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]


def prepare(output):
    output = Path(output)
    shutil.copytree(ROOT/'.sources/rust/library/compiler-builtins/libm/src', output, dirs_exist_ok=True)
    support = output/'math/support/mod.rs'
    support.write_text(support.read_text().replace(
        '#[cfg(target_has_atomic = "ptr")]\npub(crate) mod feature_detect;',
        '#[cfg(any(target_arch = "x86", target_arch = "x86_64"))]\npub(crate) mod feature_detect;'))
    return output/'lib.rs'
