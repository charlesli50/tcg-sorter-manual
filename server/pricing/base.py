from abc import ABC, abstractmethod
from server.models import Card


class BasePriceSource(ABC):
    @abstractmethod
    def get_buy_price(self, card: Card) -> float | None: ...

    @abstractmethod
    def is_buying(self, card: Card) -> bool: ...

    @abstractmethod
    def refresh(self): ...
