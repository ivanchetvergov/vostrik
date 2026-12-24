"""Estimate clock45 transistor count from its actual Logisim component tables.

PLA functions are expanded to sum-of-products using Quine-McCluskey prime
implicants and a greedy cover. This is a reproducible gate-equivalent estimate,
not a physical synthesis result or a proof of globally minimal gate count.
"""
from collections import Counter, defaultdict
from itertools import combinations
from operator import and_, or_
from pathlib import Path
import xml.etree.ElementTree as ET

CIRCUIT = Path(__file__).parents[2] / "logisim" / "clock_variant45.circ"
TRANSISTORS = {"NOT": 4, "AND": 4, "OR": 6, "DFF": 20, "DISPLAY": 400}


def prime_implicants(on_set, input_width):
    current = {(value, 0) for value in on_set}
    primes = set()
    while current:
        groups = defaultdict(set)
        for value, mask in current:
            groups[mask].add(value)
        combined = set()
        used = set()
        bit = 1
        while bit < (1 << input_width):
            for mask, values in groups.items():
                if mask & bit:
                    continue
                for value in values:
                    other = value ^ bit
                    if other in values:
                        combined.add((value & ~bit, mask | bit))
                        used.add((value, mask))
                        used.add((other, mask))
            bit <<= 1
        primes.update(current - used)
        current = combined
    return primes


def cube_cover(cube, on_set):
    value, mask = cube
    return {point for point in on_set if point & ~mask == value}


def greedy_cover(on_set, input_width):
    if not on_set:
        return set()
    primes = prime_implicants(on_set, input_width)
    covers = {cube: cube_cover(cube, on_set) for cube in primes}
    remaining = set(on_set)
    selected = set()
    while remaining:
        essential = {
            options[0]
            for point in remaining
            if len(options := [cube for cube in primes if point in covers[cube]]) == 1
        }
        if essential:
            selected.update(essential)
            for cube in essential:
                remaining.difference_update(covers[cube])
            continue
        options = [cube for cube in primes if covers[cube] & remaining]
        if not options:
            raise ValueError("Prime implicants do not cover an on-set value")
        chosen = max(
            options,
            key=lambda cube: len(covers[cube] & remaining)
            / (1 + cube[1].bit_count()),
        )
        selected.add(chosen)
        remaining.difference_update(covers[chosen])
    return selected


def read_rows(table_text):
    rows = []
    for line in (table_text or "").splitlines():
        fields = line.split()
        if len(fields) == 2 and set(fields[0] + fields[1]) <= {"0", "1"}:
            rows.append((int(fields[0], 2), int(fields[1], 2)))
    return rows


def shared_binary(expressions, signals, operation, identity):
    """Build two-input gates and share their results among expressions."""
    nodes = list(signals)
    pending = [frozenset(expression) for expression in expressions]
    while any(len(expression) > 1 for expression in pending):
        pairs = Counter(pair for expression in set(pending)
                        for pair in combinations(sorted(expression), 2))
        left, right = max(pairs, key=lambda pair: (pairs[pair], pair))
        operands = {left, right}
        output = len(nodes)
        nodes.append(operation(nodes[left], nodes[right]))
        pending = [expression - operands | {output} if operands <= expression else expression
                   for expression in pending]
    outputs = [nodes[next(iter(expression))] if expression else identity
               for expression in pending]
    return len(nodes) - len(signals), outputs


def estimate(components):
    pla_count = 0
    pla_gates = defaultdict(int)
    pla_inverters = 0
    term_count = 0
    for component in components:
        if component.get("name") != "PLA":
            continue
        attrs = {item.get("name"): item for item in component.findall("a")}
        input_width = int(attrs["in_width"].get("val"))
        output_width = int(attrs["out_width"].get("val"))
        rows = read_rows(attrs["table"].text)
        if len(rows) != 1 << input_width or len({address for address, _ in rows}) != len(rows):
            raise ValueError(f"PLA {pla_count} is not a complete truth table")
        if any(value >= 1 << output_width for _, value in rows):
            raise ValueError(f"PLA {pla_count} contains an output wider than declared")
        pla_count += 1
        output_covers = []
        for output_bit in range(output_width):
            bit = 1 << (output_width - output_bit - 1)
            on_set = {address for address, value in rows if value & bit}
            output_covers.append(greedy_cover(on_set, input_width))
        products = sorted(set().union(*output_covers))
        term_count += len(products)
        all_addresses = (1 << len(rows)) - 1
        literals = []
        for index in range(input_width):
            positive = sum(1 << address for address, _ in rows if address & (1 << index))
            literals.extend((all_addresses ^ positive, positive))
        factors = [{2 * i + int(bool(value & (1 << i))) for i in range(input_width)
                    if not mask & (1 << i)} for value, mask in products]
        pla_inverters += sum(literal % 2 == 0 for literal in set().union(*factors))
        and_count, product_signals = shared_binary(factors, literals, and_, all_addresses)

        product_index = {term: index for index, term in enumerate(products)}
        sums = [{product_index[term] for term in cover} for cover in output_covers]
        or_count, outputs = shared_binary(sums, product_signals, or_, 0)
        for index, output in enumerate(outputs):
            bit = 1 << (output_width - 1 - index)
            assert output == sum(1 << address for address, value in rows if value & bit)
        pla_gates["AND"] += and_count
        pla_gates["OR"] += or_count
    return pla_count, pla_gates, pla_inverters, term_count


