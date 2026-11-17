"""Single source of truth for the QRNG dongle: parts, nets, LCSC numbers.

Both gen_sch.py (schematic) and gen_pcb.py (board) import this, and
`kicad-cli pcb drc --schematic-parity` cross-checks the two results.
"""

PROJECT = 'qrng-dongle'

# --------------------------------------------------------------------------
# CH32V307VCT6, LQFP-100. Pin numbers/names transcribed from the WCH datasheet
# CH32V307DS0 V3.0 table 3-1 (LQFP100 column) and cross-checked against the
# KiCad 10 library symbol MCU_WCH_RiscV:CH32V30xVxTx.
# --------------------------------------------------------------------------
MCU_PINS = {
    1: 'PE2', 2: 'PE3', 3: 'PE4', 4: 'PE5', 5: 'PE6', 6: 'VBAT', 7: 'PC13',
    8: 'PC14', 9: 'PC15', 10: 'VSS', 11: 'VDD', 12: 'OSC_IN', 13: 'OSC_OUT',
    14: 'NRST', 15: 'PC0', 16: 'PC1', 17: 'PC2', 18: 'PC3', 19: 'VSSA',
    20: 'VREF-', 21: 'VREF+', 22: 'VDDA', 23: 'PA0', 24: 'PA1', 25: 'PA2',
    26: 'PA3', 27: 'VSS', 28: 'VDD', 29: 'PA4', 30: 'PA5', 31: 'PA6',
    32: 'PA7', 33: 'PC4', 34: 'PC5', 35: 'PB0', 36: 'PB1', 37: 'PB2',
    38: 'PE7', 39: 'PE8', 40: 'PE9', 41: 'PE10', 42: 'PE11', 43: 'PE12',
    44: 'PE13', 45: 'PE14', 46: 'PE15', 47: 'PB10', 48: 'PB11', 49: 'VSS',
    50: 'VIO', 51: 'PB12', 52: 'PB13', 53: 'PB14', 54: 'PB15', 55: 'PD8',
    56: 'PD9', 57: 'PD10', 58: 'PD11', 59: 'PD12', 60: 'PD13', 61: 'PD14',
    62: 'PD15', 63: 'PC6', 64: 'PC7', 65: 'PC8', 66: 'PC9', 67: 'PA8',
    68: 'PA9', 69: 'PA10', 70: 'PA11', 71: 'PA12', 72: 'PA13', 73: 'NC',
    74: 'VSS', 75: 'VDD', 76: 'PA14', 77: 'PA15', 78: 'PC10', 79: 'PC11',
    80: 'PC12', 81: 'PD0', 82: 'PD1', 83: 'PD2', 84: 'PD3', 85: 'PD4',
    86: 'PD5', 87: 'PD6', 88: 'PD7', 89: 'PB3', 90: 'PB4', 91: 'PB5',
    92: 'PB6', 93: 'PB7', 94: 'BOOT0', 95: 'PB8', 96: 'PB9', 97: 'PE0',
    98: 'PE1', 99: 'VSS', 100: 'VIO',
}
MCU_POWER = {'VBAT', 'VSS', 'VDD', 'VSSA', 'VREF-', 'VREF+', 'VDDA', 'VIO'}

