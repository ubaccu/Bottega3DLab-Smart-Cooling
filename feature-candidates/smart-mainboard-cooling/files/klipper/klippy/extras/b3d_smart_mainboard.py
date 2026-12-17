"""Local integration candidate. Requires an agreed base door; not a release."""
import logging
from .b3d_smart_mainboard_policy import MainboardPolicy, Sample

class SmartMainboard:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.policy = MainboardPolicy()
        self.registered = False
        self.printer.register_event_handler('klippy:connect', self.connect)

    def connect(self):
        if self.registered:
            return
        fan = self.printer.lookup_object('heater_fan power_fan', None)
        sensor = self.printer.lookup_object('temperature_sensor Rockchip', None)
        register = getattr(fan, 'register_cooling_policy', None)
        if not callable(register) or sensor is None:
            logging.warning('smart-mainboard: base door or CPU sensor unavailable; no registration')
            return
        try:
            register('smart-mainboard-cooling', self.demand)
        except Exception:
            logging.exception('smart-mainboard: registration failed; existing controller unchanged')
            return
        self.registered = True

    def demand(self, eventtime, native_speed, sample, *, guard_floor, guard_fault):
        return self.policy.demand(eventtime, native_speed, Sample(**sample),
                                  guard_floor=guard_floor, guard_fault=guard_fault)

def load_config(config):
    return SmartMainboard(config)
