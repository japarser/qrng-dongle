//! Illumination LED and the loop that holds the image at mid-scale.
//!
//! The loop is proportional (see `Illumination`): its first control is the
//! LED current, its second the sensor's exposure time.
//!
//! Hardware: TIM3_CH3 (PB0) PWM -> two-pole RC filter -> base of an NPN
//! current sink, so the LED current follows the duty cycle (above the
//! transistor's ~0.65 V threshold, i.e. above about 20 % duty). LED_HI (PB1)
//! left floating gives the fine range (10 k emitter resistor, up to about
//! 0.27 mA); driven low it adds 1 k in parallel (about x11).

use ch32_hal::gpio::{Flex, Pull, Speed};
use ch32_hal::time::Hertz;
use ch32_hal::timer::low_level::CountingMode;
use ch32_hal::timer::simple_pwm::{PwmPin, SimplePwm};
use ch32_hal::timer::Channel;
use ch32_hal::{peripherals as p, Peri};

use crate::sensor::EXPOSURE_ROWS;

/// Exposure the loop starts from, in rows.
const INITIAL_EXPOSURE_ROWS: u16 = 100;

/// Frame means (0..=1023) the servo leaves alone. Inside the range in which
/// rows are kept (`entropy::ROW_MEAN`), with margin on both sides.
pub const TARGET: core::ops::Range<u32> = 400..620;

const LED_CHANNEL: Channel = Channel::Ch3;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Range {
    /// 10 k emitter resistor
    Fine,
    /// 10 k parallel 1 k: about 11 times the current of `Fine`
    High,
}

/// The LED driver.
pub struct Led<'d> {
    pwm: SimplePwm<'d, p::TIM3>,
    range_pin: Flex<'d>,
    range: Range,
    duty: u32,
}

impl<'d> Led<'d> {
    pub fn new(tim: Peri<'d, p::TIM3>, pwm_pin: Peri<'d, p::PB0>, range_pin: Peri<'d, p::PB1>) -> Self {
        let pin = PwmPin::new_ch3::<0>(pwm_pin);
        // 4 kHz is far above the filter's 34 Hz corner
        let mut pwm = SimplePwm::new(tim, None, None, Some(pin), None, Hertz::khz(4), CountingMode::default());
        pwm.set_duty(LED_CHANNEL, 0);
        pwm.enable(LED_CHANNEL);
        let mut range_pin = Flex::new(range_pin);
        range_pin.set_as_input(Pull::None);
        Self {
            pwm,
            range_pin,
            range: Range::Fine,
            duty: 0,
        }
    }

    pub fn max_duty(&self) -> u32 {
        self.pwm.get_max_duty()
    }

    pub fn range(&self) -> Range {
        self.range
    }

    pub fn duty(&self) -> u32 {
        self.duty
    }

    /// `duty` is clamped to `max_duty()`.
    pub fn set(&mut self, range: Range, duty: u32) {
        let duty = duty.min(self.max_duty());
        match range {
            Range::Fine => self.range_pin.set_as_input(Pull::None),
            Range::High => {
                self.range_pin.set_low();
                self.range_pin.set_as_output(Speed::Low);
            }
        }
        self.pwm.set_duty(LED_CHANNEL, duty);
        self.range = range;
        self.duty = duty;
    }
}

/// Where the servo stands.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Status {
    /// no frame seen yet, or the LED is under manual control
    Idle,
    /// the last settled frame mean was inside `TARGET`
    InTarget,
    /// a correction was made; waiting for it to show in the image
    Seeking,
    /// too dark with the LED and the exposure at their maximum
    TooDark,
    /// too bright with the LED off and the exposure at its minimum
    TooBright,
}

impl Status {
    pub fn name(self) -> &'static str {
        match self {
            Status::Idle => "idle",
            Status::InTarget => "in-target",
            Status::Seeking => "seeking",
            Status::TooDark => "too-dark",
            Status::TooBright => "too-bright",
        }
    }
}

/// Frame mean the loop steers to: the middle of `TARGET`.
const AIM: u32 = (TARGET.start + TARGET.end) / 2;
/// Frame means that count as on target once the loop has got there. Wider
/// than `TARGET`, so frame-to-frame variation at the edge of `TARGET` does
/// not set the loop off again; still inside `entropy::ROW_MEAN`.
const HOLD: core::ops::Range<u32> = 330..690;
/// Part of the frame mean that light does not explain (the sensor's black
/// level at maximum gain, measured at roughly 50 to 150 depending on the
/// exposure). Taken off before scaling; a low figure, so the loop
/// under-corrects rather than overshoots.
const BLACK: u32 = 48;
/// Exposures up to this many rows reach back less than half a frame, so only
/// the frame in progress when a change is made mixes old and new light.
const SHORT_EXPOSURE_ROWS: u16 = 600;
/// Largest correction in one step, as a factor either way. A clipped frame
/// only says "too bright by at least some factor", so it gets this factor.
const MAX_FACTOR: u32 = 8;
/// Means at or above this are treated as clipped.
const CLIPPED: u32 = 1000;
/// High range current / fine range current at the same duty.
const HIGH_RANGE_GAIN: u32 = 11;

