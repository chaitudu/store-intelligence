"""Billing queue depth estimation."""

from dataclasses import dataclass, field


@dataclass
class QueueState:
    visitor_ids: list[str] = field(default_factory=list)

    def depth(self) -> int:
        return len(self.visitor_ids)

    def join(self, visitor_id: str) -> None:
        if visitor_id not in self.visitor_ids:
            self.visitor_ids.append(visitor_id)

    def leave(self, visitor_id: str) -> None:
        if visitor_id in self.visitor_ids:
            self.visitor_ids.remove(visitor_id)