# MCU pin name -> net (function in the comment)
MCU_NETS = {
    'PA4': 'DVP_HREF',    # DVP_HSYNC
    'PA5': 'DVP_VSYNC',   # DVP_VSYNC
    'PA6': 'DVP_PCLK',    # DVP_PCLK
    'PA9': 'DVP_D0',      # DVP_D0
    'PA10': 'DVP_D1',     # DVP_D1
    'PC8': 'DVP_D2',      # DVP_D2
    'PC9': 'DVP_D3',      # DVP_D3
    'PC11': 'DVP_D4',     # DVP_D4
    'PB3': 'DVP_D5',      # DVP_D5 (auto-remapped from PB6 when USBHS on, note 8)
    'PB8': 'DVP_D6',      # DVP_D6
    'PB9': 'DVP_D7',      # DVP_D7
    'PC10': 'DVP_D8',     # DVP_D8
    'PC12': 'DVP_D9',     # DVP_D9
    'PA8': 'XCLK_MCU',    # MCO / TIM1_CH1 -> sensor master clock
    'PB10': 'SCCB_SCL',   # I2C2_SCL
    'PB11': 'SCCB_SDA',   # I2C2_SDA
    'PC6': 'CAM_RESET',
    'PC7': 'CAM_PWDN',
    'PC5': 'CAM_PWR_EN',  # enables the 2.8 V and 1.2 V sensor LDOs
    'PB0': 'LED_PWM',     # TIM3_CH3 -> 2-pole RC -> LED (fine, uA range)
    'PB1': 'LED_HI',      # GPIO, static extra LED current (coarse range)
    'PA15': 'STAT_LED',
    'PA2': 'DBG_TX',      # USART2_TX
    'PA3': 'DBG_RX',      # USART2_RX
    'PB6': 'USB_DM',      # USBHS_DM
    'PB7': 'USB_DP',      # USBHS_DP
    'PA13': 'SWDIO',
    'PA14': 'SWCLK',
    'PB2': 'BOOT1',
    'BOOT0': 'BOOT0',
    'NRST': 'NRST',
    'OSC_IN': 'OSC_IN',
    'OSC_OUT': 'OSC_OUT',
    'VBAT': '+3V3', 'VDD': '+3V3', 'VIO': '+3V3', 'VDDA': '+3V3', 'VREF+': '+3V3',
    'VSS': 'GND', 'VSSA': 'GND', 'VREF-': 'GND',
}

# --------------------------------------------------------------------------
# OV2640 24-pin FPC module (ESP32-CAM style), module pin -> net.
# Pinout: Arducam OV2640 24-pin table + AI-Thinker ESP32-CAM V1.6 schematic.
# The connector is BOTTOM contact with the module lens-up and the flex going
# straight in, which makes connector pad n = module pin 25-n (verified against
# the maxlab Tokay-Lite KiCad layout and Adafruit's OV2640 FPC package).
# --------------------------------------------------------------------------
CAM_MODULE = {
    1: None,          # NC / STROBE
    2: 'GND',         # AGND
    3: 'SCCB_SDA',    # SIO_D
    4: '+2V8',        # AVDD
    5: 'SCCB_SCL',    # SIO_C
    6: 'CAM_RESET',   # RESETB (active low)
    7: 'DVP_VSYNC',
    8: 'CAM_PWDN',    # active high
    9: 'DVP_HREF',
    10: '+1V2',       # DVDD
    11: '+3V3',       # DOVDD
    12: 'DVP_D9',     # Y9
    13: 'XCLK',
    14: 'DVP_D8',     # Y8
    15: 'GND',        # DGND
    16: 'DVP_D7',     # Y7
    17: 'PCLK_CAM',
    18: 'DVP_D6',     # Y6
    19: 'DVP_D2',     # Y2
    20: 'DVP_D5',     # Y5
    21: 'DVP_D3',     # Y3
    22: 'DVP_D4',     # Y4
    23: 'DVP_D1',     # Y1
    24: 'DVP_D0',     # Y0
}
CAM_CONN = {str(25 - k): v for k, v in CAM_MODULE.items()}
CAM_CONN['MP'] = 'GND'

FP_R = 'Resistor_SMD:R_0402_1005Metric'
FP_C = 'Capacitor_SMD:C_0402_1005Metric'
FP_C6 = 'Capacitor_SMD:C_0603_1608Metric'
FP_LED = 'LED_SMD:LED_0603_1608Metric'
FP_TP = 'TestPoint:TestPoint_Pad_D1.0mm'

# LCSC numbers; (mpn, lcsc)
L = {
    'R10k': ('0402WGF1002TCE', 'C25744'),
    'R5k1': ('0402WGF5101TCE', 'C25905'),
    'R4k7': ('0402WGF4701TCE', 'C25900'),
    'R3k3': ('0402WGF3301TCE', 'C25890'),
    'R1k': ('0402WGF1001TCE', 'C11702'),
    'R33': ('0402WGF330JTCE', 'C25105'),
    'C100n': ('CL05B104KO5NNNC', 'C1525'),
    'C1u': ('CL05A105KA5NQNC', 'C52923'),
    'C4u7': ('CL05A475MP5NRNC', 'C23733'),
    'C10u': ('CL10A106KP8NNNC', 'C19702'),
    'C20p': ('0402CG200J500NT', 'C1554'),
}

