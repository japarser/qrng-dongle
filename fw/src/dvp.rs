//! CH32V307 digital video port: single-frame capture into a static buffer,
//! and continuous entropy harvesting from full raw rows.
//!
//! The DVP block has its own two-address DMA. It fills `DMA_BUF0` with
//! `COL_NUM` samples, then `DMA_BUF1`, and keeps alternating; after each
//! chunk ("row") it raises ROW_DONE and the handler must move the address
//! that was just used two chunks ahead (WCH EVT example `DVP_UART`). In JPEG
//! mode a "row" is simply `COL_NUM` samples of the byte stream.
//!
//! The sensor's Y9..Y2 are wired to DVP D9..D2 (and Y1/Y0 to D1/D0), so the
//! port always runs in 10-bit mode on this board: every sample is a `u16`
//! with the sensor's 10-bit value in bits 9..0. An 8-bit sensor format
//! (YUV, JPEG) is in bits 9..2.

use core::cell::UnsafeCell;
use core::sync::atomic::{AtomicBool, AtomicU32, AtomicU8, Ordering};

use ch32_hal::gpio::{Input, Pull};
use ch32_hal::pac;
use ch32_hal::pac::dvp::regs::{Cr0, Cr1, Ier, Ifr};
use ch32_hal::pac::dvp::vals::DataMode;
use ch32_hal::{peripherals as p, Peri};
use embassy_time::{Duration, Instant, Timer};

use crate::entropy::{Extractor, RowBytes, POOL};

/// Frame buffer size in bytes.
pub const FRAME_BYTES: usize = 34_000;

#[repr(C, align(4))]
struct FrameBuf(UnsafeCell<[u8; FRAME_BYTES]>);
// Safety: accessed by the DVP DMA and interrupt unless `MODE` is idle, and by the one `Dvp` owner when it is.
unsafe impl Sync for FrameBuf {}
static FRAME: FrameBuf = FrameBuf(UnsafeCell::new([0; FRAME_BYTES]));

/// What the interrupt handler is doing with the port.
#[derive(Clone, Copy, PartialEq, Eq)]
#[repr(u8)]
enum Mode {
    Idle = 0,
    Capture = 1,
    Harvest = 2,
}
static MODE: AtomicU8 = AtomicU8::new(Mode::Idle as u8);

/// Raw sensor geometry with the DSP bypassed (UXGA).
pub const RAW_COLS: u16 = 1600;
pub const RAW_ROWS: u16 = 1200;
const ROW_BYTES: u32 = RAW_COLS as u32 * 2;
const _: () = assert!(RAW_COLS as usize <= crate::entropy::MAX_ROW_BYTES * 8 * crate::entropy::PIXELS_PER_BIT as usize);
const _: () = assert!(2 * ROW_BYTES as usize <= FRAME_BYTES);

/// Harvest state that only the interrupt handler touches while harvesting.
struct HarvestState {
    extractor: Extractor,
    /// rows completed in the current frame
    row: u32,
    /// sum of the samples of those rows
    frame_sum: u64,
    /// a frame start was seen, so `row` says which DMA buffer is complete
    synced: bool,
}
struct HarvestCell(UnsafeCell<HarvestState>);
// Safety: used by the DVP interrupt in `Mode::Harvest`, and by `start_harvest`
// before it enables that mode.
unsafe impl Sync for HarvestCell {}
static HARVEST: HarvestCell = HarvestCell(UnsafeCell::new(HarvestState {
    extractor: Extractor::new(),
    row: 0,
    frame_sum: 0,
    synced: false,
}));

