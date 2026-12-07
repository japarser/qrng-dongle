//! QRNG dongle bring-up firmware: a USB console (a vendor interface, see below) that drives the
//! camera (power lines, SCCB, DVP capture) under host control.
//!
//! Protocol: one text command per line, numbers in hex. The reply is zero or
//! more text lines followed by `ok` or `err <reason>`. `d` (dump) and `e`
//! (entropy) answer `data <n>` followed by n raw bytes and then `ok`.
//!
//! From power-up the firmware harvests entropy from the camera into a pool
//! (see `entropy.rs`); `e` drains it.
//!
//! A second, vendor-class interface has one bulk IN endpoint that hands out
//! pool bytes with no protocol at all, in packets of at most 64 bytes. That
//! is what the Linux `chaoskey` driver expects (drivers/usb/misc/chaoskey.c:
//! it reads 64 bytes at a time from the first bulk IN endpoint of the
//! interface it is bound to), which makes the dongle a kernel hwrng source.

#![no_std]
#![no_main]

mod console;
mod dvp;
mod entropy;
mod illum;
mod ov2640_init;
mod sensor;

use core::cell::{Cell, RefCell};
use core::fmt::Write as _;
use core::sync::atomic::{AtomicU32, Ordering};

use ch32_hal as hal;
use console::{Command, LedCommand, Reply, Width};
use dvp::{CaptureConfig, Dvp};
use embassy_executor::Spawner;
use embassy_futures::join::join5;
use embassy_time::{Duration, Timer};
use embassy_usb::descriptor::EndpointInterval;
use embassy_usb::driver::{Endpoint as _, EndpointError, EndpointIn, EndpointOut as _};
use embassy_usb::{Builder, UsbDeviceSpeed};
use hal::gpio::{Level, Output, Speed};
use hal::i2c::I2c;
use hal::pac::dvp::regs::{Cr0, Cr1};
use hal::rcc::{Mco, McoSource};
use hal::time::Hertz;
use hal::usb::EndpointDataBuffer512;
use hal::usbhs::{Driver, InterruptHandler, WakeupInterruptHandler};
use hal::{bind_interrupts, peripherals};
use panic_halt as _;

bind_interrupts!(struct Irq {
    USBHS => InterruptHandler<peripherals::USBHS>;
    USBHS_WKUP => WakeupInterruptHandler<peripherals::USBHS>;
});

const VERSION: &str = concat!("qrng-fw ", env!("CARGO_PKG_VERSION"), " harvester");

use sensor::SCCB_ADDR;

/// The USB ID of the Altus Metrum ChaosKey (OpenMoko vendor ID), a product
/// no longer made. Used so that Linux binds its `chaoskey` driver, which
/// matches on this ID and nothing else, without any set-up on the host. The
/// manufacturer and product strings say what the device really is.
const USB_VENDOR_ID: u16 = 0x1d50;
const USB_PRODUCT_ID: u16 = 0x60c6;
const USB_CLASS_VENDOR: u8 = 0xff;

/// Times the host has suspended the bus, and resumed it. The chaoskey
/// driver turns on autosuspend, so on Linux this happens whenever the kernel
/// has not read for a couple of seconds.
static USB_SUSPENDS: AtomicU32 = AtomicU32::new(0);
static USB_RESUMES: AtomicU32 = AtomicU32::new(0);

struct BusEvents;

impl embassy_usb::Handler for BusEvents {
    fn suspended(&mut self, suspended: bool) {
        let counter = if suspended { &USB_SUSPENDS } else { &USB_RESUMES };
        counter.fetch_add(1, Ordering::Relaxed);
    }
}
/// Interface subclass of the console (the entropy stream has 0); the host
/// tools find the console by it.
const CONSOLE_SUBCLASS: u8 = 1;
/// Largest packet in either direction on the console.
const CONSOLE_PACKET_BYTES: u16 = 512;
/// Packet size on the entropy stream endpoint: the chaoskey driver's read
/// size (`CHAOSKEY_BUF_LEN`). A longer packet would overflow its buffer.
const STREAM_PACKET_BYTES: usize = 64;

