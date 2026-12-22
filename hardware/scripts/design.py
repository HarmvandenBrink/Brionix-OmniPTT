"""Brionix OmniPTT rev 6 - single source of truth: parts, nets and placement.
ESP32-S3 module + ES8311 audio codec + USB-C PD supply (up to 20 V) + converter and eFuse for the radio supply (5 to 12.5 V, set by the module) +
radio interface with K1 plug lands and a screw terminal (two PTT outputs: the usual one and a second one for radios with two PTT buttons) +
two expansion sockets (I2C and serial) on four free pins of the module.
Coordinates below are board coordinates in mm (origin at the top left corner of the board's bounding box, y down); the page offset OX, OY is added
at the end.  Net names as on the schematic labels; on the PCB every net except GND gets a leading '/'."""
OX, OY = 100.0, 100.0
DY = 8.0                                                 # rev 6: a strip of 8 mm between the module and all that stands below it, for the radio's converter
W, H = 59.0, 39.0 + DY
EDGE = 6.3                                               # the board starts here: the module's antenna (x 0..6) hangs free over the edge
RECESS = (W - 5.0, 16.5 + DY)                                 # above the plug zone the right edge steps back 5 mm, as on the AIOC
OUTLINE = [(EDGE, 0), (RECESS[0], 0), (RECESS[0], RECESS[1]), (RECESS[0] + 2.25, RECESS[1] + 2.25), (W, RECESS[1] + 2.25), (W, H), (EDGE, H)]
BOARD = (OX, OY, OX + W, OY + H)
U1_AT = (12.75, 10.3)                                    # ESP32-S3-WROOM-1 lying down, antenna to the left
K1_AT = (W, 20.25 + DY)                                       # upper end of the plug zone on the right edge
USB_AX = 21.9                                            # centre line of the USB-C receptacle on the bottom edge
HOLES = [(29.4, 36.4 + DY), (50.7, 3.2)]                     # the lower one sits between the USB-C socket and the terminal: the corner it used to occupy holds the expansion sockets
EX, EY = 46.2, 26.6 + DY                                 # eFuse
RX, RY = 31.1, 26.0                                      # converter of the radio supply, in the strip
TB = (34.0, 35.7 + DY)                                   # pin 1 of the screw terminal
TB_LABELS = ["V+", "GND", "GND", "TXD", "SPK", "MIC", "PT2", "PTT"]          # PT2: the second PTT contact; PTT (pin 8) stands on the land of the 3.5 mm plug's sleeve

R0603 = ("Resistor_SMD", "R_0603_1608Metric"); C0603 = ("Capacitor_SMD", "C_0603_1608Metric"); C0805 = ("Capacitor_SMD", "C_0805_2012Metric")
C1206 = ("Capacitor_SMD", "C_1206_3216Metric"); L0603 = ("Inductor_SMD", "L_0603_1608Metric"); L1206 = ("Inductor_SMD", "L_1206_3216Metric")
LED0603 = ("LED_SMD", "LED_0603_1608Metric"); SOD123F = ("Diode_SMD", "D_SOD-123F")
HSOP8 = ("Package_SO", "Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias")
BEAD = "600R@100MHz"; BEAD_HC = "470R/4A"
RSYM = "Device:R"; CSYM = "Device:C"; LSYM = "Device:L"; FBSYM = "Device:FerriteBead"

P = []
def part(ref, value, fp, x, y, rot, nets, lcsc="", sym=None, note=""):
    if sym is None: sym = RSYM if ref[0] == "R" else CSYM if ref[0] == "C" else FBSYM if ref.startswith("FB") else LSYM if ref[0] == "L" else None
    P.append(dict(ref=ref, value=value, fp=fp, x=x, y=y, rot=rot % 360, nets=nets, lcsc=lcsc, sym=sym, note=note))

# Three groups keep the arrangement they had on rev 2, where their tracks were laid by hand: (x, y) below are rev 2 page coordinates.
def usb(x, y): return (USB_AX + (y - 114.0), H - (x - 100.0))          # a quarter turn counter-clockwise: the receptacle now sits on the bottom edge
BUCK = (-130.5, -85.15 + DY)
def buck(x, y): return (x + BUCK[0], y + BUCK[1])
CODEC = (-98.6, -129.75)
def codec(x, y): return (x + CODEC[0], y + CODEC[1])