/// Harvest counters, all since `start_harvest`.
pub struct HarvestCounters {
    pub frames: AtomicU32,
    /// frames that did not have `RAW_ROWS` rows
    pub bad_frames: AtomicU32,
    pub rows: AtomicU32,
    /// rows whose mean was inside `entropy::ROW_MEAN`, so their bytes were kept
    pub kept_rows: AtomicU32,
    /// mean sample value of the last complete frame
    pub frame_mean: AtomicU32,
    pub accepted_pixels: AtomicU32,
    pub bits: AtomicU32,
    pub ones: AtomicU32,
    pub bytes: AtomicU32,
    /// bits and ones of the kept bytes
    /// bytes XORed into a full pool
    pub xored_bytes: AtomicU32,
    pub fifo_overflows: AtomicU32,
    /// DVP_CR1.BUF_TOG seen set after an even / odd row (diagnostic)
    pub tog_even: AtomicU32,
    pub tog_odd: AtomicU32,
    /// rows whose handler was still running when the next row completed
    pub late_rows: AtomicU32,
    /// time the extractor took for the last row, and the longest so far
    pub row_micros: AtomicU32,
    pub row_micros_max: AtomicU32,
}
pub static COUNTERS: HarvestCounters = HarvestCounters {
    frames: AtomicU32::new(0),
    bad_frames: AtomicU32::new(0),
    rows: AtomicU32::new(0),
    kept_rows: AtomicU32::new(0),
    frame_mean: AtomicU32::new(0),
    accepted_pixels: AtomicU32::new(0),
    bits: AtomicU32::new(0),
    ones: AtomicU32::new(0),
    bytes: AtomicU32::new(0),
    xored_bytes: AtomicU32::new(0),
    fifo_overflows: AtomicU32::new(0),
    tog_even: AtomicU32::new(0),
    tog_odd: AtomicU32::new(0),
    late_rows: AtomicU32::new(0),
    row_micros: AtomicU32::new(0),
    row_micros_max: AtomicU32::new(0),
};

impl HarvestCounters {
    fn reset(&self) {
        for counter in [
            &self.frames,
            &self.bad_frames,
            &self.rows,
            &self.kept_rows,
            &self.frame_mean,
            &self.accepted_pixels,
            &self.bits,
            &self.ones,
            &self.bytes,
            &self.xored_bytes,
            &self.fifo_overflows,
            &self.tog_even,
            &self.tog_odd,
            &self.late_rows,
            &self.row_micros,
            &self.row_micros_max,
        ] {
            counter.store(0, Ordering::Relaxed);
        }
    }
}

fn harvest_interrupt(flags: Ifr) {
    let dvp = pac::DVP;
    // Safety: see `HarvestCell`
    let state = unsafe { &mut *HARVEST.0.get() };
    let c = &COUNTERS;
    if flags.if_row_done() && state.synced {
        let n = state.row;
        state.row += 1;
        let tog = dvp.cr1().read().buf_tog();
        if tog {
            if n % 2 == 0 { &c.tog_even } else { &c.tog_odd }.fetch_add(1, Ordering::Relaxed);
        }
        // rows alternate between the two DMA buffers, starting with buffer 0
        let base = frame_base() + (n % 2) * ROW_BYTES;
        // Safety: the DMA is filling the other buffer; this one is complete
        let row = unsafe { core::slice::from_raw_parts(base as *const u32, RAW_COLS as usize / 2) };
        let started = Instant::now();
        let mut out = RowBytes::new();
        let summary = state.extractor.feed_row(row, &mut out);
        let micros = started.elapsed().as_micros() as u32;
        c.row_micros.store(micros, Ordering::Relaxed);
        c.row_micros_max.fetch_max(micros, Ordering::Relaxed);
        state.frame_sum += summary.sum as u64;
        c.rows.fetch_add(1, Ordering::Relaxed);
        // The extractor has taken the row in either way; its bytes are only
        // kept if the row was lit well enough.
        if crate::entropy::ROW_MEAN.contains(&(summary.sum / RAW_COLS as u32)) {
            let xored = critical_section::with(|cs| POOL.borrow(cs).borrow_mut().push(out.as_slice()));
            c.kept_rows.fetch_add(1, Ordering::Relaxed);
            c.accepted_pixels
                .fetch_add(summary.groups * crate::entropy::PIXELS_PER_BIT as u32, Ordering::Relaxed);
            c.bits.fetch_add(out.as_slice().len() as u32 * 8, Ordering::Relaxed);
            c.ones.fetch_add(summary.ones, Ordering::Relaxed);
            c.bytes.fetch_add(out.as_slice().len() as u32, Ordering::Relaxed);
            c.xored_bytes.fetch_add(xored as u32, Ordering::Relaxed);
        }
        if dvp.ifr().read().if_row_done() {
            // the next row finished while this one was being processed
            c.late_rows.fetch_add(1, Ordering::Relaxed);
        }
    }
    if flags.if_str_frm() {
        if state.synced {
            if state.row != RAW_ROWS as u32 {
                c.bad_frames.fetch_add(1, Ordering::Relaxed);
            }
            if state.row > 0 {
                let mean = state.frame_sum / (state.row as u64 * RAW_COLS as u64);
                c.frame_mean.store(mean as u32, Ordering::Relaxed);
            }
            // after the mean, so a reader that sees the count sees its mean
            c.frames.fetch_add(1, Ordering::Release);
        }
        state.row = 0;
        state.frame_sum = 0;
        state.synced = true;
    }
    if flags.if_fifo_ov() {
        c.fifo_overflows.fetch_add(1, Ordering::Relaxed);
    }
}
static DONE: AtomicBool = AtomicBool::new(false);
/// Bytes per chunk and the number of chunks that hold data; the chunk after
/// those is scratch, where everything that does not fit is dumped.
static CHUNK_BYTES: AtomicU32 = AtomicU32::new(0);
static USABLE_CHUNKS: AtomicU32 = AtomicU32::new(0);
static ROWS: AtomicU32 = AtomicU32::new(0);
static FRAME_STARTS: AtomicU32 = AtomicU32::new(0);
static FRAME_STOPS: AtomicU32 = AtomicU32::new(0);
static FIFO_OVERFLOWS: AtomicU32 = AtomicU32::new(0);
static ROW_CNT_AT_END: AtomicU32 = AtomicU32::new(0);