PARTS = []


def part(ref, lib_id, value, footprint, nets, mpn='', lcsc='', dnp=False, bom=True):
    PARTS.append(dict(ref=ref, lib_id=lib_id, value=value, footprint=footprint,
                      nets={str(k): v for k, v in nets.items()}, mpn=mpn, lcsc=lcsc,
                      dnp=dnp, bom=bom))


def R(ref, val, key, a, b):
    part(ref, 'Device:R', val, FP_R, {1: a, 2: b}, *L[key])


def C(ref, val, key, a, b='GND'):
    part(ref, 'Device:C', val, FP_C6 if key == 'C10u' else FP_C, {1: a, 2: b}, *L[key])


# ---- MCU ------------------------------------------------------------------
part('U1', 'qrng:CH32V307VCT6', 'CH32V307VCT6', 'Package_QFP:LQFP-100_14x14mm_P0.5mm',
     {n: MCU_NETS.get(name) for n, name in MCU_PINS.items()},
     'CH32V307VCT6', 'C2943979')

# ---- USB-C receptacle (USB 2.0, 16 pin) -------------------------------------
part('J1', 'Connector:USB_C_Receptacle_USB2.0_16P', 'USB-C',
     'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12',
     {'A1': 'GND', 'A12': 'GND', 'B1': 'GND', 'B12': 'GND', 'S1': 'GND',
      'A4': 'VBUS', 'A9': 'VBUS', 'B4': 'VBUS', 'B9': 'VBUS',
      'A5': 'CC1', 'B5': 'CC2',
      'A6': 'USB_DP', 'B6': 'USB_DP', 'A7': 'USB_DM', 'B7': 'USB_DM',
      'A8': None, 'B8': None},
     'TYPE-C-31-M-12', 'C165948')
R('R1', '5.1k', 'R5k1', 'CC1', 'GND')
R('R2', '5.1k', 'R5k1', 'CC2', 'GND')
part('U5', 'Power_Protection:USBLC6-2SC6', 'USBLC6-2SC6', 'Package_TO_SOT_SMD:SOT-23-6',
     {1: 'USB_DP', 6: 'USB_DP', 3: 'USB_DM', 4: 'USB_DM', 5: 'VBUS', 2: 'GND'},
     'USBLC6-2SC6', 'C7519')

# ---- power ------------------------------------------------------------------
part('U2', 'Regulator_Linear:ME6211C33M5', 'ME6211C33M5G-N', 'Package_TO_SOT_SMD:SOT-23-5',
     {1: 'VBUS', 2: 'GND', 3: 'VBUS', 4: None, 5: '+3V3'}, 'ME6211C33M5G-N', 'C82942')
part('U3', 'Regulator_Linear:ME6211C28M5', 'ME6211C28M5G-N', 'Package_TO_SOT_SMD:SOT-23-5',
     {1: '+3V3', 2: 'GND', 3: 'CAM_PWR_EN', 4: None, 5: '+2V8'}, 'ME6211C28M5G-N', 'C53099')
part('U4', 'Regulator_Linear:ME6211C12M5', 'ME6211C12M5G-N', 'Package_TO_SOT_SMD:SOT-23-5',
     {1: '+3V3', 2: 'GND', 3: 'CAM_PWR_EN', 4: None, 5: '+1V2'}, 'ME6211C12M5G-N', 'C236672')
C('C1', '4.7u', 'C4u7', 'VBUS')
C('C2', '10u', 'C10u', '+3V3')
C('C3', '1u', 'C1u', '+3V3')      # U3/U4 input
C('C4', '1u', 'C1u', '+2V8')
C('C5', '100n', 'C100n', '+2V8')  # at the FPC connector
C('C6', '1u', 'C1u', '+1V2')
C('C7', '100n', 'C100n', '+1V2')  # at the FPC connector
C('C8', '100n', 'C100n', '+3V3')  # DOVDD at the FPC connector
R('R3', '10k', 'R10k', 'CAM_PWR_EN', '+3V3')   # sensor rails default ON

# ---- MCU support ------------------------------------------------------------
for i, n in enumerate(range(9, 16)):            # C9..C15: VDD x3, VIO x2, VBAT, VDDA
    C('C%d' % n, '100n', 'C100n', '+3V3')
