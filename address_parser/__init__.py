"""中文收件地址解析。"""

from .backends import available_backends, get_backend
from .parser import parse, parse_many

__all__ = ["available_backends", "get_backend", "parse", "parse_many"]
