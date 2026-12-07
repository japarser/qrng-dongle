//! Entropy extraction from raw pixels, and the pool the bytes wait in.
//!
//! Scheme: the sensor runs at maximum analogue gain, where the noise on every
//! pixel spans tens of codes. Pixels are taken in groups of `PIXELS_PER_BIT`
//! neighbours. A group is used only if every pixel in it is inside `ACCEPT`,
//! away from both clips; it then gives one bit, the XOR of the parities of
//! its pixels' 10-bit values. Eight bits make a byte.
//!
//! A row's bytes only go to the pool if the row's mean brightness is inside
//! `ROW_MEAN`: there the signal is large enough that photon shot noise is the
//! main part of the noise. The illumination servo (`illum.rs`) steers the LED
//! to keep the frame there.

use core::cell::RefCell;

use critical_section::Mutex;

/// Pixel values that are used: `ACCEPT.start <= value < ACCEPT.end`.
pub const ACCEPT: core::ops::Range<u16> = 64..960;
/// Row means (of all pixels, 0..=1023) for which the row's bytes are kept:
/// 25 % to 75 % of full scale.
pub const ROW_MEAN: core::ops::Range<u32> = 256..768;
/// Pixels XORed into each output bit.
pub const PIXELS_PER_BIT: u8 = 4;
/// Most bytes one sensor row can produce.
pub const MAX_ROW_BYTES: usize = 64;

/// `PARITY[v]` is 1 if the 10-bit value `v` has an odd number of set bits.
static PARITY: [u8; 1024] = {
    let mut table = [0u8; 1024];
    let mut v = 0;
    while v < 1024 {
        table[v] = (v.count_ones() & 1) as u8;
        v += 1;
    }
    table
};

/// The bytes one row produced.
pub struct RowBytes {
    bytes: [u8; MAX_ROW_BYTES],
    len: usize,
}

impl RowBytes {
    pub const fn new() -> Self {
        Self {
            bytes: [0; MAX_ROW_BYTES],
            len: 0,
        }
    }

    pub fn as_slice(&self) -> &[u8] {
        &self.bytes[..self.len]
    }
}

/// Extractor state carried from row to row: the bits of the byte in
/// progress, below a marker bit (1 = no bits yet; the byte is complete when
/// the marker reaches bit 8).
pub struct Extractor {
    partial: u32,
}

/// What a row contributed.
pub struct RowSummary {
    /// sum of all samples in the row, used or not
    pub sum: u32,
    /// groups of `PIXELS_PER_BIT` pixels that gave a bit
    pub groups: u32,
    /// how many of the completed bytes' bits are 1
    pub ones: u32,
}

/// The same 16-bit value in both halves of a word.
const fn both(lane: u16) -> u32 {
    lane as u32 | (lane as u32) << 16
}

/// A row is handed over as words of two samples each (low half first).
const SAMPLE_MASK: u32 = both(0x3ff);
const LANE_TOP: u32 = both(0x8000);
/// Added to a sample, sets the lane's top bit if the sample is >= `ACCEPT.start`.
const AT_LEAST_START: u32 = both(0x8000 - ACCEPT.start);
/// Added to a sample, sets the lane's top bit if the sample is >= `ACCEPT.end`.
const AT_LEAST_END: u32 = both(0x8000 - ACCEPT.end);
/// Pairs of words whose lane sums cannot overflow 16 bits: each pair adds at
/// most 2 * 1023 to a lane.
const PAIRS_PER_SUM: usize = 16;
const _: () = assert!(PAIRS_PER_SUM * 2 * 0x3ff <= 0xffff);
const _: () = assert!(PIXELS_PER_BIT == 4, "feed_row takes the pixels four at a time");

impl Extractor {
    pub const fn new() -> Self {
        Self { partial: 1 }
    }

