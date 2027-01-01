"""Retrieve local Android hardware information."""
from . import ShizuPy


def get_info(client=None):
    return (client or ShizuPy())._get("/device/hardware")
