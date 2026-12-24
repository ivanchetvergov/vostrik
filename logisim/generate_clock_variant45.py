"""Generate the explicit Mealy controller for electronic-clock variant 45."""

from pathlib import Path
import argparse
from copy import deepcopy
import xml.etree.ElementTree as ET

BUTTONS = ("a", "b", "c", "d")
BUTTON_CODE = {"a": 0b00, "b": 0b01, "c": 0b10, "d": 0b11}
STATE_COUNT = 15
CYCLES_PER_SECOND = 32

# Each entry is (next_state, command_number). Commands are z0 through z11.
# The button columns follow BUTTONS: a, b, c, d.
TRANSITIONS = {
    0: ((2, 1), (1, 0), (9, 5), (11, 0)),
    1: ((0, 0), (1, 11), (1, 0), (1, 0)),
    2: ((3, 0), (2, 2), (2, 0), (2, 0)),
    3: ((4, 0), (3, 2), (3, 0), (3, 0)),
    4: ((5, 0), (6, 2), (4, 0), (4, 0)),
    5: ((0, 4), (7, 2), (5, 0), (5, 0)),
    6: ((7, 0), (6, 2), (6, 0), (6, 0)),
    7: ((8, 3), (7, 2), (7, 0), (7, 0)),
    8: ((0, 4), (8, 0), (8, 0), (8, 0)),
    9: ((9, 0), (10, 6), (0, 0), (9, 0)),
    10: ((0, 4), (9, 7), (9, 5), (10, 0)),
    11: ((12, 0), (11, 8), (11, 0), (11, 0)),
    12: ((13, 0), (12, 9), (12, 0), (12, 0)),
    13: ((14, 0), (13, 9), (13, 0), (13, 0)),
    14: ((0, 0), (14, 10), (14, 0), (14, 0)),
}

# Transcribed independently from the instructor-approved transition table
# supplied with variant 45. Keep this assertion as a guard: functional-block
# changes must never alter the agreed Mealy automaton.
APPROVED_TRANSITIONS = {
    0: ((2, 1), (1, 0), (9, 5), (11, 0)),
    1: ((0, 0), (1, 11), (1, 0), (1, 0)),
    2: ((3, 0), (2, 2), (2, 0), (2, 0)),
    3: ((4, 0), (3, 2), (3, 0), (3, 0)),
    4: ((5, 0), (6, 2), (4, 0), (4, 0)),
    5: ((0, 4), (7, 2), (5, 0), (5, 0)),
    6: ((7, 0), (6, 2), (6, 0), (6, 0)),
    7: ((8, 3), (7, 2), (7, 0), (7, 0)),
    8: ((0, 4), (8, 0), (8, 0), (8, 0)),
    9: ((9, 0), (10, 6), (0, 0), (9, 0)),
    10: ((0, 4), (9, 7), (9, 5), (10, 0)),
    11: ((12, 0), (11, 8), (11, 0), (11, 0)),
    12: ((13, 0), (12, 9), (12, 0), (12, 0)),
    13: ((14, 0), (13, 9), (13, 0), (13, 0)),
    14: ((0, 0), (14, 10), (14, 0), (14, 0)),
}

if TRANSITIONS != APPROVED_TRANSITIONS:
    raise ValueError("TRANSITIONS differs from the instructor-approved variant 45 table")

# A reachable walkthrough that exercises every command and all user-facing
# modes. Each press is sampled on the rising edge, followed by a release edge.
SEQUENTIAL_SCENARIO = (
    (0, "a"), (2, "b"), (2, "a"), (3, "b"), (3, "a"),
    (4, "b"), (6, "a"), (7, "b"), (7, "a"), (8, "a"),
    (0, "b"), (1, "b"), (1, "a"), (0, "c"), (9, "b"),
    (10, "b"), (9, "c"), (0, "d"), (11, "b"), (11, "a"),
    (12, "b"), (12, "a"), (13, "b"), (13, "a"), (14, "b"),
    (14, "a"),
)

LIBRARIES = (
    ("0", "#Wiring"),
    ("1", "#Gates"),
    ("2", "#Plexers"),
    ("3", "#Arithmetic"),
    ("4", "#FPArithmetic"),
    ("5", "#Memory"),
    ("6", "#I/O"),
    ("7", "#TTL"),
    ("8", "#TCL"),
    ("9", "#Base"),
    ("10", "#BFH-Praktika"),
    ("11", "#Input/Output-Extra"),
    ("12", "#Soc"),
)


def transition_rows():
    """Return all 128 address/result rows for the 7-bit transition PLA."""
    rows = []
    for state in range(16):
        for valid in range(2):
            for button in range(4):
                if state < STATE_COUNT:
                    next_state, command = (
                        TRANSITIONS[state][button] if valid else (state, 0)
                    )
                else:
                    next_state, command = (0, 0)
                address = f"{state:04b}{valid:01b}{button:02b}"
                result = f"{next_state:04b}{command:04b}"
                rows.append((address, result))
    return rows


def controller_sequence_test():
    """Build a sequential Logisim test with state preserved across rows."""
    rows = [
        "buttonCode[2] buttonValid clk reset state[4] command[4] <set> <seq>"
    ]
    sequence_number = 0
    state = 0
    command = 0

    def add_row(button_code, valid, clock, reset, expected_state, expected_command):
        nonlocal sequence_number
        sequence_number += 1
        rows.append(
            f"{button_code:02b} {valid} {clock} {reset} "
            f"{expected_state:04b} {expected_command:04b} "
            f"1 {sequence_number}"
        )

    # The test-vector runner resets before a new set, then preserves state for
    # rows with the same positive set ID and increasing sequence numbers.
    add_row(0, 0, 0, 1, 0, 0)
    add_row(0, 0, 0, 0, 0, 0)

    for expected_source, button in SEQUENTIAL_SCENARIO:
        if state != expected_source:
            raise ValueError(
                f"Scenario expects S{expected_source}, reached S{state} before {button}"
            )
        button_code = BUTTON_CODE[button]
        next_state, next_command = TRANSITIONS[state][button_code]

        # Present the event with the clock low, then capture it at the rising edge.
        add_row(button_code, 1, 0, 0, state, command)
        add_row(button_code, 1, 1, 0, next_state, next_command)
        state, command = next_state, next_command

        # Release the button and let the next rising edge clear the pulse command.
        add_row(0, 0, 0, 0, state, command)
        add_row(0, 0, 1, 0, state, 0)
        command = 0

    return rows


def add_attribute(parent, name, value):
    return ET.SubElement(parent, "a", {"name": name, "val": str(value)})


def add_component(parent, library, name, x, y, attributes=()):
    component = ET.SubElement(
        parent,
        "comp",
        {"lib": str(library), "loc": f"({x},{y})", "name": name},
    )
    for attr_name, value in attributes:
        add_attribute(component, attr_name, value)
    return component


def add_pin(parent, x, y, label, direction, width=1, radix="2"):
    facing = "west" if direction == "output" else "east"
    return add_component(
        parent,
        0,
        "Pin",
        x,
        y,
        (
            ("appearance", "classic"),
            ("label", label),
            ("type", direction),
            ("width", width),
            ("radix", radix),
            ("facing", facing),
            ("labelloc", "east"),
            ("labelfont", "SansSerif plain 11"),
        ),
    )


def display_tunnel_label(label):
    """Keep tunnel names legible at normal zoom without changing their nets."""
    parts = label.split("_")
    replacements = {
        "TK": "T", "SYS": "S", "PANEL": "P", "ALARM": "A", "SW": "W",
        "SECOND": "SEC", "SECONDS": "SEC", "MINUTE": "MIN", "HOUR": "HR",
        "UNITS": "U", "TENS": "T", "NEXT": "N", "CARRY": "C",
        "COMMAND": "CMD", "ENABLED": "EN", "ENABLE": "EN", "ACTIVE": "ACT",
        "STOPWATCH": "SW", "MELODY": "MEL", "FREQUENCY": "FREQ",
        "DISPLAY": "DSP", "SELECT": "SEL", "OFFSET": "OFF", "QUARTER": "QTR",
        "SIGNAL": "SIG", "RUNNING": "RUN", "BUTTON": "BTN", "TRIGGER": "TRIG",
        "EDITOR": "EDIT", "REGISTER": "REG", "SECONDS_ZERO": "SEC0",
    }
    return "_".join(replacements.get(part, part) for part in parts)


def add_tunnel(parent, x, y, label, width=1):
    return add_component(
        parent, 0, "Tunnel", x, y,
        (("label", label), ("width", width),
         ("labelfont", "SansSerif plain 9")),
    )


def compact_tunnel_labels(root):
    """Shorten visible/local net labels while preserving each net's identity."""
    for circuit in root.findall("circuit"):
        labels = sorted({
            next((attr.get("val") for attr in comp.findall("a")
                  if attr.get("name") == "label"), "")
            for comp in circuit.findall("comp") if comp.get("name") == "Tunnel"
        })
        grouped = {}
        for label in labels:
            grouped.setdefault(display_tunnel_label(label), []).append(label)
        aliases = {}
        for compact, originals in grouped.items():
            for index, original in enumerate(originals, 1):
                aliases[original] = compact if len(originals) == 1 else f"{compact}{index}"
        for comp in circuit.findall("comp"):
            if comp.get("name") != "Tunnel":
                continue
            label_attr = next((attr for attr in comp.findall("a")
                               if attr.get("name") == "label"), None)
            if label_attr is not None:
                label_attr.set("val", aliases[label_attr.get("val", "")])


def add_wire(parent, start, end):
    return ET.SubElement(
        parent,
        "wire",
        {"from": f"({start[0]},{start[1]})", "to": f"({end[0]},{end[1]})"},
    )


def add_path(parent, *points):
    for start, end in zip(points, points[1:]):
        if start != end:
            add_wire(parent, start, end)


def add_pla(parent, x, y, rows, input_width=7, output_width=8):
    pla = add_component(
        parent,
        1,
        "PLA",
        x,
        y,
        (
            ("in_width", input_width),
            ("out_width", output_width),
            ("labelfont", "SansSerif plain 12"),
        ),
    )
    table = ET.SubElement(pla, "a", {"name": "table"})
    table.text = "\n" + "\n".join(
        f"{address} {result}" for address, result in rows
    ) + "\n"
    return pla


def add_circuit(root, name, frequency=1.0):
    circuit = ET.SubElement(root, "circuit", {"name": name})
    add_attribute(circuit, "appearance", "logisim_evolution")
    add_attribute(circuit, "circuit", name)
    add_attribute(circuit, "simulationFrequency", frequency)
    return circuit


def build_controller(root, rows):
    circuit = add_circuit(root, "Controller")

    # The input interface accepts a one-clock press event and its 2-bit code.
    add_pin(circuit, 100, 100, "buttonCode", "input", width=2)
    add_pin(circuit, 100, 160, "buttonValid", "input")
    add_pin(circuit, 100, 220, "clk", "input")
    add_pin(circuit, 100, 280, "reset", "input")
    add_pin(circuit, 1160, 180, "state", "output", width=4, radix="16")
    add_pin(circuit, 1160, 360, "command", "output", width=4, radix="16")

    # State and command are registered together on the rising edge of clk.
    for y in (260, 400):
        add_component(
            circuit,
            5,
            "Register",
            850,
            y,
            (
                ("width", 4),
                ("appearance", "classic"),
                ("trigger", "rising"),
                ("label", "STATE" if y == 260 else "COMMAND"),
                ("labelloc", "north"),
                ("labelfont", "SansSerif plain 12"),
            ),
        )

    add_pla(circuit, 520, 260, rows)

    # Logisim .circ stores splitter output-end numbers as zero-based values.
    address_splitter = add_component(
        circuit,
        0,
        "Splitter",
        400,
        200,
        (
            ("incoming", 7),
            ("fanout", 3),
            ("facing", "west"),
            ("spacing", 1),
            ("bit0", 0),
            ("bit1", 0),
            ("bit2", 1),
            ("bit3", 2),
            ("bit4", 2),
            ("bit5", 2),
            ("bit6", 2),
        ),
    )
    result_splitter = add_component(
        circuit,
        0,
        "Splitter",
        650,
        300,
        (
            ("incoming", 8),
            ("fanout", 2),
            ("facing", "west"),
            ("spacing", 1),
            ("bit0", 0),
            ("bit1", 0),
            ("bit2", 0),
            ("bit3", 0),
            ("bit4", 1),
            ("bit5", 1),
            ("bit6", 1),
            ("bit7", 1),
        ),
    )

    # The classic register's pin indices are D=(x-30,y), clock=(x-20,y+20),
    # reset=(x-10,y+20), enable=(x-30,y+10), and Q=(x,y).
    # Keep enable asserted and reset deasserted; the external reset signal
    # drives the active-high asynchronous reset pin.
    for x, y in ((820, 270), (820, 410)):
        add_component(circuit, 0, "Constant", x, y, (("facing", "east"), ("value", "0x1")))

    # buttonCode, buttonValid, and current state form the PLA address.
    add_path(circuit, (100, 100), (340, 100), (340, 210), (380, 210))
    add_path(circuit, (100, 160), (360, 160), (360, 220), (380, 220))
    add_path(circuit, (380, 230), (400, 230), (850, 230), (850, 260))
    add_path(circuit, (400, 200), (460, 200), (460, 260), (520, 260))

    # State and command outputs return to their respective registers and pins.
    add_path(circuit, (850, 260), (1080, 260), (1080, 180), (1160, 180))
    add_path(circuit, (570, 260), (600, 260), (600, 300), (650, 300))
    # With this splitter mapping, the lower result nibble (command) leaves at
    # y=310 and the upper nibble (next state) leaves at y=320.
    add_path(circuit, (630, 310), (700, 310), (700, 400), (820, 400))
    add_path(circuit, (630, 320), (690, 320), (690, 260), (820, 260))
    add_path(circuit, (850, 400), (1040, 400), (1040, 360), (1160, 360))

    add_path(circuit, (100, 220), (160, 220))
    add_tunnel(circuit, 160, 220, "C")
    add_path(circuit, (100, 280), (160, 280))
    add_tunnel(circuit, 160, 280, "R")
    # Move register control labels away from the register symbols. The wires
    # still terminate at the same clock/reset pins; this is a layout-only edit.
    add_path(circuit, (830, 280), (720, 280))
    add_tunnel(circuit, 720, 280, "C")
    add_path(circuit, (840, 280), (840, 320), (740, 320))
    add_tunnel(circuit, 740, 320, "R")
    add_path(circuit, (830, 420), (720, 420))
    add_tunnel(circuit, 720, 420, "C")
    add_path(circuit, (840, 420), (840, 460), (740, 460))
    add_tunnel(circuit, 740, 460, "R")

    labels = (
        (100, 40, "Управляющий автомат варианта 45"),
        (100, 450, "buttonValid задаёт одиночное событие; код кнопок: a=00, b=01, c=10, d=11."),
        (100, 480, "Состояние хранится в 4-разрядном регистре; начальное состояние — S0."),
        (100, 510, "PLA вычисляет следующее состояние и код микрокоманды по таблице переходов."),
        (100, 540, "Регистр срабатывает по фронту C (clk); R задаёт сброс, command длится один такт."),
    )
    for x, y, text in labels:
        add_component(
            circuit,
            9,
            "Text",
            x,
            y,
            (("color", "#234452"), ("font", "SansSerif plain 14"), ("text", text)),
        )


def build_transition_test_sheet(root, rows):
    circuit = add_circuit(root, "TransitionTable")
    add_pin(circuit, 100, 120, "address", "input", width=7)
    add_pin(circuit, 600, 120, "nextStateAndCommand", "output", width=8, radix="16")
    add_pla(circuit, 350, 120, rows)
    add_wire(circuit, (100, 120), (350, 120))
    add_wire(circuit, (400, 120), (600, 120))


def digit_step_rows(modulus):
    """Truth table for a modulo digit: address is {advance, digit[3:0]}."""
    rows = []
    for advance in range(2):
        for digit in range(16):
            if digit >= modulus:
                following = 0
            elif advance:
                following = (digit + 1) % modulus
            else:
                following = digit
            rows.append((f"{advance:01b}{digit:04b}", f"{following:04b}"))
    return rows


def build_digit_step(root, modulus):
    """Add a testable, combinational BCD digit stepper for one radix."""
    name = f"DigitStep{modulus}"
    circuit = add_circuit(root, name)
    add_pin(circuit, 100, 140, "advanceAndDigit", "input", width=5)
    add_pin(circuit, 600, 140, "nextDigit", "output", width=4)
    rows = digit_step_rows(modulus)
    add_pla(circuit, 350, 140, rows, input_width=5, output_width=4)
    add_wire(circuit, (100, 140), (350, 140))
    add_wire(circuit, (400, 140), (600, 140))


def digit_step_test(modulus):
    rows = ["advanceAndDigit[5] nextDigit[4]"]
    for advance in range(2):
        for digit in range(16):
            following = 0 if digit >= modulus else (
                (digit + 1) % modulus if advance else digit
            )
            rows.append(f"{advance:01b}{digit:04b} {following:04b}")
    return rows


