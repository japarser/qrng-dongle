//! Text command parser for the bring-up console. All numbers are hex.

use core::fmt;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Width {
    W8,
    W16,
    W32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Command<'a> {
    Version,
    /// read `count` memory cells starting at `addr`
    Peek { width: Width, addr: u32, count: u32 },
    Poke { width: Width, addr: u32, value: u32 },
    SccbRead { reg: u8 },
    /// register / value pairs, as hex words
    SccbWrite { pairs: &'a str },
    /// camera control lines: rail enable, power-down, reset (asserted = true)
    Cam { power: bool, pwdn: bool, reset: bool },
    Capture { cr0: u8, cr1: u8, cols: u16, rows: u16, timeout_ms: u32 },
    /// send `len` bytes of the frame buffer starting at `offset`
    Dump { offset: u32, len: u32 },
    /// start (after setting the sensor up) or stop harvesting
    Harvest { on: bool },
    HarvestStats,
    /// take up to `max_bytes` from the entropy pool, without waiting
    RequestEntropy { max_bytes: u16 },
    Led(LedCommand),
    Reset,
    Bootloader,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum LedCommand {
    /// hand the LED to the illumination servo
    Auto,
    Manual { high_range: bool, duty: u32 },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ParseError {
    Empty,
    UnknownCommand,
    MissingArgument,
    BadNumber,
    OutOfRange,
}

impl fmt::Display for ParseError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            ParseError::Empty => "empty command",
            ParseError::UnknownCommand => "unknown command",
            ParseError::MissingArgument => "missing argument",
            ParseError::BadNumber => "bad hex number",
            ParseError::OutOfRange => "number out of range",
        })
    }
}

pub fn hex(word: &str) -> Result<u32, ParseError> {
    let digits = word.strip_prefix("0x").unwrap_or(word);
    u32::from_str_radix(digits, 16).map_err(|_| ParseError::BadNumber)
}

fn next_u32<'a>(words: &mut impl Iterator<Item = &'a str>) -> Result<u32, ParseError> {
    hex(words.next().ok_or(ParseError::MissingArgument)?)
}

fn next_u16<'a>(words: &mut impl Iterator<Item = &'a str>) -> Result<u16, ParseError> {
    u16::try_from(next_u32(words)?).map_err(|_| ParseError::OutOfRange)
}

fn next_u8<'a>(words: &mut impl Iterator<Item = &'a str>) -> Result<u8, ParseError> {
    u8::try_from(next_u32(words)?).map_err(|_| ParseError::OutOfRange)
}

fn next_bool<'a>(words: &mut impl Iterator<Item = &'a str>) -> Result<bool, ParseError> {
    match next_u32(words)? {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(ParseError::OutOfRange),
    }
}

pub fn parse(line: &str) -> Result<Command<'_>, ParseError> {
    let line = line.trim();
    let (name, rest) = match line.split_once(' ') {
        Some((name, rest)) => (name, rest.trim()),
        None => (line, ""),
    };
    let mut words = rest.split_ascii_whitespace();
    let peek = |width, words: &mut core::str::SplitAsciiWhitespace<'_>| {
        let addr = next_u32(words)?;
        let count = match words.next() {
            Some(word) => hex(word)?,
            None => 1,
        };
        Ok(Command::Peek { width, addr, count })
    };
    let poke = |width, words: &mut core::str::SplitAsciiWhitespace<'_>| {
        Ok(Command::Poke {
            width,
            addr: next_u32(words)?,
            value: next_u32(words)?,
        })
    };
    match name {
        "" => Err(ParseError::Empty),
        "v" => Ok(Command::Version),
        "r8" => peek(Width::W8, &mut words),
        "r16" => peek(Width::W16, &mut words),
        "r32" => peek(Width::W32, &mut words),
        "w8" => poke(Width::W8, &mut words),
        "w16" => poke(Width::W16, &mut words),
        "w32" => poke(Width::W32, &mut words),
        "sr" => Ok(Command::SccbRead {
            reg: next_u8(&mut words)?,
        }),
        "sw" => Ok(Command::SccbWrite { pairs: rest }),
        "cam" => Ok(Command::Cam {
            power: next_bool(&mut words)?,
            pwdn: next_bool(&mut words)?,
            reset: next_bool(&mut words)?,
        }),
        "cap" => Ok(Command::Capture {
            cr0: next_u8(&mut words)?,
            cr1: next_u8(&mut words)?,
            cols: next_u16(&mut words)?,
            rows: next_u16(&mut words)?,
            timeout_ms: next_u32(&mut words)?,
        }),
        "d" => Ok(Command::Dump {
            offset: next_u32(&mut words)?,
            len: next_u32(&mut words)?,
        }),
        "h" => Ok(Command::Harvest {
            on: next_bool(&mut words)?,
        }),
        "hs" => Ok(Command::HarvestStats),
        "e" => Ok(Command::RequestEntropy {
            max_bytes: next_u16(&mut words)?,
        }),
        "led" if rest == "a" => Ok(Command::Led(LedCommand::Auto)),
        "led" => Ok(Command::Led(LedCommand::Manual {
            high_range: next_bool(&mut words)?,
            duty: next_u32(&mut words)?,
        })),
        "reset" => Ok(Command::Reset),
        "boot" => Ok(Command::Bootloader),
        _ => Err(ParseError::UnknownCommand),
    }
}

/// Fixed-size text buffer for replies. Output that does not fit is dropped
/// and `truncated` is set.
pub struct Reply<const N: usize> {
    buf: [u8; N],
    len: usize,
    pub truncated: bool,
}

impl<const N: usize> Reply<N> {
    pub const fn new() -> Self {
        Self {
            buf: [0; N],
            len: 0,
            truncated: false,
        }
    }

    pub fn as_bytes(&self) -> &[u8] {
        &self.buf[..self.len]
    }
}

impl<const N: usize> fmt::Write for Reply<N> {
    fn write_str(&mut self, s: &str) -> fmt::Result {
        let room = N - self.len;
        let n = s.len().min(room);
        self.buf[self.len..self.len + n].copy_from_slice(&s.as_bytes()[..n]);
        self.len += n;
        if n < s.len() {
            self.truncated = true;
        }
        Ok(())
    }
}
