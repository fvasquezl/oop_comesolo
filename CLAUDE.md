# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Comesolo is a Python implementation of triangular Peg Solitaire (also known as "Cracker Barrel puzzle"). The game uses a triangular board where pieces can jump over adjacent pieces to remove them, with the goal of leaving as few pieces as possible.

This project also doubles as an OOP study exercise: `main.py` was rewritten from a flat-index representation to a coordinate/bitmask-based one, as a way to practice composition, dependency injection, and Python typing. The port is complete and the legacy code has been removed.

## Running the Application

```bash
python main.py
```

`main.py` runs an interactive game. `__main__` is the composition root: it builds `TriangleGeometry(rows=4)`, `BoardN` and `RulesN`, asks which algorithm to use (`[1] BFS`, `[2] DFS`; any other input falls back to DFS), builds that solver into `s: Solver` with `match`, injects them into `Game(board, solver)` and calls `run()`.

`run()` behaves like this:
- It prints the full board and asks for a position in `[1-15]`. `0`, Ctrl+D and Ctrl+C exit with `Hasta Luego`.
- After the user picks a position, it prints `Eliminamos la posicion N` and the board with that hole.
- It solves the puzzle and replays it: for each step it prints `Paso n: A salta sobre B y cae en C` (1-based) and then the board after that jump. It ends with `Quedan N ficha(s)`.
- If `solve` returns `None`, it prints `No se encontro una solucion`. On the 15-cell board this never happens: every one of the 15 starting holes has a 13-jump solution (verified).

**Current state:** everything works, basedpyright reports 0 errors and 0 warnings, and `ruff check` passes.

There are no runtime dependencies (stdlib only: `itertools`, `collections`) and no test suite, so no venv is needed (no `.venv` exists on this machine). Type checking and linting use the Mason-installed tools that Neovim also uses:
- `~/.local/share/nvim/mason/bin/basedpyright main.py`
- `~/.local/share/nvim/mason/bin/ruff check main.py`

To check behavior without typing, pipe input; the first line is the solver choice: `printf '1\n0\n' | python main.py` (BFS, then exit), `printf '2\nx\n99\n3\n' | python main.py` (DFS; invalid, out of range, then solve). You can also import the classes from `python -c`; importing `main` does not start the game.

## Architecture

### Components

- **`type Salto = tuple[int, int, int]`** (module-level PEP 695 alias, `(origen, medio, destino)`). It must stay at module scope: basedpyright rejects a `type` statement inside a function. Used by `aplicar_salto`, `BoardN.apply_move`, `RulesN.valid_moves`, `Solver.solve` (and both implementations) and `Game.run`. Don't reuse it for tuples that merely have the same shape: `print_board`'s `(fila, col, pos)` cells are annotated as `Generator[tuple[int, int, int], None, None]`, not as `Salto`.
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
  - `valid_moves(pegs) -> list[Salto]` iterates `self.moves_from(origen)` directly and returns the legal `(origen, medio, destino)` jumps: origin and middle occupied, destination empty. It is verified: with peg 0 removed it gives `[(3, 1, 0), (5, 2, 0)]`, and on a full board it gives `[]`.
- **Solver** (`typing.Protocol`): the contract `solve(self, pegs: int) -> list[Salto] | None`, body `...`. The solvers don't inherit from it; basedpyright checks them structurally. `Game` and `__main__`'s `s` are typed `Solver`, so either implementation can be injected (polymorphism).
- **DFSSolver**: identical to `BFSSolver` except it takes from the other end: `stack.pop()` (LIFO, most recent) instead of `queue.popleft()`. It still uses a `deque` and `visited`. It solves all 15 holes in ~19 ms vs ~140 ms for BFS, and usually finds a different 13-jump solution.
- **BFSSolver**: receives only `RulesN`. It works on plain `int` states (immutable and hashable), not on a `BoardN`. Its only job is searching: legality comes from `rules.valid_moves` and the next state from `aplicar_salto`.
  - `solve(pegs) -> list[Salto] | None`: a `queue: deque[tuple[int, list[Salto]]]` of `(estado, camino)` pairs, `visited = {pegs}`, and `estado.bit_count() == 1` as the goal (returns `camino`). For each `salto` in `valid_moves(estado)`, it computes `nuevo = aplicar_salto(estado, salto)`; if unseen, it adds it to `visited` and enqueues `(nuevo, camino + [salto])`. `camino + [salto]` builds a new list on purpose, because sibling states share the parent's `camino`, so `.append` would mix their paths. It returns `None` when the queue empties. It doesn't print anything: the caller reports "no solution".
  - It explores about 3000 states for the "peg 0 removed" board and returns 13 jumps.
  - Every jump removes exactly one peg, so every solution from 14 pegs has exactly 13 jumps. BFS's "shortest path" therefore gains nothing here; `DFSSolver` is the faster alternative.
