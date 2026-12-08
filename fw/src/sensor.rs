//! OV2640 set-up for entropy harvesting: raw 10-bit output with the DSP
//! bypassed, automatic gain and exposure off, analogue gain at maximum.

use embassy_time::Timer;
use embedded_hal::i2c::I2c;

use crate::ov2640_init::INIT;
use crate::CamLines;

/// OV2640 SCCB address (7-bit).
pub const SCCB_ADDR: u8 = 0x30;

/// Register bank select; the two banks share the register numbers.
const BANK_SEL: u8 = 0xff;
const BANK_DSP: u8 = 0x00;
const BANK_SENSOR: u8 = 0x01;

/// CLKRC: sensor clock = XCLK / (bits 5:0 + 1), doubled if bit 7 is set.
/// Undivided, the 8 MHz XCLK gives about 6000 rows/s (167 us per row); the
/// row handler takes about 112 us, so the next step up (the doubler) is out
/// of reach.
const CLKRC: u8 = 0;
/// GAIN register value for the largest analogue gain (about x31).
const GAIN_MAX: u8 = 0xff;
/// Exposure times the sensor is given, in rows (a frame is 1248 rows).
pub const EXPOSURE_ROWS: core::ops::RangeInclusive<u16> = 1..=1100;

#[derive(Clone, Copy, Debug)]
pub enum SensorError {
    /// no acknowledge on the SCCB bus
    Bus,
    /// the product ID register did not read 0x26
    WrongId(u8),
}

impl core::fmt::Display for SensorError {
    fn fmt(&self, f: &mut core::fmt::Formatter<'_>) -> core::fmt::Result {
        match self {
            SensorError::Bus => f.write_str("sensor does not answer"),
            SensorError::WrongId(id) => write!(f, "sensor ID {id:02x}, expected 26"),
        }
    }
}

fn write(sccb: &mut impl I2c, reg: u8, value: u8) -> Result<(), SensorError> {
    sccb.write(SCCB_ADDR, &[reg, value]).map_err(|_| SensorError::Bus)
}

fn read(sccb: &mut impl I2c, reg: u8) -> Result<u8, SensorError> {
    // SCCB has no repeated start: write the register number, stop, read
    let mut value = [0u8];
    sccb.write(SCCB_ADDR, &[reg]).map_err(|_| SensorError::Bus)?;
    sccb.read(SCCB_ADDR, &mut value).map_err(|_| SensorError::Bus)?;
    Ok(value[0])
}

/// Set the exposure time in rows (clamped to `EXPOSURE_ROWS`). The sensor
/// bank must be selected, as `start_raw` leaves it.
pub fn set_exposure(sccb: &mut impl I2c, rows: u16) -> Result<(), SensorError> {
    let rows = rows.clamp(*EXPOSURE_ROWS.start(), *EXPOSURE_ROWS.end());
    write(sccb, BANK_SEL, BANK_SENSOR)?;
    // bits 15:10 in REG45, 9:2 in AEC, 1:0 in REG04
    write(sccb, 0x45, (rows >> 10) as u8 & 0x3f)?;
    write(sccb, 0x10, (rows >> 2) as u8)?;
    let reg04 = read(sccb, 0x04)?;
    write(sccb, 0x04, (reg04 & !3) | (rows & 3) as u8)
}

/// Reset the sensor and configure it for harvesting.
pub async fn start_raw(cam: &mut CamLines<'_>, sccb: &mut impl I2c, exposure_rows: u16) -> Result<(), SensorError> {
    cam.set(true, false, true);
    Timer::after_millis(20).await;
    cam.set(true, false, false);
    Timer::after_millis(20).await;

    write(sccb, BANK_SEL, BANK_SENSOR)?;
    write(sccb, 0x12, 0x80)?; // COM7: software reset
    Timer::after_millis(100).await;
    write(sccb, BANK_SEL, BANK_SENSOR)?;
    let id = read(sccb, 0x0a)?;
    if id != 0x26 {
        return Err(SensorError::WrongId(id));
    }
    for (reg, value) in INIT {
        write(sccb, reg, value)?;
    }

    write(sccb, BANK_SEL, BANK_DSP)?;
    write(sccb, 0x05, 0x01)?; // R_BYPASS: sensor data straight to the port
    write(sccb, BANK_SEL, BANK_SENSOR)?;
    write(sccb, 0x11, CLKRC)?;
    write(sccb, 0x13, 0xe0)?; // COM8: AGC and AEC off
    write(sccb, 0x00, GAIN_MAX)?;
    set_exposure(sccb, exposure_rows)?;
    Timer::after_millis(300).await;
    Ok(())
}
