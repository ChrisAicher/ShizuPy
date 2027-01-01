"""Retrieve local Android device information."""
from . import ShizuPy


def get_info(client=None):
    return (client or ShizuPy())._get("/device/device")
