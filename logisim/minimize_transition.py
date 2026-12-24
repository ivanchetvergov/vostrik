"""Minimize the eight Boolean outputs of the variant 45 transition table."""

from pathlib import Path
import importlib.util


ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "clock_variant45", ROOT / "generate_clock_variant45.py"
)
clock = importlib.util.module_from_spec(spec)
spec.loader.exec_module(clock)

VARIABLES = ("q_3", "q_2", "q_1", "q_0", "p", "x_1", "x_0")
INPUT_WIDTH = len(VARIABLES)
PRESS_BIT = 0b100
STATE_VARIABLES = VARIABLES[:4]
SLICE_VARIABLES = STATE_VARIABLES + VARIABLES[5:]


def prime_implicants(minterms):
    current = {(value, 0) for value in minterms}
    primes = set()
    while current:
        groups = {}
        for value, mask in current:
            groups.setdefault((value.bit_count(), mask), set()).add((value, mask))

        combined = set()
        used = set()
        for (ones, mask), group in groups.items():
            for value, _ in group:
                for other in groups.get((ones + 1, mask), ()):
                    difference = value ^ other[0]
                    if difference.bit_count() == 1:
                        combined.add((value & ~difference, mask | difference))
                        used.add((value, mask))
                        used.add(other)

        primes.update(current - used)
        current = combined
    return primes


def covered_values(implicant, values):
    value, mask = implicant
    return {item for item in values if (item & ~mask) == value}


def minimum_cover(minterms, input_width=INPUT_WIDTH):
    primes = prime_implicants(minterms)
    coverage = {term: covered_values(term, minterms) for term in primes}
    selected = set()
    uncovered = set(minterms)

    while True:
        forced = set()
        for value in uncovered:
            candidates = [term for term in primes if value in coverage[term]]
            if len(candidates) == 1:
                forced.add(candidates[0])
        if not forced:
            break
        selected.update(forced)
        for term in forced:
            uncovered.difference_update(coverage[term])

    candidates = [term for term in primes if coverage[term] & uncovered]
    best = None
    best_cost = (len(minterms) + 1, len(minterms) * input_width + 1)

    def cost(terms):
        literals = sum(input_width - mask.bit_count() for _, mask in terms)
        return len(terms), literals

    def search(remaining, chosen):
        nonlocal best, best_cost
        if not remaining:
            candidate_cost = cost(chosen)
            if candidate_cost < best_cost:
                best = chosen.copy()
                best_cost = candidate_cost
            return
        if len(chosen) >= best_cost[0]:
            return

        max_coverage = max(
            (len(coverage[term] & remaining) for term in candidates if term not in chosen),
            default=1,
        )
        lower_bound = (len(remaining) + max_coverage - 1) // max_coverage
        if len(chosen) + lower_bound > best_cost[0]:
            return

        value = min(
            remaining,
            key=lambda item: sum(item in coverage[term] for term in candidates),
        )
        options = sorted(
            (term for term in candidates if value in coverage[term]),
            key=lambda term: (
                input_width - term[1].bit_count(),
                -len(coverage[term] & remaining),
                term,
            ),
        )
        for term in options:
            if term not in chosen:
                search(remaining - coverage[term], chosen + [term])

    search(uncovered, sorted(selected))
    return sorted(best if best is not None else selected)


def value_of(implicant, input_value):
    value, mask = implicant
    return (input_value & ~mask) == value


def latex_term(implicant, separator=r"\land ", variables=VARIABLES):
    value, mask = implicant
    factors = []
    for index, variable in enumerate(variables):
        bit = 1 << (len(variables) - index - 1)
        if mask & bit:
            continue
        symbol, _, subscript = variable.partition("_")
        negated = rf"\bar{{{symbol}}}" + ("_" + subscript if subscript else "")
        factors.append(variable if value & bit else negated)
    return separator.join(factors) if factors else "1"


def latex_equation(label, terms):
    products = [latex_term(term, " ") for term in terms]
    chunks = [products[index : index + 3] for index in range(0, len(products), 3)]
    lines = [r" \lor ".join(chunk) for chunk in chunks]
    joined = r" \lor{} \\ &{}\lor ".join(lines)
    symbol, subscript = label.split("_", 1)
    return (rf"\begin{{equation}}\begin{{split}}{symbol}_{{{subscript}}}(u) &= {joined}"
            rf"\end{{split}}\label{{eq:{label}}}\end{{equation}}")



