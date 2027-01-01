"""Retrieve local Android network information."""
from . import ShizuPy


def get_info(client=None):
    return (client or ShizuPy())._get("/device/network")
