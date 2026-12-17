"""Proposed feature callback; no device access or runtime patching."""
from smart_top_cover.policy import native_preset, next_speed

def cooling_policy(operation, values):
    if operation == 'preset':
        p = native_preset(**values)
        return None if p is None else (p.minimum, p.desired, p.critical, p.initial)
    if operation == 'adjust':
        return next_speed(**values)
    raise ValueError('unknown cooling operation')