C('C16', '1u', 'C1u', '+3V3')                   # VDDA / VREF+
C('C17', '100n', 'C100n', 'NRST')
part('Y1', 'Device:Crystal_GND24', '8MHz', 'Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm',
     {1: 'OSC_IN', 3: 'OSC_OUT', 2: 'GND', 4: 'GND'}, 'XL2EL89COI-111YLC-8M', 'C2973805')
C('C18', '20p', 'C20p', 'OSC_IN')
C('C19', '20p', 'C20p', 'OSC_OUT')
part('SW1', 'Switch:SW_Push', 'BOOT', 'Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A',
     {1: '+3V3', 2: 'BOOT0'}, 'TS-1187A-B-A-B', 'C318884')
R('R4', '10k', 'R10k', 'BOOT0', 'GND')
R('R5', '10k', 'R10k', 'BOOT1', 'GND')

# ---- camera -----------------------------------------------------------------
part('J2', 'Connector_Generic_MountingPin:Conn_01x24_MountingPin', 'OV2640 FPC 24P 0.5mm',
     'Connector_FFC-FPC:Jushuo_AFC07-S24FCA-00_1x24-1MP_P0.50_Horizontal',
     CAM_CONN, 'AFC07-S24FCA-00', 'C262567')
R('R6', '33', 'R33', 'XCLK_MCU', 'XCLK')        # source termination at the MCU
R('R7', '33', 'R33', 'PCLK_CAM', 'DVP_PCLK')    # source termination at the sensor
R('R8', '4.7k', 'R4k7', 'SCCB_SCL', '+3V3')
R('R9', '4.7k', 'R4k7', 'SCCB_SDA', '+3V3')
R('R10', '10k', 'R10k', 'CAM_RESET', '+3V3')
R('R11', '10k', 'R10k', 'CAM_PWDN', 'GND')

# ---- illumination LED: PWM -> 2-pole RC (fc ~34 Hz) -> 1k -> LED --------------
R('R12', '4.7k', 'R4k7', 'LED_PWM', 'LED_F1')
C('C20', '1u', 'C1u', 'LED_F1')
R('R13', '4.7k', 'R4k7', 'LED_F1', 'LED_F2')
C('C21', '1u', 'C1u', 'LED_F2')
R('R14', '1k', 'R1k', 'LED_F2', 'LED_A')
R('R15', '3.3k', 'R3k3', 'LED_HI', 'LED_A')
part('D1', 'Device:LED', 'WHITE', FP_LED, {1: 'GND', 2: 'LED_A'}, 'KT-0603W', 'C2290')

# ---- status LED ---------------------------------------------------------------
R('R16', '1k', 'R1k', 'STAT_LED', 'STAT_A')
part('D2', 'Device:LED', 'RED', FP_LED, {1: 'GND', 2: 'STAT_A'}, 'KT-0603R', 'C2286')

# ---- debug / programming pads (WCH-LinkE 2-wire + UART) ------------------------
for i, net in enumerate(['+3V3', 'GND', 'SWDIO', 'SWCLK', 'NRST', 'DBG_TX', 'DBG_RX'], 1):
    part('TP%d' % i, 'Connector:TestPoint', net, FP_TP, {1: net}, bom=False)

# ---- light-cap mounting holes (NPTH, M2 thread-forming screws from the back) ----
# positions and keep-outs: gen/cap.py
for i in range(1, 5):
    part('H%d' % i, 'Mechanical:MountingHole', 'CAP M2 NPTH', 'MountingHole:MountingHole_2.2mm_M2', {}, bom=False)

# power flags for ERC (schematic only)
FLAGS = ['VBUS', 'GND']


def netlist():
    """net -> [(ref, pad)]"""
    nets = {}
    for p in PARTS:
        for pad, net in p['nets'].items():
            if net:
                nets.setdefault(net, []).append((p['ref'], pad))
    return nets


if __name__ == '__main__':
    nl = netlist()
    for n in sorted(nl):
        print('%-12s %s' % (n, ' '.join('%s.%s' % x for x in nl[n])))
    single = [n for n in nl if len(nl[n]) < 2]
    print('single-pin nets:', single)
    print(len(PARTS), 'parts,', len(nl), 'nets')