/// Camera control lines, in terms of what they do rather than pin levels.
pub struct CamLines<'d> {
    /// CAM_PWR_EN: high enables the 2.8 V and 1.3 V regulators
    power: Output<'d>,
    /// PWDN, active high
    pwdn: Output<'d>,
    /// RESETB, active low
    reset_n: Output<'d>,
}

impl CamLines<'_> {
    fn set(&mut self, power: bool, pwdn: bool, reset: bool) {
        self.power.set_level(power.into());
        self.pwdn.set_level(pwdn.into());
        self.reset_n.set_level((!reset).into());
    }
}

/// What the main loop has to do after the reply went out.
enum After {
    Nothing,
    Dump { offset: usize, len: usize },
    /// up to `max_bytes` from the entropy pool
    Entropy { max_bytes: u16 },
    Reset,
    Bootloader,
}

#[embassy_executor::main(entry = "qingke_rt::entry")]
async fn main(_spawner: Spawner) {
    let p = hal::init(hal::Config {
        rcc: hal::rcc::Config::SYSCLK_FREQ_144MHZ_HSE,
        ..Default::default()
    });

    let mut status_led = Output::new(p.PA15, Level::High, Speed::Low);
    let illumination = RefCell::new(illum::Illumination::new(illum::Led::new(p.TIM3, p.PB0, p.PB1)));

    // XCLK: the 8 MHz crystal straight out of MCO
    let _xclk = Mco::new(p.PA8, McoSource::HSE);

    let mut cam = CamLines {
        power: Output::new(p.PC5, Level::High, Speed::Low),
        pwdn: Output::new(p.PC7, Level::Low, Speed::Low),
        reset_n: Output::new(p.PC6, Level::Low, Speed::Low),
    };
    Timer::after_millis(20).await;
    cam.set(true, false, false);

    let mut i2c_config = hal::i2c::Config::default();
    i2c_config.timeout = Duration::from_millis(50);
    // shared by the console and the illumination servo; neither may hold it
    // while the other could run, except as noted at `Command::Harvest`
    let sccb = RefCell::new(I2c::new_blocking(p.I2C2, p.PB10, p.PB11, Hertz::khz(100), i2c_config));

    let mut dvp = Dvp::new(
        p.DVP, p.PA4, p.PA5, p.PA6, p.PA9, p.PA10, p.PC8, p.PC9, p.PC11, p.PB3, p.PB8, p.PB9, p.PC10, p.PC12,
    );

    // harvest from power-up; without a camera the console still works
    let exposure = illumination.borrow().exposure_rows();
    #[allow(clippy::await_holding_refcell_ref)] // nothing else runs yet
    if sensor::start_raw(&mut cam, &mut *sccb.borrow_mut(), exposure).await.is_ok() {
        dvp.start_harvest();
    }

    // EP0, the entropy stream, the console's two
    let mut ep_buffers: [EndpointDataBuffer512; 4] = core::array::from_fn(|_| EndpointDataBuffer512::default());
    let driver = Driver::new(p.USBHS, Irq, p.PB7, p.PB6, &mut ep_buffers);

    let mut usb_config = embassy_usb::Config::new(USB_VENDOR_ID, USB_PRODUCT_ID);
    usb_config.manufacturer = Some("qrng-dongle");
    usb_config.product = Some("QRNG dongle");
    usb_config.serial_number = Some("0001");
    usb_config.max_speed = UsbDeviceSpeed::High;

    let mut config_descriptor = [0; 256];
    let mut bos_descriptor = [0; 256];
    let mut msos_descriptor = [0; 256];
    let mut control_buf = [0; 64];
    let mut bus_events = BusEvents;
    let mut builder = Builder::new(
        driver,
        usb_config,
        &mut config_descriptor,
        &mut bos_descriptor,
        &mut msos_descriptor,
        &mut control_buf,
    );
    // The interface the chaoskey driver is meant for. High speed requires a
    // 512-byte bulk endpoint; the driver asks for 64 bytes per read, so the
    // packets written to it are never longer than that.
    let mut stream_ep = {
        let mut function = builder.function(USB_CLASS_VENDOR, 0, 0);
        let mut interface = function.interface();
        let mut alt = interface.alt_setting(USB_CLASS_VENDOR, 0, 0, None);
        alt.endpoint_bulk_in(None, Default::default())
    };
    // The console: commands on a bulk OUT endpoint, replies on an interrupt
    // IN endpoint. Not a serial port, and not bulk IN, because chaoskey
    // matches on the USB ID alone and so is offered every interface of the
    // device; it turns down any interface without a bulk IN endpoint.
    let (mut console_out, mut console_in) = {
        let mut function = builder.function(USB_CLASS_VENDOR, CONSOLE_SUBCLASS, 0);
        let mut interface = function.interface();
        let mut alt = interface.alt_setting(USB_CLASS_VENDOR, CONSOLE_SUBCLASS, 0, None);
        let out = alt.endpoint_bulk_out(None, Default::default());
        let in_ = alt.endpoint_interrupt_in_interval(None, CONSOLE_PACKET_BYTES, EndpointInterval::Microframes(1));
        (out, in_)
    };
    builder.handler(&mut bus_events);
    let mut usb = builder.build();

    // Set while the console is sending an entropy reply: it has promised a
    // byte count, so the stream must not take bytes from under it.
    let console_draining = Cell::new(false);

    let console = async {
        let mut line = [0u8; 512];
        let mut line_len = 0;
        let mut packet = [0u8; 512];
        loop {
            let n = match console_out.read(&mut packet).await {
                Ok(n) => n,
                Err(_) => {
                    line_len = 0;
                    console_out.wait_enabled().await;
                    continue;
                }
            };
            for &byte in &packet[..n] {
                if byte != b'\n' && byte != b'\r' {
                    if line_len < line.len() {
                        line[line_len] = byte;
                        line_len += 1;
                    }
                    continue;
                }
                let text = core::str::from_utf8(&line[..line_len]).unwrap_or("");
                line_len = 0;
                if text.trim().is_empty() {
                    continue;
                }

                let mut reply = Reply::<1024>::new();
                let after = match console::parse(text) {
                    Ok(command) => match execute(command, &mut reply, &mut cam, &sccb, &mut dvp, &illumination).await {
                        Ok(after) => {
                            if !matches!(after, After::Dump { .. } | After::Entropy { .. }) {
                                let _ = reply.write_str("ok\n");
                            }
                            after
                        }
                        Err(reason) => {
                            let _ = writeln!(reply, "err {reason}");
                            After::Nothing
                        }
                    },
                    Err(e) => {
                        let _ = writeln!(reply, "err {e}");
                        After::Nothing
                    }
                };
                // a dropped connection shows up on the next read
                let _ = send_all(&mut console_in, reply.as_bytes()).await;
                match after {
                    After::Nothing => {}
                    After::Dump { offset, len } => {
                        // `execute` checked that the frame is available
                        if let Some(frame) = dvp.frame() {
                            let _ = send_all(&mut console_in, &frame[offset..offset + len]).await;
                        }
                        let _ = send_all(&mut console_in, b"ok\n").await;
                    }
                    After::Entropy { max_bytes } => {
                        // Whatever is there now, without waiting. Nothing
                        // else takes bytes out while the flag is set.
                        console_draining.set(true);
                        let available = critical_section::with(|cs| entropy::POOL.borrow(cs).borrow().len());
                        let len = available.min(max_bytes as usize);
                        let mut header = Reply::<24>::new();
                        let _ = writeln!(header, "data {len:x}");
                        let _ = send_all(&mut console_in, header.as_bytes()).await;
                        let _ = send_entropy(&mut console_in, len).await;
                        console_draining.set(false);
                        let _ = send_all(&mut console_in, b"ok\n").await;
                    }
                    After::Reset => {
                        Timer::after_millis(50).await;
                        system_reset();
                    }
                    After::Bootloader => {
                        Timer::after_millis(50).await;
                        jump_to_bootloader();
                    }
                }
            }
        }
    };

    let heartbeat = async {
        loop {
            status_led.toggle();
            Timer::after_millis(500).await;
        }
    };

    // one servo step per completed frame
    let servo = async {
        let mut seen = 0;
        loop {
            Timer::after_millis(20).await;
            let frames = dvp::COUNTERS.frames.load(Ordering::Acquire);
            if frames != seen {
                seen = frames;
                let mean = dvp::COUNTERS.frame_mean.load(Ordering::Relaxed);
                // the console holds the bus while it restarts the sensor;
                // that frame's step is skipped
                let Ok(mut sccb) = sccb.try_borrow_mut() else { continue };
                if let Some(rows) = illumination.borrow_mut().on_frame(mean) {
                    let _ = sensor::set_exposure(&mut *sccb, rows);
                }
            }
        }
    };

    // Entropy for the chaoskey driver: pool bytes, one packet per read. With
    // an empty pool, or no reader, the endpoint simply answers NAK.
    let stream = async {
        let mut packet = [0u8; STREAM_PACKET_BYTES];
        loop {
            stream_ep.wait_enabled().await;
            loop {
                let n = if console_draining.get() {
                    0
                } else {
                    critical_section::with(|cs| entropy::POOL.borrow(cs).borrow_mut().pop(&mut packet))
                };
                if n == 0 {
                    Timer::after_millis(1).await;
                    continue;
                }
                let sent = stream_ep.write(&packet[..n]).await;
                packet.fill(0);
                if sent.is_err() {
                    break;
                }
            }
        }
    };

    join5(usb.run(), console, heartbeat, servo, stream).await;
}

