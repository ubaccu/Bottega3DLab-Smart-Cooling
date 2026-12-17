"""Proposed feature callback; no device access or runtime patching."""
from smart_mainboard.policy import MainboardPolicy, Sample

class MainboardAdapter:
    def __init__(self):
        self.policy = MainboardPolicy()

    def __call__(self, eventtime, native_speed, sample, *, guard_floor, guard_fault):
        return self.policy.demand(eventtime, native_speed, Sample(**sample),
                                  guard_floor=guard_floor, guard_fault=guard_fault)