ROW_GRAY = ("00", "01", "11", "10")


def group_color(index):
    return f"karnaughgroup{chr(ord('a') + index - 1)}"


def contiguous_ranges(indices):
    """Return half-open runs of adjacent positions in the printed grid."""
    runs = []
    for index in indices:
        if runs and runs[-1][1] == index:
            runs[-1] = (runs[-1][0], index + 1)
        else:
            runs.append((index, index + 1))
    return runs


def karnaugh_grid(row_codes, column_codes, address_at, minterms, terms,
                  corner=r"$q_1q_0$", scale="x=8.4mm,y=-5.4mm"):
    """Draw one panel and the visible pieces of its implicant outlines."""
    nrows, ncols = len(row_codes), len(column_codes)
    addresses = [[address_at(row, col) for col in column_codes] for row in row_codes]
    lines = [rf"\begin{{tikzpicture}}[{scale},every node/.style={{inner sep=0pt}}]"]
    lines.extend((
        rf"\fill[black!6] (0,0) rectangle ({ncols+1},1);",
        rf"\fill[black!6] (0,1) rectangle (1,{nrows+1});",
    ))
    for row, values in enumerate(addresses, 1):
        for col, address in enumerate(values, 1):
            if address in minterms:
                lines.append(rf"\fill[karnaughunit] ({col},{row}) rectangle ({col+1},{row+1});")
    for col in range(ncols + 2):
        lines.append(rf"\draw[black!55,thin] ({col},0) -- ({col},{nrows+1});")
    for row in range(nrows + 2):
        lines.append(rf"\draw[black!55,thin] (0,{row}) -- ({ncols+1},{row});")

    occupied_lanes = []
    for index, term in enumerate(terms, 1):
        cells = {
            (row, col) for row, values in enumerate(addresses, 1)
            for col, address in enumerate(values, 1) if value_of(term, address)
        }
        if not cells:
            continue
        rows = sorted({row for row, _ in cells})
        cols = sorted({col for _, col in cells})
        assert len(cells) == len(rows) * len(cols)
        rectangles = [
            (top, bottom, left, right)
            for top, bottom in contiguous_ranges(rows)
            for left, right in contiguous_ranges(cols)
        ]
        # Use a separate inset only where contours share a grid edge.
        edges = set()
        for top, bottom, left, right in rectangles:
            edges.update(("h", y, x) for y in (top, bottom) for x in range(left, right))
            edges.update(("v", x, y) for x in (left, right) for y in range(top, bottom))
        lane = next((i for i, used in enumerate(occupied_lanes) if used.isdisjoint(edges)),
                    len(occupied_lanes))
        if lane == len(occupied_lanes):
            occupied_lanes.append(set())
        occupied_lanes[lane].update(edges)
        dx, dy = 0.06 + lane * 0.044, 0.075 + lane * 0.053
        for top, bottom, left, right in rectangles:
            lines.append(
                rf"\draw[{group_color(index)},line width=.6pt,rounded corners=1pt] "
                rf"({left+dx:.3f},{top+dy:.3f}) rectangle ({right-dx:.3f},{bottom-dy:.3f});"
            )

    for col, code in enumerate((corner, *column_codes)):
        lines.append(rf"\node at ({col+.5},.5) {{{code}}};")
    for row, (code, values) in enumerate(zip(row_codes, addresses), 1):
        lines.append(rf"\node at (.5,{row+.5}) {{{code}}};")
        for col, address in enumerate(values, 1):
            value = int(address in minterms)
            background = "[fill=karnaughunit,inner xsep=.7pt,inner ysep=0pt]" if value else ""
            lines.append(rf"\node{background} at ({col+.5},{row+.5}) {{{value}}};")
    lines.append(r"\end{tikzpicture}")
    return "\n".join(lines)


