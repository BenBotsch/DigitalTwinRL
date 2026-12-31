"""Composition root, the only place that creates concrete objects from a configuration."""

from .plant import create_plant

__all__ = ["create_plant"]
