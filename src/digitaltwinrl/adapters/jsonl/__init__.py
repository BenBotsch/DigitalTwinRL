"""Records of episodes as JSON Lines, and strict reading of JSON."""

from .episode_log import JsonlEpisodeLog
from .strict import parse_object

__all__ = ["JsonlEpisodeLog", "parse_object"]
