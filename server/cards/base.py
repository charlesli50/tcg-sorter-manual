from abc import ABC, abstractmethod
from server.models import Card


class BaseCardSource(ABC):
    @abstractmethod
    def lookup(self, set_code: str, collector_number: str) -> Card | None: ...

    @abstractmethod
    def get_sets(self) -> list[dict]: ...
