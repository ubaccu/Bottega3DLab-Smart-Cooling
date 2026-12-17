"""Offline chamber policy; base owns mode transitions, alarms and actuators."""
import math
from dataclasses import dataclass

@dataclass(frozen=True)
class Preset:
    minimum: float
    desired: float
    critical: float
    initial: float

def native_preset(*, fan_speed, desired, alarm, delay_off, dynamic,
                  from_print, explicit_dynamic, hardware_ready, temperature,
                  off_below, max_power, min_temp_diff):
    if (not dynamic or not from_print or explicit_dynamic or
            delay_off != 0 or fan_speed != .6 or not hardware_ready or
            temperature is None or not math.isfinite(temperature) or
            off_below > .2 or max_power != 1.):
        return None
    if (desired, alarm) == (42., 48.):
        desired, alarm = 35., 40.
    elif (desired, alarm) != (45., 51.):
        return None
    if alarm - desired < min_temp_diff:
        return None
    return Preset(.2, desired, alarm, 1. if temperature >= alarm else .2)

def next_speed(*, current, previous_temp, temperature, desired, critical,
               minimum, maximum, decrement=.10, start_increment=0.):
    """One due dynamic adjustment; caller owns timing and safety checks."""
    target_speed = current
    if temperature >= critical:
        # Above critical: always full speed
        target_speed = maximum
    elif temperature <= desired - 2.0:
        # U1 Smart Chamber Cooling V1: quiet recovery independent of trend.
        if current > minimum:
            target_speed = round(max(minimum, current - decrement), 2)
    elif temperature > previous_temp:
        # Temperature rising: linear from current to max, 1% resolution
        # Floor at minimum so manually lowered speed recovers
        if critical <= desired:
            target_speed = maximum if temperature >= desired else max(current, minimum)
        elif temperature <= desired:
            if temperature < desired - start_increment:
                target_speed = current
            else:
                target_speed = max(current, minimum)
        elif temperature >= critical:
            target_speed = maximum
        else:
            ratio = (temperature - desired) / (critical - desired)
            target_speed = max(current, minimum) + ratio * (maximum - max(current, minimum))
        target_speed = round(target_speed / 0.01) * 0.01
        target_speed = min(target_speed, maximum)
    elif temperature < previous_temp:
        # Temperature falling: decrease by 10%, min at threshold
        if temperature < desired:
            if current > minimum:
                target_speed = round(max(minimum, current - decrement), 2)
    else:
        target_speed = current


    return target_speed if abs(target_speed - current) > .0001 else current