async fn execute<const N: usize>(
    command: Command<'_>,
    reply: &mut Reply<N>,
    cam: &mut CamLines<'_>,
    sccb: &RefCell<impl embedded_hal::i2c::I2c>,
    dvp: &mut Dvp<'_>,
    illumination: &RefCell<illum::Illumination<'_>>,
) -> Result<After, &'static str> {
    match command {
        Command::Version => {
            let _ = writeln!(reply, "{VERSION}, frame buffer {} bytes", dvp::FRAME_BYTES);
        }
        Command::Peek { width, addr, count } => {
            if count > 64 {
                return Err("count above 0x40");
            }
            for i in 0..count {
                // Safety: none; the host is trusted to name readable addresses
                let _ = match width {
                    Width::W8 => write!(reply, "{:02x} ", unsafe { ((addr + i) as *const u8).read_volatile() }),
                    Width::W16 => write!(reply, "{:04x} ", unsafe {
                        ((addr + 2 * i) as *const u16).read_volatile()
                    }),
                    Width::W32 => write!(reply, "{:08x} ", unsafe {
                        ((addr + 4 * i) as *const u32).read_volatile()
                    }),
                };
            }
            let _ = reply.write_str("\n");
        }
        Command::Poke { width, addr, value } => {
            // Safety: none; the host is trusted to name writable addresses
            unsafe {
                match width {
                    Width::W8 => (addr as *mut u8).write_volatile(value as u8),
                    Width::W16 => (addr as *mut u16).write_volatile(value as u16),
                    Width::W32 => (addr as *mut u32).write_volatile(value),
                }
            }
        }
        Command::SccbRead { reg } => {
            // SCCB has no repeated start: write the register number, stop, read
            let mut value = [0u8];
            let mut sccb = sccb.borrow_mut();
            sccb.write(SCCB_ADDR, &[reg]).map_err(|_| "sccb write failed")?;
            sccb.read(SCCB_ADDR, &mut value).map_err(|_| "sccb read failed")?;
            let _ = writeln!(reply, "{:02x}", value[0]);
        }
        Command::SccbWrite { pairs } => {
            let mut words = pairs.split_ascii_whitespace();
            let mut written = 0u32;
            let mut sccb = sccb.borrow_mut();
            while let Some(reg) = words.next() {
                let value = words.next().ok_or("odd number of words")?;
                let reg = byte(reg)?;
                let value = byte(value)?;
                if sccb.write(SCCB_ADDR, &[reg, value]).is_err() {
                    let _ = writeln!(reply, "failed at pair {written:x}");
                    return Err("sccb write failed");
                }
                written += 1;
            }
        }
        Command::Cam { power, pwdn, reset } => cam.set(power, pwdn, reset),
        Command::Capture {
            cr0,
            cr1,
            cols,
            rows,
            timeout_ms,
        } => {
            let config = CaptureConfig {
                cr0: Cr0(cr0),
                cr1: Cr1(cr1),
                cols,
                rows,
                timeout: Duration::from_millis(timeout_ms.min(10_000) as u64),
            };
            let s = dvp.capture(config).await.map_err(|e| match e {
                dvp::CaptureError::BadChunkSize => "bad chunk size",
                dvp::CaptureError::Harvesting => "harvesting; stop it with h 0",
            })?;
            let _ = writeln!(
                reply,
                "done={} chunk={:x} usable={:x} rows={:x} starts={:x} stops={:x} fifo_ov={:x} row_cnt={:x} ifr={:x} status={:x} ms={:x}",
                s.done as u8,
                s.chunk_bytes,
                s.usable_chunks,
                s.rows,
                s.frame_starts,
                s.frame_stops,
                s.fifo_overflows,
                s.row_cnt,
                s.ifr,
                s.status,
                s.elapsed_ms
            );
        }
        Command::Dump { offset, len } => {
            let (offset, len) = (offset as usize, len as usize);
            if offset.checked_add(len).is_none_or(|end| end > dvp::FRAME_BYTES) {
                return Err("range outside the frame buffer");
            }
            if dvp.frame().is_none() {
                return Err("harvesting; stop it with h 0");
            }
            let _ = writeln!(reply, "data {len:x}");
            return Ok(After::Dump { offset, len });
        }
        Command::Harvest { on: true } => {
            dvp.stop_harvest();
            let exposure = illumination.borrow().exposure_rows();
            // Held across the waits in `start_raw`; the servo skips its
            // step when it cannot get the bus.
            #[allow(clippy::await_holding_refcell_ref)]
            let started = sensor::start_raw(cam, &mut *sccb.borrow_mut(), exposure).await;
            if let Err(e) = started {
                let _ = writeln!(reply, "{e}");
                return Err("sensor set-up failed");
            }
            dvp.start_harvest();
        }
        Command::Harvest { on: false } => dvp.stop_harvest(),
        Command::HarvestStats => {
            let c = &dvp::COUNTERS;
            let pool = critical_section::with(|cs| entropy::POOL.borrow(cs).borrow().len());
            let get = |counter: &core::sync::atomic::AtomicU32| counter.load(Ordering::Relaxed);
            let _ = writeln!(
                reply,
                "on={} pool={:x} frames={:x} bad_frames={:x} mean={:x} rows={:x} kept_rows={:x} accepted={:x} bits={:x} ones={:x} bytes={:x} xored={:x} fifo_ov={:x} tog_even={:x} tog_odd={:x} late_rows={:x} isr_us={:x} isr_max_us={:x}",
                dvp.harvesting() as u8,
                pool,
                get(&c.frames),
                get(&c.bad_frames),
                get(&c.frame_mean),
                get(&c.rows),
                get(&c.kept_rows),
                get(&c.accepted_pixels),
                get(&c.bits),
                get(&c.ones),
                get(&c.bytes),
                get(&c.xored_bytes),
                get(&c.fifo_overflows),
                get(&c.tog_even),
                get(&c.tog_odd),
                get(&c.late_rows),
                get(&c.row_micros),
                get(&c.row_micros_max)
            );
            let illumination = illumination.borrow();
            let led = illumination.led();
            let _ = writeln!(
                reply,
                "led_auto={} led_high={} led_duty={:x} led_max={:x} exposure={:x} servo={}",
                illumination.is_auto() as u8,
                (led.range() == illum::Range::High) as u8,
                led.duty(),
                led.max_duty(),
                illumination.exposure_rows(),
                illumination.status().name()
            );
            let _ = writeln!(
                reply,
                "usb_suspends={:x} usb_resumes={:x}",
                USB_SUSPENDS.load(Ordering::Relaxed),
                USB_RESUMES.load(Ordering::Relaxed)
            );
        }
        Command::Led(LedCommand::Auto) => illumination.borrow_mut().set_auto(),
        Command::Led(LedCommand::Manual { high_range, duty }) => {
            let range = if high_range { illum::Range::High } else { illum::Range::Fine };
            illumination.borrow_mut().set_manual(range, duty);
        }
        Command::RequestEntropy { max_bytes } => {
            return Ok(After::Entropy { max_bytes });
        }
        Command::Reset => return Ok(After::Reset),
        Command::Bootloader => return Ok(After::Bootloader),
    }
    Ok(After::Nothing)
}