TIME_DIGITS = (
    ("second_units", 10),
    ("second_tens", 6),
    ("minute_units", 10),
    ("minute_tens", 6),
    ("hour_units", 10),
    ("hour_tens", 3),
)


def stepper_rows(modulus):
    """Map {advance,digit} to {carry,next_digit} for one clock digit."""
    rows = []
    for advance in range(2):
        for digit in range(16):
            if digit >= modulus:
                next_digit, carry = 0, 0
            elif advance:
                next_digit = (digit + 1) % modulus
                carry = int(digit == modulus - 1)
            else:
                next_digit, carry = digit, 0
            rows.append((f"{advance:01b}{digit:04b}", f"{carry:01b}{next_digit:04b}"))
    return rows


def hour_units_stepper_rows():
    """Special 24-hour units stepper: 23 rolls directly to 00."""
    rows = []
    for advance in range(2):
        for tens in range(16):
            for units in range(16):
                valid = tens < 3 and units < 10 and (tens < 2 or units < 4)
                roll_day = advance and tens == 2 and units == 3
                if not valid:
                    next_units, carry = 0, 0
                elif roll_day:
                    next_units, carry = 0, 1
                elif advance:
                    next_units = (units + 1) % 10
                    carry = int(units == 9)
                else:
                    next_units, carry = units, 0
                address = f"{advance:01b}{tens:04b}{units:04b}"
                rows.append((address, f"{carry:01b}{next_units:04b}"))
    return rows


def split_stepper_rows(rows):
    """Split combined {carry,next} results into separate 1-bit/4-bit PLAs."""
    return (
        [(address, result[1:]) for address, result in rows],
        [(address, result[0]) for address, result in rows],
    )


def build_hour_units_stepper(root):
    """Expose the 24-hour unit-hour logic as a separately testable sheet."""
    circuit = add_circuit(root, "HourUnitsStep")
    add_pin(circuit, 100, 140, "advanceTensAndUnits", "input", width=9)
    next_rows, carry_table = split_stepper_rows(hour_units_stepper_rows())
    add_pla(circuit, 350, 140, next_rows, input_width=9, output_width=4)
    add_pla(circuit, 350, 240, carry_table, input_width=9, output_width=1)
    add_path(circuit, (100, 140), (350, 140))
    add_path(circuit, (100, 140), (200, 140), (200, 240), (350, 240))
    add_pin(circuit, 600, 140, "nextHourUnits", "output", width=4)
    add_pin(circuit, 600, 240, "carryToHourTens", "output")
    add_path(circuit, (400, 140), (600, 140))
    add_path(circuit, (400, 240), (600, 240))


def hour_units_step_test():
    rows = ["advanceTensAndUnits[9] nextHourUnits[4] carryToHourTens"]
    for advance in range(2):
        for tens in range(16):
            for units in range(16):
                valid = tens < 3 and units < 10 and (tens < 2 or units < 4)
                roll_day = advance and tens == 2 and units == 3
                if not valid:
                    next_units, carry = 0, 0
                elif roll_day:
                    next_units, carry = 0, 1
                elif advance:
                    next_units = (units + 1) % 10
                    carry = int(units == 9)
                else:
                    next_units, carry = units, 0
                rows.append(f"{advance}{tens:04b}{units:04b} {next_units:04b} {carry}")
    return rows


