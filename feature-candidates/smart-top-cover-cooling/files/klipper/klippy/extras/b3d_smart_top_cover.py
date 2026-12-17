"""Local integration candidate. Requires an agreed base door; not a release."""
import logging
from .b3d_smart_top_cover_policy import native_preset, next_speed

class SmartTopCover:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.registered = False
        self.printer.register_event_handler('klippy:connect', self.connect)

    def connect(self):
        if self.registered:
            return
        # Transitional exclusion, not a shared arbitration API. The package
        # also declares a conflict. Never replace the existing controller.
        if self.printer.lookup_object('u1_top_cover', None) is not None:
            logging.warning('smart-top-cover: official u1-top-cover present; no registration')
            return
        purifier = self.printer.lookup_object('purifier', None)
        register = getattr(purifier, 'register_cooling_policy', None)
        if not callable(register):
            logging.warning('smart-top-cover: base door unavailable; no registration')
            return
        try:
            register('smart-top-cover-cooling', self.demand)
        except Exception:
            logging.exception('smart-top-cover: registration failed; existing controller unchanged')
            return
        self.registered = True

    def demand(self, operation, values):
        if operation == 'preset':
            preset = native_preset(**values)
            if preset is None:
                return None
            return (preset.minimum, preset.desired, preset.critical, preset.initial)
        if operation == 'adjust':
            return next_speed(**values)
        raise ValueError('unknown cooling operation')

def load_config(config):
    return SmartTopCover(config)