fn byte(word: &str) -> Result<u8, &'static str> {
    console::hex(word)
        .ok()
        .and_then(|v| u8::try_from(v).ok())
        .ok_or("bad hex byte")
}

/// Send `data` in packets. The host reads packet by packet, so nothing
/// marks the end.
async fn send_all(endpoint: &mut impl EndpointIn, data: &[u8]) -> Result<(), EndpointError> {
    for chunk in data.chunks(CONSOLE_PACKET_BYTES as usize) {
        endpoint.write(chunk).await?;
    }
    Ok(())
}

/// Send `len` bytes out of the entropy pool.
async fn send_entropy(endpoint: &mut impl EndpointIn, len: usize) -> Result<(), EndpointError> {
    let mut packet = [0u8; CONSOLE_PACKET_BYTES as usize];
    let mut left = len;
    let mut result = Ok(());
    while left > 0 && result.is_ok() {
        let want = left.min(packet.len());
        let got = critical_section::with(|cs| entropy::POOL.borrow(cs).borrow_mut().pop(&mut packet[..want]));
        debug_assert_eq!(got, want);
        if got == 0 {
            break;
        }
        result = endpoint.write(&packet[..got]).await;
        left -= got;
    }
    // do not leave handed-out bytes lying in RAM
    packet.fill(0);
    result
}

