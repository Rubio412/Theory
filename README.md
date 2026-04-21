# PDA Constructor & Simulator (GUI)

This is a Python desktop application (Tkinter GUI) that lets you:

- Define a Pushdown Automaton (PDA) using a JSON 6‑tuple-like format
- Simulate the PDA on an input string (nondeterministic, with epsilon transitions)
- Convert a PDA to an equivalent Context-Free Grammar (CFG) using a Sipser-style construction (Theorem 2.20 preprocessing + variable generation)

## Requirements

- Python 3.10+ (tested with Python 3.12)
- Tkinter (bundled with standard Python on Windows)

## Run

From `pda_simulator/`:

```bash
python app.py
```

## Run the Web GUI

This is a static site. Serve it with any local web server so the Examples menu can fetch JSON files.

From `pda_simulator/`:

```bash
python -m http.server 8000
```

Then open `http://localhost:8000/web/` in your browser.

## PDA JSON format

Top-level fields:

- `states`: array of state names (strings)
- `input_alphabet`: array of terminals (strings, usually single characters)
- `stack_alphabet`: array of stack symbols (strings, usually single characters)
- `start_state`: string
- `accept_states`: array of accept states
- `start_stack_symbol`: stack bottom marker (e.g. `"Z"`)
- `acceptance`:
  - `require_empty_input` (bool)
  - `accept_by_final_state` (bool)
  - `require_empty_stack` (bool)
- `transitions`: array of transitions, each:
  - `from`: state
  - `input`: input symbol, or `""` for epsilon
  - `pop`: stack symbol to pop, or `""` for epsilon (no pop)
  - `to`: next state
  - `push`: array of stack symbols to push **in order**, where the **last** element becomes the new top.
    - Example: pushing `["A","Z"]` results in `... A Z` with `Z` on top.

## Included examples

See `examples/`:

- `anbn.json`: language \( \{ a^n b^n \mid n \ge 0 \} \)
- `palindrome_wwr.json`: nondeterministic PDA for \( \{ w w^R \} \) over `{a,b}`
- `parentheses.json`: balanced parentheses (useful for conversion testing)

## Notes on PDA → CFG conversion

The converter implements a practical Sipser-style construction with preprocessing:

- single accept state
- acceptance by empty stack (adds a bottom marker and a “pop to empty” phase)
- standardizes pushes so transitions push **either 0 or 2** symbols (uses an internal helper stack symbol when needed)

The generated grammar is displayed as productions of variables of the form `[p A q]`.

