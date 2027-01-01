"""Retrieve local Android battery information."""
from . import ShizuPy


def get_info(client=None):
    return (client or ShizuPy())._get("/device/battery")
