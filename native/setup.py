import os
import sys
import sysconfig

from pybind11.setup_helpers import Pybind11Extension
from setuptools import setup

# Respect the interpreter's deployment target instead of pybind11's C++17
# default (macOS 10.14 predates Apple silicon).
if sys.platform == "darwin":
    target = sysconfig.get_config_var("MACOSX_DEPLOYMENT_TARGET")
    if target:
        os.environ.setdefault("MACOSX_DEPLOYMENT_TARGET", target)

# Keep the module baseline portable. Only the AVX2 function may emit AVX2 instructions.
setup(
    packages=[],
    ext_modules=[
        Pybind11Extension(
            "_cn_address_native", ["module.cpp"], depends=["context.h", "decoder.h"], cxx_std=17
        )
    ],
)
