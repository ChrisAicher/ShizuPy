"""Retrieve local Android display information."""
from . import ShizuPy


def get_info(client=None):
    return (client or ShizuPy())._get("/device/display")