def pressed_equation(label, terms):
    """Typeset the minimum cover of the six-variable restriction to p=1."""
    symbol, subscript = label.split("_", 1)
    products = [latex_term(term, " ", SLICE_VARIABLES) for term in terms]
    lines = [r" \lor ".join(products[i:i + 4]) for i in range(0, len(products), 4)]
    formula = r" \lor{} \\ &{}\lor ".join(lines)
    return rf"\[\begin{{aligned}}{symbol}_{{{subscript}}} &= {formula}\end{{aligned}}\]"


def study_tables(rows, impulse_equations):
    """Prepare the report tables and the worked Karnaugh map for the supplement."""
    supp_transitions = []
    transitions = []
    binary_transitions = []
    impulse_rows = []
    for state, outcomes in clock.TRANSITIONS.items():
        state_label = rf"\(S_{{{state}}}\)"
        supp_values = [state_label, rf"\texttt{{{state:04b}}}"]
        supp_values.extend(
            rf"\(S_{{{next_state}}}/z_{{{command}}}\)" for next_state, command in outcomes
        )
        supp_transitions.append(" & ".join(supp_values) + r" \\")
        state_code = rf"\texttt{{{state:04b}}}"
        values = [state_label]
        binary_values = [state_code]
        for button, (next_state, command) in zip(clock.BUTTONS, outcomes):
            values.extend((rf"\(S_{{{next_state}}}\)", rf"\(z_{{{command}}}\)"))
            binary_values.extend((rf"\texttt{{{next_state:04b}}}", rf"\texttt{{{command:04b}}}"))
            button_bits = f"{clock.BUTTON_CODE[button]:02b}"
            signals = [str(int(command == index)) for index in range(1, 12)]
            first_button = button == clock.BUTTONS[0]
            last_button = button == clock.BUTTONS[-1]
            impulse_values = [state_label if first_button else "", state_code, *button_bits, *signals]
            row_end = r" \\" if last_button else r" \\*"
            impulse_rows.append(" & ".join(impulse_values) + row_end)
        impulse_rows.append(r"\midrule")
        transitions.append(" & ".join(values) + r" \\")
        binary_transitions.append(" & ".join(binary_values) + r" \\")
    impulse_rows.pop()

    selectors = []
    level_rows = []
    level_equations = []
    sources = ("Второй пояс", "Редактируемое время", "Секундомер", "Уставка будильника")
    for index, ((signal, states), source) in enumerate(zip(clock.mode_selectors(), sources), 1):
        minterms = {state * 8 + suffix for state in states for suffix in range(8)}
        terms = minimum_cover(minterms)
        for address, _ in rows:
            value = int(address, 2)
            assert any(value_of(term, value) for term in terms) == (value // 8 in states)
        expression = r" \lor ".join(latex_term(term, " ") for term in terms)
        state_list = ",".join(f"S_{{{state}}}" for state in sorted(states))
        level_rows.append(rf"\(L_{index}\) & {source} & \({state_list}\) \\")
        level_equations.append(rf"    & L_{index} = {expression}, &&")
        selectors.append(
            rf"\(L_{index}\) & \texttt{{{signal.replace('_', r'\_')}}} & "
            rf"\({state_list}\) & \({expression}\) \\"
        )

    y3_minterms = {int(address, 2) for address, result in rows if result[4] == "1"}
    button_b = 0b101
    assert all(address & 0b111 == button_b for address in y3_minterms)
    y3_grid = karnaugh_grid(
        ROW_GRAY, ROW_GRAY, lambda row, col: int(row + col, 2) * 8 + button_b,
        y3_minterms, minimum_cover(y3_minterms),
        corner=r"\footnotesize $q_3q_2/q_1q_0$", scale="x=13mm,y=-5.2mm",
    )
    potential_rows = [
        " & ".join((rf"\(S_{{{state}}}\)", rf"\texttt{{{code}}}", *bits)) + r" \\"
        for state, (code, bits) in enumerate(clock.mode_selector_rows()[:clock.STATE_COUNT])
    ]
    sections = {
        "SuppTransitionRows": "\n".join(supp_transitions),
        "ReportTransitionRows": "\n".join(transitions),
        "ReportBinaryTransitionRows": "\n".join(binary_transitions),
        "SuppSelectors": "\n".join(selectors),
        "LevelSignalRows": "\n".join(level_rows),
        "ImpulseTruthRows": "\n".join(impulse_rows),
        "PotentialTruthRows": "\n".join(potential_rows),
        "ReportImpulseEquations": (r" \\" + "\n").join(impulse_equations),
        "LevelSignalEquations": (r" \\" + "\n").join(level_equations),
        "SuppYThreeMap": y3_grid,
    }
    return "\n\n".join(rf"\newcommand{{\{name}}}{{%" + "\n" + value + "\n}"
                       for name, value in sections.items()) + "\n"

def pressed_address(address):
    return ((address >> 3) << 2) | (address & 0b11)


def main():
    rows = clock.transition_rows()
    equations = []
    pressed_equations = []
    labels = ("F_3", "F_2", "F_1", "F_0", "Y_3", "Y_2", "Y_1", "Y_0")
    for output_index, label in enumerate(labels):
        minterms = {
            int(address, 2)
            for address, result in rows
            if result[output_index] == "1"
        }
        terms = minimum_cover(minterms)
        pressed_minterms = {pressed_address(value) for value in minterms if value & PRESS_BIT}
        pressed_terms = minimum_cover(pressed_minterms, len(SLICE_VARIABLES))
        map_label = label.replace("F_", "Q_").replace("Y_", "y_")
        key = map_label.replace("_", "")
        pressed_equations.append(
            rf"\expandafter\def\csname Pressed{key}\endcsname{{{pressed_equation(map_label, pressed_terms)}}}"
        )
        for address, result in rows:
            value = int(address, 2)
            actual = any(value_of(term, value) for term in terms)
            assert actual == (result[output_index] == "1")
            state = value >> 3
            if value & PRESS_BIT:
                from_slices = any(value_of(term, pressed_address(value)) for term in pressed_terms)
            else:
                from_slices = output_index < 4 and state != 15 and bool(state & (8 >> output_index))
            assert from_slices == actual, (label, address)
        equations.append(latex_equation(label, terms))
        literal_count = sum(INPUT_WIDTH - mask.bit_count() for _, mask in terms)
        print(f"{label}: {len(terms)} product terms, {literal_count} literals")

    command_equations = []
    impulse_equations = []
    for command in range(1, 12):
        minterms = {int(address, 2) for address, result in rows if int(result[4:], 2) == command}
        terms = minimum_cover(minterms)
        for address, result in rows:
            actual = any(value_of(term, int(address, 2)) for term in terms)
            assert actual == (int(result[4:], 2) == command)
        expression = r" \lor ".join(latex_term(term, " ") for term in terms)
        command_equations.append(rf"I_{{{command}}}(u) &= {expression}")
        assert all(value & PRESS_BIT for value in minterms)
        pressed_minterms = {pressed_address(value) for value in minterms}
        pressed_terms = minimum_cover(pressed_minterms, len(SLICE_VARIABLES))
        for value in range(1 << len(SLICE_VARIABLES)):
            assert any(value_of(term, value) for term in pressed_terms) == (value in pressed_minterms)
        pressed_expression = r" \lor ".join(latex_term(term, " ", SLICE_VARIABLES) for term in pressed_terms)
        impulse_equations.append(rf"    & I_{{{command}}} = {pressed_expression}, &&")

    output = Path(__file__).parents[1] / "report" / "generated" / "minimized_functions.tex"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n\n".join(equations) + "\n", encoding="utf-8")
    output.with_name("pressed_functions.tex").write_text(
        "\n".join(pressed_equations) + "\n", encoding="utf-8"
    )
    output.with_name("minimized_commands.tex").write_text(
        "\n".join((
            r"\[",
            r"\begin{alignedat}{2}",
            (r" \\" + "\n").join(
                left + r" \qquad & " + right
                for left, right in zip(command_equations[:6], command_equations[6:] + ["&"])
            ),
            r"\end{alignedat}",
            r"\]",
        )) + "\n",
        encoding="utf-8",
    )
    output.with_name("supp_tables.tex").write_text(study_tables(rows, impulse_equations), encoding="utf-8")
    print(f"Wrote {output}, minimized_commands.tex and pressed_functions.tex")


if __name__ == "__main__":
    main()
