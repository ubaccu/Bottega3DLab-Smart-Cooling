# Bottega3DLab Smart Cooling

Experimental cooling controllers for the Snapmaker U1, proposed for Bespok3d integration.

**Development preview only. Not an installable Bespok3d package. Do not copy the candidate files onto a printer.**

## Scope

- **Smart PSU Cooling:** dynamic power supply cooling fan (`power_fan`) control using Rockchip and driver temperatures, with post-print cooling and thermal safeguards.
- **Smart Top Cover Cooling:** dynamic chamber exhaust control, starting at 20% in the tested cooling presets, preserving the stock keep-warm mode.

The Rockchip and driver temperatures are indirect indicators, not direct PSU temperature measurements. Adequate power supply cooling under different loads and with stock hardware must be independently validated before deployment.

Two PLA prints on a U1 with modified power supply cooling hardware confirmed the intended behavior with custom and stock OrcaSlicer start G-code. Other materials, stock fan hardware, power-loss recovery and the official Bespok3d lifecycle remain unvalidated.

## Integration status

The candidate architecture follows ADR-0043: only the base layer patches manufacturer source. Two base-layer interfaces are proposed, not released or approved. Smart PSU Cooling requires the official `cpu-temp-sensor` service. Smart Top Cover overlaps the existing `u1-top-cover`; the shared interface or alternative policy must be agreed under ADR-0045 before submission. No published `.b3` package is available.

The development reference is Snapmaker's U1 Klipper 2.0.0 source commit `93cb12faebf6e74c51bbc5f0be66e95124af14c8`. Firmware-image equivalence and other firmware versions still require validation. The official gate has not been run.

The development folders and internal identifiers currently retain their original `smart_mainboard` naming for reproducibility. This refers to the PSU fan controller, not a separate mainboard fan.

## References

- [Integration proposal (u1-base issue #8)](https://github.com/Bespok3d/u1-base/issues/8)
- [Bespok3d standards](https://github.com/Bespok3d/standards)
- [Base-layer ownership](https://github.com/Bespok3d/standards/blob/main/adr/0043-base-layer-owns-patching.md)
- [Shared interfaces](https://github.com/Bespok3d/standards/blob/main/adr/0045-common-ground-of-last-resort.md)
- [Snapmaker U1 Klipper](https://github.com/Snapmaker/u1-klipper/tree/93cb12faebf6e74c51bbc5f0be66e95124af14c8)

## Licence

GPL-3.0-only for the Klipper-derived development code and patches. Retain all upstream copyright notices.
