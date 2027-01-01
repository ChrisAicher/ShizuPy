"""Retrieve local Android sensors information."""
from . import ShizuPy


def get_info(client=None):
    return (client or ShizuPy())._get("/device/sensors")