# ---------------------------------------------------------------- USB-C: supply (PD, up to 20 V), flashing, console
part("J1", "GT-USB-7010ASV", ("Connector_USB", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal"), *usb(102.3, 114.0), 270 + 90,
     {"A4": "VBUS_USB", "A9": "VBUS_USB", "B4": "VBUS_USB", "B9": "VBUS_USB", "A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "S1": "GND",
      "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN"}, "C2988369", "Connector:USB_C_Receptacle_USB2.0",
     "16-pin USB-C socket by G-Switch; it has the pad pattern of the GCT USB4105-GF-A, whose footprint is used (KiCad's footprints for the two differ by 0.05 mm)")
part("U6", "USBLC6-2SC6", ("Package_TO_SOT_SMD", "SOT-23-6"), *usb(111.0, 114.0), 0 + 90,
     {"1": "USB_DN", "2": "GND", "3": "USB_DP", "4": "USB_DP", "6": "USB_DN"}, "C2687116", "Power_Protection:USBLC6-2SC6",
     "the part of this name by UMW (in stock at JLCPCB; the one by ST, C7519, is pre-order only); same pin assignment")   # pin 5 (VBUS) open: it must not see more than 5 V
part("F1", "3A fast", ("Fuse", "Fuse_1206_3216Metric"), *usb(110.7, 109.9), 0 + 90, {"1": "VBUS_USB", "2": "VBUS_F"}, "C14165", "Device:Fuse")
# PD sink in resistor configuration: 56 kOhm at CFG1 asks for 15 V by itself; in this mode CFG2 and CFG3 are an I2C port, over which the firmware reads what
# the charger offers and asks for another voltage.  The port hangs on the bus of the expansion socket J3, whose tracks pass under the chip.
# Receptacle CC1/CC2 go to the chip's CC2/CC1 pins: the sink does not care, and the tracks do not cross.
part("U7", "CH224A", ("omniptt", "SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm"), 14.3, 30.9, 180 + 90,
     {"1": "VBUS_F", "8": "VBUS_F", "6": "CC1", "7": "CC2", "2": "EXP_SCL", "3": "EXP_SDA", "9": "PD_CFG", "11": "GND"}, "C42459160", "omniptt:CH224A")
part("R87", "56K", R0603, 15.2, 35.75, 0, {"1": "PD_CFG", "2": "GND"}, "C23206", note="voltage the PD sink asks for without the firmware: 6.8K 9 V, 24K 12 V, 56K 15 V, 120K 20 V")
part("C71", "1u/50V", C0603, *usb(116.6, 109.9), 180 + 90, {"1": "VBUS_F", "2": "GND"}, "C15849")
# USB-C voltage to the ADC (1/11).  On IO2, although that pin is on the far side of the module: the free pins nearby (IO15, IO18) belong to the second
# converter, which the Wi-Fi driver keeps for itself as long as it runs.
part("R85", "100K", R0603, 17.8, 27.6, 90, {"1": "VBUS_F", "2": "VUSB"}, "C25803")
part("R86", "10K", R0603, 15.1, 22.3, 90, {"1": "GND", "2": "VUSB"}, "C25804")
part("C109", "100n", C0603, 16.38, 22.3, 270, {"1": "VUSB", "2": "GND"}, "C14663")
# ---------------------------------------------------------------- converter: makes the radio's 5 to 12.5 V from the 9 to 20 V of the charger
# Output voltage = 1 V x (1 + R80 / R81 + R80 / (R82 + R83)) - V(VSET) x R80 / (R82 + R83), V(VSET) being the filtered PWM signal of the module:
# 12.65 V at 0 V, 5.0 V at 1.0 V.  Pin floating (reset, flashing): 4.9 V.  Pin high: more than 1 V at the feedback pin, the converter stands still.
part("FB13", BEAD_HC, L1206, 25.3, 29.4, 90, {"1": "VBUS_F", "2": "VIN_RAD"}, "C710518")
part("C100", "10u/50V", C1206, RX - 2.45, RY + 3.4, 0, {"1": "VIN_RAD", "2": "GND"}, "C13585")
part("C101", "10u/50V", C1206, RX - 5.825, RY - 1.27, 90, {"1": "VIN_RAD", "2": "GND"}, "C13585")
part("C102", "1u/50V", C0603, RX - 4.2, RY - 1.27, 90, {"1": "VIN_RAD", "2": "GND"}, "C15849")          # right at the pins; about 0.4 uF is left of it at 20 V
part("U10", "LMR33630ADDA", HSOP8, RX, RY, 0,
     {"1": "GND", "2": "VIN_RAD", "3": "VIN_RAD", "5": "REG_FB", "6": "REG_VCC", "7": "REG_BOOT", "8": "REG_SW", "9": "GND"}, "C841384", "Regulator_Switching:LMR33630ADDA",
     "3 A, 400 kHz, 3.8 to 36 V in; pin 4 (power good) open")
part("C103", "100n", C0603, RX + 4.2, RY - 1.27, 270, {"1": "REG_SW", "2": "REG_BOOT"}, "C14663")
part("C104", "1u/50V", C0603, RX + 4.2, RY + 1.475, 270, {"1": "REG_VCC", "2": "GND"}, "C15849")
part("L2", "10uH/5.5A", ("Inductor_SMD", "L_Sunlord_MWSA0603S"), RX + 9.1, RY - 0.1, 0, {"1": "REG_SW", "2": "VRAD"}, "C132141",
     note="MWSA0603S-100MT: moulded, 10 uH, saturation 5.5 A (the converter's own limit is 5.05 A at most), 67 mOhm")
# output capacitors: ground at the upper end, so that the ripple current returns to the converter on the top layer, right beside the coil
part("C105", "22u/25V", C1206, RX + 14.55, RY - 0.4, 90, {"1": "VRAD", "2": "GND"}, "C12891")
part("C106", "22u/25V", C1206, RX + 16.6, RY - 0.4, 90, {"1": "VRAD", "2": "GND"}, "C12891")
part("C107", "22u/25V", C1206, RX + 18.65, RY - 0.4, 90, {"1": "VRAD", "2": "GND"}, "C12891")
part("R80", "39K", R0603, RX + 4.25, RY + 4.3, 270, {"1": "REG_FB", "2": "VRAD"}, "C23153", note="1 %; upper resistor of the feedback divider")
part("R81", "10K", R0603, RX + 2.95, RY + 4.3, 270, {"1": "REG_FB", "2": "GND"}, "C25804", note="1 %; lower resistor of the feedback divider")
part("R83", "4.7K", R0603, RX + 1.65, RY + 4.3, 270, {"1": "REG_FB", "2": "VSET"}, "C23162", note="1 %; with R82 the range of the voltage setting")
part("C108", "10u/10V", C0603, RX + 0.35, RY + 4.3, 90, {"1": "VSET", "2": "GND"}, "C19702")              # at the converter: its ground is the reference of the voltage setting
part("R82", "330R", R0603, 20.19, 21.6, 270, {"1": "VSET_PWM", "2": "VSET"}, "C23138", note="1 %; filter of the voltage setting, at the module")
# output voltage of the converter to the ADC (1/11): the upper resistor stands at the converter, so that the line across the board only carries the divided voltage
part("R34", "100K", R0603, 46.7, 28.75, 0, {"1": "VRAD", "2": "VSENSE"}, "C25803")
part("R35", "10K", R0603, 17.65, 24.3, 90, {"1": "GND", "2": "VSENSE"}, "C25804")
part("C63", "100n", C0603, 18.92, 24.3, 270, {"1": "VSENSE", "2": "GND"}, "C14663")
# ---------------------------------------------------------------- eFuse: switches, limits and measures what goes to the radio
part("U9", "TPS259470ARPWR", ("omniptt", "Texas_RPW0010A_VQFN-HR-10_2x2mm"), EX, EY, 90,
     {"1": "PWR_EN", "2": "OVLO", "4": "EFUSE_FLT", "5": "VRAD", "6": "RAD_SW", "7": "DVDT", "8": "GND", "9": "ILM"}, "C3662799", "omniptt:TPS25947",
     note="auto-retry version (the latch-off version TPS259470LRPWR, C3662793, has the same pins but is not in stock at JLCPCB); pin 3 (AUXOFF) and pin 10 (ITIMER) open")
part("C41", "10u/50V", C1206, EX - 2.4, EY + 1.3, 270, {"1": "VRAD", "2": "GND"}, "C13585")
part("R50", "13K", R0603, 42.2, 30.0 + DY, 270, {"1": "VRAD", "2": "OVLO"}, "C22797")       # 13k / 1.2k: nothing above 14.2 V passes, whatever the converter does
part("R51", "1.2K", R0603, 46.5, 30.1 + DY, 270, {"1": "OVLO", "2": "GND"}, "C22765")
part("R26", "100K", R0603, 44.2, 31.0 + DY, 180, {"1": "PWR_EN", "2": "GND"}, "C25803")
part("R47", "100K", R0603, 44.0, 23.6 + DY, 90, {"1": "ILM", "2": "ISENSE"}, "C25803")      # high value: the filter must not load the current-limit resistor
part("R53", "1K", R0603, 45.6, 23.6 + DY, 90, {"1": "ILM", "2": "GND"}, "C21190", note="1 %; sets the current limit (3.3 A)")
part("C80", "10n", C0603, 47.2, 23.6 + DY, 90, {"1": "DVDT", "2": "GND"}, "C57112")
part("C81", "1u/50V", C0603, 48.9, 23.7 + DY, 90, {"1": "RAD_SW", "2": "GND"}, "C15849")     # 1 uF as the datasheet asks; not more: its charge rings through the bead on a short circuit
part("FB10", BEAD_HC, L1206, EX + 3.7, EY - 0.25, 0, {"1": "RAD_SW", "2": "RAD_OUT"}, "C710518")
# Schottky diode right at the eFuse's output: when the eFuse opens on a short circuit, the current in the bead and the cable goes on flowing and would pull the
# output pin far below ground (doc/sim/clamp.py).  A 3 A type: it carries 10 to 20 A for some microseconds.
part("D11", "DSS34", SOD123F, 49.25, 29.6 + DY, 270, {"1": "RAD_SW", "2": "GND"}, "C2923958", "Device:D_Schottky", "3 A, 40 V Schottky in SOD-123FL")
part("C45", "1n", C0603, 29.9, 32.0 + DY, 0, {"1": "GND", "2": "RAD_OUT"}, "C1588")
part("J2", "V+ GND GND TXD SPK MIC PT2 PTT", ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MPT-0,5-8-2.54_1x08_P2.54mm_Horizontal"), TB[0], TB[1], 0,
     {"1": "RAD_OUT", "2": "GND", "3": "GND", "4": "K_TX", "5": "K_SPK", "6": "K_MIC", "7": "K_PTT2", "8": "K_PTT"}, "", "Connector:Screw_Terminal_01x08", "THT, hand-soldered")
# ---------------------------------------------------------------- 3.3 V supply: bead, buck converter
part("FB3", BEAD_HC, L1206, 25.3, 34.6, 90, {"1": "VIN_BUCK", "2": "VBUS_F"}, "C710518")
part("C50", "10u/50V", C1206, *buck(169.0, 108.2), 180, {"1": "VIN_BUCK", "2": "GND"}, "C13585")
part("C51", "100n", C0603, *buck(169.0, 109.95), 180, {"1": "VIN_BUCK", "2": "GND"}, "C14663")
part("U4", "AP63200WU-7", ("Package_TO_SOT_SMD", "TSOT-23-6"), *buck(169.0, 112.5), 180,
     {"1": "BUCK_FB", "2": "VIN_BUCK", "3": "VIN_BUCK", "4": "GND", "5": "BUCK_SW", "6": "BUCK_BST"}, "C2071868", "Regulator_Switching:AP63200WU",
     "adjustable version, 500 kHz (the fixed 3.3 V version AP63203WU-7 of rev 3 was not in stock at JLCPCB); output set by R60 and R61")
# output voltage: 0.8 V x (1 + R60 / R61) = 3.31 V.  Both values are in the parts list already; C82 gives the loop some phase lead (zero at 34 kHz).
FBX = (39.64, 30.225 + DY)
part("R60", "4.7K", R0603, FBX[0], FBX[1], 270, {"1": "BUCK_FB", "2": "+3V3"}, "C23162", note="1 %; upper resistor of the feedback divider")
part("R61", "1.5K", R0603, FBX[0] + 1.31, FBX[1], 270, {"1": "GND", "2": "BUCK_FB"}, "C22843", note="1 %; lower resistor of the feedback divider")
part("C82", "1n", C0603, FBX[0] - 1.24, FBX[1], 270, {"1": "BUCK_FB", "2": "+3V3"}, "C1588")
part("C52", "100n", C0603, *buck(167.7, 115.1), 270, {"1": "BUCK_BST", "2": "BUCK_SW"}, "C14663")
part("L1", "6.8uH/2.8A", ("Inductor_SMD", "L_Changjiang_FNR5040S"), *buck(164.3, 112.5), 0, {"1": "+3V3", "2": "BUCK_SW"}, "C167965",
     note="FNR5040S6R8MT: the value the converter's data sheet gives for 3.3 V at 500 kHz")
part("C53", "22u/25V", C0805, *buck(159.9, 111.4), 0, {"1": "GND", "2": "+3V3"}, "C45783")
part("C54", "22u/25V", C0805, *buck(159.9, 113.6), 0, {"1": "GND", "2": "+3V3"}, "C45783")
# ---------------------------------------------------------------- ESP32-S3 module
part("U1", "ESP32-S3-WROOM-1-N16R8", ("RF_Module", "ESP32-S3-WROOM-1"), U1_AT[0], U1_AT[1], 90,
     {"1": "GND", "2": "+3V3", "3": "EN", "4": "EXP_TX", "5": "EXP_SCL", "6": "EXP_RX", "7": "EXP_SDA", "9": "PTT", "10": "PWR_EN", "11": "VSET_PWM", "12": "VSENSE", "13": "USB_DN", "14": "USB_DP",
      "15": "ISENSE", "16": "EFUSE_FLT", "17": "PTT2", "18": "RADIO_URX", "19": "I2S_DOUT", "20": "I2S_LRCK", "21": "I2S_DIN", "22": "I2S_BCLK", "23": "I2S_MCLK",
      "24": "I2C_SCL", "25": "I2C_SDA", "27": "BOOT", "31": "LED_WIFI", "32": "LED_RADIO", "33": "LED_RX", "34": "LED_TX", "38": "VUSB", "40": "GND", "41": "GND"},
     "C2913202", "RF_Module:ESP32-S3-WROOM-1")
part("R32", "10K", R0603, 9.4, 20.9, 0, {"1": "+3V3", "2": "EN"}, "C25804")
part("C62", "1u/50V", C0603, 11.95, 20.8, 0, {"1": "EN", "2": "GND"}, "C15849")
part("C56", "100n", C0603, 8.125, 22.5, 0, {"1": "GND", "2": "+3V3"}, "C14663")
part("C55", "22u/25V", C0805, 8.35, 24.4, 0, {"1": "GND", "2": "+3V3"}, "C45783")
part("C73", "100n", C0603, 27.6, 17.4, 0, {"1": "ISENSE", "2": "GND"}, "C14663")
part("SW2", "B3U-1000P (BOOT)", ("Button_Switch_SMD", "SW_SPST_B3U-1000P"), 29.0, 2.2, 0, {"1": "BOOT", "2": "GND"}, "C231329", "Switch:SW_Push")
# ---------------------------------------------------------------- lights on the top edge: WIFI, RAD (radio supply), RX, TX, PWR
# The first four hang on outputs of the module; PWR is fed from the 3.3 V rail directly, so it also lights without firmware.
# The green lights are InGaN (2.7 to 3.7 V at 20 mA, about 2.8 V at 1 mA): 470 Ohm from 3.3 V gives them about 1 mA.  Red and yellow (about 1.9 V) get 0.9 mA
# through 1.5 kOhm.  PWR is on all the time and is kept dimmer.
LEDS = [("D1", "GREEN", "C12624", "R14", "470R", "C23179", "LED_WIFI", "WIFI"), ("D3", "YELLOW", "C2287", "R17", "1.5K", "C22843", "LED_RADIO", "RAD"),
        ("D4", "GREEN", "C12624", "R19", "470R", "C23179", "LED_RX", "RX"), ("D2", "RED", "C2286", "R15", "1.5K", "C22843", "LED_TX", "TX"),
        ("D9", "GREEN", "C12624", "R16", "1.5K", "C22843", "+3V3", "PWR")]
LED_X0, LED_DX, LED_Y, LEDR_Y = 33.4, 3.3, 1.4, 3.0
for i, (d, col, lc, r, rv, rl, src, name) in enumerate(LEDS):
    part(d, col, LED0603, LED_X0 + i * LED_DX, LED_Y, 0, {"1": "GND", "2": d + "_A"}, lc, "Device:LED")
    part(r, rv, R0603, LED_X0 + i * LED_DX, LEDR_Y, 0, {"1": src, "2": d + "_A"}, rl)
# ---------------------------------------------------------------- audio codec (group as on rev 2)
CX, CY = codec(132.0, 139.4)
part("U5", "ES8311", ("Package_DFN_QFN", "QFN-20-1EP_3x3mm_P0.4mm_EP1.65x1.65mm"), CX, CY, 270,
     {"1": "I2C_SCL", "2": "MCLK_R", "3": "+3V3", "4": "+3V3", "5": "GND", "6": "BCLK_R", "7": "I2S_DIN", "8": "I2S_LRCK", "9": "I2S_DOUT", "10": "GND",
      "11": "+3V3A", "12": "CODEC_OUT", "14": "DACVREF", "15": "ADCVREF", "16": "VMID", "17": "MIC_N", "18": "MIC_P", "19": "I2C_SDA", "20": "GND", "21": "GND"},
     "C962342", "omniptt:ES8311")
part("R38", "22R", R0603, 27.9, 7.1, 0, {"1": "I2S_MCLK", "2": "MCLK_R"}, "C23345")
part("R39", "22R", R0603, 27.9, 8.6, 0, {"1": "I2S_BCLK", "2": "BCLK_R"}, "C23345")
part("C59", "100n", C0603, CX - 2.0, CY - 3.6, 0, {"1": "GND", "2": "+3V3"}, "C14663")
part("R36", "5.1K", R0603, 40.55, 5.6, 180, {"1": "+3V3", "2": "I2C_SDA"}, "C23186")
part("R37", "5.1K", R0603, 36.6, 5.8, 180, {"1": "+3V3", "2": "I2C_SCL"}, "C23186")
part("C58", "100n", C0603, *codec(128.9, 142.6), 0, {"1": "GND", "2": "+3V3A"}, "C14663")
part("C57", "10u/10V", C0603, *codec(128.9, 144.3), 0, {"1": "GND", "2": "+3V3A"}, "C19702")
part("FB12", BEAD, L0603, *codec(128.9, 146.0), 0, {"1": "+3V3", "2": "+3V3A"}, "C1002")
part("C64", "1u/50V", C0603, *codec(131.3, 143.5), 90, {"1": "TXA", "2": "CODEC_OUT"}, "C15849")
part("C65", "1u/50V", C0603, *codec(132.8, 143.5), 90, {"1": "GND", "2": "DACVREF"}, "C15849")
part("C66", "1u/50V", C0603, *codec(134.3, 143.5), 90, {"1": "GND", "2": "ADCVREF"}, "C15849")
part("C67", "1u/50V", C0603, *codec(135.8, 143.5), 90, {"1": "GND", "2": "VMID"}, "C15849")
part("C69", "1u/50V", C0603, *codec(136.2, 139.4), 0, {"1": "MIC_P", "2": "AF_RX"}, "C15849")
part("C68", "1u/50V", C0603, *codec(136.2, 141.0), 0, {"1": "MIC_N", "2": "GND"}, "C15849")
# ---------------------------------------------------------------- audio level matching
part("R41", "1.5K", R0603, *codec(139.2, 139.4), 0, {"1": "AF_RX", "2": "GND"}, "C22843")
part("C70", "1n", C0603, *codec(139.2, 137.8), 0, {"1": "AF_RX", "2": "GND"}, "C1588")
part("R40", "10K", R0603, *codec(139.2, 141.0), 0, {"1": "AF_RX", "2": "RADIO-SPK"}, "C25804")
part("R42", "10K", R0603, *codec(133.0, 145.6), 0, {"1": "TXA", "2": "AF_TX"}, "C25804")
part("R43", "1.5K", R0603, *codec(136.0, 145.6), 0, {"1": "AF_TX", "2": "GND"}, "C22843")
part("C13", "4.7u/16V", C0603, *codec(136.0, 147.3), 0, {"1": "AF_TX", "2": "RADIO-MIC"}, "C19666")
# ---------------------------------------------------------------- PTT (also the data line to a K1 radio), second PTT, data from the radio
# Two stages of the same kind, as on the AIOC: 1.5 kOhm into the base, a resistor in the collector.  The 100 kOhm from base to ground keeps the
# transistor off while the module's pin floats (reset, flashing).
# Q1 switches the usual PTT contact (sleeve of the 3.5 mm plug); in programming mode it also carries the data to the radio.  It stands left of the filters.
PA = (40.8, 16.95)                                        # Q1, collector upwards
part("R13", "22R", R0603, PA[0] - 0.1, 13.85, 90, {"1": "Q1_C", "2": "RADIO-PTT1"}, "C23345")
part("Q1", "MMBT3904", ("Package_TO_SOT_SMD", "SOT-23"), PA[0], PA[1], 90, {"1": "Q1_B", "2": "GND", "3": "Q1_C"}, "C20526", "Transistor_BJT:MMBT3904")
part("R27", "100K", R0603, PA[0], 19.4, 180, {"1": "GND", "2": "Q1_B"}, "C25803")
part("R11", "1.5K", R0603, 39.7, 20.75, 0, {"1": "PTT", "2": "Q1_B"}, "C22843")
# Q2 switches the second PTT contact (tip of the 3.5 mm plug): radios with two PTT buttons key their other frequency with it.
# Its collector resistor is 470 Ohm and not 22 Ohm: on a radio with one PTT button that contact carries a supply voltage from the radio, and
# the stage must not be able to short it (doc/design-calculations.md, section 8.6).  A PTT line only has to be pulled low against a pull-up.
part("R28", "100K", R0603, 44.1, 7.0, 0, {"1": "GND", "2": "Q2_B"}, "C25803")
part("R10", "1.5K", R0603, 44.1, 8.6, 0, {"1": "PTT2", "2": "Q2_B"}, "C22843")
part("Q2", "MMBT3904", ("Package_TO_SOT_SMD", "SOT-23"), 47.3, 7.8, 0, {"1": "Q2_B", "2": "GND", "3": "Q2_C"}, "C20526", "Transistor_BJT:MMBT3904")
part("R12", "470R", R0603, 49.4, 8.0, 270, {"1": "Q2_C", "2": "RADIO-PTT2"}, "C23179",
     note="limits the current when the second PTT is switched on at a radio that has none; 22R, as on the AIOC, if a radio's second PTT does not respond")
part("R9", "4.7K", R0603, 51.8, 7.2, 0, {"1": "RADIO-TX", "2": "RADIO_URX"}, "C23162")
# ---------------------------------------------------------------- radio connection: C-L-C filter in every line, plug lands on the edge, screw terminal
# Five lines, each in a column of its own: capacitor, bead, capacitor.  From left to right in the order in which the lines reach the plug lands and the
# terminal further down, so that they do not cross: PTT, microphone, second PTT, data from the radio, speaker.  The first capacitor of the PTT line
# stands beside its transistor (C37): the microphone line passes where it would stand in the column.
CHAIN_Y = (11.3, 14.2, 17.1)
#     name    net of the board side  first capacitor  x     capacitor, bead, capacitor
K1 = [("PTT", "RADIO-PTT1", "100p", 43.5, ("C37", "FB6", "C32")), ("MIC", "RADIO-MIC", "1n", 45.2, ("C36", "FB5", "C31")),
      ("PTT2", "RADIO-PTT2", "100p", 47.2, ("C40", "FB9", "C35")), ("TX", "RADIO-TX", "100p", 49.2, ("C38", "FB7", "C33")),
      ("SPK", "RADIO-SPK", "1n", 51.2, ("C39", "FB8", "C34"))]
CHAIN_X = [k[3] for k in K1]
CAPL = {"1n": "C1588", "100p": "C14858"}
for n, inner, cb, x, (c1, fb, c2) in K1:
    if n == "PTT": part(c1, cb, C0603, 42.2, 13.85, 270, {"1": inner, "2": "GND"}, CAPL[cb])
    else: part(c1, cb, C0603, x, CHAIN_Y[0], 90, {"1": inner, "2": "GND"}, CAPL[cb])
    part(fb, BEAD, L0603, x, CHAIN_Y[1], 270, {"1": inner, "2": "K_" + n}, "C1002")
    part(c2, "100p", C0603, x, CHAIN_Y[2], 270, {"1": "K_" + n, "2": "GND"}, "C14858")
part("J5", "K1 plugs", ("omniptt", "K1_Plug_Lands_AIOC"), K1_AT[0], K1_AT[1], 0,
     {"1": "K_SPK", "2": "K_TX", "3": "GND", "4": "K_PTT2", "5": "K_MIC", "6": "K_PTT"}, "", "omniptt:K1_Plugs",
     "2.5 mm and 3.5 mm jack plugs with solder lugs, hand-soldered; the tip of the 3.5 mm plug (pad 4) is the second PTT contact")
# ---------------------------------------------------------------- expansion: two top-entry sockets (1 mm pitch, JST SH pattern) on the left edge, below the module
# The part is the HC-1.0-4PLT by HCTL: JST's own BM04B-SRSS-TB (C160390) was not in stock at JLCPCB.  It has the same pin and tab positions (its drawing
# puts the two rows of pads 2.48 mm apart, JST 2.53 mm); the pads here are those of the JST drawing, which are a little shorter than HCTL draws them.
# J3 has the pin order of Qwiic / STEMMA QT (GND, 3V3, SDA, SCL), and its bus also reaches the PD sink (U7, address 0x22 or 0x23); J4 the same with TXD and RXD in place of the bus lines.  Module pins IO4..IO7 (all four
# can also be analogue inputs).  Every signal line: 470 Ohm in series and 100 pF to ground at the socket.  The 3.3 V pins hang on the module's own
# decoupling capacitors, 4 mm away.  No pull-ups: boards made for this socket carry their own.
JX = 8.7; J3Y, J4Y = 28.8 + DY, 35.29 + DY                          # 6.5 mm apart: the bodies are 6.3 mm long
JSH = ("Connector_JST", "JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical"); JSYM = "Connector_Generic_MountingPin:Conn_01x04_MountingPin"
part("J3", "HC-1.0-4PLT", JSH, JX, J3Y, 270, {"1": "GND", "2": "+3V3", "3": "X_SDA", "4": "X_SCL", "MP": "GND"}, "C2845372", JSYM, "I2C: GND 3V3 SDA SCL (the pin order of Qwiic); 4-pin socket with 1 mm pitch, top entry, takes JST SH plugs; pin 1 towards the module")
part("J4", "HC-1.0-4PLT", JSH, JX, J4Y, 270, {"1": "GND", "2": "+3V3", "3": "X_TX", "4": "X_RX", "MP": "GND"}, "C2845372", JSYM, "serial: GND 3V3 TXD RXD (TXD is the module's output); same socket as J3; pin 1 towards the module")
XC = [11.95, 13.2, 14.45, 15.7]; XR = (31.3 + DY, 35.775 + DY)       # four columns, two rows of upright parts; the bus lines of J3 in the upper row
part("C90", "100p", C0603, XC[0], XR[0], 270, {"1": "X_SDA", "2": "GND"}, "C14858")
part("R70", "470R", R0603, XC[1], XR[0], 270, {"1": "X_SDA", "2": "EXP_SDA"}, "C23179")
part("R71", "470R", R0603, XC[2], XR[0], 270, {"1": "X_SCL", "2": "EXP_SCL"}, "C23179")
part("C91", "100p", C0603, XC[3], XR[0], 270, {"1": "X_SCL", "2": "GND"}, "C14858")
part("C92", "100p", C0603, XC[0], XR[1], 270, {"1": "GND", "2": "X_RX"}, "C14858")
part("R72", "470R", R0603, XC[1], XR[1], 270, {"1": "EXP_RX", "2": "X_RX"}, "C23179")
part("R73", "470R", R0603, XC[2], XR[1], 270, {"1": "EXP_TX", "2": "X_TX"}, "C23179")
part("C93", "100p", C0603, XC[3], XR[1], 270, {"1": "GND", "2": "X_TX"}, "C14858")
for i, (x, y) in enumerate(HOLES): part("H%d" % (i + 1), "M2.5", ("MountingHole", "MountingHole_2.7mm_M2.5"), x, y, 0, {}, "", "Mechanical:MountingHole", "no part")

for _p in P: _p["x"] += OX; _p["y"] += OY
def pcbnet(n): return n if n == "GND" else "/" + n
# part numbers that were not looked up: none.  All were read on JLCPCB's parts pages on 22 December 2026 (name, value, class, stock)
UNVERIFIED_LCSC = set()