/// The LED with its control loop.
///
/// The image brightness is close to proportional to LED current x exposure
/// time, so the loop is proportional: after a settled frame it scales the
/// light by `AIM / mean`. It changes the LED current first and the exposure
/// only when the LED runs out of range: longer when the LED is at maximum,
/// shorter when the image is too bright with the LED off (outside light).
pub struct Illumination<'d> {
    led: Led<'d>,
    auto: bool,
    /// LED current in units of fine-range duty counts above the threshold
    /// duty; the high range multiplies by `HIGH_RANGE_GAIN`
    current: u32,
    exposure_rows: u16,
    /// frames still to ignore
    settling: u8,
    status: Status,
}

impl<'d> Illumination<'d> {
    pub fn new(led: Led<'d>) -> Self {
        let mut this = Self {
            led,
            auto: true,
            current: 0,
            exposure_rows: INITIAL_EXPOSURE_ROWS,
            settling: 1,
            status: Status::Idle,
        };
        this.set_current(this.fine_span() / 2);
        this
    }

    /// Duty below which the filtered voltage is under the current sink's
    /// threshold (about 0.65 V of 3.3 V) and the LED is off.
    fn threshold_duty(&self) -> u32 {
        self.led.max_duty() / 5
    }

    /// Current units the fine range covers.
    fn fine_span(&self) -> u32 {
        self.led.max_duty() - self.threshold_duty()
    }

    fn max_current(&self) -> u32 {
        self.fine_span() * HIGH_RANGE_GAIN
    }

    /// Smallest current worth setting: below it the LED is switched off.
    fn min_current(&self) -> u32 {
        (self.fine_span() / 64).max(1)
    }

    /// Frames to ignore after a change made now.
    fn settle_frames(&self) -> u8 {
        if self.exposure_rows <= SHORT_EXPOSURE_ROWS {
            1
        } else {
            2
        }
    }

    fn set_current(&mut self, current: u32) {
        let current = current.min(self.max_current());
        let threshold = self.threshold_duty();
        if current < self.min_current() {
            self.current = 0;
            self.led.set(Range::Fine, 0);
        } else if current <= self.fine_span() {
            self.current = current;
            self.led.set(Range::Fine, threshold + current);
        } else {
            self.current = current;
            self.led.set(Range::High, threshold + current / HIGH_RANGE_GAIN);
        }
    }

    pub fn led(&self) -> &Led<'d> {
        &self.led
    }

    pub fn status(&self) -> Status {
        self.status
    }

    pub fn is_auto(&self) -> bool {
        self.auto
    }

    /// The exposure the sensor should have, in rows.
    pub fn exposure_rows(&self) -> u16 {
        self.exposure_rows
    }

    /// Take the LED away from the loop.
    pub fn set_manual(&mut self, range: Range, duty: u32) {
        self.auto = false;
        self.status = Status::Idle;
        self.led.set(range, duty);
    }

    pub fn set_auto(&mut self) {
        self.auto = true;
        self.settling = self.settle_frames();
        self.set_current(self.fine_span() / 2);
    }

    /// Feed the mean of a completed frame. Returns the new exposure when the
    /// sensor's has to change.
    #[must_use]
    pub fn on_frame(&mut self, mean: u32) -> Option<u16> {
        if !self.auto {
            return None;
        }
        if self.settling > 0 {
            self.settling -= 1;
            return None;
        }
        let wanted = if self.status == Status::InTarget { HOLD } else { TARGET };
        if wanted.contains(&mean) {
            self.status = Status::InTarget;
            return None;
        }

        // light wanted / light now, as a fraction, limited to MAX_FACTOR
        let (num, den) = if mean >= CLIPPED {
            (1, MAX_FACTOR)
        } else {
            let (aim, lit) = (AIM - BLACK, mean.saturating_sub(BLACK));
            if lit * MAX_FACTOR < aim {
                (MAX_FACTOR, 1)
            } else {
                (aim, lit)
            }
        };
        let scale = |value: u32| (value as u64 * num as u64 / den as u64) as u32;
        let brighter = num > den;
        let (min_rows, max_rows) = (*EXPOSURE_ROWS.start(), *EXPOSURE_ROWS.end());
        let old_exposure = self.exposure_rows;

        if brighter {
            if self.current == 0 {
                // nothing to scale from: probe with a small current
                self.set_current(self.min_current() * 4);
            } else if self.current < self.max_current() {
                let wanted = scale(self.current).max(self.current + 1);
                let max = self.max_current();
                self.set_current(wanted);
                if wanted > max {
                    // the LED cannot give all of it: the rest from exposure
                    let rows = self.exposure_rows as u64 * wanted as u64 / max as u64;
                    self.exposure_rows = rows.min(max_rows as u64) as u16;
                }
            } else if self.exposure_rows < max_rows {
                self.exposure_rows = scale(self.exposure_rows as u32)
                    .max(self.exposure_rows as u32 + 1)
                    .min(max_rows as u32) as u16;
            } else {
                self.status = Status::TooDark;
                return None;
            }
        } else if self.current > 0 {
            // may switch the LED off, if the result is under min_current
            self.set_current(scale(self.current));
        } else if self.exposure_rows > min_rows {
            // LED off and still too bright: outside light
            self.exposure_rows = scale(self.exposure_rows as u32).max(min_rows as u32) as u16;
        } else {
            self.status = Status::TooBright;
            return None;
        }

        self.status = Status::Seeking;
        self.settling = self.settle_frames();
        (self.exposure_rows != old_exposure).then_some(self.exposure_rows)
    }
}
