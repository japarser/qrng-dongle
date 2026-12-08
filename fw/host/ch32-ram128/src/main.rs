//! Set a CH32V307's flash/RAM split to 192 KB code + 128 KB RAM.
//!
//! The split is the SRAM_CODE_MODE field (bits 7:6) of the USER option byte.
//! wchisp 0.3.0 can read the option bytes but its `config set` is not
//! implemented, so this sends the ROM loader's write-config command itself.
//! The board must be in the ROM loader (BOOT held while plugging in).
//!
//! Usage: ch32-ram128 [--write]   (without --write it only shows the change)

use anyhow::{bail, ensure, Result};
use wchisp::constants::CFG_MASK_RDPR_USER_DATA_WPR;
use wchisp::transport::UsbTransport;
use wchisp::{Command, Transport};

/// Device type / chip ID the ROM loader reports for a CH32V307VCT6.
const CH32V30X: u8 = 0x17;
const CH32V307VCT6: u8 = 0x70;

/// USER byte, bits 7:6. 0b00: 192 KB code + 128 KB RAM (wchisp device table).
const SRAM_CODE_MODE_MASK: u8 = 0b1100_0000;
const SRAM_CODE_MODE_RAM_128K: u8 = 0b0000_0000;

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

fn read_config(transport: &mut UsbTransport) -> Result<Vec<u8>> {
    let resp = transport.transfer(Command::read_config(CFG_MASK_RDPR_USER_DATA_WPR))?;
    ensure!(resp.is_ok(), "read_config failed");
    let config = resp.payload()[2..].to_vec();
    // RDPR nRDPR USER nUSER, DATA0 nDATA0 DATA1 nDATA1, WRP0..3
    ensure!(config.len() == 12, "unexpected config length {}", config.len());
    Ok(config)
}

fn main() -> Result<()> {
    let write = match std::env::args().nth(1).as_deref() {
        None => false,
        Some("--write") => true,
        Some(other) => bail!("unknown argument {other}"),
    };

    let mut transport = UsbTransport::open_any()?;
    let resp = transport.transfer(Command::identify(0, 0))?;
    ensure!(resp.is_ok(), "identify failed");
    let (chip_id, device_type) = (resp.payload()[0], resp.payload()[1]);
    ensure!(
        (chip_id, device_type) == (CH32V307VCT6, CH32V30X),
        "not a CH32V307VCT6: chip ID {chip_id:#04x}, device type {device_type:#04x}"
    );

    let current = read_config(&mut transport)?;
    ensure!(current[0] == 0xa5, "code flash is read-protected (RDPR {:#04x}); not touching it", current[0]);
    ensure!(current[2] == !current[3], "USER {:#04x} and its complement {:#04x} disagree", current[2], current[3]);

    let mut wanted = current.clone();
    wanted[2] = (current[2] & !SRAM_CODE_MODE_MASK) | SRAM_CODE_MODE_RAM_128K;
    wanted[3] = !wanted[2];
    println!("current config: {}", hex(&current));
    println!("wanted config:  {}", hex(&wanted));
    if wanted == current {
        println!("already 192 KB code + 128 KB RAM");
        return Ok(());
    }
    if !write {
        println!("not written (pass --write)");
        return Ok(());
    }

    let resp = transport.transfer(Command::write_config(CFG_MASK_RDPR_USER_DATA_WPR, wanted.clone()))?;
    ensure!(resp.is_ok(), "write_config failed");
    let after = read_config(&mut transport)?;
    println!("read back:      {}", hex(&after));
    ensure!(after == wanted, "the config did not take the new value");
    println!("done; the new split applies from the next reset");
    Ok(())
}
