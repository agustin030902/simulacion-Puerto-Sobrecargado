import heapq
from src.event import Event
from src.event_queue import EventQueue


class Simulation:
    def __init__(self):
        self.clock = 0.0
        self.events = EventQueue()
        self.stats = {}

    def schedule(self, delay: float, kind: str, payload=None):
        self.events.push(Event(self.clock + delay, kind, payload))

    def run(self, until: float):
        while self.events and self.clock < until:
            ev = self.events.pop()
            if ev.time > until:
                break
            self.clock = ev.time
            self.handle(ev)

    def handle(self, ev: Event):
        raise NotImplementedError
