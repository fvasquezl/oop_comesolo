# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Comesolo is a Python implementation of triangular Peg Solitaire (also known as "Cracker Barrel puzzle"). The game uses a triangular board where pieces can jump over adjacent pieces to remove them, with the goal of leaving as few pieces as possible.

This project also doubles as an OOP study exercise: `main.py` is mid-refactor, moving from a flat-index representation to a coordinate/bitmask-based one, as a way to practice composition, dependency injection, and Python typing.

## Running the Application

```bash
python main.py
```

`main.py` runs the **new implementation** (see Architecture below). `__main__` is currently a solver smoke test: it builds `TriangleGeometry(rows=4)`, `BoardN`, `RulesN` and `BFSSolver`, removes peg 0, calls `solve(b.pegs)`, prints `No hay solucion` if it returns `None`, otherwise replays the returned jumps on the board and prints it. Output: `13`, a board with one peg (at cell 12), and `1`. `Game(b).run()` (interactive: print board, ask for a 1-indexed position, remove it, print again) is commented out at the bottom.

**Current state:** the solver works, and basedpyright reports 0 errors, 0 warnings.

There are no runtime dependencies (stdlib only: `itertools`, `collections`) and no test suite, so no venv is needed. Type checking uses the Mason-installed basedpyright that Neovim also uses: `~/.local/share/nvim/mason/bin/basedpyright main.py`. (No `.venv` exists on this machine.) To check behavior, run `main.py` or import the classes from a `python -c` / REPL session.

## Architecture

### Legacy reference (inside a `"""..."""` block)

Only legacy `BFSSolver.solve()` is kept, as the template for the new solver. The rest of the legacy code (`Board`, `Rules`, `Comesolo`, the bitmask helpers) has been ported and removed. Legacy `solve()` collected every single-peg end state and used a helper that returned `(new_state, origin, delete, dest)`. The new code splits that into `RulesN.valid_moves` + `aplicar_salto`.

### New implementation

- **`type Salto = tuple[int, int, int]`** (module-level PEP 695 alias, `(origen, medio, destino)`). It must stay at module scope: basedpyright rejects a `type` statement inside a function. Used by `aplicar_salto`, `BoardN.apply_move` and `BFSSolver.solve`; `valid_moves` still spells out `tuple[int, int, int]`.
- **`aplicar_salto(pegs, salto) -> int`** (module-level pure function): returns the state after the jump `(origen, medio, destino)` (clear origen and medio, set destino). It never mutates anything, because `int` is immutable. It is the **only** place with jump bit logic. It is deliberately a free function, not a method, because it uses no object state.
- **TriangleGeometry**: pure triangle geometry, independent of any board/game state.
  - Given `rows`, computes `total_cells` and `subtriangles_no`.
  - Converts between flat index and `(fila, columna)` via `index_to_coord`/`coord_to_index`. These are mutually inverse, and both raise `IndexError` for out-of-triangle input.
  - The class constant `JUMP_SPAN = 2` (a jump covers 3 cells in a line) fixes the sub-triangle size.
  - `get_subtriangles()` returns the flat-index triples (origin, jumped-over, destination) for the 3 sides of every sub-triangle.
- **BoardN**: receives a `TriangleGeometry` through its constructor (dependency injection) and owns only state + display.
  - State is a single `int` bitmask, `self.pegs` (one bit per cell, all set initially).
  - Methods: `has_peg(pos)`, `remove(pos)`, `apply_move(salto)`, `count()` (`int.bit_count()`) and `print_board()` (builds `(fila, col, pos)` on the fly and groups rows with `itertools.groupby`; empty holes in yellow).
  - `apply_move(salto)` does `self.pegs = aplicar_salto(self.pegs, salto)` and does not check that the jump is legal.
  - It has no `input()`, because user interaction lives in `Game`.
