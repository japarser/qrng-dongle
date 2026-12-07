//! Illumination LED and the loop that holds the image at mid-scale.
//!
//! The loop's fine control is the LED current. Its coarse control is the
//! sensor's exposure time: halved when the image is too bright with the LED
//! off (light from outside), doubled when it is too dark with the LED at
//! maximum.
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

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Direction {
    Up,
    Down,
}

/// Where the servo stands.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Status {
    /// no frame seen yet, or the LED is under manual control
    Idle,
    /// the last frame mean was inside `TARGET`
    InTarget,
    /// adjusting the LED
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

/// The LED with its control loop.
///
/// The loop does not know how much light a duty step gives (that depends on
/// the cap), so it only uses the sign of the error: it steps the duty towards
/// the target, lengthens the step while the sign stays the same and halves it
/// when the sign flips.
pub struct Illumination<'d> {
    led: Led<'d>,
    auto: bool,
    step: u32,
    last: Option<Direction>,
    status: Status,
    exposure_rows: u16,
}

impl<'d> Illumination<'d> {
    pub fn new(mut led: Led<'d>) -> Self {
        let max = led.max_duty();
        // start just above the current sink's threshold
        led.set(Range::Fine, max / 4);
        Self {
            led,
            auto: true,
            step: max / 16,
            last: None,
            status: Status::Idle,
            exposure_rows: INITIAL_EXPOSURE_ROWS,
        }
    }

    /// The exposure the sensor should have, in rows.
    pub fn exposure_rows(&self) -> u16 {
        self.exposure_rows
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

    /// Take the LED away from the loop.
    pub fn set_manual(&mut self, range: Range, duty: u32) {
        self.auto = false;
        self.status = Status::Idle;
        self.led.set(range, duty);
    }

    pub fn set_auto(&mut self) {
        self.auto = true;
        self.last = None;
        self.step = self.led.max_duty() / 16;
    }

    /// Feed the mean of a completed frame. Returns the new exposure when the
    /// sensor's has to change.
    #[must_use]
    pub fn on_frame(&mut self, mean: u32) -> Option<u16> {
        if !self.auto {
            return None;
        }
        let direction = if mean < TARGET.start {
            Direction::Up
        } else if mean >= TARGET.end {
            Direction::Down
        } else {
            self.status = Status::InTarget;
            self.last = None;
            return None;
        };

        let max = self.led.max_duty();
        // below this duty the filtered voltage is under the transistor's
        // threshold and the LED is off
        let dark_duty = max / 5;
        let min_step = (max / 2048).max(1);
        self.step = match self.last {
            Some(last) if last != direction => (self.step / 2).max(min_step),
            Some(_) => (self.step + self.step / 2).min(max / 8),
            None => self.step,
        };
        self.last = Some(direction);
        self.status = Status::Seeking;

        let (range, duty) = (self.led.range(), self.led.duty());
        match (direction, range) {
            (Direction::Up, Range::Fine) if duty == max => {
                // same current in the high range: (duty - 0.2) / 11 + 0.2
                self.led.set(Range::High, dark_duty + (max - dark_duty) / 11);
                self.step = max / 16;
            }
            (Direction::Up, Range::High) if duty == max => {
                if self.exposure_rows == *EXPOSURE_ROWS.end() {
                    self.status = Status::TooDark;
                    return None;
                }
                self.exposure_rows = self.exposure_rows.saturating_mul(2).min(*EXPOSURE_ROWS.end());
                self.last = None;
                return Some(self.exposure_rows);
            }
            (Direction::Up, _) => self.led.set(range, duty.saturating_add(self.step)),
            (Direction::Down, Range::High) if duty <= dark_duty => {
                self.led.set(Range::Fine, max);
                self.step = max / 16;
            }
            (Direction::Down, Range::Fine) if duty <= dark_duty => {
                self.led.set(Range::Fine, 0);
                if self.exposure_rows == *EXPOSURE_ROWS.start() {
                    self.status = Status::TooBright;
                    return None;
                }
                self.exposure_rows = (self.exposure_rows / 2).max(*EXPOSURE_ROWS.start());
                self.last = None;
                return Some(self.exposure_rows);
            }
            (Direction::Down, _) => self.led.set(range, duty.saturating_sub(self.step).max(dark_duty)),
        }
        None
    }
}