def timekeeper_test_rows():
    """Check all 86,400 one-second steps through the 24-hour rollover."""
    rows = [
        "clk reset run second_units[4] second_tens[4] minute_units[4] "
        "minute_tens[4] hour_units[4] hour_tens[4] <set> <seq>"
    ]
    sequence = 0

    def add_row(clock, reset, run, seconds):
        nonlocal sequence
        sequence += 1
        hours = (seconds // 3600) % 24
        minutes = (seconds // 60) % 60
        seconds %= 60
        digits = (
            seconds % 10, seconds // 10, minutes % 10,
            minutes // 10, hours % 10, hours // 10,
        )
        rows.append(
            f"{clock} {reset} {run} "
            + " ".join(f"{digit:04b}" for digit in digits)
            + f" 1 {sequence}"
        )

    add_row(0, 1, 0, 0)
    add_row(0, 0, 1, 0)
    for seconds in range(1, 86401):
        add_row(0, 0, 1, seconds - 1)
        add_row(1, 0, 1, seconds)
    add_row(0, 0, 0, 0)
    add_row(1, 0, 0, 0)
    return rows


def system_core_test_rows():
    """Exercise the approved FSM together with staged time editing and stopwatch."""
    rows = [
        "clk reset buttonCode[2] buttonValid secondTick second_units[4] second_tens[4] "
        "minute_units[4] minute_tens[4] hour_units[4] hour_tens[4] "
        "state[4] command[4] zone_hour_units[4] zone_hour_tens[4] running "
        "editor_hour_tens[4] editor_hour_units[4] editor_minute_tens[4] "
        "editor_minute_units[4] "
        "sw_second_units[4] sw_second_tens[4] sw_minute_units[4] "
        "sw_minute_tens[4] sw_hour_units[4] sw_hour_tens[4] stopwatch_running "
        "alarm_minute_units[4] alarm_minute_tens[4] "
        "alarm_hour_units[4] alarm_hour_tens[4] alarm_enabled alarm_melody[2] "
        "alarm_melody_number[4] alarm_active quarter_signal buzzer "
        "<set> <seq>"
    ]
    sequence = 0
    state, command, stopped, elapsed = 0, 0, 0, 0
    zone_offset = 0
    sound_armed = False
    stopwatch_active, stopwatch_elapsed = 0, 0
    editor = {"hour_tens": 0, "hour_units": 0,
              "minute_tens": 0, "minute_units": 0}
    alarm_enabled, alarm_hour, alarm_minute, alarm_melody = 0, 0, 0, 0

    def digit_outputs(seconds):
        hours = (seconds // 3600) % 24
        minutes = (seconds // 60) % 60
        second = seconds % 60
        return (second % 10, second // 10, minutes % 10,
                minutes // 10, hours % 10, hours // 10)

    def write(clock, reset, code, valid, second_tick=1):
        nonlocal sequence
        sequence += 1
        outputs = digit_outputs(elapsed)
        main_hour = (elapsed // 3600) % 24
        zone_hour = (main_hour + zone_offset) % 24
        zone_digits = (zone_hour % 10, zone_hour // 10)
        sw_outputs = digit_outputs(stopwatch_elapsed)
        editor_fields = (editor["hour_tens"], editor["hour_units"],
                         editor["minute_tens"], editor["minute_units"])
        alarm_fields = (alarm_minute % 10, alarm_minute // 10,
                        alarm_hour % 10, alarm_hour // 10)
        main_hour = (elapsed // 3600) % 24
        main_minute = (elapsed // 60) % 60
        main_second = elapsed % 60
        alarm_active = int(alarm_enabled and main_hour == alarm_hour and
                           main_minute == alarm_minute and main_second == 0)
        quarter_signal = int(sound_armed and not stopped and main_second == 0
                             and main_minute in (0, 15, 30, 45))
        melody_number = alarm_melody + 1
        wide_fields = (*outputs, state, command, *zone_digits, 1 - stopped,
                       *editor_fields, *sw_outputs, stopwatch_active,
                       *alarm_fields, alarm_enabled, alarm_melody, melody_number,
                       alarm_active, quarter_signal,
                       int(alarm_active or quarter_signal))
        field_widths = (
            *(4 for _ in range(6)), 4, 4, 4, 4, 1,
            *(4 for _ in range(4)), *(4 for _ in range(6)), 1,
            *(4 for _ in range(4)), 1, 2, 4, 1, 1, 1,
        )
        rows.append(
            f"{clock} {reset} {code:02b} {valid} {second_tick} "
            + " ".join(f"{value:0{width}b}" for value, width in zip(wide_fields, field_widths))
            + f" 1 {sequence}"
        )

    command_source = 0
    write(0, 1, 0, 0)
    write(0, 0, 0, 0)

    def edge(valid=0, code=0, second_tick=1):
        nonlocal state, command, stopped, elapsed, zone_offset, sound_armed
        nonlocal command_source
        nonlocal stopwatch_active, stopwatch_elapsed
        nonlocal alarm_enabled, alarm_hour, alarm_minute, alarm_melody
        write(0, 0, code, valid, second_tick)
        sound_armed = sound_armed or bool(second_tick)
        previous_state = state
        previous_command = command
        previous_stopped = stopped
        previous_sw_active = stopwatch_active
        if previous_command == 1:
            _, _, minute_units, minute_tens, hour_units, hour_tens = digit_outputs(elapsed)
            editor.update(hour_tens=hour_tens, hour_units=hour_units,
                          minute_tens=minute_tens, minute_units=minute_units)
        elif previous_command == 2:
            if previous_state == 2:
                editor["hour_tens"] = (editor["hour_tens"] + 1) % 3
            elif previous_state == 3:
                limit = 4 if editor["hour_tens"] == 2 else 10
                editor["hour_units"] = (editor["hour_units"] + 1) % limit
            elif previous_state == 6:
                editor["minute_tens"] = (editor["minute_tens"] + 1) % 6
            elif previous_state == 7:
                editor["minute_units"] = (editor["minute_units"] + 1) % 10
        elif previous_command == 9:
            if previous_state == 12:
                alarm_hour = (alarm_hour + 1) % 24
            elif previous_state == 13:
                alarm_minute = (alarm_minute + 1) % 60
        elif previous_command == 10:
            alarm_melody = (alarm_melody + 1) % 3

        if second_tick and previous_sw_active and previous_command != 5:
            stopwatch_elapsed = (stopwatch_elapsed + 1) % 86400
        if previous_command == 5:
            stopwatch_elapsed = 0
        if previous_command == 11:
            zone_offset = (zone_offset + 1) % 24
        if previous_command == 8:
            alarm_enabled ^= 1
        if previous_command == 3 or (previous_command == 4 and command_source == 5):
            hours = editor["hour_tens"] * 10 + editor["hour_units"]
            minutes = editor["minute_tens"] * 10 + editor["minute_units"]
            elapsed = (hours * 3600 + minutes * 60) % 86400
        elif second_tick and not previous_stopped:
            elapsed = (elapsed + 1) % 86400
        if previous_command == 3:
            stopped = 1
        elif previous_command == 4:
            stopped = 0
        command_source = previous_state
        if valid:
            state, command = TRANSITIONS[state][code]
        else:
            command = 0
        if command == 3 or (command == 4 and command_source == 5):
            elapsed = (elapsed // 60) * 60
        if previous_command == 6:
            stopwatch_active = 1
        elif previous_command in (5, 7):
            stopwatch_active = 0
        if command == 5:
            stopwatch_elapsed = 0
        write(1, 0, code, valid, second_tick)

    def press(button, second_tick=1):
        edge(1, BUTTON_CODE[button], second_tick)
        edge(0, 0, second_tick)

    # Button commands on fast edges must not advance the time.
    press("b", second_tick=0)
    press("a", second_tick=0)
    # Exercise the second timezone, then change minutes, stop, and resume.
    press("b")
    press("b")
    press("a")
    for button in ("a", "b", "a", "b", "a", "b", "a", "b", "a"):
        press(button)
    edge()
    edge()
    press("a")
    edge()
    edge()
    # Reset, start, pause, continue, and reset the independent stopwatch.
    press("c")
    press("b")
    edge()
    edge()
    press("b")
    edge()
    press("b")
    edge()
    press("c")
    edge()
    press("c")
    press("c", second_tick=0)
    press("b", second_tick=0)
    edge(second_tick=1)
    # Returning from a running stopwatch must preserve the main time.
    press("a", second_tick=0)
    # Configure the alarm through its approved S11-S14 route.
    press("d")
    press("b")
    press("a")
    press("a")
    press("b")
    press("a")
    press("b")
    press("a")
    return rows


def build_timekeeper(root):
    """Build six registered BCD digits with a ripple carry and 24h rollover."""
    circuit = add_circuit(root, "Timekeeper", frequency=1.0)
    add_pin(circuit, 100, 100, "clk", "input")
    add_pin(circuit, 100, 160, "reset", "input")
    add_pin(circuit, 410, 100, "run", "input")
    add_path(circuit, (100, 100), (160, 100))
    add_tunnel(circuit, 160, 100, "TK_CLK")
    add_path(circuit, (100, 160), (160, 160))
    add_tunnel(circuit, 160, 160, "TK_RESET")
    add_path(circuit, (410, 100), (490, 100))
    add_tunnel(circuit, 490, 100, "TK_RUN")

    first_y = 220
    row_step = 180
    for index, (label, modulus) in enumerate(TIME_DIGITS):
        y = first_y + index * row_step
        reg_x = 300
        add_component(
            circuit, 5, "Register", reg_x, y,
            (("width", 4), ("appearance", "classic"), ("trigger", "rising"),
             ("labelfont", "SansSerif plain 12")),
        )
        add_tunnel(circuit, reg_x - 20, y + 20, "TK_CLK")
        add_tunnel(circuit, reg_x - 10, y + 20, "TK_RESET")
        add_tunnel(circuit, reg_x - 30, y + 10, "TK_RUN")

        current = f"TK_{label.upper()}"
        next_value = f"TK_NEXT_{label.upper()}"
        carry = f"TK_CARRY_{label.upper()}"
        add_path(circuit, (reg_x, y), (480, y))
        add_tunnel(circuit, 480, y, current, width=4)

        # Bundle the current digit and its advance condition into the PLA address.
        splitter_x = 700
        is_hour_units = label == "hour_units"
        if is_hour_units:
            splitter_attrs = (
                ("incoming", 9), ("fanout", 3), ("facing", "west"), ("spacing", 1),
                ("bit0", 0), ("bit1", 0), ("bit2", 0), ("bit3", 0),
                ("bit4", 1), ("bit5", 1), ("bit6", 1), ("bit7", 1), ("bit8", 2),
            )
        else:
            splitter_attrs = (
                ("incoming", 5), ("fanout", 2), ("facing", "west"), ("spacing", 1),
                ("bit0", 0), ("bit1", 0), ("bit2", 0), ("bit3", 0), ("bit4", 1),
            )
        add_component(
            circuit, 0, "Splitter", splitter_x, y, splitter_attrs,
        )
        add_tunnel(circuit, splitter_x - 20, y + 10, current, width=4)
        if index == 0:
            add_component(circuit, 0, "Constant", splitter_x - 100, y + 20,
                          (("facing", "east"), ("value", "0x1")))
            add_path(circuit, (splitter_x - 100, y + 20), (splitter_x - 20, y + 20))
        elif not is_hour_units:
            previous_carry = f"TK_CARRY_{TIME_DIGITS[index - 1][0].upper()}"
            add_tunnel(circuit, splitter_x - 20, y + 20, previous_carry)

        if is_hour_units:
            add_tunnel(circuit, splitter_x - 20, y + 20, "TK_HOUR_TENS", width=4)
            previous_carry = f"TK_CARRY_{TIME_DIGITS[index - 1][0].upper()}"
            add_tunnel(circuit, splitter_x - 20, y + 30, previous_carry)
            rows = hour_units_stepper_rows()
            in_width = 9
        else:
            rows = stepper_rows(modulus)
            in_width = 5

        next_rows, carry_table = split_stepper_rows(rows)
        pla_x = 950
        add_pla(circuit, pla_x, y, next_rows, input_width=in_width, output_width=4)
        add_path(circuit, (splitter_x, y), (pla_x, y))
        carry_y = y + 70
        add_pla(circuit, pla_x, carry_y, carry_table,
                input_width=in_width, output_width=1)
        add_path(circuit, (splitter_x, y), (850, y), (850, carry_y), (pla_x, carry_y))
        add_tunnel(circuit, pla_x + 50, y, next_value, width=4)
        add_tunnel(circuit, pla_x + 50, carry_y, carry)
        add_tunnel(circuit, reg_x - 30, y, next_value, width=4)
        add_tunnel(circuit, reg_x + 1050, y, current, width=4)
        add_path(circuit, (reg_x + 1050, y), (reg_x + 1100, y))
        add_pin(circuit, reg_x + 1100, y, label, "output", width=4, radix="16")


def run_control_rows():
    """Update a stored STOP flag from the Mealy start/stop commands."""
    rows = []
    for stopped in range(2):
        for command in range(16):
            following = 1 if command == 3 else 0 if command == 4 else stopped
            rows.append((f"{stopped}{command:04b}", f"{following}"))
    return rows


def command_decode_rows(command_number):
    return [(f"{value:04b}", f"{int(value == command_number)}")
            for value in range(16)]


def append_flag_pla(circuit, x, y, inputs, result_label, operation):
    """Combine named one-bit signals with a small PLA truth table."""
    width = len(inputs)
    add_component(
        circuit, 0, "Splitter", x, y,
        (("incoming", width), ("fanout", width), ("facing", "west"), ("spacing", 1),
         *((f"bit{bit}", width - 1 - bit) for bit in range(width))),
    )
    for index, signal in enumerate(inputs):
        add_tunnel(circuit, x - 20, y + 10 * (index + 1), signal)
    rows = []
    for code in range(1 << width):
        address = f"{code:0{width}b}"
        rows.append((address, str(int(operation(*(bit == "1" for bit in address))))))
    add_pla(circuit, x + 200, y, rows, input_width=width, output_width=1)
    add_wire(circuit, (x, y), (x + 200, y))
    add_tunnel(circuit, x + 250, y, result_label)


def append_two_flag_pla(circuit, x, y, left_label, right_label,
                        result_label, operation):
    append_flag_pla(circuit, x, y, (right_label, left_label), result_label, operation)


def edit_select_rows(selected_state):
    return [(f"{state:04b}", f"{int(state == selected_state)}")
            for state in range(16)]


def editor_step_rows(label):
    """Map load, one selected edit pulse, and current digits to a staged value."""
    rows = []
    if label == "hour_units":
        for tens in range(16):
            for load in range(2):
                for advance in range(2):
                    for current in range(16):
                        for source in range(16):
                            limit = 4 if tens == 2 else 10
                            valid_current = tens < 3 and current < limit
                            valid_source = source < 10
                            if load:
                                following = source if valid_source else 0
                            elif advance:
                                following = (current + 1) % limit if valid_current else 0
                            else:
                                following = current if valid_current else 0
                            address = f"{tens:04b}{load}{advance}{current:04b}{source:04b}"
                            rows.append((address, f"{following:04b}"))
        return rows, 14

    modulus = {"hour_tens": 3, "minute_tens": 6, "minute_units": 10}[label]
    for load in range(2):
        for advance in range(2):
            for current in range(16):
                for source in range(16):
                    if load:
                        following = source if source < modulus else 0
                    elif advance:
                        following = (current + 1) % modulus if current < modulus else 0
                    else:
                        following = current if current < modulus else 0
                    address = f"{load}{advance}{current:04b}{source:04b}"
                    rows.append((address, f"{following:04b}"))
    return rows, 10


def append_editor_bank(circuit):
    """Keep the editable HH:MM copy separate from the running clock registers."""
    row_info = (
        ("hour_tens", 9000, 2),
        ("hour_units", 9200, 3),
        ("minute_tens", 9400, 6),
        ("minute_units", 9600, 7),
    )
    for label, y, state in row_info:
        current = f"SYS_EDITOR_{label.upper()}"
        next_value = f"SYS_EDITOR_NEXT_{label.upper()}"
        advance = f"SYS_EDITOR_ADVANCE_{label.upper()}"
        rows, input_width = editor_step_rows(label)
        is_hour_units = label == "hour_units"

        add_component(circuit, 5, "Register", 300, y,
                      (("width", 4), ("appearance", "classic"), ("trigger", "rising")))
        add_tunnel(circuit, 270, y, next_value, width=4)
        add_component(circuit, 0, "Constant", 270, y + 10,
                      (("facing", "east"), ("value", "0x1")))
        add_tunnel(circuit, 280, y + 20, "TK_CLK")
        add_tunnel(circuit, 290, y + 20, "TK_RESET")
        add_path(circuit, (300, y), (480, y))
        add_tunnel(circuit, 480, y, current, width=4)

        if is_hour_units:
            splitter_bits = (
                ("incoming", 14), ("fanout", 5), ("facing", "west"), ("spacing", 1),
                *((f"bit{bit}", group) for group, last in ((0, 3), (1, 7), (2, 8), (3, 9), (4, 13))
                  for bit in range((0 if group == 0 else 4 if group == 1 else 8 if group == 2 else 9 if group == 3 else 10), last + 1)),
            )
        else:
            splitter_bits = (
                ("incoming", 10), ("fanout", 4), ("facing", "west"), ("spacing", 1),
                *((f"bit{bit}", group) for group, start, end in
                  ((0, 0, 3), (1, 4, 7), (2, 8, 8), (3, 9, 9))
                  for bit in range(start, end + 1)),
            )
        add_component(circuit, 0, "Splitter", 700, y, splitter_bits)
        add_tunnel(circuit, 680, y + 10, f"TK_{label.upper()}", width=4)
        add_tunnel(circuit, 680, y + 20, current, width=4)
        add_tunnel(circuit, 680, y + 30, advance)
        add_tunnel(circuit, 680, y + 40, "SYS_EDITOR_LOAD")
        if is_hour_units:
            add_tunnel(circuit, 680, y + 50, "SYS_EDITOR_HOUR_TENS", width=4)

        add_pla(circuit, 950, y, rows, input_width=input_width, output_width=4)
        add_path(circuit, (700, y), (950, y))
        add_tunnel(circuit, 1000, y, next_value, width=4)
        add_tunnel(circuit, 1400, y, current, width=4)
        add_path(circuit, (1400, y), (1500, y))
        add_pin(circuit, 1500, y, f"editor_{label}", "output", width=4, radix="16")


def append_main_load_muxes(circuit):
    """Select the normal BCD step or the staged edit value at the main registers."""
    row_y = {"minute_units": 580, "minute_tens": 760,
             "hour_units": 940, "hour_tens": 1120}
    for label, y in row_y.items():
        mux_x = 2600
        add_component(circuit, 2, "Multiplexer", mux_x, 500 + row_y[label] // 2,
                      (("width", 4), ("select", 1), ("enable", "false"), ("selloc", "bl")))
        mux_y = 500 + row_y[label] // 2
        add_tunnel(circuit, mux_x - 30, mux_y - 10, f"TK_NEXT_{label.upper()}", width=4)
        add_tunnel(circuit, mux_x - 30, mux_y + 10, f"SYS_EDITOR_{label.upper()}", width=4)
        add_tunnel(circuit, mux_x - 20, mux_y + 20, "SYS_EDIT_COMMIT")
        add_tunnel(circuit, mux_x, mux_y, f"SYS_MAIN_D_{label.upper()}", width=4)


def build_edit_controls(circuit):
    """Decode the unchanged controller outputs into editor load/save controls."""
    state_output = next(c for c in circuit.findall("comp")
                        if c.get("name") == "Pin" and
                        next((a.get("val") for a in c.findall("a")
                              if a.get("name") == "label"), "") == "state")
    state_x, state_y = (int(v) for v in state_output.get("loc")[1:-1].split(","))
    add_tunnel(circuit, state_x, state_y, "SYS_STATE", width=4)

    decode_x, decode_y = 2700, 1900
    add_pla(circuit, decode_x, decode_y, command_decode_rows(1),
            input_width=4, output_width=1)
    add_tunnel(circuit, decode_x, decode_y, "SYS_COMMAND", width=4)
    add_tunnel(circuit, decode_x + 50, decode_y, "SYS_EDITOR_LOAD")

    advance_targets = ((2, "HOUR_TENS"), (3, "HOUR_UNITS"),
                       (6, "MINUTE_TENS"), (7, "MINUTE_UNITS"))
    for index, (state, name) in enumerate(advance_targets):
        y = decode_y + 100 + index * 120
        add_pla(circuit, decode_x, y, command_decode_rows(2),
                input_width=4, output_width=1)
        add_tunnel(circuit, decode_x, y, "SYS_COMMAND", width=4)
        command_flag = f"SYS_EDITOR_COMMAND_{name}"
        add_tunnel(circuit, decode_x + 50, y, command_flag)
        add_pla(circuit, decode_x, y + 40, edit_select_rows(state),
                input_width=4, output_width=1)
        add_tunnel(circuit, decode_x, y + 40, "SYS_STATE", width=4)
        state_flag = f"SYS_EDITOR_STATE_{name}"
        add_tunnel(circuit, decode_x + 50, y + 40, state_flag)
        append_two_flag_pla(circuit, 3100, y, command_flag, state_flag,
                            f"SYS_EDITOR_ADVANCE_{name}", lambda a, b: a and b)

    # z4 also leaves the stopwatch and resumes a stopped clock. Only the
    # transition from S5 uses it to save the editor registers.
    commit_x, commit_y = 2700, 2450
    add_component(circuit, 0, "Splitter", commit_x, commit_y,
                  (("incoming", 8), ("fanout", 2), ("facing", "west"), ("spacing", 1),
                   *((f"bit{bit}", bit // 4) for bit in range(8))))
    add_tunnel(circuit, commit_x - 20, commit_y + 10, "SYS_COMMAND", width=4)
    add_tunnel(circuit, commit_x - 20, commit_y + 20, "SYS_PREVIOUS_STATE", width=4)
    commit_rows = [(f"{state:04b}{command:04b}", str(int(command == 3 or
                    (command == 4 and state == 5))))
                   for state in range(16) for command in range(16)]
    add_pla(circuit, 2900, commit_y, commit_rows, input_width=8, output_width=1)
    add_wire(circuit, (commit_x, commit_y), (2900, commit_y))
    add_tunnel(circuit, 2950, commit_y, "SYS_EDIT_COMMIT")

    append_flag_pla(circuit, 3000, 2500, ("SYS_EDIT_COMMIT", "TK_RESET"),
                    "SYS_SECOND_RESET", lambda commit, reset: commit or reset)
    for y in (240, 420):
        reset_tunnel = next(
            c for c in circuit.findall("comp")
            if c.get("name") == "Tunnel" and c.get("loc") == f"(290,{y})"
        )
        for attr in reset_tunnel.findall("a"):
            if attr.get("name") == "label":
                attr.set("val", "SYS_SECOND_RESET")

    append_flag_pla(circuit, 3200, 2600, ("CORE_RUN", "SECOND_TICK", "SYS_EDIT_COMMIT"),
                    "SYS_MAIN_ENABLE", lambda run, second, commit: (run and second) or commit)
    append_editor_bank(circuit)


def stopwatch_active_rows():
    rows = []
    for active in range(2):
        for command in range(16):
            following = 1 if command == 6 else 0 if command in (5, 7) else active
            rows.append((f"{active}{command:04b}", f"{following}"))
    return rows


def stopwatch_reset_rows():
    rows = []
    for reset in range(2):
        for command in range(16):
            rows.append((f"{reset}{command:04b}", f"{int(reset or command == 5)}"))
    return rows


def append_stopwatch(circuit, source_circuit):
    """Clone the tested clock bank and give it independent run/reset control."""
    y_offset = 4000
    ignored_inputs = {"clk", "reset", "run"}
    output_map = {
        name: f"sw_{name}"
        for name, _radix in TIME_DIGITS
    }
    for element in list(source_circuit):
        if element.tag not in ("comp", "wire"):
            continue
        clone = deepcopy(element)
        if clone.tag == "comp":
            x, y = (int(v) for v in clone.get("loc")[1:-1].split(","))
            clone.set("loc", f"({x},{y + y_offset})")
            if clone.get("name") == "Pin":
                label_attr = next((a for a in clone.findall("a") if a.get("name") == "label"), None)
                if label_attr is not None:
                    if label_attr.get("val") in ignored_inputs:
                        continue
                    label_attr.set("val", output_map.get(label_attr.get("val"), label_attr.get("val")))
            if clone.get("name") == "Tunnel":
                for attr in clone.findall("a"):
                    if attr.get("name") != "label":
                        continue
                    label = attr.get("val")
                    if label == "TK_CLK":
                        continue
                    if label == "TK_RESET":
                        attr.set("val", "SYS_SW_RESET")
                    elif label == "TK_RUN":
                        attr.set("val", "SYS_SW_TICK")
                    elif label.startswith("TK_"):
                        attr.set("val", "SW_" + label[3:])
        elif clone.tag == "wire":
            for endpoint in ("from", "to"):
                x, y = (int(v) for v in clone.get(endpoint)[1:-1].split(","))
                clone.set(endpoint, f"({x},{y + y_offset})")
        circuit.append(clone)

    add_component(circuit, 5, "Register", 1500, 6200,
                  (("width", 1), ("appearance", "classic"), ("trigger", "rising")))
    add_component(circuit, 0, "Constant", 1470, 6210,
                  (("facing", "east"), ("value", "0x1")))
    add_tunnel(circuit, 1470, 6200, "SYS_SW_ACTIVE_NEXT")
    add_tunnel(circuit, 1480, 6220, "TK_CLK")
    add_tunnel(circuit, 1490, 6220, "TK_RESET")
    add_tunnel(circuit, 1500, 6200, "SYS_SW_ACTIVE")

    add_component(circuit, 0, "Splitter", 2000, 6200,
                  (("incoming", 5), ("fanout", 2), ("facing", "west"),
                   ("spacing", 1), ("bit0", 0), ("bit1", 0),
                   ("bit2", 0), ("bit3", 0), ("bit4", 1)))
    add_tunnel(circuit, 1980, 6210, "SYS_COMMAND", width=4)
    add_tunnel(circuit, 1980, 6220, "SYS_SW_ACTIVE")
    add_pla(circuit, 2200, 6200, stopwatch_active_rows(),
            input_width=5, output_width=1)
    add_path(circuit, (2000, 6200), (2200, 6200))
    add_tunnel(circuit, 2250, 6200, "SYS_SW_ACTIVE_NEXT")

    add_component(circuit, 0, "Splitter", 2000, 6400,
                  (("incoming", 5), ("fanout", 2), ("facing", "west"),
                   ("spacing", 1), ("bit0", 0), ("bit1", 0),
                   ("bit2", 0), ("bit3", 0), ("bit4", 1)))
    add_tunnel(circuit, 1980, 6410, "SYS_COMMAND", width=4)
    add_tunnel(circuit, 1980, 6420, "TK_RESET")
    add_pla(circuit, 2200, 6400, stopwatch_reset_rows(),
            input_width=5, output_width=1)
    add_path(circuit, (2000, 6400), (2200, 6400))
    add_tunnel(circuit, 2250, 6400, "SYS_SW_RESET")

    append_flag_pla(circuit, 2600, 6200, ("SYS_SW_ACTIVE", "SECOND_TICK"),
                    "SYS_SW_TICK", lambda active, second: active and second)

    add_pin(circuit, 2400, 6280, "stopwatch_running", "output")
    add_tunnel(circuit, 2350, 6280, "SYS_SW_ACTIVE")
    add_wire(circuit, (2350, 6280), (2400, 6280))


def append_alarm_digit_bank(circuit, source_circuit):
    """Clone the four BCD digit rows with modulo-24 and modulo-60 carry logic."""
    row_map = {
        "minute_units": (580, "alarm_minute_units"),
        "minute_tens": (760, "alarm_minute_tens"),
        "hour_units": (940, "alarm_hour_units"),
        "hour_tens": (1120, "alarm_hour_tens"),
    }
    y_offset = 10000
    for row_name, (row_y, output_name) in row_map.items():
        for element in list(source_circuit):
            if element.tag == "comp":
                _, y = (int(v) for v in element.get("loc")[1:-1].split(","))
                if not row_y <= y <= row_y + 70:
                    continue
            elif element.tag == "wire":
                points = [tuple(int(v) for v in element.get(endpoint)[1:-1].split(","))
                          for endpoint in ("from", "to")]
                if not all(row_y <= point[1] <= row_y + 70 for point in points):
                    continue
            else:
                continue

            clone = deepcopy(element)
            if clone.tag == "comp":
                x, y = (int(v) for v in clone.get("loc")[1:-1].split(","))
                clone.set("loc", f"({x},{y + y_offset})")
                if clone.get("name") == "Pin":
                    for attr in clone.findall("a"):
                        if attr.get("name") == "label" and attr.get("val") == row_name:
                            attr.set("val", output_name)
                if clone.get("name") == "Tunnel":
                    for attr in clone.findall("a"):
                        if attr.get("name") != "label":
                            continue
                        label = attr.get("val")
                        if label == "TK_RUN":
                            attr.set("val", "ALARM_RUN")
                        elif row_name == "minute_units" and label == "TK_CARRY_SECOND_TENS":
                            attr.set("val", "ALARM_EDIT_MINUTES")
                        elif row_name == "hour_units" and label == "TK_CARRY_MINUTE_TENS":
                            attr.set("val", "ALARM_EDIT_HOURS")
                        elif row_name == "hour_units" and label == "TK_HOUR_TENS":
                            attr.set("val", "ALARM_HOUR_TENS")
                        elif label.startswith("TK_") and any(
                            digit in label for digit in
                            ("MINUTE_UNITS", "MINUTE_TENS", "HOUR_UNITS", "HOUR_TENS")
                        ):
                            attr.set("val", "ALARM_" + label[3:])
            else:
                for endpoint in ("from", "to"):
                    x, y = (int(v) for v in clone.get(endpoint)[1:-1].split(","))
                    clone.set(endpoint, f"({x},{y + y_offset})")
            circuit.append(clone)

        add_component(circuit, 0, "Constant", 270, row_y + y_offset + 10,
                      (("facing", "east"), ("value", "0x1")))


def alarm_toggle_rows():
    return [
        (f"{state:04b}{command:04b}{enabled}",
         str(enabled ^ int(state == 11 and command == 8)))
        for state in range(16)
        for command in range(16)
        for enabled in range(2)
    ]


def alarm_melody_rows():
    rows = []
    for advance in range(2):
        for melody in range(4):
            following = (melody + 1) % 3 if advance and melody < 3 else melody
            if melody >= 3:
                following = 0
            rows.append((f"{melody:02b}{advance}", f"{following:02b}"))
    return rows


def melody_tone_rows():
    patterns = (
        (440, 440, 554, 440, 440, 554, 659, 554),
        (659, 554, 659, 784, 659, 554, 440, 554),
        (440, 554, 659, 784, 880, 784, 659, 554),
    )
    rows = []
    for melody in range(4):
        pattern = patterns[melody] if melody < 3 else patterns[0]
        for step, frequency in enumerate(pattern):
            rows.append((f"{melody:02b}{step:03b}", f"1{frequency:014b}"))
    return rows


def build_melody_tone_sheet(root):
    circuit = add_circuit(root, "MelodyTone")
    add_pin(circuit, 100, 140, "melodyAndStep", "input", width=5)
    add_pla(circuit, 350, 140, melody_tone_rows(), input_width=5, output_width=15)
    add_component(circuit, 0, "Splitter", 450, 140,
                  (("incoming", 15), ("fanout", 2), ("facing", "west"),
                   ("spacing", 1), *((f"bit{bit}", 0 if bit < 14 else 1)
                                      for bit in range(15))))
    add_pin(circuit, 650, 150, "frequency", "output", width=14)
    add_pin(circuit, 650, 160, "toneEnabled", "output")
    add_wire(circuit, (100, 140), (350, 140))
    add_wire(circuit, (400, 140), (450, 140))
    add_wire(circuit, (430, 150), (650, 150))
    add_wire(circuit, (430, 160), (650, 160))


def melody_tone_test_rows():
    return ["melodyAndStep[5] frequency[14] toneEnabled"] + [
        f"{address} {result[1:]} {result[0]}"
        for address, result in melody_tone_rows()
    ]


def bcd_equal_rows():
    return [
        (f"{left:04b}{right:04b}", str(int(left == right and left < 10)))
        for left in range(16) for right in range(16)
    ]


def alarm_minute_rows():
    return [
        (f"{tens:04b}{units:04b}",
         str(int(tens < 6 and units < 10 and tens * 10 + units in (0, 15, 30, 45))))
        for tens in range(16) for units in range(16)
    ]


def alarm_ring_next_rows():
    rows = []
    for trigger in range(2):
        for ringing in range(2):
            for clear in range(2):
                rows.append((f"{clear}{ringing}{trigger}",
                             str(int((trigger or ringing) and not clear))))
    return rows


def alarm_note_step_rows():
    return [
        (f"{ringing}{step:03b}",
         f"{((step + 1) % 8) if ringing else 0:03b}")
        for ringing in range(2) for step in range(8)
    ]


def build_alarm_note_step_sheet(root):
    circuit = add_circuit(root, "AlarmNoteStep")
    add_pin(circuit, 100, 140, "ringingAndStep", "input", width=4)
    add_pla(circuit, 350, 140, alarm_note_step_rows(), input_width=4, output_width=3)
    add_pin(circuit, 600, 140, "nextStep", "output", width=3)
    add_wire(circuit, (100, 140), (350, 140))
    add_wire(circuit, (400, 140), (600, 140))


def alarm_note_step_test_rows():
    rows = ["ringingAndStep[4] nextStep[3]"]
    for ringing in range(2):
        for step in range(8):
            following = (step + 1) % 8 if ringing else 0
            rows.append(f"{ringing}{step:03b} {following:03b}")
    return rows


def append_alarm_status_logic(circuit, timed=False):
    """Compare alarm time and generate quarter-hour and combined sound signals."""
    matches = []
    for index, (digit, y) in enumerate((("HOUR_UNITS", 8100), ("HOUR_TENS", 8220),
                                        ("MINUTE_UNITS", 8340), ("MINUTE_TENS", 8460))):
        output = f"ALARM_MATCH_{index}"
        add_component(circuit, 0, "Splitter", 2200, y,
                      (("incoming", 8), ("fanout", 2), ("facing", "west"), ("spacing", 1),
                       ("bit0", 0), ("bit1", 0), ("bit2", 0), ("bit3", 0),
                       ("bit4", 1), ("bit5", 1), ("bit6", 1), ("bit7", 1)))
        add_tunnel(circuit, 2180, y + 10, f"TK_{digit}", width=4)
        add_tunnel(circuit, 2180, y + 20, f"ALARM_{digit}", width=4)
        add_pla(circuit, 2450, y, bcd_equal_rows(), input_width=8, output_width=1)
        add_path(circuit, (2200, y), (2450, y))
        add_tunnel(circuit, 2500, y, output)
        matches.append(output)

    previous_match = matches[0]
    for index in range(1, 4):
        chain = f"ALARM_MATCH_CHAIN_{index}"
        append_two_flag_pla(circuit, 2800, 8100 + index * 90,
                            previous_match, matches[index], chain,
                            lambda a, b: a and b)
        previous_match = chain
    add_component(circuit, 0, "Splitter", 2200, 8580,
                  (("incoming", 8), ("fanout", 2), ("facing", "west"), ("spacing", 1),
                   ("bit0", 0), ("bit1", 0), ("bit2", 0), ("bit3", 0),
                   ("bit4", 1), ("bit5", 1), ("bit6", 1), ("bit7", 1)))
    add_tunnel(circuit, 2180, 8590, "TK_SECOND_UNITS", width=4)
    add_tunnel(circuit, 2180, 8600, "TK_SECOND_TENS", width=4)
    add_pla(circuit, 2450, 8580, seconds_zero_rows(), input_width=8, output_width=1)
    add_path(circuit, (2200, 8580), (2450, 8580))
    add_tunnel(circuit, 2500, 8580, "ALARM_SECONDS_ZERO")
    append_two_flag_pla(circuit, 3300, 8400, previous_match, "ALARM_SECONDS_ZERO",
                        "ALARM_AT_SET_TIME", lambda a, b: a and b)
    append_two_flag_pla(circuit, 3700, 8400, "SYS_ALARM_ENABLED", "ALARM_AT_SET_TIME",
                        "SYS_ALARM_TRIGGER", lambda a, b: a and b)

    add_pla(circuit, 4000, 8400, command_decode_rows(8), input_width=4, output_width=1)
    add_tunnel(circuit, 4000, 8400, "SYS_COMMAND", width=4)
    add_tunnel(circuit, 4050, 8400, "ALARM_Z8_COMMAND")
    add_pla(circuit, 4000, 8520, edit_select_rows(11), input_width=4, output_width=1)
    add_tunnel(circuit, 4000, 8520, "SYS_STATE", width=4)
    add_tunnel(circuit, 4050, 8520, "ALARM_Z8_STATE")
    append_two_flag_pla(circuit, 4300, 8400, "ALARM_Z8_COMMAND", "ALARM_Z8_STATE",
                        "SYS_ALARM_CLEAR", lambda a, b: a and b)
    add_component(circuit, 0, "Splitter", 4700, 8400,
                  (("incoming", 3), ("fanout", 3), ("facing", "west"),
                   ("spacing", 1), ("bit0", 0), ("bit1", 1), ("bit2", 2)))
    add_tunnel(circuit, 4680, 8410, "SYS_ALARM_TRIGGER")
    add_tunnel(circuit, 4680, 8420, "SYS_ALARM_ACTIVE")
    add_tunnel(circuit, 4680, 8430, "SYS_ALARM_CLEAR")
    add_pla(circuit, 4950, 8400, alarm_ring_next_rows(),
            input_width=3, output_width=1)
    add_path(circuit, (4700, 8400), (4950, 8400))
    add_tunnel(circuit, 5000, 8400, "SYS_ALARM_RINGING_NEXT")
    add_component(circuit, 5, "Register", 5300, 8400,
                  (("width", 1), ("appearance", "classic"), ("trigger", "rising")))
    add_tunnel(circuit, 5270, 8400, "SYS_ALARM_RINGING_NEXT")
    add_component(circuit, 0, "Constant", 5270, 8410,
                  (("facing", "east"), ("value", "0x1")))
    add_tunnel(circuit, 5280, 8420, "TK_CLK")
    add_tunnel(circuit, 5290, 8420, "TK_RESET")
    add_tunnel(circuit, 5300, 8400, "SYS_ALARM_ACTIVE")

    # Advance one melody note per second while the alarm remains active.
    add_component(circuit, 0, "Splitter", 5700, 8400,
                  (("incoming", 4), ("fanout", 2), ("facing", "west"),
                   ("spacing", 1), ("bit0", 0), ("bit1", 0),
                   ("bit2", 0), ("bit3", 1)))
    add_tunnel(circuit, 5680, 8410, "SYS_ALARM_NOTE_STEP", width=3)
    add_tunnel(circuit, 5680, 8420, "SYS_ALARM_ACTIVE")
    add_pla(circuit, 5950, 8400, alarm_note_step_rows(),
            input_width=4, output_width=3)
    add_path(circuit, (5700, 8400), (5950, 8400))
    add_tunnel(circuit, 6000, 8400, "SYS_ALARM_NOTE_STEP_NEXT", width=3)
    add_component(circuit, 5, "Register", 6300, 8400,
                  (("width", 3), ("appearance", "classic"), ("trigger", "rising")))
    add_tunnel(circuit, 6270, 8400, "SYS_ALARM_NOTE_STEP_NEXT", width=3)
    if timed:
        add_tunnel(circuit, 6270, 8410, "SYS_ALARM_NOTE_TICK")
        append_flag_pla(circuit, 6000, 8250, ("SYS_ALARM_ACTIVE", "SECOND_TICK"),
                        "SYS_ALARM_NOTE_TICK", lambda active, second: not active or second)
    else:
        add_component(circuit, 0, "Constant", 6270, 8410,
                      (("facing", "east"), ("value", "0x1")))
    add_tunnel(circuit, 6280, 8420, "TK_CLK")
    add_tunnel(circuit, 6290, 8420, "TK_RESET")
    add_tunnel(circuit, 6300, 8400, "SYS_ALARM_NOTE_STEP", width=3)

    add_component(circuit, 0, "Splitter", 5700, 8600,
                  (("incoming", 5), ("fanout", 2), ("facing", "west"),
                   ("spacing", 1), ("bit0", 0), ("bit1", 0),
                   ("bit2", 0), ("bit3", 1), ("bit4", 1)))
    add_tunnel(circuit, 5680, 8610, "SYS_ALARM_NOTE_STEP", width=3)
    add_tunnel(circuit, 5680, 8620, "SYS_ALARM_MELODY", width=2)
    add_pla(circuit, 5950, 8600, melody_tone_rows(),
            input_width=5, output_width=15)
    add_path(circuit, (5700, 8600), (5950, 8600))
    add_component(circuit, 0, "Splitter", 6150, 8600,
                  (("incoming", 15), ("fanout", 2), ("facing", "west"),
                   ("spacing", 1), *((f"bit{bit}", 0 if bit < 14 else 1)
                                      for bit in range(15))))
    add_path(circuit, (6000, 8600), (6150, 8600))
    add_tunnel(circuit, 6130, 8610, "SYS_MELODY_FREQUENCY", width=14)
    add_tunnel(circuit, 6130, 8620, "SYS_MELODY_ENABLE")

    add_component(circuit, 0, "Splitter", 2200, 8800,
                  (("incoming", 8), ("fanout", 2), ("facing", "west"), ("spacing", 1),
                   ("bit0", 0), ("bit1", 0), ("bit2", 0), ("bit3", 0),
                   ("bit4", 1), ("bit5", 1), ("bit6", 1), ("bit7", 1)))
    add_tunnel(circuit, 2180, 8810, "TK_MINUTE_UNITS", width=4)
    add_tunnel(circuit, 2180, 8820, "TK_MINUTE_TENS", width=4)
    add_pla(circuit, 2450, 8800, alarm_minute_rows(), input_width=8, output_width=1)
    add_path(circuit, (2200, 8800), (2450, 8800))
    add_tunnel(circuit, 2500, 8800, "ALARM_QUARTER_MINUTE")
    quarter_inputs = ("ALARM_QUARTER_MINUTE", "ALARM_SECONDS_ZERO")
    if timed:
        # Do not start the Mac's audio output on the reset screen or leave it
        # active when the main clock stops at a quarter-hour boundary.
        add_component(circuit, 5, "Register", 2450, 9020,
                      (("width", 1), ("appearance", "classic"), ("trigger", "rising")))
        add_component(circuit, 0, "Constant", 2420, 9020, (("value", "0x1"),))
        add_tunnel(circuit, 2420, 9030, "SECOND_TICK")
        add_tunnel(circuit, 2430, 9040, "TK_CLK")
        add_tunnel(circuit, 2440, 9040, "TK_RESET")
        add_tunnel(circuit, 2450, 9020, "SYS_SOUND_ARMED")
        quarter_inputs += ("CORE_RUN", "SYS_SOUND_ARMED")
    append_flag_pla(circuit, 2900, 8800, quarter_inputs,
                    "SYS_QUARTER_SIGNAL", lambda *conditions: all(conditions))
    append_two_flag_pla(circuit, 6500, 8800, "SYS_ALARM_ACTIVE", "SYS_MELODY_ENABLE",
                        "SYS_ALARM_TONE_ACTIVE", lambda a, b: a and b)
    append_two_flag_pla(circuit, 6800, 8800, "SYS_ALARM_TONE_ACTIVE", "SYS_QUARTER_SIGNAL",
                        "SYS_BUZZER", lambda a, b: a or b)
    add_component(circuit, 2, "Multiplexer", 6800, 9000,
                  (("width", 14), ("select", 1), ("enable", "false"),
                   ("selloc", "bl")))
    add_tunnel(circuit, 6770, 8990, "SYS_MELODY_FREQUENCY", width=14)
    add_component(circuit, 0, "Constant", 6770, 9010,
                  (("facing", "east"), ("width", 14), ("value", "0x370")))
    add_tunnel(circuit, 6780, 9020, "SYS_QUARTER_SIGNAL")
    add_tunnel(circuit, 6800, 9000, "SYS_BUZZER_FREQUENCY", width=14)
    for label, y, signal in (("alarm_active", 9160, "SYS_ALARM_ACTIVE"),
                             ("quarter_signal", 9220, "SYS_QUARTER_SIGNAL"),
                             ("buzzer", 9280, "SYS_BUZZER")):
        add_tunnel(circuit, 3300, y, signal)
        add_pin(circuit, 3500, y, label, "output")
        add_wire(circuit, (3300, y), (3500, y))


def alert_logic_test_rows():
    input_labels = (
        "clk reset state[4] command[4] main_second_units[4] main_second_tens[4] "
        "main_minute_units[4] main_minute_tens[4] main_hour_units[4] main_hour_tens[4] "
        "alarm_minute_units[4] alarm_minute_tens[4] alarm_hour_units[4] "
        "alarm_hour_tens[4] alarm_enabled alarm_melody[2]"
    )
    rows = [input_labels + " alarm_active quarter_signal buzzer <set> <seq>"]
    sequence = 0

    def add_row(clock, reset, state, command, digits, enabled, expected, melody=0):
        nonlocal sequence
        sequence += 1
        formatted = [str(clock), str(reset), f"{state:04b}", f"{command:04b}"]
        formatted.extend(f"{value:04b}" for value in digits)
        formatted.extend((str(enabled), f"{melody:02b}",
                          *(str(value) for value in expected)))
        rows.append(" ".join(formatted) + f" 1 {sequence}")

    match = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    add_row(0, 1, 0, 0, match, 1, (0, 1, 1))
    add_row(0, 0, 0, 0, match, 1, (0, 1, 1))
    add_row(1, 0, 0, 0, match, 1, (1, 1, 1))
    one_second = (1, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    add_row(0, 0, 0, 0, one_second, 1, (1, 0, 1))
    add_row(1, 0, 0, 0, one_second, 1, (1, 0, 1))
    add_row(0, 0, 11, 8, one_second, 1, (1, 0, 1))
    add_row(1, 0, 11, 8, one_second, 1, (0, 0, 0))

    # Reset the latch, then confirm a mismatched time does not trigger it.
    one_minute = (0, 0, 1, 0, 0, 0, 0, 0, 0, 0)
    add_row(0, 1, 0, 0, one_minute, 1, (0, 0, 0))
    add_row(0, 0, 0, 0, one_minute, 1, (0, 0, 0))
    add_row(1, 0, 0, 0, one_minute, 1, (0, 0, 0))

    quarter_hour = (0, 0, 5, 1, 0, 0, 0, 0, 0, 0)
    add_row(0, 0, 0, 0, quarter_hour, 0, (0, 1, 1))
    add_row(1, 0, 0, 0, quarter_hour, 0, (0, 1, 1))
    not_quarter = (0, 0, 0, 2, 0, 0, 0, 0, 0, 0)
    add_row(0, 0, 0, 0, not_quarter, 0, (0, 0, 0))
    not_quarter_seconds = (1, 0, 5, 1, 0, 0, 0, 0, 0, 0)
    add_row(0, 0, 0, 0, not_quarter_seconds, 0, (0, 0, 0))
    for minute in range(60):
        for second in (0, 1):
            digits = (second, 0, minute % 10, minute // 10,
                      0, 0, 0, 0, 0, 0)
            quarter = int(second == 0 and minute in (0, 15, 30, 45))
            add_row(0, 0, 0, 0, digits, 0, (0, quarter, quarter))
    return rows


def build_alert_logic_test_sheet(root):
    circuit = add_circuit(root, "AlertLogic")
    inputs = (
        ("clk", "TK_CLK", 1),
        ("reset", "TK_RESET", 1),
        ("state", "SYS_STATE", 4),
        ("command", "SYS_COMMAND", 4),
        ("main_second_units", "TK_SECOND_UNITS", 4),
        ("main_second_tens", "TK_SECOND_TENS", 4),
        ("main_minute_units", "TK_MINUTE_UNITS", 4),
        ("main_minute_tens", "TK_MINUTE_TENS", 4),
        ("main_hour_units", "TK_HOUR_UNITS", 4),
        ("main_hour_tens", "TK_HOUR_TENS", 4),
        ("alarm_minute_units", "ALARM_MINUTE_UNITS", 4),
        ("alarm_minute_tens", "ALARM_MINUTE_TENS", 4),
        ("alarm_hour_units", "ALARM_HOUR_UNITS", 4),
        ("alarm_hour_tens", "ALARM_HOUR_TENS", 4),
        ("alarm_enabled", "SYS_ALARM_ENABLED", 1),
        ("alarm_melody", "SYS_ALARM_MELODY", 2),
    )
    for index, (pin_label, signal, width) in enumerate(inputs):
        y = 100 + index * 60
        add_pin(circuit, 100, y, pin_label, "input", width=width)
        add_wire(circuit, (100, y), (160, y))
        add_tunnel(circuit, 160, y, signal, width=width)
    append_alarm_status_logic(circuit)


def seconds_zero_rows():
    return [
        (f"{tens:04b}{units:04b}", str(int(tens == 0 and units == 0)))
        for tens in range(16) for units in range(16)
    ]


def append_alarm_controls(circuit, source_circuit):
    """Add alarm HH:MM storage, on/off, melody selection and sound conditions."""
    append_alarm_digit_bank(circuit, source_circuit)

    # z9 edits the whole hour or minute according to S12/S13.
    decode_x, decode_y = 2600, 7000
    for digit, state, y in (("HOURS", 12, decode_y + 120), ("MINUTES", 13, decode_y + 240)):
        command_signal = f"ALARM_EDIT_{digit}_COMMAND"
        state_signal = f"ALARM_EDIT_{digit}_STATE"
        add_pla(circuit, decode_x, y, command_decode_rows(9),
                input_width=4, output_width=1)
        add_tunnel(circuit, decode_x, y, "SYS_COMMAND", width=4)
        add_tunnel(circuit, decode_x + 50, y, command_signal)
        add_pla(circuit, decode_x, y + 40, edit_select_rows(state),
                input_width=4, output_width=1)
        add_tunnel(circuit, decode_x, y + 40, "SYS_STATE", width=4)
        add_tunnel(circuit, decode_x + 50, y + 40, state_signal)
        append_flag_pla(circuit, 3000, y, (command_signal, state_signal),
                        f"ALARM_EDIT_{digit}", lambda command, selected: command and selected)

    # Replace cloned row enable inputs with a constant-high enable.
    add_tunnel(circuit, 500, 10800, "ALARM_RUN")
    add_component(circuit, 0, "Constant", 450, 10800,
                  (("facing", "east"), ("value", "0x1")))
    add_wire(circuit, (450, 10800), (500, 10800))

    # The existing row networks also provide carry between units and tens.
    # The alarm hours and minutes are incremented independently of the main time.
    add_component(circuit, 0, "Splitter", 2200, 7500,
                  (("incoming", 9), ("fanout", 3), ("facing", "west"), ("spacing", 1),
                   ("bit0", 0), ("bit1", 1), ("bit2", 1), ("bit3", 1),
                   ("bit4", 1), ("bit5", 2), ("bit6", 2), ("bit7", 2), ("bit8", 2)))
    add_tunnel(circuit, 2180, 7510, "SYS_ALARM_ENABLED")
    add_tunnel(circuit, 2180, 7520, "SYS_COMMAND", width=4)
    add_tunnel(circuit, 2180, 7530, "SYS_STATE", width=4)
    add_pla(circuit, 2450, 7500, alarm_toggle_rows(), input_width=9, output_width=1)
    add_path(circuit, (2200, 7500), (2450, 7500))
    add_tunnel(circuit, 2500, 7500, "SYS_ALARM_ENABLED_NEXT")
    add_component(circuit, 5, "Register", 2800, 7500,
                  (("width", 1), ("appearance", "classic"), ("trigger", "rising")))
    add_tunnel(circuit, 2770, 7500, "SYS_ALARM_ENABLED_NEXT")
    add_component(circuit, 0, "Constant", 2770, 7510,
                  (("facing", "east"), ("value", "0x1")))
    add_tunnel(circuit, 2780, 7520, "TK_CLK")
    add_tunnel(circuit, 2790, 7520, "TK_RESET")
    add_tunnel(circuit, 2800, 7500, "SYS_ALARM_ENABLED")
    add_pin(circuit, 3000, 7500, "alarm_enabled", "output")
    add_wire(circuit, (2800, 7500), (3000, 7500))

    # Three melodies, encoded internally as 0..2 and shown to the user as 1..3.
    melody_y = 7800
    add_pla(circuit, 2450, melody_y, command_decode_rows(10),
            input_width=4, output_width=1)
    add_tunnel(circuit, 2450, melody_y, "SYS_COMMAND", width=4)
    add_tunnel(circuit, 2500, melody_y, "ALARM_MELODY_COMMAND")
    add_pla(circuit, 2450, melody_y + 80, edit_select_rows(14),
            input_width=4, output_width=1)
    add_tunnel(circuit, 2450, melody_y + 80, "SYS_STATE", width=4)
    add_tunnel(circuit, 2500, melody_y + 80, "ALARM_MELODY_STATE")
    append_two_flag_pla(circuit, 2800, melody_y + 200, "ALARM_MELODY_COMMAND",
                        "ALARM_MELODY_STATE", "ALARM_MELODY_ADVANCE",
                        lambda a, b: a and b)
    add_component(circuit, 0, "Splitter", 2200, melody_y,
                  (("incoming", 3), ("fanout", 2), ("facing", "west"), ("spacing", 1),
                   ("bit0", 0), ("bit1", 1), ("bit2", 1)))
    add_tunnel(circuit, 2180, melody_y + 10, "ALARM_MELODY_ADVANCE")
    add_tunnel(circuit, 2180, melody_y + 20, "SYS_ALARM_MELODY", width=2)
    add_pla(circuit, 2450, melody_y + 100, alarm_melody_rows(), input_width=3, output_width=2)
    add_path(circuit, (2200, melody_y), (2300, melody_y),
             (2300, melody_y + 100), (2450, melody_y + 100))
    add_tunnel(circuit, 2500, melody_y + 100, "SYS_ALARM_MELODY_NEXT", width=2)
    add_component(circuit, 5, "Register", 2800, melody_y,
                  (("width", 2), ("appearance", "classic"), ("trigger", "rising")))
    add_tunnel(circuit, 2770, melody_y, "SYS_ALARM_MELODY_NEXT", width=2)
    add_component(circuit, 0, "Constant", 2770, melody_y + 10,
                  (("facing", "east"), ("value", "0x1")))
    add_tunnel(circuit, 2780, melody_y + 20, "TK_CLK")
    add_tunnel(circuit, 2790, melody_y + 20, "TK_RESET")
    add_tunnel(circuit, 2800, melody_y, "SYS_ALARM_MELODY", width=2)
    add_pin(circuit, 3000, melody_y, "alarm_melody", "output", width=2)
    add_wire(circuit, (2800, melody_y), (3000, melody_y))
    add_pla(circuit, 3200, melody_y, [("00", "0001"), ("01", "0010"),
                                      ("10", "0011"), ("11", "0001")],
            input_width=2, output_width=4)
    add_tunnel(circuit, 3200, melody_y, "SYS_ALARM_MELODY", width=2)
    add_tunnel(circuit, 3250, melody_y, "SYS_ALARM_MELODY_NUMBER", width=4)
    add_pin(circuit, 3400, melody_y, "alarm_melody_number", "output", width=4)
    add_wire(circuit, (3250, melody_y), (3400, melody_y))

    append_alarm_status_logic(circuit, timed=True)


def build_zone_hour_counters(circuit):
    """Store a modulo-24 offset and derive zone hours from the main hour."""
    add_pla(circuit, 1750, 2050, command_decode_rows(11),
            input_width=4, output_width=1)
    add_tunnel(circuit, 1750, 2050, "SYS_COMMAND", width=4)
    add_tunnel(circuit, 1800, 2050, "SYS_ZONE_ADD")

    # OFFSET is an unsigned 5-bit count from 0 through 23. z11 increments it.
    add_component(circuit, 5, "Register", 300, 2700,
                  (("width", 5), ("appearance", "classic"), ("trigger", "rising")))
    add_component(circuit, 0, "Constant", 270, 2710,
                  (("facing", "east"), ("value", "0x1")))
    add_tunnel(circuit, 280, 2720, "TK_CLK")
    add_tunnel(circuit, 290, 2720, "TK_RESET")
    add_path(circuit, (300, 2700), (480, 2700))
    add_tunnel(circuit, 480, 2700, "SYS_ZONE_OFFSET", width=5)
    add_component(circuit, 0, "Splitter", 700, 2700,
                  (("incoming", 6), ("fanout", 2), ("facing", "west"),
                   ("spacing", 1), ("bit0", 0), ("bit1", 0),
                   ("bit2", 0), ("bit3", 0), ("bit4", 0), ("bit5", 1)))
    add_tunnel(circuit, 680, 2710, "SYS_ZONE_OFFSET", width=5)
    add_tunnel(circuit, 680, 2720, "SYS_ZONE_ADD")
    add_pla(circuit, 950, 2700, zone_offset_rows(), input_width=6, output_width=5)
    add_path(circuit, (700, 2700), (950, 2700))
    add_tunnel(circuit, 1000, 2700, "SYS_ZONE_OFFSET_NEXT", width=5)
    add_tunnel(circuit, 270, 2700, "SYS_ZONE_OFFSET_NEXT", width=5)

    # Pack {main_hour_tens, main_hour_units, offset} for a modulo-24 lookup.
    # Two independent 4-bit outputs avoid splitting the result bus afterward.
    add_component(circuit, 0, "Splitter", 700, 3150,
                  (("incoming", 13), ("fanout", 3), ("facing", "west"),
                   ("spacing", 1), ("bit0", 0), ("bit1", 0), ("bit2", 0),
                   ("bit3", 0), ("bit4", 0), ("bit5", 1), ("bit6", 1),
                   ("bit7", 1), ("bit8", 1), ("bit9", 2), ("bit10", 2),
                   ("bit11", 2), ("bit12", 2)))
    add_tunnel(circuit, 680, 3160, "SYS_ZONE_OFFSET", width=5)
    add_tunnel(circuit, 680, 3170, "TK_HOUR_UNITS", width=4)
    add_tunnel(circuit, 680, 3180, "TK_HOUR_TENS", width=4)
    zone_tables = zone_hour_tables()
    add_pla(circuit, 950, 3150, zone_tables[0], input_width=13, output_width=4)
    add_pla(circuit, 950, 3250, zone_tables[1], input_width=13, output_width=4)
    add_path(circuit, (700, 3150), (950, 3150))
    add_path(circuit, (700, 3150), (850, 3150), (850, 3250), (950, 3250))
    add_tunnel(circuit, 1000, 3150, "SYS_ZONE_HOUR_UNITS", width=4)
    add_tunnel(circuit, 1000, 3250, "SYS_ZONE_HOUR_TENS", width=4)
    for label, y in (("zone_hour_units", 2700), ("zone_hour_tens", 2900)):
        add_tunnel(circuit, 1350, y, f"SYS_{label.upper()}", width=4)
        add_path(circuit, (1350, y), (1400, y))
        add_pin(circuit, 1400, y, label, "output", width=4, radix="16")


def zone_hour_tables():
    """Lookup main BCD hours plus a 0..23 offset, modulo 24, to BCD digits."""
    units_rows, tens_rows = [], []
    for tens in range(16):
        for units in range(16):
            for offset in range(32):
                valid = tens < 3 and units < 10 and (tens < 2 or units < 4)
                zone = ((tens * 10 + units + offset) % 24) if valid and offset < 24 else 0
                address = f"{tens:04b}{units:04b}{offset:05b}"
                units_rows.append((address, f"{zone % 10:04b}"))
                tens_rows.append((address, f"{zone // 10:04b}"))
    return units_rows, tens_rows


def zone_offset_rows():
    rows = []
    for advance in range(2):
        for offset in range(32):
            following = (offset + 1) % 24 if advance and offset < 24 else offset
            if offset >= 24:
                following = 0
            rows.append((f"{advance}{offset:05b}", f"{following:05b}"))
    return rows


def build_zone_offset_test_sheet(root):
    circuit = add_circuit(root, "ZoneOffsetStep")
    add_pin(circuit, 100, 140, "advanceAndOffset", "input", width=6)
    add_pin(circuit, 600, 140, "nextOffset", "output", width=5)
    add_pla(circuit, 350, 140, zone_offset_rows(), input_width=6, output_width=5)
    add_wire(circuit, (100, 140), (350, 140))
    add_wire(circuit, (400, 140), (600, 140))


def zone_offset_test_rows():
    rows = ["advanceAndOffset[6] nextOffset[5]"]
    for advance in range(2):
        for offset in range(32):
            following = (offset + 1) % 24 if advance and offset < 24 else offset
            if offset >= 24:
                following = 0
            rows.append(f"{advance}{offset:05b} {following:05b}")
    return rows


def build_zone_hours_test_sheet(root):
    circuit = add_circuit(root, "ZoneHours")
    add_pin(circuit, 100, 140, "mainHourAndOffset", "input", width=13)
    units_rows, tens_rows = zone_hour_tables()
    add_pla(circuit, 350, 140, units_rows, input_width=13, output_width=4)
    add_pla(circuit, 350, 240, tens_rows, input_width=13, output_width=4)
    add_wire(circuit, (100, 140), (350, 140))
    add_path(circuit, (100, 140), (200, 140), (200, 240), (350, 240))
    add_pin(circuit, 600, 140, "zoneUnits", "output", width=4)
    add_pin(circuit, 600, 240, "zoneTens", "output", width=4)
    add_wire(circuit, (400, 140), (600, 140))
    add_wire(circuit, (400, 240), (600, 240))


def zone_hours_test_rows():
    rows = ["mainHourAndOffset[13] zoneUnits[4] zoneTens[4]"]
    for tens in range(16):
        for units in range(16):
            for offset in range(32):
                valid = tens < 3 and units < 10 and (tens < 2 or units < 4)
                zone = ((tens * 10 + units + offset) % 24) if valid and offset < 24 else 0
                address = f"{tens:04b}{units:04b}{offset:05b}"
                rows.append(f"{address} {zone % 10:04b} {zone // 10:04b}")
    return rows


def build_system_core(root):
    """Join the unchanged controller to the clock and hold/run latch."""
    base = next(c for c in root.findall("circuit") if c.get("name") == "Timekeeper")
    circuit = deepcopy(base)
    circuit.set("name", "SystemCore")
    for attr in circuit.findall("a"):
        if attr.get("name") == "circuit":
            attr.set("val", "SystemCore")
    run_pin = next(c for c in circuit.findall("comp")
                   if c.get("name") == "Pin" and
                   next((a.get("val") for a in c.findall("a") if a.get("name") == "label"), "") == "run")
    circuit.remove(run_pin)
    circuit.remove(circuit.find("wire[@from='(410,100)']"))
    circuit.remove(circuit.find("comp[@loc='(490,100)']"))
    main_data_tunnels = {
        (270, 580): "SYS_MAIN_D_MINUTE_UNITS",
        (270, 760): "SYS_MAIN_D_MINUTE_TENS",
        (270, 940): "SYS_MAIN_D_HOUR_UNITS",
        (270, 1120): "SYS_MAIN_D_HOUR_TENS",
    }
    main_enable_tunnels = {
        (270, y + 10) for y, _label in
        ((220, "second_units"), (400, "second_tens"), (580, "minute_units"),
         (760, "minute_tens"), (940, "hour_units"), (1120, "hour_tens"))
    }
    for component in circuit.findall("comp"):
        if component.get("name") == "Tunnel":
            location = tuple(int(v) for v in component.get("loc")[1:-1].split(","))
            for attr in component.findall("a"):
                if (attr.get("name") == "label" and attr.get("val") == "TK_RUN" and
                        location in main_enable_tunnels):
                    attr.set("val", "SYS_MAIN_ENABLE")
                elif attr.get("name") == "label" and attr.get("val") == "TK_RUN":
                    attr.set("val", "CORE_RUN")
                elif (attr.get("name") == "label" and
                      location in main_data_tunnels and
                      attr.get("val") == f"TK_NEXT_{TIME_DIGITS[(location[1] - 220) // 180][0].upper()}"):
                    attr.set("val", main_data_tunnels[location])

    controller = next(c for c in root.findall("circuit") if c.get("name") == "Controller")
    controller_y_offset = 1300
    for element in list(controller):
        if element.tag not in ("comp", "wire"):
            continue
        clone = deepcopy(element)
        if clone.tag == "comp":
            x, y = (int(v) for v in clone.get("loc")[1:-1].split(","))
            clone.set("loc", f"({x},{y + controller_y_offset})")
            if clone.get("name") == "Pin":
                label = next((a.get("val") for a in clone.findall("a") if a.get("name") == "label"), "")
                if label in ("clk", "reset"):
                    continue
            if clone.get("name") == "Tunnel":
                for attr in clone.findall("a"):
                    if attr.get("name") == "label":
                        if attr.get("val") == "C":
                            attr.set("val", "TK_CLK")
                        elif attr.get("val") == "R":
                            attr.set("val", "TK_RESET")
        elif clone.tag == "wire":
            for endpoint in ("from", "to"):
                x, y = (int(v) for v in clone.get(endpoint)[1:-1].split(","))
                clone.set(endpoint, f"({x},{y + controller_y_offset})")
        circuit.append(clone)

    add_pin(circuit, 100, 50, "secondTick", "input")
    add_wire(circuit, (100, 50), (180, 50))
    add_tunnel(circuit, 180, 50, "SECOND_TICK")
    add_component(circuit, 5, "Register", 1570, 1740,
                  (("width", 4), ("appearance", "classic"), ("trigger", "rising"),
                   ("label", "Предыдущее состояние")))
    add_tunnel(circuit, 1540, 1740, "SYS_STATE", width=4)
    add_component(circuit, 0, "Constant", 1540, 1750, (("value", "0x1"),))
    add_tunnel(circuit, 1550, 1760, "TK_CLK")
    add_tunnel(circuit, 1560, 1760, "TK_RESET")
    add_tunnel(circuit, 1570, 1740, "SYS_PREVIOUS_STATE", width=4)

    # The controller command output is also consumed by a registered STOP flag.
    add_tunnel(circuit, 1160, 1660, "SYS_COMMAND", width=4)
    build_zone_hour_counters(circuit)
    stop_x, stop_y = 1500, 3400
    add_component(circuit, 5, "Register", stop_x, stop_y,
                  (("width", 1), ("appearance", "classic"), ("trigger", "rising")))
    add_component(circuit, 0, "Constant", stop_x - 30, stop_y + 10,
                  (("facing", "east"), ("value", "0x1")))
    add_tunnel(circuit, stop_x - 30, stop_y, "SYS_STOP_NEXT")
    add_tunnel(circuit, stop_x - 20, stop_y + 20, "TK_CLK")
    add_tunnel(circuit, stop_x - 10, stop_y + 20, "TK_RESET")
    add_tunnel(circuit, stop_x, stop_y, "SYS_STOPPED")

    split_x = 1900
    add_component(circuit, 0, "Splitter", split_x, stop_y,
                  (("incoming", 5), ("fanout", 2), ("facing", "west"),
                   ("spacing", 1), ("bit0", 0), ("bit1", 0),
                   ("bit2", 0), ("bit3", 0), ("bit4", 1)))
    add_tunnel(circuit, split_x - 20, stop_y + 10, "SYS_COMMAND", width=4)
    add_tunnel(circuit, split_x - 20, stop_y + 20, "SYS_STOPPED")
    add_pla(circuit, 2150, stop_y, run_control_rows(), input_width=5, output_width=1)
    add_path(circuit, (split_x, stop_y), (2150, stop_y))
    add_tunnel(circuit, 2200, stop_y, "SYS_STOP_NEXT")

    add_pla(circuit, 2150, stop_y + 80, [("0", "1"), ("1", "0")],
            input_width=1, output_width=1)
    add_tunnel(circuit, 2150, stop_y + 80, "SYS_STOPPED")
    add_tunnel(circuit, 2200, stop_y + 80, "CORE_RUN")
    add_pin(circuit, 2400, stop_y + 80, "running", "output")
    add_path(circuit, (2200, stop_y + 80), (2400, stop_y + 80))
    add_component(circuit, 9, "Text", 100, 1360,
                  (("color", "#234452"), ("font", "SansSerif plain 14"),
                   ("text", "Управление: buttonCode и одиночное buttonValid; кнопки a=00, b=01, c=10, d=11")))
    for y, label in (
        (40, "Основной счётчик: шесть BCD-разрядов, каскадные переносы"),
        (2550, "Второй пояс: сдвиг 0–23 часа и перевод в формат HH по модулю 24"),
        (3250, "Остановка/запуск основных часов по командам z3 и z4"),
        (5800, "Секундомер: отдельный счётчик, запуск, пауза и сброс"),
        (6900, "Будильник: отдельные регистры HH:MM, включение и номер сигнала"),
        (8050, "Будильник удерживает сигнал до z8; четвертной сигнал длится один такт"),
    ):
        add_component(circuit, 9, "Text", 100, y,
                      (("color", "#234452"), ("font", "SansSerif bold 12"),
                       ("text", label)))
    build_edit_controls(circuit)
    append_main_load_muxes(circuit)
    append_stopwatch(circuit, base)
    append_alarm_controls(circuit, base)
    root.append(circuit)


def pin_label(component):
    return next((a.get("val") for a in component.findall("a")
                 if a.get("name") == "label"), "")


def find_pin(circuit, label):
    return next((c for c in circuit.findall("comp")
                 if c.get("name") == "Pin" and pin_label(c) == label), None)


def mode_display_digits():
    return (
        ("hour_tens", "TK_HOUR_TENS", "SYS_ZONE_HOUR_TENS", "SYS_EDITOR_HOUR_TENS",
         "SW_HOUR_TENS", "ALARM_HOUR_TENS"),
        ("hour_units", "TK_HOUR_UNITS", "SYS_ZONE_HOUR_UNITS", "SYS_EDITOR_HOUR_UNITS",
         "SW_HOUR_UNITS", "ALARM_HOUR_UNITS"),
        ("minute_tens", "TK_MINUTE_TENS", "TK_MINUTE_TENS", "SYS_EDITOR_MINUTE_TENS",
         "SW_MINUTE_TENS", "ALARM_MINUTE_TENS"),
        ("minute_units", "TK_MINUTE_UNITS", "TK_MINUTE_UNITS", "SYS_EDITOR_MINUTE_UNITS",
         "SW_MINUTE_UNITS", "ALARM_MINUTE_UNITS"),
        ("second_tens", "TK_SECOND_TENS", "TK_SECOND_TENS", "SCREEN_ZERO",
         "SW_SECOND_TENS", "SCREEN_ZERO"),
        ("second_units", "TK_SECOND_UNITS", "TK_SECOND_UNITS", "SCREEN_ZERO",
         "SW_SECOND_UNITS", "SCREEN_ZERO"),
    )


def mode_display_source_labels():
    return tuple(dict.fromkeys(
        source for row in mode_display_digits() for source in row[1:]
    ))


def add_mode_display_muxes(circuit, expose_outputs=False):
    """Route each FSM mode to one HH:MM:SS seven-segment display bank."""
    selectors = mode_selectors()
    for index, (name, selected_states) in enumerate(selectors):
        y = 1160 + index * 80
        add_pla(circuit, 4170, y,
                [(f"{state:04b}", str(int(state in selected_states)))
                 for state in range(16)], input_width=4, output_width=1)
        add_tunnel(circuit, 4170, y, "SYS_STATE", width=4)
        add_tunnel(circuit, 4220, y, name)

    # Display order is conventional HH:MM:SS. Sources are BCD values already
    # maintained by the clock, editor, stopwatch and alarm register banks.
    for index, (label, main_source, zone_source, edit_source, sw_source, alarm_source) in enumerate(mode_display_digits()):
        y = 1600 + index * 125
        mux_sources = (main_source, zone_source, edit_source, sw_source, alarm_source)
        mux_xs = (4200, 4460, 4720, 4980)
        previous = mux_sources[0]
        for stage, mux_x in enumerate(mux_xs):
            mux_y = y
            following = f"SCREEN_MUX_{index}_{stage}"
            add_component(circuit, 2, "Multiplexer", mux_x, mux_y,
                          (("width", 4), ("select", 1), ("enable", "false"),
                           ("selloc", "bl")))
            add_tunnel(circuit, mux_x - 30, mux_y - 10, previous, width=4)
            add_tunnel(circuit, mux_x - 30, mux_y + 10, mux_sources[stage + 1], width=4)
            add_tunnel(circuit, mux_x - 20, mux_y + 20, selectors[stage][0])
            add_tunnel(circuit, mux_x, mux_y, following, width=4)
            previous = following
        if expose_outputs:
            add_tunnel(circuit, 5300, y, previous, width=4)
            add_wire(circuit, (5300, y), (5450, y))
            add_pin(circuit, 5450, y, f"display_{label}", "output", width=4)


def mode_display_test_rows():
    labels = mode_display_source_labels()
    displays = mode_display_digits()
    rows = ["state[4] " + " ".join(f"src_{label}[4]" for label in labels)
            + " " + " ".join(f"display_{row[0]}[4]" for row in displays)]
    values = {
        "TK_HOUR_TENS": 1, "TK_HOUR_UNITS": 2,
        "TK_MINUTE_TENS": 3, "TK_MINUTE_UNITS": 4,
        "TK_SECOND_TENS": 5, "TK_SECOND_UNITS": 6,
        "SYS_ZONE_HOUR_TENS": 2, "SYS_ZONE_HOUR_UNITS": 3,
        "SYS_EDITOR_HOUR_TENS": 0, "SYS_EDITOR_HOUR_UNITS": 7,
        "SYS_EDITOR_MINUTE_TENS": 1, "SYS_EDITOR_MINUTE_UNITS": 8,
        "SW_HOUR_TENS": 1, "SW_HOUR_UNITS": 9,
        "SW_MINUTE_TENS": 2, "SW_MINUTE_UNITS": 7,
        "SW_SECOND_TENS": 3, "SW_SECOND_UNITS": 8,
        "ALARM_HOUR_TENS": 0, "ALARM_HOUR_UNITS": 4,
        "ALARM_MINUTE_TENS": 0, "ALARM_MINUTE_UNITS": 9,
        "SCREEN_ZERO": 0,
    }
    for state in range(16):
        if state == 1:
            selected = 2
        elif state in range(2, 8):
            selected = 3
        elif state in (9, 10):
            selected = 4
        elif state in range(11, 15):
            selected = 5
        else:
            selected = 1
        expected = [values[displays[i][selected]] for i in range(6)]
        fields = [state, *(values[label] for label in labels), *expected]
        rows.append(" ".join(f"{value:04b}" for value in fields))
    return rows


def build_mode_display_test_sheet(root):
    circuit = add_circuit(root, "ModeDisplay")
    add_pin(circuit, 100, 100, "state", "input", width=4)
    add_wire(circuit, (100, 100), (150, 100))
    add_tunnel(circuit, 150, 100, "SYS_STATE", width=4)
    for index, signal in enumerate(mode_display_source_labels()):
        y = 200 + index * 50
        add_pin(circuit, 100, y, f"src_{signal}", "input", width=4)
        add_wire(circuit, (100, y), (150, y))
        add_tunnel(circuit, 150, y, signal, width=4)
    add_mode_display_muxes(circuit, expose_outputs=True)


def mode_selectors():
    return (
        ("VIEW_ZONE", {1}),
        ("VIEW_EDIT", set(range(2, 8))),
        ("VIEW_STOPWATCH", {9, 10}),
        ("VIEW_ALARM", set(range(11, 15))),
    )


def mode_selector_rows():
    rows = []
    for state in range(16):
        bits = "".join(str(int(state in states)) for _name, states in mode_selectors())
        rows.append((f"{state:04b}", bits))
    return rows


def state_decimal_rows():
    return [(f"{state:04b}", f"{state // 10:04b}{state % 10:04b}")
            for state in range(16)]


def build_mode_selector(root):
    circuit = add_circuit(root, "ModeSelector")
    add_pin(circuit, 100, 140, "state", "input", width=4)
    add_pla(circuit, 350, 140, mode_selector_rows(), input_width=4, output_width=4)
    add_pin(circuit, 600, 140, "viewSelect", "output", width=4)
    add_wire(circuit, (100, 140), (350, 140))
    add_wire(circuit, (400, 140), (600, 140))


def mode_selector_test_rows():
    rows = ["state[4] viewSelect[4]"]
    for state in range(16):
        selected = "".join(str(int(state in states))
                           for _name, states in mode_selectors())
        rows.append(f"{state:04b} {selected}")
    return rows


def button_encoder_rows():
    rows = []
    for mask in range(16):
        pressed = [button for bit, button in enumerate(("a", "b", "c", "d"))
                   if mask & (1 << bit)]
        selected = next((button for button in ("d", "c", "b", "a")
                         if button in pressed), None)
        code = BUTTON_CODE[selected] if selected else 0
        rows.append((f"{mask:04b}", f"{(code << 1) | int(selected is not None):03b}"))
    return rows


def build_button_encoder(root):
    circuit = add_circuit(root, "ButtonEncoder")
    add_pin(circuit, 100, 140, "buttonPressed", "input", width=4)
    add_pla(circuit, 350, 140, button_encoder_rows(), input_width=4, output_width=3)
    add_component(circuit, 0, "Splitter", 450, 140,
                  (("incoming", 3), ("fanout", 2), ("facing", "west"),
                   ("spacing", 1), ("bit0", 0), ("bit1", 1), ("bit2", 1)))
    add_pin(circuit, 650, 150, "buttonValid", "output")
    add_pin(circuit, 650, 200, "buttonCode", "output", width=2)
    add_wire(circuit, (100, 140), (350, 140))
    add_wire(circuit, (400, 140), (450, 140))
    add_wire(circuit, (430, 150), (650, 150))
    add_path(circuit, (430, 160), (530, 160), (530, 200), (650, 200))


def button_encoder_test_rows():
    rows = ["buttonPressed[4] buttonValid buttonCode[2]"]
    for mask, encoded in button_encoder_rows():
        code, valid = encoded[:2], encoded[2]
        rows.append(f"{mask} {valid} {code}")
    return rows


def component_location(component):
    return tuple(map(int, component.get("loc").strip("()").split(",")))


def appearance_text(appearance, x, y, caption, size, color, bold=False):
    element = ET.SubElement(appearance, "text", {
        "x": str(x), "y": str(y), "font-family": "SansSerif",
        "font-size": str(size), "font-weight": "bold" if bold else "normal",
        "fill": color, "text-anchor": "middle", "dominant-baseline": "middle",
    })
    element.text = caption


def add_circuit_appearance(circuit, ports):
    """Bind an instance's graphical ports to the circuit's named pins."""
    circuit.find("a[@name='appearance']").set("val", "custom")
    appearance = ET.Element("appear")
    circuit.insert(len(circuit.findall("a")), appearance)
    for label, (x, y) in ports.items():
        pin = find_pin(circuit, label)
        pin_x, pin_y = component_location(pin)
        is_input = pin.find("a[@name='type']").get("val") == "input"
        size = 8 if is_input else 10
        ET.SubElement(appearance, "circ-port", {
            "x": str(100 + x - size // 2), "y": str(100 + y - size // 2),
            "width": str(size), "height": str(size),
            "pin": f"{pin_x},{pin_y}", "dir": "in" if is_input else "out",
        })
    ET.SubElement(appearance, "circ-anchor", {
        "x": "97", "y": "97", "width": "6", "height": "6", "facing": "east",
    })
    return appearance


def add_block_appearance(circuit, width, height, ports, title):
    appearance = add_circuit_appearance(circuit, ports)
    appearance.insert(0, ET.Element("rect", {
        "x": "100", "y": "100", "width": str(width), "height": str(height),
        "fill": "#edf3f7", "stroke": "#4b6578", "stroke-width": "2",
    }))
    appearance_text(appearance, 100 + width // 2, 100 + height // 2,
                    title, 17, "#123445", bold=True)



def add_subcircuit(circuit, source, x, y):
    return ET.SubElement(circuit, "comp", {"name": source, "loc": f"({x},{y})"})


def add_caption(circuit, x, y, value, size=13, bold=False, color="#123445"):
    add_component(circuit, 9, "Text", x, y,
                  (("text", value), ("color", color),
                   ("font", f"SansSerif {'bold' if bold else 'plain'} {size}")))


def connect_pin_to_net(circuit, x, y, label, direction, signal, width=1):
    add_pin(circuit, x, y, label, direction, width=width)
    tunnel_x = x + 170 if direction == "input" else x - 170
    add_wire(circuit, (x, y), (tunnel_x, y))
    tunnel = add_tunnel(circuit, tunnel_x, y, signal, width)
    add_attribute(tunnel, "facing", "west" if direction == "input" else "east")


CORE_BLOCKS = (
    ("Control", "Управляющий автомат"),
    ("MainTime", "Счётчик времени"),
    ("RunControl", "Останов и запуск"),
    ("TimeEditor", "Установка времени"),
    ("SecondZone", "Второй часовой пояс"),
    ("Stopwatch", "Секундомер"),
    ("Alarm", "Настройка будильника"),
    ("Sound", "Звуковые сигналы"),
    ("Screen", "Выбор показаний"),
)


def core_block_at(x, y):
    # Coordinates are the section boundaries of the original component layout.
    if x >= 3900 and y < 5000:
        return "Screen"
    if y < 1300:
        return "MainTime"
    if y < 1890:
        return "Control"
    if 1900 <= y <= 2650 and x >= 2560 or y >= 8970 and y < 10500 and x < 1550:
        return "TimeEditor"
    if x < 1600 and 2650 <= y <= 3310 or (x, y) in ((1750, 2050), (1800, 2050)):
        return "SecondZone"
    if y < 4000:
        return "RunControl"
    if y < 6800:
        return "Stopwatch"
    if y < 8050 or y >= 10500:
        return "Alarm"
    return "Sound"


def core_block_coordinates(name, x, y):
    """Move complete groups of wires and components into each block's canvas."""
    if name == "Control":
        return x, y - 1300
    if name == "MainTime" and x >= 2500:
        return x - 2060, y + 550
    if name == "RunControl":
        return x - 1350, y - 3100
    if name == "TimeEditor":
        return (x - 2440, y - 1800) if y < 3000 else (x, y - 8000)
    if name == "SecondZone":
        if y == 2050:
            return x - 1500, 80
        return x, y - 2400
    if name == "Stopwatch":
        return (x, y - 4000) if y < 5300 else (x - 1350, y - 4550)
    if name == "Alarm":
        return (x - 2000, y - 6800) if y < 8050 else (x, y - 9200)
    if name == "Sound":
        if x >= 5450:
            return x - 5280, y - 6450
        return x - 2020, y - 7950
    if name == "Screen":
        return x - 3800, y - 980
    return x, y


def tunnel_source(signal):
    """Identify the sole driving functional block for every inter-block signal."""
    if signal == "SECOND_TICK" or signal.startswith("TK_"):
        return "MainTime"
    if signal in ("SYS_COMMAND", "SYS_STATE", "SYS_PREVIOUS_STATE"):
        return "Control"
    if signal == "CORE_RUN":
        return "RunControl"
    if signal.startswith(("SYS_EDITOR_", "SYS_EDIT_", "SYS_MAIN_", "SYS_SECOND_")):
        return "TimeEditor"
    if signal.startswith("SYS_ZONE_"):
        return "SecondZone"
    if signal.startswith("SW_"):
        return "Stopwatch"
    if signal.startswith(("ALARM_", "SYS_ALARM_")):
        return "Alarm"
    if signal == "SYS_BUZZER_FREQUENCY":
        return "Sound"
    raise ValueError(f"Undeclared driver for {signal}")


def move_input_tunnel(circuit, tunnel, *points):
    """Extend an input lead so its net label sits clear of the symbol."""
    add_path(circuit, component_location(tunnel), *points)
    x, y = points[-1]
    tunnel.set("loc", f"({x},{y})")
    add_attribute(tunnel, "facing", "east")


def space_input_labels(circuit):
    tunnels = {component_location(c): c for c in circuit.findall("comp[@name='Tunnel']")}
    components = {component_location(c): c for c in circuit.findall("comp")}
    wire_points = {
        tuple(map(int, wire.get(end).strip("()").split(",")))
        for wire in circuit.findall("wire") for end in ("from", "to")
    }
    output_pins = {component_location(pin) for pin in circuit.findall("comp[@name='Pin']")
                   if pin.find("a[@name='type']").get("val") == "output"}
    for wire in circuit.findall("wire"):
        start, end = (tuple(map(int, wire.get(key).strip("()").split(",")))
                      for key in ("from", "to"))
        if start in tunnels and end in output_pins and start[0] < end[0]:
            if tunnels[start].find("a[@name='facing']") is None:
                add_attribute(tunnels[start], "facing", "east")
    for component in circuit.findall("comp"):
        x, y = component_location(component)
        name = component.get("name")
        if name == "PLA":
            inputs = (((x, y), "east"),)
        elif name == "Multiplexer":
            inputs = (((x - 30, y - 10), "east"), ((x - 30, y + 10), "east"),
                      ((x - 20, y + 20), "north"))
        else:
            continue
        for point, direction in inputs:
            tunnel = tunnels.get(point)
            if tunnel is not None and tunnel.find("a[@name='facing']") is None:
                add_attribute(tunnel, "facing", direction)
    for register in circuit.findall("comp[@name='Register']"):
        x, y = component_location(register)
        # Control pins are ten units apart on the symbol. Put their labels on
        # separate rows and leave the Q connection on the right.
        routes = (
            ((x - 30, y), ((x - 60, y), (x - 60, y - 20), (x - 95, y - 20))),
            ((x - 30, y + 10), ((x - 95, y + 10),)),
            ((x - 20, y + 20), ((x - 20, y + 40), (x - 95, y + 40))),
            ((x - 10, y + 20), ((x - 10, y + 70), (x - 95, y + 70))),
        )
        for start, route in routes:
            if start in tunnels and start not in wire_points:
                move_input_tunnel(circuit, tunnels[start], *route)
    for splitter in circuit.findall("comp[@name='Splitter']"):
        facing = splitter.find("a[@name='facing']")
        spacing = splitter.find("a[@name='spacing']")
        if facing is None or facing.get("val") != "west" or spacing is None or spacing.get("val") != "1":
            continue
        x, y = component_location(splitter)
        fanout = int(splitter.find("a[@name='fanout']").get("val"))
        old_branches = [(x - 20, y + 10 + 10 * index) for index in range(fanout)]
        if any(point not in tunnels or point in wire_points for point in old_branches):
            direct = [point for point in old_branches if point in tunnels and point not in wire_points]
            if len(direct) == 1:
                point = direct[0]
                move_input_tunnel(circuit, tunnels[point], (x - 50, point[1]))
            continue
        new_branches = [(x - 20, y + 10 + 20 * index) for index in range(fanout)]
        reserved = set(components) - set(old_branches)
        if any((col, row) in reserved or (col, row) in wire_points
               for _, row in new_branches for col in range(x - 50, x - 19, 10)):
            continue
        spacing.set("val", "2")
        for start, (branch_x, row) in zip(old_branches, new_branches):
            tunnel = tunnels[start]
            tunnel.set("loc", f"({branch_x},{row})")
            move_input_tunnel(circuit, tunnel, (x - 50, row))


BLOCK_SECTIONS = {
    "Control": ((390, 63, "Сборка адреса PLA"), (815, 75, "Память состояния и команды")),
    "MainTime": ((640, 150, "Счётчики разрядов и переносы"), (520, 1290, "Загрузка времени из редактора")),
    "RunControl": ((530, 238, "Регистр останова и разрешение хода"),),
    "TimeEditor": ((580, 62, "Декодирование команд"), (580, 910, "Регистры редактируемого времени")),
    "SecondZone": ((515, 220, "Счётчик смещения"), (790, 674, "Сложение по модулю 24")),
    "Stopwatch": ((640, 150, "Счётчики разрядов"), (770, 1460, "Запуск, пауза и сброс")),
    "Alarm": ((585, 110, "Выбор полей и включение"), (580, 1300, "Регистры уставки")),
    "Sound": ((640, 85, "Сравнение текущего времени с уставкой"),
               (740, 1470, "Номер ноты, выбор частоты и зуммер")),
    "Screen": ((450, 100, "Режимы табло по состоянию автомата"),
                (690, 560, "Выбор источника для каждого разряда"),
                (440, 1540, "Десятичный номер состояния"), (1250, 1540, "Выходы режимов")),
}


def add_block_interfaces(core, block, inputs, outputs, title, origin):
    """Place a block and connect its ports to the named signals on the overview."""
    width = 280
    height = 50 + 30 * max(len(inputs), len(outputs))
    bx, by = origin
    offsets = {}
    interface_y = max(component_location(c)[1] for c in block.findall("comp")) + 140
    add_caption(block, 330, interface_y - 45, "Входы и выходы", 15, bold=True)
    for direction, signals in (("input", inputs), ("output", outputs)):
        left = direction == "input"
        for index, (signal, bits) in enumerate(signals):
            pin_x = 100 if left else 780
            pin_y = interface_y + 40 * index
            connect_pin_to_net(block, pin_x, pin_y, signal, direction, signal, bits)
            offset = 30 + index * 30
            offsets[signal] = (0 if left else width, offset)
            x = bx if left else bx + width
            tunnel_x = x - 35 if left else x + 35
            add_wire(core, (x, by + offset), (tunnel_x, by + offset))
            tunnel = add_tunnel(core, tunnel_x, by + offset, signal, bits)
            add_attribute(tunnel, "facing", "east" if left else "west")
    add_block_appearance(block, width, height, offsets, title)
    add_subcircuit(core, block.get("name"), bx, by)


def discard_test_outputs(circuit, panel_labels):
    """Drop diagnostic output pins and their final wire stubs in the panel build."""
    locations = {}
    for component in circuit.findall("comp"):
        locations.setdefault(component.get("loc"), []).append(component)
    for pin in circuit.findall("comp[@name='Pin']"):
        if pin.find("a[@name='type']").get("val") != "output" or pin_label(pin) in panel_labels:
            continue
        location = pin.get("loc")
        circuit.remove(pin)
        if len(locations[location]) == 1:
            for wire in circuit.findall("wire"):
                if location in (wire.get("from"), wire.get("to")):
                    circuit.remove(wire)


def decompose_system_core(root, core, include_tests):
    """Build the functional overview from its named signals and I/O."""
    panel_labels = {label for label, _ in panel_outputs()}
    if not include_tests:
        discard_test_outputs(core, panel_labels)
    blocks = {name: add_circuit(root, name) for name, _ in CORE_BLOCKS}
    signals = {name: {} for name in blocks}
    pin_signals = {}
    owners = {}
    for element in list(core):
        if element.tag == "wire":
            positions = [tuple(map(int, element.get(end).strip("()").split(",")))
                         for end in ("from", "to")]
            name = core_block_at(*positions[0])
            if name != core_block_at(*positions[1]):
                raise ValueError(f"Wire crosses block boundary: {positions}")
            for end, position in zip(("from", "to"), positions):
                x, y = core_block_coordinates(name, *position)
                element.set(end, f"({x},{y})")
        elif element.tag == "comp":
            position = component_location(element)
            name = core_block_at(*position)
            x, y = core_block_coordinates(name, *position)
            element.set("loc", f"({x},{y})")
            bits_attr = element.find("a[@name='width']")
            bits = int(bits_attr.get("val")) if bits_attr is not None else 1
            label = pin_label(element)
            if element.get("name") == "Pin":
                direction = element.find("a[@name='type']").get("val")
                signal = f"IO_{label}"
                pin_signals[label] = signal, bits, direction
                signals[name][signal] = bits
                if direction == "output":
                    owners[signal] = name
                core.remove(element)
                target = blocks[name]
                # State and command already have a tunnel at their output pin.
                # Extend the wire to add the diagnostic name at a distinct point.
                if name == "Control" and direction == "output":
                    add_wire(target, (x, y), (x + 80, y))
                    x += 80
                tunnel = add_tunnel(target, x, y, signal, bits)
                add_attribute(tunnel, "facing", "east" if direction == "input" else "west")
                continue
            if element.get("name") == "Tunnel":
                signals[name][label] = bits
            if element.get("name") == "Text":
                core.remove(element)
                continue
        else:
            continue
        core.remove(element)
        blocks[name].append(element)

    public_inputs = {signal for signal, _, direction in pin_signals.values() if direction == "input"}
    public_outputs = {signal for signal, _, direction in pin_signals.values() if direction == "output"}
    uses = {}
    for name, block_signals in signals.items():
        for signal, bits in block_signals.items():
            uses.setdefault(signal, {})[name] = bits
    crossings = set(public_inputs | public_outputs)
    for signal, block_widths in uses.items():
        if len(block_widths) > 1:
            owner = tunnel_source(signal)
            if owner not in block_widths or len(set(block_widths.values())) != 1:
                raise ValueError(f"Inconsistent signal {signal}: {block_widths}")
            owners[signal] = owner
            crossings.add(signal)

    row_bottom = 110
    row_y = 110
    for index, (name, title) in enumerate(CORE_BLOCKS):
        _, column = divmod(index, 3)
        if column == 0:
            row_y = row_bottom
        add_caption(blocks[name], 530, 20, title, 19, bold=True)
        for x, y, caption in BLOCK_SECTIONS.get(name, ()):
            add_caption(blocks[name], x, y, caption, 15, bold=True)
        block_signals = signals[name]
        inputs = sorted((signal, bits) for signal, bits in block_signals.items()
                        if signal in crossings and owners.get(signal) != name)
        outputs = sorted((signal, bits) for signal, bits in block_signals.items()
                         if signal in crossings and owners.get(signal) == name)
        add_block_interfaces(core, blocks[name], inputs, outputs, title,
                             (380 + 620 * column, row_y))
        row_bottom = max(row_bottom, row_y + 120 + 30 * max(len(inputs), len(outputs)))

    for index, (label, (signal, bits, direction)) in enumerate(pin_signals.items()):
        x = 350 + 600 * (index // 12)
        y = row_bottom + 40 * (index % 12)
        connect_pin_to_net(core, x, y, label, direction, signal, bits)
    add_caption(core, 990, 40, "Функциональная схема часов", 24, bold=True)
    add_caption(core, 410, row_bottom - 45, "Входы и выходы", 18, bold=True)


PANEL_INPUTS = ("a", "b", "c", "d", "clk", "reset")
PANEL_STATUSES = (
    ("zone_view", "Второй пояс", "#2875a1", "VIEW_ZONE"),
    ("edit_view", "Установка времени", "#2875a1", "VIEW_EDIT"),
    ("stopwatch_view", "Экран секундомера", "#2875a1", "VIEW_STOPWATCH"),
    ("alarm_view", "Экран будильника", "#2875a1", "VIEW_ALARM"),
    ("running", "Часы идут", "#279069", "CORE_RUN"),
    ("stopwatch_running", "Секундомер идёт", "#279069", "SYS_SW_ACTIVE"),
    ("alarm_enabled", "Будильник включён", "#d78917", "SYS_ALARM_ENABLED"),
    ("alarm_active", "Будильник звонит", "#ca4c4b", "SYS_ALARM_ACTIVE"),
    ("quarter_signal", "Сигнал раз в 15 минут", "#d78917", "SYS_QUARTER_SIGNAL"),
)
DIGIT_XS = (260, 310, 370, 420, 480, 530)
BLOCK_ORIGIN = (240, 200)
BLOCK_WIDTH = 330
BLOCK_HEIGHT = 260
READOUTS = (("state_tens", 330), ("state_units", 370), ("alarm_melody_number", 450))


def panel_outputs():
    return (
        *((f"display_{digit[0]}", 4) for digit in mode_display_digits()),
        *((label, 1) for label, _, _, _ in PANEL_STATUSES),
        ("state_tens", 4), ("state_units", 4), ("alarm_melody_number", 4),
        
    )


def add_screen_outputs(core):
    add_mode_display_muxes(core, expose_outputs=True)
    add_component(core, 0, "Constant", 4540, 1160,
                  (("width", 4), ("value", "0x0")))
    add_tunnel(core, 4540, 1160, "SCREEN_ZERO", width=4)
    add_pla(core, 4200, 2580, state_decimal_rows(), input_width=4, output_width=8)
    add_tunnel(core, 4200, 2580, "SYS_STATE", width=4)
    add_component(core, 0, "Splitter", 4400, 2580,
                  (("incoming", 8), ("fanout", 2), ("facing", "west"),
                   ("spacing", 1), *((f"bit{bit}", bit // 4) for bit in range(8))))
    add_wire(core, (4250, 2580), (4400, 2580))
    add_tunnel(core, 4380, 2590, "STATE_UNITS", width=4)
    add_tunnel(core, 4380, 2600, "STATE_TENS", width=4)
    add_component(core, 11, "Buzzer", 5900, 9200,
                  (("channel", "1"), ("facing", "west")))
    for y, signal, bits in ((9190, "SYS_BUZZER_FREQUENCY", 14),
                            (9200, "SYS_BUZZER", 1)):
        add_wire(core, (5740, y), (5900, y))
        tunnel = add_tunnel(core, 5740, y, signal, bits)
        add_attribute(tunnel, "facing", "east")
    add_component(core, 0, "Constant", 5740, 9210, (("width", 7), ("value", "0x40")))
    add_wire(core, (5740, 9210), (5900, 9210))
    external_signals = {
        **{label: signal for label, _, _, signal in PANEL_STATUSES[:4]},
        "state_tens": "STATE_TENS",
        "state_units": "STATE_UNITS",
    }
    for index, (label, signal) in enumerate(external_signals.items()):
        width = 4 if label.startswith("state_") else 1
        connect_pin_to_net(core, 5200, 2580 + index * 40, label, "output", signal, width)


def build_cadence(root):
    """Make one second-enable pulse per 32 rising edges of the fast clock."""
    circuit = add_circuit(root, "Cadence")
    connect_pin_to_net(circuit, 120, 110, "clk", "input", "FAST_CLK")
    connect_pin_to_net(circuit, 120, 150, "reset", "input", "RESET")
    count_width = (CYCLES_PER_SECOND - 1).bit_length()
    add_component(circuit, 5, "Register", 440, 330,
                  (("width", count_width), ("appearance", "classic"), ("trigger", "rising")))
    add_tunnel(circuit, 410, 330, "PHASE_NEXT", count_width)
    add_component(circuit, 0, "Constant", 410, 340, (("value", "0x1"),))
    add_tunnel(circuit, 420, 350, "FAST_CLK")
    add_tunnel(circuit, 430, 350, "RESET")
    add_tunnel(circuit, 440, 330, "PHASE", count_width)
    states = range(1 << count_width)
    add_pla(circuit, 720, 330,
            [(f"{phase:0{count_width}b}", f"{(phase + 1) % CYCLES_PER_SECOND:0{count_width}b}")
             for phase in states], input_width=count_width, output_width=count_width)
    add_tunnel(circuit, 720, 330, "PHASE", count_width)
    add_tunnel(circuit, 770, 330, "PHASE_NEXT", count_width)
    add_pla(circuit, 720, 400,
            [(f"{phase:0{count_width}b}", str(int(phase == CYCLES_PER_SECOND - 1)))
             for phase in states], input_width=count_width, output_width=1)
    add_tunnel(circuit, 720, 400, "PHASE", count_width)
    add_tunnel(circuit, 770, 400, "SECOND_TICK")
    connect_pin_to_net(circuit, 1100, 150, "secondTick", "output", "SECOND_TICK")
    space_input_labels(circuit)
    add_block_appearance(circuit, 200, 120,
                         {"clk": (0, 30), "reset": (0, 70), "secondTick": (200, 30)},
                         "Делитель такта")
    add_caption(circuit, 570, 235, "Регистр фазы 0–31 и выход секундного разрешения", 15, bold=True)


def build_button_events(root):
    """Latch rising button edges until the controller has sampled them."""
    circuit = add_circuit(root, "ButtonEvents")
    connect_pin_to_net(circuit, 120, 110, "buttons", "input", "BUTTON_MASK", 4)
    connect_pin_to_net(circuit, 120, 150, "clk", "input", "FAST_CLK")
    connect_pin_to_net(circuit, 120, 190, "reset", "input", "RESET")
    packed_bits = (("incoming", 4), ("fanout", 4), ("facing", "west"), ("spacing", 3),
                   *((f"bit{bit}", bit) for bit in range(4)))
    add_component(circuit, 0, "Splitter", 550, 120, packed_bits)
    add_component(circuit, 0, "Splitter", 1000, 120, packed_bits)
    add_tunnel(circuit, 550, 120, "BUTTON_MASK", 4)
    add_tunnel(circuit, 1000, 120, "PENDING_MASK", 4)
    for index, button in enumerate(BUTTONS):
        raw = f"BUTTON_{button}"
        pending = f"PENDING_{button}"
        ack = f"ACK_{button}"
        clear = f"CLEAR_{button}"
        branch_y = 130 + 30 * index
        add_tunnel(circuit, 530, branch_y, raw)
        add_tunnel(circuit, 980, branch_y, pending)
        y = 350 + 180 * index
        for x, signal, clock, reset in (
            (430, pending, raw, clear),
            (780, ack, "FAST_CLK", "RESET"),
        ):
            add_component(circuit, 5, "Register", x, y,
                          (("width", 1), ("appearance", "classic"), ("trigger", "rising")))
            add_component(circuit, 0, "Constant", x - 30, y + 10, (("value", "0x1"),))
            add_tunnel(circuit, x - 20, y + 20, clock)
            add_tunnel(circuit, x - 10, y + 20, reset)
            add_tunnel(circuit, x, y, signal)
        add_component(circuit, 0, "Constant", 400, y, (("value", "0x1"),))
        add_tunnel(circuit, 750, y, pending)
        # ACK arrives after the sampling edge. Clearing pending cannot retract
        # the input already sampled on that edge, and holding the button
        # cannot retrigger the pending register.
        append_flag_pla(circuit, 1070, y, (ack, "RESET"), clear,
                        lambda acknowledged, reset: acknowledged or reset)
    connect_pin_to_net(circuit, 1420, 120, "pending", "output", "PENDING_MASK", 4)
    space_input_labels(circuit)
    add_block_appearance(circuit, 180, 130, {
        "buttons": (0, 50), "clk": (0, 80), "reset": (0, 110), "pending": (180, 50),
    }, "Фиксация нажатий")
    for index, button in enumerate(BUTTONS):
        add_caption(circuit, 722, 350 + 180 * index - 57, f"Кнопка {button}", 14, bold=True)


def build_clock_logic(root, include_tests):
    """Connect the button encoder to the functional core and expose panel signals."""
    core = root.find("circuit[@name='SystemCore']")
    add_screen_outputs(core)
    decompose_system_core(root, core, include_tests)
    core_inputs = ("buttonCode", "buttonValid", "clk", "reset", "secondTick")
    outputs = panel_outputs()
    used_outputs = {label for label, _ in outputs}
    # Existing pins remain available to the SystemCore test vectors.
    diagnostic_ports = [pin_label(pin) for pin in core.findall("comp[@name='Pin']")
                        if pin_label(pin) not in (*core_inputs, *used_outputs)]
    core_ports = dict(zip(core_inputs, ((0, 40), (0, 80), (0, 270), (0, 320), (0, 390))))
    core_ports.update({label: (280, 20 + index * 30)
                       for index, (label, _) in enumerate(outputs)})
    core_ports.update({label: (20 + index * 10, 620)
                       for index, label in enumerate(diagnostic_ports)})
    add_block_appearance(core, 280, 620, core_ports, "Функциональная схема")
    encoder = root.find("circuit[@name='ButtonEncoder']")
    add_block_appearance(encoder, 170, 100,
                         {"buttonPressed": (0, 50), "buttonCode": (170, 30),
                          "buttonValid": (170, 70)}, "Кодировщик")

    logic = add_circuit(root, "ClockLogic")
    add_caption(logic, 310, 40, "Кнопки и функциональная схема", 18, bold=True)
    for label, y in zip(PANEL_INPUTS, (160, 200, 240, 280, 360, 410)):
        add_pin(logic, 100, y, label, "input")
    add_component(logic, 0, "Splitter", 350, 150,
                  (("incoming", 4), ("fanout", 4), ("facing", "west"),
                   ("spacing", 4), *((f"bit{bit}", bit) for bit in range(4))))
    for y in (160, 200, 240, 280):
        add_wire(logic, (100, y), (330, y))
    build_button_events(root)
    add_subcircuit(logic, "ButtonEvents", 470, 100)
    add_wire(logic, (350, 150), (470, 150))
    for y, signal in ((180, "FAST_CLK"), (210, "RESET")):
        tunnel = add_tunnel(logic, 420, y, signal)
        add_attribute(tunnel, "facing", "east")
        add_wire(logic, (420, y), (470, y))
    add_subcircuit(logic, "ButtonEncoder", 740, 100)
    add_wire(logic, (650, 150), (740, 150))
    core_x, core_y = 1040, 90
    add_subcircuit(logic, "SystemCore", core_x, core_y)
    for label, start in (("buttonCode", (910, 130)), ("buttonValid", (910, 170))):
        add_wire(logic, start, (core_x, core_y + core_ports[label][1]))
    for x, y, signal in ((230, 360, "FAST_CLK"), (290, 410, "RESET")):
        add_path(logic, (100, y), (x, y), (core_x, y))
        add_wire(logic, (x, y), (x, y + 30))
        add_tunnel(logic, x, y + 30, signal)
    build_cadence(root)
    add_subcircuit(logic, "Cadence", 470, 450)
    for y, signal in ((480, "FAST_CLK"), (520, "RESET")):
        tunnel = add_tunnel(logic, 410, y, signal)
        add_attribute(tunnel, "facing", "east")
        add_wire(logic, (410, y), (470, y))
    add_wire(logic, (670, 480), (core_x, 480))
    for label, width in outputs:
        y = core_y + core_ports[label][1]
        add_wire(logic, (core_x + 280, y), (core_x + 360, y))
        add_pin(logic, core_x + 360, y, label, "output", width=width)

    bx, by = BLOCK_ORIGIN
    ports = {label: (0, 30 + index * 35 + (5 if index % 2 else 0))
             for index, label in enumerate(PANEL_INPUTS)}
    ports.update({label: (x - bx, 0) for (label, _), x in zip(outputs[:6], DIGIT_XS)})
    ports.update({label: (BLOCK_WIDTH, 20 + index * 30)
                  for index, (label, _, _, _) in enumerate(PANEL_STATUSES)})
    ports.update({label: (x - bx, BLOCK_HEIGHT) for label, x in READOUTS})
    add_block_appearance(logic, BLOCK_WIDTH, BLOCK_HEIGHT, ports, "Функциональная схема")
    return ports


def add_digit(circuit, x, y, label=""):
    add_component(circuit, 6, "Hex Digit Display", x, y,
                  (("color", "#64f1ce"), ("offcolor", "#23484e"),
                   ("bg", "#102d35"), ("decimalPoint", "false"),
                   ("label", label)))


def build_readouts(root):
    """Draw the state and melody in a separate bank below the functional block."""
    circuit = add_circuit(root, "Readouts")
    origin_x = READOUTS[0][1]
    ports = {label: (x - origin_x, 0) for label, x in READOUTS}
    for index, (label, _) in enumerate(READOUTS):
        x = 140 + index * 200
        pin = add_pin(circuit, x, 270, label, "input", width=4, radix="16")
        pin.find("a[@name='facing']").set("val", "north")
        add_digit(circuit, x, 200)
        add_wire(circuit, (x, 200), (x, 270))
    appearance = add_circuit_appearance(circuit, ports)
    for index, (_, panel_x) in enumerate(READOUTS):
        digit_x = 140 + index * 200
        appearance.insert(0, ET.Element("visible-hexdigit", {
            "x": str(100 + panel_x - origin_x - 13), "y": "100",
            "value-scale": "4", "path": f"/Hex Digit Display({digit_x},200)",
        }))
    appearance_text(appearance, 120, 153, "Состояние", 13, "#123445")
    appearance_text(appearance, 220, 153, "Мелодия", 13, "#123445")



def build_running_clock(root, include_tests):
    """Build the compact user-facing panel from the real clock logic."""
    ports = build_clock_logic(root, include_tests)
    build_readouts(root)
    panel = add_circuit(root, "Clock45", frequency=float(2 * CYCLES_PER_SECOND))
    bx, by = BLOCK_ORIGIN
    add_subcircuit(panel, "ClockLogic", bx, by)

    add_caption(panel, 300, 94, "Часы", 13, bold=True)
    add_caption(panel, 400, 94, "Минуты", 13, bold=True)
    add_caption(panel, 500, 94, "Секунды", 13, bold=True)
    for x in DIGIT_XS:
        add_digit(panel, x, 160)
        add_wire(panel, (x, 160), (x, by))
    for x in (345, 455):
        add_caption(panel, x, 137, ":", 24, bold=True)

    add_caption(panel, 116, 195, "Управление", 15, bold=True)
    for label, caption in zip(PANEL_INPUTS, ("a", "b", "c", "d", "Такт", "Сброс")):
        _, offset_y = ports[label]
        y = by + offset_y
        if label == "clk":
            add_component(panel, 0, "Clock", 150, y)
        else:
            add_component(panel, 6, "Button", 150, y,
                          (("color", "#dd9b9f" if label == "reset" else "#b5cfe0"),))
        add_caption(panel, 104, y + 4, caption, 13)
        add_wire(panel, (150, y), (bx, y))

    add_caption(panel, 672, 180, "Индикаторы", 15, bold=True)
    for label, caption, color, _ in PANEL_STATUSES:
        _, offset_y = ports[label]
        y = by + offset_y
        add_component(panel, 6, "LED", 600, y,
                      (("color", color), ("offcolor", "#e7eef2"), ("facing", "west")))
        add_wire(panel, (bx + BLOCK_WIDTH, y), (600, y))
        add_caption(panel, 640 + round(len(caption) * 3.45), y + 4, caption, 13)


    readout_y = by + BLOCK_HEIGHT + 30
    add_subcircuit(panel, "Readouts", READOUTS[0][1], readout_y)
    for _, x in READOUTS:
        add_wire(panel, (x, by + BLOCK_HEIGHT), (x, readout_y))


def add_toolbar(root):
    """Give a freshly opened project working controls and editing tools."""
    mappings = ET.SubElement(root, "mappings")
    for shortcut, tool in (("Button2", "Poke Tool"), ("Button3", "Menu Tool"),
                           ("Ctrl Button1", "Menu Tool")):
        ET.SubElement(mappings, "tool", {"map": shortcut, "name": tool})
    toolbar = ET.SubElement(root, "toolbar")
    for tool in ("Poke Tool", "Edit Tool", "Wiring Tool", "Text Tool"):
        ET.SubElement(toolbar, "tool", {"name": tool})


def build_project(include_tests=False):
    root = ET.Element("project", {"source": "5.1.0", "version": "1.0"})
    root.append(ET.Comment("Variant 45 electronic clock; functional sheets are generated from TRANSITIONS."))
    for library_id, description in LIBRARIES:
        ET.SubElement(root, "lib", {"desc": description, "name": library_id})
    ET.SubElement(root, "main", {"name": "Controller"})
    add_toolbar(root)

    rows = transition_rows()
    build_controller(root, rows)
    build_timekeeper(root)
    build_system_core(root)
    build_button_encoder(root)
    if include_tests:
        build_transition_test_sheet(root, rows)
        for modulus in (10, 6, 3):
            build_digit_step(root, modulus)
        build_hour_units_stepper(root)
        build_zone_offset_test_sheet(root)
        build_zone_hours_test_sheet(root)
        build_alert_logic_test_sheet(root)
        build_mode_selector(root)
        build_mode_display_test_sheet(root)
        build_melody_tone_sheet(root)
        build_alarm_note_step_sheet(root)
    build_running_clock(root, include_tests)
    for name in ("Timekeeper", *(name for name, _ in CORE_BLOCKS)):
        space_input_labels(root.find(f"circuit[@name='{name}']"))
    if not include_tests:
        for name in ("Controller", "Timekeeper"):
            root.remove(root.find(f"circuit[@name='{name}']"))
    # Present the circuits in the order they are opened during the defense.
    order = ("Clock45", "ClockLogic", "ButtonEvents", "ButtonEncoder", "Cadence", "SystemCore",
             *(name for name, _ in CORE_BLOCKS), "Readouts")
    rank = {name: index for index, name in enumerate(order)}
    circuits = root.findall("circuit")
    for circuit in circuits:
        root.remove(circuit)
    root.extend(sorted(circuits, key=lambda circuit: rank.get(circuit.get("name"), len(rank))))
    compact_tunnel_labels(root)
    root.find("main").set("name", "Clock45")
    return root, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-project", type=Path, help="Write the project with test-only sheets and pins here")
    args = parser.parse_args()
    output = args.test_project or Path(__file__).with_name("clock_variant45.circ")
    root, rows = build_project(include_tests=args.test_project is not None)
    ET.indent(root, space="  ")
    output.write_bytes(ET.tostring(root, encoding="UTF-8", xml_declaration=True))
    if args.test_project:
        print(f"Wrote test project {output}")
        return
    sequence_output = Path(__file__).with_name("controller_sequence_test.txt")
    sequence_output.write_text("\n".join(controller_sequence_test()) + "\n")
    for modulus in (10, 6, 3):
        test_output = output.with_name(f"digit_step_{modulus}_test.txt")
        test_output.write_text("\n".join(digit_step_test(modulus)) + "\n")
    output.with_name("hour_units_step_test.txt").write_text(
        "\n".join(hour_units_step_test()) + "\n"
    )
    output.with_name("zone_hours_test.txt").write_text(
        "\n".join(zone_hours_test_rows()) + "\n"
    )
    output.with_name("zone_offset_test.txt").write_text(
        "\n".join(zone_offset_test_rows()) + "\n"
    )
    output.with_name("timekeeper_test.txt").write_text(
        "\n".join(timekeeper_test_rows()) + "\n"
    )
    output.with_name("system_core_test.txt").write_text(
        "\n".join(system_core_test_rows()) + "\n"
    )
    output.with_name("mode_selector_test.txt").write_text(
        "\n".join(mode_selector_test_rows()) + "\n"
    )
    output.with_name("mode_display_test.txt").write_text(
        "\n".join(mode_display_test_rows()) + "\n"
    )
    output.with_name("button_encoder_test.txt").write_text(
        "\n".join(button_encoder_test_rows()) + "\n"
    )
    output.with_name("alert_logic_test.txt").write_text(
        "\n".join(alert_logic_test_rows()) + "\n"
    )
    output.with_name("melody_tone_test.txt").write_text(
        "\n".join(melody_tone_test_rows()) + "\n"
    )
    output.with_name("alarm_note_step_test.txt").write_text(
        "\n".join(alarm_note_step_test_rows()) + "\n"
    )
    print(f"Wrote {output} with {len(rows)} transition rows.")
    print(f"Wrote {sequence_output} with a sequential walkthrough of all modes.")


if __name__ == "__main__":
    main()
