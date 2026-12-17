"""Offline mainboard policy derived from the 17 Dec 2026 tested reference.
No Klipper imports, device writes, timers or runtime monkeypatching.
The base adapter supplies read-only telemetry; this policy returns a demand.
"""
import math
from dataclasses import dataclass
from typing import Mapping, Sequence, Optional

@dataclass(frozen=True)
class Sample:
    steppers: Mapping[str, bool]
    bed: tuple
    hotends: Sequence[tuple]
    print_state: str
    probing: bool
    cpu_temp: Optional[float]
    drivers: Mapping[str, Mapping]
    min_speed: float = 0.0

class MainboardPolicy:
    def __init__(self):
        self._smart_mainboard_index = 0
        self._smart_mainboard_idle_hot = False
        self._smart_mainboard_was_printing = False
        self._smart_mainboard_was_active = False
        self._smart_mainboard_print_end = None
        self._smart_mainboard_manual_end = None
        self._smart_mainboard_print_cycle_done = False
        self._smart_mainboard_cooldown_floor = 0.
        self._smart_mainboard_fault = False
        self._smart_mainboard_recovering = False
        self._smart_mainboard_last_driver_temps = {}
        self._smart_mainboard_applied_speed = 0.
        self._smart_mainboard_lower_since = None

    def _smart_mainboard_cooldown(self, eventtime, printing, active):
        # A print end starts the timer independently of residual heater heat.
        # Paused jobs remain printing. A fresh boot never starts a cooldown.
        was_printing = self._smart_mainboard_was_printing
        was_active = self._smart_mainboard_was_active
        if printing:
            self._smart_mainboard_print_end = None
            self._smart_mainboard_manual_end = None
            self._smart_mainboard_print_cycle_done = False
        elif was_printing:
            self._smart_mainboard_print_end = eventtime
            self._smart_mainboard_manual_end = None
            self._smart_mainboard_print_cycle_done = True
        elif active and not was_active:
            self._smart_mainboard_print_cycle_done = False
            self._smart_mainboard_manual_end = None
        elif was_active and not active and not self._smart_mainboard_print_cycle_done:
            # Keep aftercooling for manual heating/motion, without a second
            # cycle merely because a finished print's heaters finally cool.
            self._smart_mainboard_manual_end = eventtime
        self._smart_mainboard_was_printing = printing
        self._smart_mainboard_was_active = active
        floor = 0.
        if self._smart_mainboard_print_end is not None:
            elapsed = eventtime - self._smart_mainboard_print_end
            if elapsed < 30.:
                floor = 1.
            elif elapsed < 60.:
                floor = .6
            else:
                self._smart_mainboard_print_end = None
        if self._smart_mainboard_manual_end is not None:
            if eventtime - self._smart_mainboard_manual_end < 60.:
                floor = max(floor, .6)
            else:
                self._smart_mainboard_manual_end = None
        self._smart_mainboard_cooldown_floor = floor
    def _smart_mainboard_speed(self, eventtime, native_speed, sample):
        # Missing required telemetry always demands full cooling.
        self._smart_mainboard_fault = True
        try:
            enabled = sample.steppers
            if not enabled or not all(isinstance(enabled.get(n), bool)
                                      for n in ('stepper_x', 'stepper_y')):
                return 1.0
            bed_t, bed_target = sample.bed
            hotends = sample.hotends
            if not all(math.isfinite(float(t)) for t in
                       (bed_t, bed_target, *(v for pair in hotends for v in pair))):
                return 1.0
            if not isinstance(sample.print_state, str) or not sample.print_state:
                return 1.0
            printing = sample.print_state in ('printing', 'paused')
            active = (printing or native_speed > 0. or bed_target > 0. or bed_t > 45. or
                      any(cur > 45. or target > 0. for cur, target in hotends) or
                      any(enabled.values()) or sample.probing)
            self._smart_mainboard_cooldown(eventtime, printing, active)
            temps = []
            temp = float(sample.cpu_temp)
            if not math.isfinite(temp) or not 0.0 < temp < 150.0:
                return 1.0
            temps.append(temp)
            driver_status = sample.drivers
            driver_alarm = any((status.get('drv_status') or {}).get(flag, False)
                               for status in driver_status.values() for flag in ('otpw', 'ot'))
            missing_driver_temp = False
            for name, status in driver_status.items():
                raw = status.get('temperature')
                if raw is None and not enabled[name]:
                    # No live temperature is expected with this driver disabled.
                    # Do not shorten the original 180 s thermal-cache safeguard.
                    cached = self._smart_mainboard_last_driver_temps.get(name)
                    if cached is not None and eventtime - cached[1] < 180.:
                        temps.append(cached[0])
                    continue
                try:
                    temp = float(raw)
                    if not math.isfinite(temp) or not 0.0 < temp < 150.0:
                        raise ValueError('invalid driver temperature')
                except (TypeError, ValueError, OverflowError):
                    missing_driver_temp = True
                    continue
                temps.append(temp)
                if enabled[name]:
                    self._smart_mainboard_last_driver_temps[name] = (temp, eventtime)
            if missing_driver_temp:
                # A known full-speed demand is not a telemetry-only fault.
                if (driver_alarm or native_speed >= 1.0 or max(temps) >= 75.
                        or (self._smart_mainboard_index == 4 and max(temps) > 72.)):
                    self._smart_mainboard_fault = False
                return 1.0
            self._smart_mainboard_fault = False
        except Exception:
            return 1.0

        temp = max(temps)
        thresholds = (0., 60., 65., 70., 75.)
        speeds = (.4, .5, .6, .8, 1.)
        while (self._smart_mainboard_index < len(thresholds) - 1 and
               temp >= thresholds[self._smart_mainboard_index + 1]):
            self._smart_mainboard_index += 1
        while (self._smart_mainboard_index > 0 and
               temp <= thresholds[self._smart_mainboard_index] - 3.):
            self._smart_mainboard_index -= 1
        if temp >= 55.:
            self._smart_mainboard_idle_hot = True
        elif temp <= 52.:
            self._smart_mainboard_idle_hot = False
        # Native full cooling and driver thermal alarms retain priority.
        if native_speed >= 1.0 or driver_alarm:
            return 1.0
        if not (active or self._smart_mainboard_idle_hot):
            return 0.
        speed = speeds[self._smart_mainboard_index]
        # Keep the original conservative higher-load floors.
        if (bed_target > 65. or bed_t > 70. or
                any(max(cur, target) > 240. for cur, target in hotends)):
            speed = max(speed, native_speed, .6)
        return max(sample.min_speed, speed)
    def _smart_mainboard_stabilize(self, eventtime, requested):
        # Stabilize thermal demand independently of the timed cooldown floor.
        # Five continuous seconds of valid telemetry release a fault-only hold.
        # Real thermal/full-load demand retains the usual 30-second hold.
        applied = self._smart_mainboard_applied_speed
        if self._smart_mainboard_fault:
            if applied < 1.:
                self._smart_mainboard_recovering = True
            self._smart_mainboard_lower_since = None
            self._smart_mainboard_applied_speed = 1.
        elif requested >= applied or (requested <= 0. and not self._smart_mainboard_recovering):
            self._smart_mainboard_recovering = False
            self._smart_mainboard_lower_since = None
            self._smart_mainboard_applied_speed = requested
        elif self._smart_mainboard_lower_since is None:
            self._smart_mainboard_lower_since = eventtime
        elif eventtime - self._smart_mainboard_lower_since >= (5. if self._smart_mainboard_recovering else 30.):
            self._smart_mainboard_applied_speed = requested
            self._smart_mainboard_recovering = False
            self._smart_mainboard_lower_since = None
        return self._smart_mainboard_applied_speed
    def demand(self, eventtime, native_speed, sample, *, guard_floor=0.0, guard_fault=False):
        """One tick. The base owns guard evaluation, scheduling and PWM.

        guard_floor is zero when inactive, otherwise the native guard demand.
        guard_fault indicates invalid required guard telemetry. Never invoke this
        after the base has discarded its shutdown/MCU safety state.
        """
        speed = self._smart_mainboard_speed(eventtime, native_speed, sample)
        if native_speed >= 1.0:
            self._smart_mainboard_fault = False
            speed = 1.0
        if guard_floor >= 1.0:
            self._smart_mainboard_fault = False
        speed = max(speed, guard_floor)
        if guard_fault:
            self._smart_mainboard_fault = True
            speed = 1.0
        return max(self._smart_mainboard_stabilize(eventtime, speed),
                   self._smart_mainboard_cooldown_floor)