def main():
    root = ET.parse(CIRCUIT).getroot()
    circuits = {circuit.get("name"): circuit for circuit in root.findall("circuit")}

    def instantiated_components(name):
        for component in circuits[name].findall("comp"):
            if component.get("lib") is None:
                yield from instantiated_components(component.get("name"))
            else:
                yield component

    components = list(instantiated_components(root.find("main").get("name")))
    pla_count, pla_gates, pla_inverters, term_count = estimate(components)

    def width(component):
        attribute = component.find("a[@name='width']")
        return int(attribute.get("val")) if attribute is not None else 1

    registers = [item for item in components if item.get("name") == "Register"]
    register_bits = sum(map(width, registers))
    muxes = [item for item in components if item.get("name") == "Multiplexer"]
    mux_bits = sum(map(width, muxes))
    displays = sum(item.get("name") == "Hex Digit Display" for item in components)

    # Each 2:1 mux output bit is two AND gates plus one OR gate. Its selector
    # inversion is counted per component, which avoids assuming global sharing.
    gate_counts = defaultdict(int, pla_gates)
    gate_counts["NOT"] += pla_inverters + len(muxes)
    gate_counts["AND"] += 2 * mux_bits
    gate_counts["OR"] += mux_bits
    transistor_count = (
        sum(gate_counts[kind] * TRANSISTORS[kind] for kind in ("NOT", "AND", "OR"))
        + register_bits * TRANSISTORS["DFF"]
        + displays * TRANSISTORS["DISPLAY"]
    )
    values = {
        "PlaCount": pla_count, "RegisterCount": len(registers), "RegisterBits": register_bits,
        "MuxCount": len(muxes), "MuxBits": mux_bits, "DisplayCount": displays,
        "NotCount": gate_counts["NOT"], "AndCount": gate_counts["AND"], "OrCount": gate_counts["OR"],
        "PlaNotCount": pla_inverters, "PlaAndCount": pla_gates["AND"], "PlaOrCount": pla_gates["OR"],
        "NotTotal": gate_counts["NOT"] * TRANSISTORS["NOT"],
        "AndTotal": gate_counts["AND"] * TRANSISTORS["AND"],
        "OrTotal": gate_counts["OR"] * TRANSISTORS["OR"],
        "RegisterTotal": register_bits * TRANSISTORS["DFF"],
        "DisplayTotal": displays * TRANSISTORS["DISPLAY"],
        "TransistorTotal": transistor_count,
        "AreaRounded": f"{transistor_count / 1000:.1f}".replace(".", "{,}"),
        "AreaResult": f"{transistor_count / 1000:.3f}".replace(".", "{,}"),
    }
    values_file = Path(__file__).with_name("area_values.tex")
    values_file.write_text("".join(
        rf"\newcommand{{\Clock{key}}}{{{value}}}" + "\n" for key, value in values.items()
    ), encoding="utf-8")

    print(f"PLA blocks: {pla_count}; product terms after greedy cover: {term_count}")
    print(f"Estimated gate counts: NOT={gate_counts['NOT']}, AND={gate_counts['AND']}, OR={gate_counts['OR']}")
    print(f"Registers: {len(registers)} ({register_bits} bits); 2:1 muxes: {len(muxes)} ({mux_bits} bit lanes)")
    print(f"Seven-segment decoders/displays counted: {displays}")
    print(f"Estimated transistors: {transistor_count}")
    print(f"Estimated area at 1000 transistors/mm^2: {transistor_count / 1000:.3f} mm^2")


if __name__ == "__main__":
    main()
