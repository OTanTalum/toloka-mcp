"""Small process-local cache for public metadata only."""
from collections import OrderedDict
from threading import Lock
from time import monotonic


class PublicCache:
    def __init__(self, capacity, ttl):
        self.capacity = capacity
        self.ttl = ttl
        self.entries = OrderedDict()
        self.lock = Lock()

    def get(self, key):
        with self.lock:
            item = self.entries.get(key)
            if item is None:
                return None
            expiry, value = item
            if monotonic() >= expiry:
                del self.entries[key]
                return None
            self.entries.move_to_end(key)
            return value

    def put(self, key, value):
        if value is not None:
            with self.lock:
                self.entries[key] = (monotonic()+self.ttl, value)
                self.entries.move_to_end(key)
                if len(self.entries) > self.capacity:
                    self.entries.popitem(last=False)
        return value