- **RulesN**: receives only a `TriangleGeometry`. It never *stores* board state, and methods that need the state take `pegs` as an argument.
  - Built complete in `__init__` via `_build_rules()`, which groups jumps in lists with `setdefault` and then freezes them. The result is `self.rules: dict[int, tuple[tuple[int, int], ...]]`, i.e. `{origen: ((medio, destino), ...)}`.
  - The tuples are immutable on purpose, so callers can't corrupt the rules.
  - 36 jumps for 15 cells, identical to the legacy `Rules(5)`.
  - `moves_from(origen)` returns that tuple, or `()` when the origin has no jumps.
  - `valid_moves(pegs) -> list[tuple[int, int, int]]` returns the legal `(origen, medio, destino)` jumps: origin and middle occupied, destination empty. It is verified: with peg 0 removed it gives `[(3, 1, 0), (5, 2, 0)]`, and on a full board it gives `[]`.
- **BFSSolver**: receives only `RulesN`. It works on plain `int` states (immutable and hashable), not on a `BoardN`. Its only job is searching: legality comes from `rules.valid_moves` and the next state from `aplicar_salto`.
  - `solve(pegs) -> list[Salto] | None`: a `queue: deque[tuple[int, list[Salto]]]` of `(estado, camino)` pairs, `visited = {pegs}`, and `estado.bit_count() == 1` as the goal (returns `camino`). For each `salto` in `valid_moves(estado)`, it computes `nuevo = aplicar_salto(estado, salto)`; if unseen, it adds it to `visited` and enqueues `(nuevo, camino + [salto])`. `camino + [salto]` builds a new list on purpose, because sibling states share the parent's `camino`, so `.append` would mix their paths. It returns `None` when the queue empties. It doesn't print anything: the caller reports "no solution".
  - It explores about 3000 states for the "peg 0 removed" board and returns 13 jumps.
  - Every jump removes exactly one peg, so every solution from 14 pegs has exactly 13 jumps. BFS's "shortest path" therefore gains nothing here, and DFS/backtracking would likely be faster (a later comparison).
- **Game**: user interaction. Receives a `BoardN`. `ask_initial_position()` asks for a 1-indexed position, validates it (print + `continue`; return inside `try`) and returns it 0-indexed. `run()` prints the board, removes that peg, and prints it again. It does not receive the solver yet.

**`rows` semantics:** `TriangleGeometry(rows=4)` takes the **0-indexed last row** (4 → rows 0..4 → 15 cells, `total_cells = (rows+1)(rows+2)/2`). This is the same board as legacy `Board(5)`.

Design intent:
- Rules and geometry stay decoupled from the board's runtime peg state.
- Shared calculations live in one place (index↔coordinate conversion in `TriangleGeometry`, jump bits in `aplicar_salto`).
- `__main__` is the composition root: every object is built there and injected.

### In progress / next steps

1. Wire the solver into `Game` (inject it via the constructor), replay the solution step by step, and print each board.
2. Try other starting holes from `Game` and see which ones return `None`.
3. Optionally rename `BFSSolver` → `Solver`, use `Salto` in `valid_moves` too, and compare against a DFS/backtracking solver.

## Board Indexing

The triangular board is stored/numbered as a flat list with positions:
```
        0
      1   2
    3   4   5
  6   7   8   9
10  11  12  13  14
```
`TriangleGeometry.index_to_coord`/`coord_to_index` use this numbering, and bit `n` of `pegs` is cell `n`.

## Readme.md

`Readme.md` holds scratch notes in Spanish, not user docs: the hand derivation of the sub-triangle formula (`P1=P0+i`, `P2=P1+1`, `P3=P1+i+1`, `P4=P2+i+1`, `P5=P4+1`) and a list of candidate solver approaches for later (backtracking, Q-learning, DQN, MCTS, A*).

## Language

Code comments and user prompts are in Spanish.

## Working style

The user writes all the code as an OOP learning exercise. Explain, review, and verify by running code and basedpyright; don't implement in `main.py` unless explicitly asked. Mechanical actions such as commit/push are fine when asked.
