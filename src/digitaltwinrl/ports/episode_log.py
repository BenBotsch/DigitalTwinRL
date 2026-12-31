"""Port for the stored records of episodes."""

from typing import Protocol

from ..domain.episode import StepRecord


class EpisodeLog(Protocol):
    """Records of several episodes. A stored record is never changed."""

    def read(self, episode: str) -> tuple[StepRecord, ...]:
        """Return the records of one episode in the order of the ticks, or an empty tuple.

        Raises:
            ValueError: If a stored record is damaged, missing or repeated.
        """
        ...

    def append(self, record: StepRecord) -> None:
        """Store the record of the next tick.

        Raises:
            ValueError: If the tick is not the next one of its episode.
        """
        ...
