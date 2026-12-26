"""Brionix OmniPTT rev 8 - single source of truth: parts, nets and placement.
ESP32-S3 module + ES8311 audio codec + USB-C PD supply (up to 20 V) + converter and eFuse for the radio supply (5 to 12.5 V, set by the module) +
radio interface with K1 plug lands and a screw terminal (two PTT outputs: the usual one and a second one for radios with two PTT buttons) +
two expansion sockets (I2C and serial) on four free pins of the module.
Rev 7 has the circuit of rev 6 on a board of 58 % of its area: four layers, parts on both sides.
Rev 8 is rev 7 after a review of its layout: same circuit and outline, plus four test pads; what changed is in doc/design-calculations.md, section 16.
Coordinates below are board coordinates in mm (origin at the top left corner of the board's bounding box, y down), always as seen from the front, also for
parts on the back; the page offset OX, OY is added at the end.  Net names as on the schematic labels; on the PCB every net except GND gets a leading '/'."""
OX, OY = 100.0, 100.0
W, H = 50.4, 32.0
EDGE = 6.3                                               # the board starts here: the module's antenna (x 0..6) hangs free over the edge
RECESS = (W - 5.0, H - 22.5)                             # above the plug zone the right edge steps back 5 mm, as on the AIOC
OUTLINE = [(EDGE, 0), (RECESS[0], 0), (RECESS[0], RECESS[1]), (RECESS[0] + 2.25, RECESS[1] + 2.25), (W, RECESS[1] + 2.25), (W, H), (EDGE, H)]
BOARD = (OX, OY, OX + W, OY + H)
U1_AT = (12.75, 9.9)                                     # ESP32-S3-WROOM-1 lying down, antenna to the left
K1_AT = (W, H - 18.75)                                   # upper end of the plug zone on the right edge
USB_AX = 17.55                                           # centre line of the USB-C receptacle on the bottom edge
HOLES = [(9.25, H - 2.95), (42.45, 2.95)]                # opposite corners
TB = (25.1, H - 3.3)                                     # pin 1 of the screw terminal
TB_LABELS = ["V+", "GND", "GND", "TXD", "SPK", "MIC", "PT2", "PTT"]          # PT2: the second PTT contact; PTT (pin 8) stands on the land of the 3.5 mm plug's sleeve

R0603 = ("Resistor_SMD", "R_0603_1608Metric"); C0603 = ("Capacitor_SMD", "C_0603_1608Metric"); C0805 = ("Capacitor_SMD", "C_0805_2012Metric")
C1206 = ("Capacitor_SMD", "C_1206_3216Metric"); L0603 = ("Inductor_SMD", "L_0603_1608Metric"); L1206 = ("Inductor_SMD", "L_1206_3216Metric")
LED0603 = ("LED_SMD", "LED_0603_1608Metric"); SOD123F = ("Diode_SMD", "D_SOD-123F")
HSOP8 = ("Package_SO", "Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias")
BEAD = "600R@100MHz"; BEAD_HC = "470R/4A"
RSYM = "Device:R"; CSYM = "Device:C"; LSYM = "Device:L"; FBSYM = "Device:FerriteBead"

# ================================================================ placement: x, y, rotation, side (F front, B back)
# Rotations are KiCad's.  For a part with two pads they read the same on both sides: 0 pad 1 left, 90 pad 1 below, 180 pad 1 right, 270 pad 1 above.
# They stand in placement.py.
from placement import PLACE

P = []
def part(ref, value, fp, nets, lcsc="", sym=None, note=""):
    if sym is None: sym = RSYM if ref[0] == "R" else CSYM if ref[0] == "C" else FBSYM if ref.startswith("FB") else LSYM if ref[0] == "L" else None
    x, y, rot, side = PLACE[ref]
    P.append(dict(ref=ref, value=value, fp=fp, x=x, y=y, rot=rot % 360, side=side, nets=nets, lcsc=lcsc, sym=sym, note=note))