/// PFIC_CFGR: KEY3 with SYSRESET. BOOT0 is read on the way up, so holding
/// the BOOT button across this enters the ROM loader.
fn system_reset() -> ! {
    unsafe { (0xE000_E048 as *mut u32).write_volatile(0xBEEF_0080) };
    loop {}
}

/// Experimental: enter the ROM loader without the button by jumping to it.
fn jump_to_bootloader() -> ! {
    unsafe {
        core::arch::asm!("csrci mstatus, 8");
        // drop off the bus so the host sees the loader as a new device
        hal::pac::RCC.ahbrstr().modify(|w| w.set_usbhsrst(true));
        for _ in 0..3_000_000 {
            core::arch::asm!("nop");
        }
        hal::pac::RCC.ahbrstr().modify(|w| w.set_usbhsrst(false));
        // every interrupt off and not pending, SysTick stopped
        for i in 0..4 {
            ((0xE000_E180u32 + 4 * i) as *mut u32).write_volatile(0xFFFF_FFFF);
            ((0xE000_E280u32 + 4 * i) as *mut u32).write_volatile(0xFFFF_FFFF);
        }
        (0xE000_F000 as *mut u32).write_volatile(0);
        // back to the reset clock: HSI as SYSCLK
        hal::pac::RCC.cfgr0().modify(|w| w.0 &= !0b11);
        while hal::pac::RCC.cfgr0().read().0 & 0b1100 != 0 {}
        core::arch::asm!("jr {0}", in(reg) 0x1FFF_8000u32, options(noreturn));
    }
}
