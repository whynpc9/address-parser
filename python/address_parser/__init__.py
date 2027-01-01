"""中文收件地址解析。"""

from .backends import available_backends, get_backend
from .parser import parse, parse_many
from .region_codes import get_region_codes

__all__ = ["available_backends", "get_backend", "get_region_codes", "parse", "parse_many"]