const IFR_ALL: u8 = 0x1f;

fn frame_base() -> u32 {
    FRAME.0.get() as u32
}

#[ch32_hal::interrupt]
fn DVP() {
    let dvp = pac::DVP;
    let flags = dvp.ifr().read();
    // flags are cleared by writing 0 to them (EVT example: `IFR &= ~flag`)
    dvp.ifr().write_value(Ifr(!flags.0 & IFR_ALL));

    if MODE.load(Ordering::Relaxed) == Mode::Harvest as u8 {
        harvest_interrupt(flags);
        return;
    }
    if flags.if_str_frm() {
        FRAME_STARTS.fetch_add(1, Ordering::Relaxed);
    }
    if flags.if_row_done() {
        let n = ROWS.fetch_add(1, Ordering::Relaxed);
        let chunk = CHUNK_BYTES.load(Ordering::Relaxed);
        let usable = USABLE_CHUNKS.load(Ordering::Relaxed);
        // chunk n is complete, n + 1 is being filled: place chunk n + 2
        let addr = frame_base() + (n + 2).min(usable) * chunk;
        if n % 2 == 0 {
            dvp.dma_buf0().write(|w| w.set_dma_buf0(addr));
        } else {
            dvp.dma_buf1().write(|w| w.set_dma_buf1(addr));
        }
    }
    if flags.if_fifo_ov() {
        FIFO_OVERFLOWS.fetch_add(1, Ordering::Relaxed);
    }
    if flags.if_stp_frm() {
        FRAME_STOPS.fetch_add(1, Ordering::Relaxed);
    }
    if flags.if_frm_done() && FRAME_STARTS.load(Ordering::Relaxed) > 0 {
        dvp.cr0().modify(|w| w.set_enable(false));
        ROW_CNT_AT_END.store(dvp.row_cnt().read().row_cnt() as u32, Ordering::Relaxed);
        DONE.store(true, Ordering::Release);
    }
}

/// What to capture. `cr0` / `cr1` are the register values with the bits the
/// driver owns (enable, DMA enable, clears) masked off.
#[derive(Clone, Copy)]
pub struct CaptureConfig {
    /// VSYNC / HSYNC / PCLK polarity, data width, JPEG mode
    pub cr0: Cr0,
    /// snapshot mode, crop enable, frame rate divider
    pub cr1: Cr1,
    /// samples per chunk (per row in raw mode)
    pub cols: u16,
    /// rows per frame (raw mode)
    pub rows: u16,
    pub timeout: Duration,
}

#[derive(Clone, Copy, Debug)]
pub enum CaptureError {
    /// the port is harvesting entropy
    Harvesting,
    /// `cols` is zero, or fewer than three chunks fit in the buffer
    BadChunkSize,
}

