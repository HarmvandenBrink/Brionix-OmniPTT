# Brionix OmniPTT rev 8: where every part stands (read by design.py).  ref=(x, y, rotation, side): mm as seen from the front, degrees, F front or B back.
# The parts with a fixed place (module, sockets, terminal, lights, converters, eFuse) were put down by hand, the others by an annealing program that kept the
# connections short and the critical ones (converter, eFuse, codec) shortest; the rows were straightened afterwards.
# Rev 8 moved parts by hand after the review of rev 7: the radio converter and its coil to the left, the microphone path into one row under the terminal, the
# loudspeaker filter to its land, the USB protection and the fuse towards the edge; and it added the four test pads.
PLACE = dict(
    # USB-C socket, ESD protection, fuse, PD sink, divider of the USB voltage
    J1=(17.55, 29.7, 0, "F"), U6=(17.6, 27.1, 270, "B"), F1=(17.55, 30, 0, "B"), U7=(18.6, 19.75, 270, "B"), R87=(14.15, 23.25, 180, "B"), C71=(17.85, 15.25, 0, "B"),
    R85=(14.95, 14.3, 180, "B"), R86=(12.25, 3.1, 180, "B"), C109=(10.1, 2.75, 270, "B"),
    # converter of the radio supply; its feedback parts and the voltage setting are on the back under pin 5
    FB13=(21.95, 22.2, 90, "F"), C100=(27.75, 21.6, 90, "B"), C101=(24.15, 21.75, 90, "F"), C102=(25.825, 20.53, 90, "F"), U10=(30.175, 21.8, 0, "F"),
    C103=(34.525, 20.53, 270, "F"), C104=(34.525, 23.275, 270, "F"), L2=(39.7, 21.7, 0, "F"), C105=(38.7, 15.6, 90, "F"), C106=(40.85, 15.6, 90, "F"),
    C107=(43, 15.6, 90, "F"), R80=(33.75, 22.6, 90, "B"), R81=(35.0, 23.4, 90, "B"), R83=(32.35, 22.6, 90, "B"), C108=(32.7, 19.9, 90, "B"), R82=(23.2, 20.6, 270, "B"),
    R34=(28.75, 12.65, 90, "B"), R35=(23.7, 16.2, 270, "B"), C63=(22.15, 17.1, 90, "B"),
    # eFuse beside the output capacitors; its output goes through the board to the bead and the diode on the back
    U9=(31.9, 15.8, 270, "F"), C41=(35.3, 15.15, 90, "F"), R50=(30.3, 13.25, 0, "F"), R51=(29.45, 12.1, 180, "F"), R26=(34.05, 14.6, 0, "B"), R53=(33.35, 18.35, 0, "F"),
    R47=(30.75, 18.4, 180, "B"), C80=(30.3, 18.35, 180, "F"), C81=(30.15, 13.45, 90, "B"), FB10=(28, 16.5, 180, "B"), D11=(32.25, 16.5, 0, "B"),
    C45=(26.05, 24.9, 180, "F"), C73=(27, 15.7, 90, "F"),
    # 3.3 V converter
    FB3=(31.35, 4.35, 180, "F"), C50=(36.9, 4.45, 180, "F"), C51=(36.9, 6.2, 180, "F"), U4=(36.9, 8.75, 180, "F"), R60=(38.04, 11.625, 270, "F"),
    R61=(39.35, 11.625, 270, "F"), C82=(36.8, 11.625, 270, "F"), C52=(35.425, 11.6, 270, "F"), L1=(32, 8.75, 0, "F"), C53=(27.8, 7.65, 0, "F"),
    C54=(27.8, 9.85, 0, "F"),
    # ESP32 module, its capacitors and the BOOT button
    U1=(12.75, 9.9, 90, "F"), R32=(10.7, 15.6, 270, "B"), C62=(11.1, 17.75, 0, "B"), C56=(9.9, 19.45, 180, "B"), C55=(8.3, 17, 270, "B"), SW2=(42.8, 7.85, 0, "F"),
    # lights on the top edge, their resistors on the back
    D1=(27.45, 1.35, 0, "F"), R14=(27.45, 3.1, 0, "B"), D3=(30.15, 1.35, 0, "F"), R17=(30.15, 3.1, 0, "B"), D4=(32.85, 1.35, 0, "F"), R19=(32.85, 3.1, 0, "B"),
    D2=(35.55, 1.35, 0, "F"), R15=(35.55, 3.1, 0, "B"), D9=(38.25, 1.35, 0, "F"), R16=(38.25, 3.35, 90, "B"),
    # audio codec on the back, behind the module
    U5=(21.5, 8.6, 270, "B"), R38=(25.4, 6.95, 180, "B"), R39=(25.4, 8.35, 180, "B"), C59=(22.55, 5.55, 180, "B"), R36=(24.3, 3.4, 270, "B"), R37=(14.25, 8.85, 0, "B"),
    C58=(23.7, 12.65, 90, "B"), C57=(25, 12.65, 90, "B"), FB12=(26.3, 12.65, 90, "B"), C64=(22.4, 12.65, 90, "B"), C65=(21.1, 12.65, 90, "B"), C66=(19.8, 12.65, 90, "B"),
    C67=(18.5, 12.65, 90, "B"), C69=(17.7, 7.65, 180, "B"), C68=(17.7, 9, 180, "B"),
    # audio levels
    R41=(16.4, 5.5, 90, "B"), C70=(14.25, 6.3, 180, "B"), R40=(18.55, 5.4, 0, "B"), R42=(27.9, 25.6, 180, "B"), R43=(30.55, 25.6, 180, "B"), C13=(33.2, 25.6, 0, "B"),
    # push-to-talk stages, data from the radio
    R13=(38.9, 8.25, 0, "B"), Q1=(35.5, 7.45, 0, "B"), R27=(32.85, 7.8, 270, "B"), R11=(30.7, 9.2, 0, "B"), R28=(39.75, 10.35, 180, "B"), R10=(37.65, 11.75, 0, "B"),
    Q2=(40, 14.4, 270, "B"), R12=(40.8, 17.8, 270, "B"), R9=(35.5, 19.45, 180, "B"),
    # radio filters
    C37=(41.2, 8.05, 90, "B"), FB6=(42.1, 10.95, 270, "B"), C32=(41.55, 11.7, 180, "F"), C36=(35.85, 25.6, 180, "B"), FB5=(38.5, 25.6, 0, "B"),
    C31=(41.15, 25.6, 0, "B"), C40=(40.7, 19.95, 180, "B"), FB9=(41.8, 22.1, 270, "B"), C35=(40.6, 24.45, 180, "B"), C38=(36.45, 21.6, 270, "B"), FB7=(38.6, 21.35, 0, "B"),
    C33=(39.45, 22.75, 0, "B"), C39=(36.2, 15.5, 270, "B"), FB8=(37.5, 16.4, 270, "B"), C34=(38.7, 16.55, 90, "B"),
    # terminal, plug lands, expansion sockets with their filters, screw holes
    J2=(25.1, 28.7, 0, "F"), J5=(50.4, 13.25, 0, "F"), J3=(10.1, 22.18, 180, "F"), J4=(17.25, 22.18, 180, "F"), C90=(10.05, 24.45, 270, "B"), R70=(11.1, 22.3, 0, "B"),
    R71=(9.1, 20.9, 0, "B"), C91=(8.05, 23.05, 270, "B"), C92=(14.4, 16.5, 270, "B"), R72=(14.15, 18.65, 0, "B"), R73=(13, 20.05, 0, "B"), C93=(14.15, 21.45, 0, "B"),
    H1=(9.25, 29.05, 0, "F"), H2=(42.45, 2.95, 0, "F"),
    # test pads
    TP1=(10.4, 25.95, 0, "F"), TP2=(11.9, 26.0, 0, "F"), TP3=(37.0, 16.9, 0, "F"), TP4=(28.0, 4.45, 0, "F"),
)