    /// Feed one row of raw samples, two per word (10-bit values in the low
    /// bits of each half).
    ///
    /// The row is taken in groups of four neighbouring pixels. A group gives
    /// one bit, the XOR of its four pixels' parities, if all four are inside
    /// `ACCEPT`; a group with any pixel outside is dropped whole.
    ///
    /// `row` may hold at most `MAX_ROW_BYTES * 8 * PIXELS_PER_BIT` samples.
    #[inline]
    pub fn feed_row(&mut self, row: &[u32], out: &mut RowBytes) -> RowSummary {
        debug_assert!(row.len() % 2 == 0);
        debug_assert!(row.len() * 2 <= MAX_ROW_BYTES * 8 * PIXELS_PER_BIT as usize);
        out.len = 0;
        let mut partial = self.partial;
        let bits_before = partial.ilog2();
        let mut sum = 0u32;
        for block in row.chunks(2 * PAIRS_PER_SUM) {
            let mut lane_sum = 0u32;
            for pair in block.chunks_exact(2) {
                let a = pair[0] & SAMPLE_MASK;
                let b = pair[1] & SAMPLE_MASK;
                lane_sum += a + b;
                // top bit of a lane: a sample at or above the end, or not
                // at or above the start
                let outside = ((a + AT_LEAST_END) | (b + AT_LEAST_END) | !((a + AT_LEAST_START) & (b + AT_LEAST_START)))
                    & LANE_TOP;
                if outside != 0 {
                    continue;
                }
                // XOR of the four parities = parity of the XOR of the four
                let x = a ^ b;
                let x = (x ^ (x >> 16)) & 0x3ff;
                partial = partial << 1 | PARITY[x as usize] as u32;
                if partial >= 0x100 {
                    if let Some(slot) = out.bytes.get_mut(out.len) {
                        *slot = partial as u8;
                        out.len += 1;
                    }
                    partial = 1;
                }
            }
            sum += (lane_sum & 0xffff) + (lane_sum >> 16);
        }
        self.partial = partial;
        let groups = out.len as u32 * 8 + partial.ilog2() - bits_before;
        let ones = out.as_slice().iter().map(|byte| byte.count_ones()).sum();
        RowSummary { sum, groups, ones }
    }
}

/// Ring of entropy bytes. When it is full, new bytes are XORed over the
/// stored ones instead of being dropped.
pub struct Pool<const N: usize> {
    buf: [u8; N],
    start: usize,
    len: usize,
    xor_at: usize,
}

impl<const N: usize> Pool<N> {
    const POWER_OF_TWO: () = assert!(N.is_power_of_two());

    pub const fn new() -> Self {
        let () = Self::POWER_OF_TWO;
        Self {
            buf: [0; N],
            start: 0,
            len: 0,
            xor_at: 0,
        }
    }

    pub fn len(&self) -> usize {
        self.len
    }

    /// Returns how many of `bytes` were XORed in because the pool was full.
    pub fn push(&mut self, bytes: &[u8]) -> usize {
        let mut xored = 0;
        for &byte in bytes {
            if self.len < N {
                self.buf[(self.start + self.len) & (N - 1)] = byte;
                self.len += 1;
            } else {
                self.buf[self.xor_at] ^= byte;
                self.xor_at = (self.xor_at + 1) & (N - 1);
                xored += 1;
            }
        }
        xored
    }

    /// Move up to `out.len()` bytes out of the pool. A byte is handed out once.
    pub fn pop(&mut self, out: &mut [u8]) -> usize {
        let n = out.len().min(self.len);
        for slot in &mut out[..n] {
            *slot = core::mem::take(&mut self.buf[self.start]);
            self.start = (self.start + 1) & (N - 1);
        }
        self.len -= n;
        n
    }
}

/// Large enough that the biggest request (`u16::MAX` bytes) can be met in one reply.
pub const POOL_BYTES: usize = 1 << 16;
const _: () = assert!(POOL_BYTES > u16::MAX as usize);
pub static POOL: Mutex<RefCell<Pool<POOL_BYTES>>> = Mutex::new(RefCell::new(Pool::new()));