# ---------------------------------------------------------------- USB-C: supply (PD, up to 20 V), flashing, console
part("J1", "GT-USB-7010ASV", ("Connector_USB", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal"),
     {"A4": "VBUS_USB", "A9": "VBUS_USB", "B4": "VBUS_USB", "B9": "VBUS_USB", "A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "S1": "GND",
      "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN"}, "C2988369", "Connector:USB_C_Receptacle_USB2.0",
     "16-pin USB-C socket by G-Switch; it has the pad pattern of the GCT USB4105-GF-A, whose footprint is used (KiCad's footprints for the two differ by 0.05 mm)")
part("U6", "USBLC6-2SC6", ("Package_TO_SOT_SMD", "SOT-23-6"),
     {"1": "USB_DN", "2": "GND", "3": "USB_DP", "4": "USB_DP", "6": "USB_DN"}, "C2687116", "Power_Protection:USBLC6-2SC6",
     "the part of this name by UMW (in stock at JLCPCB; the one by ST, C7519, is pre-order only); same pin assignment")   # pin 5 (VBUS) open: it must not see more than 5 V
part("F1", "3A fast", ("Fuse", "Fuse_1206_3216Metric"), {"1": "VBUS_USB", "2": "VBUS_F"}, "C14165", "Device:Fuse")
# PD sink in resistor configuration: 56 kOhm at CFG1 asks for 15 V by itself; in this mode CFG2 and CFG3 are an I2C port, over which the firmware reads what
# the charger offers and asks for another voltage.  The port hangs on the bus of the expansion socket J3.
# Receptacle CC1/CC2 go to the chip's CC2/CC1 pins: the sink does not care, and the tracks do not cross.
part("U7", "CH224A", ("omniptt", "SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm"),
     {"1": "VBUS_F", "8": "VBUS_F", "6": "CC1", "7": "CC2", "2": "EXP_SCL", "3": "EXP_SDA", "9": "PD_CFG", "11": "GND"}, "C42459160", "omniptt:CH224A")
part("R87", "56K", R0603, {"1": "PD_CFG", "2": "GND"}, "C23206", note="voltage the PD sink asks for without the firmware: 6.8K 9 V, 24K 12 V, 56K 15 V, 120K 20 V")
part("C71", "1u/50V", C0603, {"1": "VBUS_F", "2": "GND"}, "C15849")
# USB-C voltage to the ADC (1/11).  On IO2, although that pin is on the far side of the module: the free pins nearby (IO15, IO18) belong to the second
# converter, which the Wi-Fi driver keeps for itself as long as it runs.
part("R85", "100K", R0603, {"1": "VBUS_F", "2": "VUSB"}, "C25803")
part("R86", "10K", R0603, {"1": "GND", "2": "VUSB"}, "C25804")
part("C109", "100n", C0603, {"1": "VUSB", "2": "GND"}, "C14663")
# ---------------------------------------------------------------- converter: makes the radio's 5 to 12.5 V from the 9 to 20 V of the charger
# Output voltage = 1 V x (1 + R80 / R81 + R80 / (R82 + R83)) - V(VSET) x R80 / (R82 + R83), V(VSET) being the filtered PWM signal of the module:
# 12.65 V at 0 V, 5.0 V at 1.0 V.  Pin floating (reset, flashing): 4.9 V.  Pin high: more than 1 V at the feedback pin, the converter stands still.
part("FB13", BEAD_HC, L1206, {"1": "VBUS_F", "2": "VIN_RAD"}, "C710518")
part("C100", "10u/50V", C1206, {"1": "VIN_RAD", "2": "GND"}, "C13585")
part("C101", "10u/50V", C1206, {"1": "VIN_RAD", "2": "GND"}, "C13585")
part("C102", "1u/50V", C0603, {"1": "VIN_RAD", "2": "GND"}, "C15849")                                   # right at the pins; about 0.4 uF is left of it at 20 V
part("U10", "LMR33630ADDA", HSOP8,
     {"1": "GND", "2": "VIN_RAD", "3": "VIN_RAD", "5": "REG_FB", "6": "REG_VCC", "7": "REG_BOOT", "8": "REG_SW", "9": "GND"}, "C841384", "Regulator_Switching:LMR33630ADDA",
     "3 A, 400 kHz, 3.8 to 36 V in; pin 4 (power good) open")
part("C103", "100n", C0603, {"1": "REG_SW", "2": "REG_BOOT"}, "C14663")
part("C104", "1u/50V", C0603, {"1": "REG_VCC", "2": "GND"}, "C15849")
part("L2", "10uH/5.5A", ("Inductor_SMD", "L_Sunlord_MWSA0603S"), {"1": "REG_SW", "2": "VRAD"}, "C132141",
     note="MWSA0603S-100MT: moulded, 10 uH, saturation 5.5 A (the converter's own limit is 5.05 A at most), 67 mOhm")
part("C105", "22u/25V", C1206, {"1": "VRAD", "2": "GND"}, "C12891")
part("C106", "22u/25V", C1206, {"1": "VRAD", "2": "GND"}, "C12891")
part("C107", "22u/25V", C1206, {"1": "VRAD", "2": "GND"}, "C12891")
part("R80", "39K", R0603, {"1": "REG_FB", "2": "VRAD"}, "C23153", note="1 %; upper resistor of the feedback divider")
part("R81", "10K", R0603, {"1": "REG_FB", "2": "GND"}, "C25804", note="1 %; lower resistor of the feedback divider")
part("R83", "4.7K", R0603, {"1": "REG_FB", "2": "VSET"}, "C23162", note="1 %; with R82 the range of the voltage setting")
part("C108", "10u/10V", C0603, {"1": "VSET", "2": "GND"}, "C19702")                                     # at the converter: its ground is the reference of the voltage setting
part("R82", "330R", R0603, {"1": "VSET_PWM", "2": "VSET"}, "C23138", note="1 %; filter of the voltage setting, at the module")
# output voltage of the converter to the ADC (1/11): the upper resistor stands at the converter, so that the line across the board only carries the divided voltage
part("R34", "100K", R0603, {"1": "VRAD", "2": "VSENSE"}, "C25803")
part("R35", "10K", R0603, {"1": "GND", "2": "VSENSE"}, "C25804")
part("C63", "100n", C0603, {"1": "VSENSE", "2": "GND"}, "C14663")
# ---------------------------------------------------------------- eFuse: switches, limits and measures what goes to the radio
part("U9", "TPS259470ARPWR", ("omniptt", "Texas_RPW0010A_VQFN-HR-10_2x2mm"),
     {"1": "PWR_EN", "2": "OVLO", "4": "EFUSE_FLT", "5": "VRAD", "6": "RAD_SW", "7": "DVDT", "8": "GND", "9": "ILM"}, "C3662799", "omniptt:TPS25947",
     note="auto-retry version (the latch-off version TPS259470LRPWR, C3662793, has the same pins but is not in stock at JLCPCB); pin 3 (AUXOFF) and pin 10 (ITIMER) open")
part("C41", "10u/50V", C1206, {"1": "VRAD", "2": "GND"}, "C13585")
part("R50", "13K", R0603, {"1": "VRAD", "2": "OVLO"}, "C22797")                                          # 13k / 1.2k: nothing above 14.2 V passes, whatever the converter does
part("R51", "1.2K", R0603, {"1": "OVLO", "2": "GND"}, "C22765")
part("R26", "100K", R0603, {"1": "PWR_EN", "2": "GND"}, "C25803")
part("R47", "100K", R0603, {"1": "ILM", "2": "ISENSE"}, "C25803")                                        # high value: the filter must not load the current-limit resistor
part("R53", "1K", R0603, {"1": "ILM", "2": "GND"}, "C21190", note="1 %; sets the current limit (3.3 A)")
part("C80", "10n", C0603, {"1": "DVDT", "2": "GND"}, "C57112")
part("C81", "1u/50V", C0603, {"1": "RAD_SW", "2": "GND"}, "C15849")                                      # 1 uF as the datasheet asks; not more: its charge rings through the bead on a short circuit
part("FB10", BEAD_HC, L1206, {"1": "RAD_SW", "2": "RAD_OUT"}, "C710518")
# Schottky diode right at the eFuse's output: when the eFuse opens on a short circuit, the current in the bead and the cable goes on flowing and would pull the
# output pin far below ground (doc/sim/clamp.py).  A 3 A type: it carries 10 to 20 A for some microseconds.
part("D11", "DSS34", SOD123F, {"1": "RAD_SW", "2": "GND"}, "C2923958", "Device:D_Schottky", "3 A, 40 V Schottky in SOD-123FL")
part("C45", "1n", C0603, {"1": "GND", "2": "RAD_OUT"}, "C1588")
part("J2", "V+ GND GND TXD SPK MIC PT2 PTT", ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MPT-0,5-8-2.54_1x08_P2.54mm_Horizontal"),
     {"1": "RAD_OUT", "2": "GND", "3": "GND", "4": "K_TX", "5": "K_SPK", "6": "K_MIC", "7": "K_PTT2", "8": "K_PTT"}, "", "Connector:Screw_Terminal_01x08", "THT, hand-soldered")
# ---------------------------------------------------------------- 3.3 V supply: bead, buck converter
part("FB3", BEAD_HC, L1206, {"1": "VIN_BUCK", "2": "VBUS_F"}, "C710518")
part("C50", "10u/50V", C1206, {"1": "VIN_BUCK", "2": "GND"}, "C13585")
part("C51", "100n", C0603, {"1": "VIN_BUCK", "2": "GND"}, "C14663")
part("U4", "AP63200WU-7", ("Package_TO_SOT_SMD", "TSOT-23-6"),
     {"1": "BUCK_FB", "2": "VIN_BUCK", "3": "VIN_BUCK", "4": "GND", "5": "BUCK_SW", "6": "BUCK_BST"}, "C2071868", "Regulator_Switching:AP63200WU",
     "adjustable version, 500 kHz (the fixed 3.3 V version AP63203WU-7 of rev 3 was not in stock at JLCPCB); output set by R60 and R61")
# output voltage: 0.8 V x (1 + R60 / R61) = 3.31 V.  Both values are in the parts list already; C82 gives the loop some phase lead (zero at 34 kHz).
part("R60", "4.7K", R0603, {"1": "BUCK_FB", "2": "+3V3"}, "C23162", note="1 %; upper resistor of the feedback divider")
part("R61", "1.5K", R0603, {"1": "GND", "2": "BUCK_FB"}, "C22843", note="1 %; lower resistor of the feedback divider")
part("C82", "1n", C0603, {"1": "BUCK_FB", "2": "+3V3"}, "C1588")
part("C52", "100n", C0603, {"1": "BUCK_BST", "2": "BUCK_SW"}, "C14663")
part("L1", "6.8uH/2.8A", ("Inductor_SMD", "L_Changjiang_FNR5040S"), {"1": "+3V3", "2": "BUCK_SW"}, "C167965",
     note="FNR5040S6R8MT: the value the converter's data sheet gives for 3.3 V at 500 kHz")
part("C53", "22u/25V", C0805, {"1": "GND", "2": "+3V3"}, "C45783")
part("C54", "22u/25V", C0805, {"1": "GND", "2": "+3V3"}, "C45783")
# ---------------------------------------------------------------- ESP32-S3 module
part("U1", "ESP32-S3-WROOM-1-N16R8", ("RF_Module", "ESP32-S3-WROOM-1"),
     {"1": "GND", "2": "+3V3", "3": "EN", "4": "EXP_TX", "5": "EXP_SCL", "6": "EXP_RX", "7": "EXP_SDA", "9": "PTT", "10": "PWR_EN", "11": "VSET_PWM", "12": "VSENSE", "13": "USB_DN", "14": "USB_DP",
      "15": "ISENSE", "16": "EFUSE_FLT", "17": "PTT2", "18": "RADIO_URX", "19": "I2S_DOUT", "20": "I2S_LRCK", "21": "I2S_DIN", "22": "I2S_BCLK", "23": "I2S_MCLK",
      "24": "I2C_SCL", "25": "I2C_SDA", "27": "BOOT", "31": "LED_WIFI", "32": "LED_RADIO", "33": "LED_RX", "34": "LED_TX", "38": "VUSB", "40": "GND", "41": "GND"},
     "C2913202", "RF_Module:ESP32-S3-WROOM-1")
part("R32", "10K", R0603, {"1": "+3V3", "2": "EN"}, "C25804")
part("C62", "1u/50V", C0603, {"1": "EN", "2": "GND"}, "C15849")
part("C56", "100n", C0603, {"1": "GND", "2": "+3V3"}, "C14663")
part("C55", "22u/25V", C0805, {"1": "GND", "2": "+3V3"}, "C45783")
part("C73", "100n", C0603, {"1": "ISENSE", "2": "GND"}, "C14663")
part("SW2", "B3U-1000P (BOOT)", ("Button_Switch_SMD", "SW_SPST_B3U-1000P"), {"1": "BOOT", "2": "GND"}, "C231329", "Switch:SW_Push")
# ---------------------------------------------------------------- lights on the top edge: WIFI, RAD (radio supply), RX, TX, PWR
# The first four hang on outputs of the module; PWR is fed from the 3.3 V rail directly, so it also lights without firmware.
# The green lights are InGaN (2.7 to 3.7 V at 20 mA, about 2.8 V at 1 mA): 470 Ohm from 3.3 V gives them about 1 mA.  Red and yellow (about 1.9 V) get 0.9 mA
# through 1.5 kOhm.  PWR is on all the time and is kept dimmer.
LEDS = [("D1", "GREEN", "C12624", "R14", "470R", "C23179", "LED_WIFI", "WIFI"), ("D3", "YELLOW", "C2287", "R17", "1.5K", "C22843", "LED_RADIO", "RAD"),
        ("D4", "GREEN", "C12624", "R19", "470R", "C23179", "LED_RX", "RX"), ("D2", "RED", "C2286", "R15", "1.5K", "C22843", "LED_TX", "TX"),
        ("D9", "GREEN", "C12624", "R16", "1.5K", "C22843", "+3V3", "PWR")]
for d, col, lc, r, rv, rl, src, name in LEDS:
    part(d, col, LED0603, {"1": "GND", "2": d + "_A"}, lc, "Device:LED")
    part(r, rv, R0603, {"1": src, "2": d + "_A"}, rl)
# ---------------------------------------------------------------- audio codec
part("U5", "ES8311", ("Package_DFN_QFN", "QFN-20-1EP_3x3mm_P0.4mm_EP1.65x1.65mm"),
     {"1": "I2C_SCL", "2": "MCLK_R", "3": "+3V3", "4": "+3V3", "5": "GND", "6": "BCLK_R", "7": "I2S_DIN", "8": "I2S_LRCK", "9": "I2S_DOUT", "10": "GND",
      "11": "+3V3A", "12": "CODEC_OUT", "14": "DACVREF", "15": "ADCVREF", "16": "VMID", "17": "MIC_N", "18": "MIC_P", "19": "I2C_SDA", "20": "GND", "21": "GND"},
     "C962342", "omniptt:ES8311")
part("R38", "22R", R0603, {"1": "I2S_MCLK", "2": "MCLK_R"}, "C23345")
part("R39", "22R", R0603, {"1": "I2S_BCLK", "2": "BCLK_R"}, "C23345")
part("C59", "100n", C0603, {"1": "GND", "2": "+3V3"}, "C14663")
part("R36", "5.1K", R0603, {"1": "+3V3", "2": "I2C_SDA"}, "C23186")
part("R37", "5.1K", R0603, {"1": "+3V3", "2": "I2C_SCL"}, "C23186")
part("C58", "100n", C0603, {"1": "GND", "2": "+3V3A"}, "C14663")
part("C57", "10u/10V", C0603, {"1": "GND", "2": "+3V3A"}, "C19702")
part("FB12", BEAD, L0603, {"1": "+3V3", "2": "+3V3A"}, "C1002")
part("C64", "1u/50V", C0603, {"1": "TXA", "2": "CODEC_OUT"}, "C15849")
part("C65", "1u/50V", C0603, {"1": "GND", "2": "DACVREF"}, "C15849")
part("C66", "1u/50V", C0603, {"1": "GND", "2": "ADCVREF"}, "C15849")
part("C67", "1u/50V", C0603, {"1": "GND", "2": "VMID"}, "C15849")
part("C69", "1u/50V", C0603, {"1": "MIC_P", "2": "AF_RX"}, "C15849")
part("C68", "1u/50V", C0603, {"1": "MIC_N", "2": "GND"}, "C15849")
# ---------------------------------------------------------------- audio level matching
part("R41", "1.5K", R0603, {"1": "AF_RX", "2": "GND"}, "C22843")
part("C70", "1n", C0603, {"1": "AF_RX", "2": "GND"}, "C1588")
part("R40", "10K", R0603, {"1": "AF_RX", "2": "RADIO-SPK"}, "C25804")
part("R42", "10K", R0603, {"1": "TXA", "2": "AF_TX"}, "C25804")
part("R43", "1.5K", R0603, {"1": "AF_TX", "2": "GND"}, "C22843")
part("C13", "4.7u/16V", C0603, {"1": "AF_TX", "2": "RADIO-MIC"}, "C19666")
# ---------------------------------------------------------------- PTT (also the data line to a K1 radio), second PTT, data from the radio
# Two stages of the same kind, as on the AIOC: 1.5 kOhm into the base, a resistor in the collector.  The 100 kOhm from base to ground keeps the
# transistor off while the module's pin floats (reset, flashing).
# Q1 switches the usual PTT contact (sleeve of the 3.5 mm plug); in programming mode it also carries the data to the radio.
part("R13", "22R", R0603, {"1": "Q1_C", "2": "RADIO-PTT1"}, "C23345")
part("Q1", "MMBT3904", ("Package_TO_SOT_SMD", "SOT-23"), {"1": "Q1_B", "2": "GND", "3": "Q1_C"}, "C20526", "Transistor_BJT:MMBT3904")
part("R27", "100K", R0603, {"1": "GND", "2": "Q1_B"}, "C25803")
part("R11", "1.5K", R0603, {"1": "PTT", "2": "Q1_B"}, "C22843")
# Q2 switches the second PTT contact (tip of the 3.5 mm plug): radios with two PTT buttons key their other frequency with it.
# Its collector resistor is 470 Ohm and not 22 Ohm: on a radio with one PTT button that contact carries a supply voltage from the radio, and
# the stage must not be able to short it (doc/design-calculations.md, section 8.6).  A PTT line only has to be pulled low against a pull-up.
part("R28", "100K", R0603, {"1": "GND", "2": "Q2_B"}, "C25803")
part("R10", "1.5K", R0603, {"1": "PTT2", "2": "Q2_B"}, "C22843")
part("Q2", "MMBT3904", ("Package_TO_SOT_SMD", "SOT-23"), {"1": "Q2_B", "2": "GND", "3": "Q2_C"}, "C20526", "Transistor_BJT:MMBT3904")
part("R12", "470R", R0603, {"1": "Q2_C", "2": "RADIO-PTT2"}, "C23179",
     note="limits the current when the second PTT is switched on at a radio that has none; 22R, as on the AIOC, if a radio's second PTT does not respond")
part("R9", "4.7K", R0603, {"1": "RADIO-TX", "2": "RADIO_URX"}, "C23162")
# ---------------------------------------------------------------- radio connection: C-L-C filter in every line, plug lands on the edge, screw terminal
#     name    net of the board side  first capacitor     capacitor, bead, capacitor
K1 = [("PTT", "RADIO-PTT1", "100p", ("C37", "FB6", "C32")), ("MIC", "RADIO-MIC", "1n", ("C36", "FB5", "C31")),
      ("PTT2", "RADIO-PTT2", "100p", ("C40", "FB9", "C35")), ("TX", "RADIO-TX", "100p", ("C38", "FB7", "C33")),
      ("SPK", "RADIO-SPK", "1n", ("C39", "FB8", "C34"))]
CAPL = {"1n": "C1588", "100p": "C14858"}
for n, inner, cb, (c1, fb, c2) in K1:
    part(c1, cb, C0603, {"1": inner, "2": "GND"}, CAPL[cb])
    part(fb, BEAD, L0603, {"1": inner, "2": "K_" + n}, "C1002")
    part(c2, "100p", C0603, {"1": "K_" + n, "2": "GND"}, "C14858")
part("J5", "K1 plugs", ("omniptt", "K1_Plug_Lands_AIOC"),
     {"1": "K_SPK", "2": "K_TX", "3": "GND", "4": "K_PTT2", "5": "K_MIC", "6": "K_PTT"}, "", "omniptt:K1_Plugs",
     "2.5 mm and 3.5 mm jack plugs with solder lugs, hand-soldered; the tip of the 3.5 mm plug (pad 4) is the second PTT contact")
# ---------------------------------------------------------------- expansion: two top-entry sockets (1 mm pitch, JST SH pattern) between the module and the USB-C socket
# The part is the HC-1.0-4PLT by HCTL: JST's own BM04B-SRSS-TB (C160390) was not in stock at JLCPCB.  It has the same pin and tab positions (its drawing
# puts the two rows of pads 2.48 mm apart, JST 2.53 mm); the pads here are those of the JST drawing, which are a little shorter than HCTL draws them.
# J3 has the pin order of Qwiic / STEMMA QT (GND, 3V3, SDA, SCL), and its bus also reaches the PD sink (U7, address 0x22 or 0x23); J4 the same with TXD and RXD in place of the bus lines.  Module pins IO4..IO7 (all four
# can also be analogue inputs).  Every signal line: 470 Ohm in series and 100 pF to ground at the socket.  The 3.3 V pins hang on the module's own
# decoupling capacitors.  No pull-ups: boards made for this socket carry their own.
JSH = ("Connector_JST", "JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical"); JSYM = "Connector_Generic_MountingPin:Conn_01x04_MountingPin"
part("J3", "HC-1.0-4PLT", JSH, {"1": "GND", "2": "+3V3", "3": "X_SDA", "4": "X_SCL", "MP": "GND"}, "C2845372", JSYM, "I2C: GND 3V3 SDA SCL (the pin order of Qwiic); 4-pin socket with 1 mm pitch, top entry, takes JST SH plugs; pin 1 on the right, with the USB socket towards you")
part("J4", "HC-1.0-4PLT", JSH, {"1": "GND", "2": "+3V3", "3": "X_TX", "4": "X_RX", "MP": "GND"}, "C2845372", JSYM, "serial: GND 3V3 TXD RXD (TXD is the module's output); same socket as J3; pin 1 on the right, with the USB socket towards you")
part("C90", "100p", C0603, {"1": "X_SDA", "2": "GND"}, "C14858")
part("R70", "470R", R0603, {"1": "X_SDA", "2": "EXP_SDA"}, "C23179")
part("R71", "470R", R0603, {"1": "X_SCL", "2": "EXP_SCL"}, "C23179")
part("C91", "100p", C0603, {"1": "X_SCL", "2": "GND"}, "C14858")
part("C92", "100p", C0603, {"1": "GND", "2": "X_RX"}, "C14858")
part("R72", "470R", R0603, {"1": "EXP_RX", "2": "X_RX"}, "C23179")
part("R73", "470R", R0603, {"1": "EXP_TX", "2": "X_TX"}, "C23179")
part("C93", "100p", C0603, {"1": "GND", "2": "X_TX"}, "C14858")
# ---------------------------------------------------------------- test pads: bare round pads of 1 mm on the front, no part.  Their names are on the assembly drawing
for _r, _n, _t in (("TP1", "GND", "ground"), ("TP2", "+3V3", "3.3 V"), ("TP3", "VRAD", "output of the radio converter, before the eFuse"), ("TP4", "VBUS_F", "USB voltage behind the fuse")):
    part(_r, _n.lstrip("+"), ("TestPoint", "TestPoint_Pad_D1.0mm"), {"1": _n}, "", "Connector:TestPoint", "test pad for " + _t + ", no part")
for i in range(len(HOLES)): part("H%d" % (i + 1), "M2.5", ("MountingHole", "MountingHole_2.7mm_M2.5"), {}, "", "Mechanical:MountingHole", "no part")

# ---------------------------------------------------------------- printed text: side, text, x, y (centre), height, angle, width of the letters against their height.  The stitching vias keep out of it (route.py)
# All printed text is 1 mm high with strokes of 0.16 mm, the smallest JLCPCB prints legibly; where room is short the letters are narrower, not lower.
TEXT = [("F", led[7], 27.45 + 2.7 * i, 2.5, 1.0, 0, 0.7) for i, led in enumerate(LEDS)] + [
    ("F", "BOOT", 42.8, 10.2, 1.0, 0, 0.9), ("F", "OmniPTT r8", 46.35, 12.62, 1.0, 0, 0.75), ("F", "I2C", 10.1, 24.78, 1.0, 0, 1), ("F", "SER", 17.25, 24.78, 1.0, 0, 1),
    # names of the plug lands: beside or between the lands
    ("F", "SPK", 45.3, 15.5, 1.0, 90, 1), ("F", "TXD", 47.3, 20.85, 1.0, 0, 0.9), ("F", "2.5/3.5", 47.3, 22.62, 1.0, 0, 0.8), ("F", "PT2", 47.3, 24.4, 1.0, 0, 0.9),      # "2.5/3.5": the 2.5 mm plug above this line, the 3.5 mm plug below
    ("F", "MIC", 45.6, 27.9, 1.0, 90, 1),
    ("B", "2.5: GND", 46.7, 19.8, 1.0, 0, 0.8), ("B", "BRIONIX", 46.7, 21.9, 1.1, 0, 0.95), ("B", "3.5: PTT", 46.7, 24.0, 1.0, 0, 0.8),
    ("B", "OmniPTT rev 8", 8.1, 9.2, 1.0, 90, 0.8), ("B", "MIT License", 9.5, 9.2, 1.0, 90, 0.8), ("B", "USB-C PD 9-20 V", 17.8, 1.5, 1.0, 0, 0.8),
    ("B", "INSPIRED BY THE", 24.45, 22.7, 1.0, 90, 0.68), ("B", "AIOC, S. KUEPPERS", 25.95, 22.7, 1.0, 90, 0.6)] + [
    # names of the terminal's contacts, below the pins (the row above them carries the microphone filter)
    ("B", name, TB[0] + 2.54 * i - (0.55 if i == 7 else 0), 30.55, 1.0, 0, 0.6 if i == 7 else 0.7) for i, name in enumerate(TB_LABELS)]
# ---------------------------------------------------------------- copper areas (net, layer, corners); F top, P second inner layer, B bottom.  The rest of every layer is ground.
# They carry up to 3 A, and the power parts lose their heat through them.
AREAS = [
    # supply pads of the USB socket -> fuse.  Nothing of this net lies under the socket on the front: three vias behind the left pair of pads and two behind the right
    # pair; the right pair crosses on the inner layer, and the back carries it past the socket's locating peg to the fuse
    ("VBUS_USB", "B", [(14.2, 24.3), (16.15, 24.3), (16.15, 28.95), (16.9, 28.95), (16.9, 31.0), (15.4, 31.0), (15.4, 28.3), (15.25, 28.3), (15.25, 26.2), (14.2, 26.2)]),
    ("VBUS_USB", "P", [(14.2, 24.2), (16.1, 24.2), (16.1, 25.55), (19.55, 25.55), (19.55, 24.45), (20.9, 24.45), (20.9, 26.45), (19.8, 26.45), (19.8, 27.6), (15.3, 27.6), (15.3, 26.45), (14.2, 26.45)]),
    ("VBUS_F", "B", [(18.3, 29.05), (19.25, 29.05), (19.25, 27.85), (22.6, 27.85), (22.6, 24.4), (23.5, 24.4), (23.5, 29.6), (20.3, 29.6), (20.3, 30.95), (18.3, 30.95)]),          # fuse -> bead of the converter
    ("VBUS_F", "F", [(20.95, 23.1), (23.0, 23.1), (23.0, 24.3), (23.75, 24.3), (23.75, 25.7), (22.45, 25.7), (22.45, 24.45), (20.95, 24.45)]),
    ("VIN_RAD", "F", [(21.0, 20.0), (23.05, 20.0), (23.05, 21.05), (25.2, 21.05), (25.2, 20.65), (28.35, 20.65), (28.35, 22.95), (26.65, 22.95), (26.65, 23.5), (25.6, 23.5), (25.6, 23.85), (23.3, 23.85), (23.3, 22.1), (21.0, 22.1)]),     # under the bead and under the first input capacitor
    ("VIN_RAD", "B", [(25.95, 22.1), (28.75, 22.1), (28.75, 23.75), (25.95, 23.75)]),                                                             # -> second input capacitor
    ("REG_SW", "F", [(32.05, 19.3), (37.9, 19.3), (37.9, 23.5), (35.45, 23.5), (35.45, 20.3), (32.05, 20.3)]),                                    # switch node, kept small
    ("VRAD", "F", [(33.0, 15.38), (36.4, 15.38), (36.4, 16.3), (44.05, 16.3), (44.05, 23.65), (41.2, 23.65), (41.2, 18.7), (35.7, 18.7), (35.7, 17.55), (33.8, 17.55), (33.8, 16.7), (33.3, 16.2), (33.3, 15.72), (33.0, 15.72)]),
    ("RAD_SW", "F", [(30.8, 15.9), (30.45, 15.9), (30.45, 14.7), (28.6, 14.7), (28.6, 15.4), (28.3, 15.4), (28.3, 17.5), (30.45, 17.5), (30.45, 16.2), (30.8, 16.2)]),               # out of the eFuse ...
    ("RAD_SW", "B", [(28.6, 14.85), (29.6, 14.85), (29.6, 13.8), (30.7, 13.8), (30.7, 14.85), (31.45, 14.85), (31.45, 17.55), (28.3, 17.55), (28.3, 15.4), (28.6, 15.4)]),       # ... to its capacitor, diode and bead
    ("RAD_OUT", "B", [(25.2, 15.4), (27.3, 15.4), (27.3, 17.0), (25.75, 18.55), (25.75, 29.6), (23.9, 29.6), (23.9, 18.3), (25.2, 17.0)]),             # bead -> terminal
    ("+3V3", "P", [(7.3, 14.2), (24.0, 14.2), (26.7, 11.5), (26.7, 5.9), (31.3, 5.9), (31.3, 11.3), (39.0, 11.3), (39.0, 13.6), (27.6, 13.6), (25.0, 16.2), (10.2, 16.2), (10.2, 19.8), (7.3, 19.8)]),
]
assert {p["ref"] for p in P} == set(PLACE), {p["ref"] for p in P} ^ set(PLACE)
for _r, _q in dict(U1=U1_AT, J5=K1_AT, J2=TB, H1=HOLES[0], H2=HOLES[1], J1=(USB_AX, H - 2.3)).items(): assert PLACE[_r][:2] == _q or max(abs(PLACE[_r][0] - _q[0]), abs(PLACE[_r][1] - _q[1])) < 1e-6, _r
for _p in P: _p["x"] += OX; _p["y"] += OY
def pcbnet(n): return n if n == "GND" else "/" + n
# part numbers that were not looked up: none.  All were read on JLCPCB's parts pages on 22 December 2026 (name, value, class, stock)
UNVERIFIED_LCSC = set()
