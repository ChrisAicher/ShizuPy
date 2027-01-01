"""Retrieve local Android system information."""
from . import ShizuPy


def get_info(client=None):
    return (client or ShizuPy())._get("/device/system")


def get_properties(client=None):
    return (client or ShizuPy())._get("/device/properties")