- **Game**: user interaction during the game (`__main__` only asks for the algorithm). Receives a `BoardN` and a `Solver` (both injected) and doesn't know which algorithm it got.
  - `ask_initial_position() -> int | None` returns the position 0-indexed, or `None` when the user types `0` to exit. The `0` check comes before the range check. `EOFError`/`KeyboardInterrupt` also return `None`. Invalid input is reported with print + `continue`, and the method returns inside `try`.
  - `run()` uses early returns (`if pos is None: return`, `if saltos is None: return`), so the type is narrowed and the replay loop isn't nested. It numbers steps with `enumerate(saltos, start=1)`, and adds 1 to every index it shows.

**`rows` semantics:** `TriangleGeometry(rows=4)` takes the **0-indexed last row** (4 → rows 0..4 → 15 cells, `total_cells = (rows+1)(rows+2)/2`).

Design intent:
- Rules and geometry stay decoupled from the board's runtime peg state.
- Shared calculations live in one place (index↔coordinate conversion in `TriangleGeometry`, jump bits in `aplicar_salto`).
- `__main__` is the composition root: every object is built there and injected.

### Next steps (agreed plan, the user writes the code)

1. ~~Stack DFS solver~~ and ~~`Solver` Protocol + choice in `__main__`~~: **done (2026-11-30)**. Still open from this step: a recursive DFS (backtracking) version, and measuring states explored per solver with `time.perf_counter()`. Optional: `BFSSolver` and `DFSSolver` duplicate the same body; factoring that out is a possible later exercise.
3. **Different solutions per game:** the user wants to play the same starting hole several times and see different solutions.
   - First, a DFS that shuffles `valid_moves` with an injected `random.Random`, so a seed makes runs reproducible.
   - Then add "jugar otra vez" in `Game`. `BoardN` has no reset method yet; deciding where that responsibility lives is part of the exercise.
   - Later, a generator (`yield`) that enumerates all solutions. It must drop `visited`, which is why the current solver only ever finds one solution; it can memoize dead states instead.
4. Then: greedy best-first with a solvability heuristic, MCTS/random-playout stats, tabular Q-learning, and DQN last. See the corrected algorithm notes in `Readme.md`.

Measured facts (15 cells, scratch scripts, not in `main.py`):
- Distinct solutions per starting hole (1-based):
  - 29 760 from 1, 11 and 15;
  - 85 258 from 4, 6 and 13;
  - 1 550 from 5, 8 and 9;
  - 14 880 from the rest.
- From hole 1 the last peg can end on cells 1, 7, 10 or 13.
- BFS explores 1651–4233 states (~184 ms for all 15 holes); a stack DFS explores 19–816 (~19 ms).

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

## DOCUMENTACION.md

Spanish learning/porting guide: game rules, cell numbering formulas, bitmask operations, architecture diagram, sub-triangle jump generation, BFS pseudocode, a Python→other-language equivalence table, and practice ideas. `main.py` also has a module docstring and detailed Spanish docstrings/comments on every class and method. Keep both in sync when the code changes.

## Readme.md

`Readme.md` holds the user's scratch notes in Spanish, not user docs.
- The top part is the hand derivation of the sub-triangle formula (`P1=P0+i`, `P2=P1+1`, `P3=P1+i+1`, `P4=P2+i+1`, `P5=P4+1`); leave it as is.
- Below it is an "Algoritmos posibles" section, corrected with measured data on 2026-11-27. It notes that A* with "pegs left" as the heuristic is useless here, because every solution has 13 jumps, and that a solvability heuristic, i.e. greedy best-first, is what works. It ends with the recommended order.

## Language

Code comments and user prompts are in Spanish.

## Working style

The user writes all the code as an OOP learning exercise. Explain, review, and verify by running code and basedpyright; don't implement in `main.py` unless explicitly asked. Mechanical actions such as commit/push are fine when asked.
