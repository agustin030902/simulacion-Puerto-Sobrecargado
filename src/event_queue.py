import heapq
from src.event import Event


class EventQueue:
    def __init__(self):
        self._heap = []

    def push(self, event: Event):
        heapq.heappush(self._heap, event)

    def pop(self) -> Event:
        return heapq.heappop(self._heap)

    def peek(self) -> Event:
        return self._heap[0]

    def __bool__(self):
        return bool(self._heap)

    def __len__(self):
        return len(self._heap)