#[derive(Clone, Copy, Debug)]
pub struct CaptureStats {
    pub done: bool,
    pub chunk_bytes: u32,
    pub usable_chunks: u32,
    pub rows: u32,
    pub frame_starts: u32,
    pub frame_stops: u32,
    pub fifo_overflows: u32,
    pub row_cnt: u32,
    pub ifr: u8,
    pub status: u8,
    pub elapsed_ms: u32,
}

/// The DVP block and its pins.
pub struct Dvp<'d> {
    _pins: [Input<'d>; 13],
}

impl<'d> Dvp<'d> {
    /// Pin functions: CH32V307 datasheet table 3-1. D5 is on PB3 because its
    /// default pin PB6 is USBHS D-; the chip moves it when USBHS is enabled.
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        _dvp: Peri<'d, p::DVP>,
        hsync: Peri<'d, p::PA4>,
        vsync: Peri<'d, p::PA5>,
        pclk: Peri<'d, p::PA6>,
        d0: Peri<'d, p::PA9>,
        d1: Peri<'d, p::PA10>,
        d2: Peri<'d, p::PC8>,
        d3: Peri<'d, p::PC9>,
        d4: Peri<'d, p::PC11>,
        d5: Peri<'d, p::PB3>,
        d6: Peri<'d, p::PB8>,
        d7: Peri<'d, p::PB9>,
        d8: Peri<'d, p::PC10>,
        d9: Peri<'d, p::PC12>,
    ) -> Self {
        let pins = [
            Input::new(hsync, Pull::None),
            Input::new(vsync, Pull::None),
            Input::new(pclk, Pull::None),
            Input::new(d0, Pull::None),
            Input::new(d1, Pull::None),
            Input::new(d2, Pull::None),
            Input::new(d3, Pull::None),
            Input::new(d4, Pull::None),
            Input::new(d5, Pull::None),
            Input::new(d6, Pull::None),
            Input::new(d7, Pull::None),
            Input::new(d8, Pull::None),
            Input::new(d9, Pull::None),
        ];
        pac::RCC.ahbpcenr().modify(|w| w.set_dvp_en(true));
        pac::DVP.cr0().write_value(Cr0(0));
        pac::DVP.ier().write_value(Ier(0));
        unsafe { qingke::pfic::enable_interrupt(pac::Interrupt::DVP as u8) };
        Self { _pins: pins }
    }

    /// Capture one frame (from frame start to frame end) into the buffer.
    pub async fn capture(&mut self, cfg: CaptureConfig) -> Result<CaptureStats, CaptureError> {
        if self.harvesting() {
            return Err(CaptureError::Harvesting);
        }
        let dvp = pac::DVP;
        let mut cr0 = Cr0(cfg.cr0.0 & 0x7e);
        cr0.set_enable(false);
        let bytes_per_sample: u32 = match cr0.msk_dat_mod() {
            DataMode::_8BIT => 1,
            _ => 2,
        };
        let chunk = cfg.cols as u32 * bytes_per_sample;
        if chunk == 0 || FRAME_BYTES as u32 / chunk < 3 {
            return Err(CaptureError::BadChunkSize);
        }
        let usable = FRAME_BYTES as u32 / chunk - 1;

        dvp.cr0().write_value(Cr0(0));
        dvp.ier().write_value(Ier(0));
        let mut clr = Cr1(0);
        clr.set_all_clr(true);
        clr.set_rcv_clr(true);
        dvp.cr1().write_value(clr);
        dvp.cr1().write_value(Cr1(cfg.cr1.0 & 0xf0));
        dvp.cr0().write_value(cr0);
        dvp.col_num().write(|w| w.set_col_num(cfg.cols));
        dvp.row_num().write(|w| w.set_row_num(cfg.rows));

        // a pattern the sensor does not produce, to show what was written
        self.frame_mut().fill(0xa5);

        CHUNK_BYTES.store(chunk, Ordering::Relaxed);
        USABLE_CHUNKS.store(usable, Ordering::Relaxed);
        for counter in [&ROWS, &FRAME_STARTS, &FRAME_STOPS, &FIFO_OVERFLOWS, &ROW_CNT_AT_END] {
            counter.store(0, Ordering::Relaxed);
        }
        DONE.store(false, Ordering::Relaxed);
        dvp.dma_buf0().write(|w| w.set_dma_buf0(frame_base()));
        dvp.dma_buf1().write(|w| w.set_dma_buf1(frame_base() + chunk));
        dvp.ifr().write_value(Ifr(0));
        dvp.ier().write_value(Ier(IFR_ALL));

        MODE.store(Mode::Capture as u8, Ordering::Release);
        let start = Instant::now();
        dvp.cr1().modify(|w| w.set_dma_en(true));
        dvp.cr0().modify(|w| w.set_enable(true));

        while !DONE.load(Ordering::Acquire) && start.elapsed() < cfg.timeout {
            Timer::after_micros(500).await;
        }

        let ifr = dvp.ifr().read().0;
        let status = dvp.status().read().0;
        dvp.cr0().modify(|w| w.set_enable(false));
        dvp.ier().write_value(Ier(0));
        dvp.cr1().modify(|w| w.set_dma_en(false));
        MODE.store(Mode::Idle as u8, Ordering::Release);

        Ok(CaptureStats {
            done: DONE.load(Ordering::Acquire),
            chunk_bytes: chunk,
            usable_chunks: usable,
            rows: ROWS.load(Ordering::Relaxed),
            frame_starts: FRAME_STARTS.load(Ordering::Relaxed),
            frame_stops: FRAME_STOPS.load(Ordering::Relaxed),
            fifo_overflows: FIFO_OVERFLOWS.load(Ordering::Relaxed),
            row_cnt: ROW_CNT_AT_END.load(Ordering::Relaxed),
            ifr,
            status,
            elapsed_ms: start.elapsed().as_millis() as u32,
        })
    }

    pub fn harvesting(&self) -> bool {
        MODE.load(Ordering::Acquire) == Mode::Harvest as u8
    }

    /// Start continuous harvesting: full raw rows (DSP bypassed, 10 bit) into
    /// two alternating row buffers, each processed in the row interrupt.
    pub fn start_harvest(&mut self) {
        self.stop_harvest();
        let dvp = pac::DVP;
        let mut clr = Cr1(0);
        clr.set_all_clr(true);
        clr.set_rcv_clr(true);
        dvp.cr1().write_value(clr);
        dvp.cr1().write_value(Cr1(0));
        // 10-bit data; VSYNC polarity 0 is what the bypassed sensor needs
        let mut cr0 = Cr0(0);
        cr0.set_msk_dat_mod(DataMode::_10BIT);
        dvp.cr0().write_value(cr0);
        dvp.col_num().write(|w| w.set_col_num(RAW_COLS));
        dvp.row_num().write(|w| w.set_row_num(RAW_ROWS));
        dvp.dma_buf0().write(|w| w.set_dma_buf0(frame_base()));
        dvp.dma_buf1().write(|w| w.set_dma_buf1(frame_base() + ROW_BYTES));
        // Safety: the port is disabled and its interrupts are off
        unsafe {
            *HARVEST.0.get() = HarvestState {
                extractor: Extractor::new(),
                row: 0,
                frame_sum: 0,
                synced: false,
            };
        }
        COUNTERS.reset();
        dvp.ifr().write_value(Ifr(0));
        MODE.store(Mode::Harvest as u8, Ordering::Release);
        dvp.ier().write_value(Ier(IFR_ALL));
        dvp.cr1().modify(|w| w.set_dma_en(true));
        dvp.cr0().modify(|w| w.set_enable(true));
    }

    pub fn stop_harvest(&mut self) {
        if !self.harvesting() {
            return;
        }
        let dvp = pac::DVP;
        dvp.ier().write_value(Ier(0));
        dvp.cr0().modify(|w| w.set_enable(false));
        dvp.cr1().modify(|w| w.set_dma_en(false));
        MODE.store(Mode::Idle as u8, Ordering::Release);
    }

    /// The frame buffer, or `None` while the harvester is using it. `capture`
    /// borrows `self` mutably, so its DMA cannot run while this borrow lives.
    pub fn frame(&self) -> Option<&[u8]> {
        if self.harvesting() {
            return None;
        }
        Some(unsafe { &*FRAME.0.get() })
    }

    fn frame_mut(&mut self) -> &mut [u8] {
        debug_assert!(MODE.load(Ordering::Acquire) == Mode::Idle as u8);
        unsafe { &mut *FRAME.0.get() }
    }
}
