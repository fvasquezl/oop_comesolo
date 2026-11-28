from collections import deque
from itertools import count, groupby
from os import path

#     0 1 2 3 4
#   + ---------
# 0 | 0
# 1 | 0 1
# 2 | 0 1 2
# 3 | 0 1 2 3
# 4 | 0 1 2 3 4


def aplicar_salto(pegs: int, salto: tuple[int, int, int]) -> int:
    """Devuelve el estado tras aplicar salto. No modifica nada: pegs es un int."""

    origen, medio, destino = salto

    pegs &= ~(1 << origen)  # vacia origen
    pegs &= ~(1 << medio)  # vacia medio (la ficha comida)
    pegs |= 1 << destino  # llena destino

    return pegs


class TriangleGeometry:
    # Un salto recorre 3 celdas en linea (origen, medio, destino),
    # por eso cada sub-triangulo abarca 2 filas hacia abajo de su vertice.
    JUMP_SPAN: int = 2

    def __init__(self, rows: int = 4) -> None:
        self.rows: int = rows
        self.total_cells: int = (self.rows + 1) * (self.rows + 2) // 2
        # Vertices posibles: todas las celdas de las filas 0..rows-JUMP_SPAN
        last_vertex_row: int = self.rows - self.JUMP_SPAN
        self.subtriangles_no: int = (
            (last_vertex_row + 1) * (last_vertex_row + 2) // 2
            if last_vertex_row >= 0
            else 0
        )

    def get_subtriangles(self) -> list[tuple[int, int, int]]:
        """Regresa las 3 lineas (origen, medio, destino) de cada sub-triangulo."""
        triangles: list[tuple[int, int, int]] = []
        for f in range(self.rows - self.JUMP_SPAN + 1):
            for c in range(f + 1):
                # Lado izquierdo (vertical)
                triangles.append(
                    (
                        self.coord_to_index(f, c),
                        self.coord_to_index(f + 1, c),
                        self.coord_to_index(f + 2, c),
                    )
                )
                # Lado derecho (diagonal)
                triangles.append(
                    (
                        self.coord_to_index(f, c),
                        self.coord_to_index(f + 1, c + 1),
                        self.coord_to_index(f + 2, c + 2),
                    )
                )
                # Base (horizontal)
                triangles.append(
                    (
                        self.coord_to_index(f + 2, c),
                        self.coord_to_index(f + 2, c + 1),
                        self.coord_to_index(f + 2, c + 2),
                    )
                )

        return triangles

    def index_to_coord(self, pos: int) -> tuple[int, int]:
        """Dado un índice plano (0, 1, 2...), regresa (fila, columna)."""
        if not 0 <= pos < self.total_cells:
            raise IndexError(f"Indice {pos} fuera de rango [0, {self.total_cells - 1}]")
        row = 0
        while (row + 1) * (row + 2) // 2 <= pos:
            row += 1
        col = pos - row * (row + 1) // 2
        return (row, col)

    def coord_to_index(self, i: int, j: int) -> int:
        """Dado (fila, columna), regresa el índice plano correspondiente."""
        if not (0 <= i <= self.rows and 0 <= j <= i):
            raise IndexError(f"Coordenada ({i}, {j}) fuera del triangulo")
        return j + i * (i + 1) // 2


class BoardN:
    def __init__(self, geometry: TriangleGeometry) -> None:
        self.geometry: TriangleGeometry = geometry
        self.pegs: int = (1 << self.geometry.total_cells) - 1

    def has_peg(self, pos: int) -> bool:
        """¿Hay ficha en el indice plano pos (0-based)?"""
        return bool(self.pegs & (1 << pos))

    def remove(self, pos: int):
        """Apaga el bit pos"""
        self.pegs = self.pegs & ~(
            1 << pos
        )  # apaga el bit en el indce de la posicion (pos)

    def apply_move(self, salto: tuple[int, int, int]):
        """Aplica salto:origen y medio quedan vacios, destino se llena"""

        self.pegs = aplicar_salto(self.pegs, salto)

    def count(self) -> int:
        """Cuantas fichas quedan"""
        return self.pegs.bit_count()

    def print_board(self):
        """Construye las coordenadas como variable LOCAL y las imprimes con groupby."""
        celdas = (
            (*self.geometry.index_to_coord(pos=pos), pos)
            for pos in range(self.geometry.total_cells)
        )
        for fila, grupo in groupby(celdas, key=lambda c: c[0]):
            fila_str = [
                "1" if self.has_peg(pos) else "\033[33m0\033[0m"
                for (_, _, pos) in grupo
            ]
            print("  " * (self.geometry.rows - fila) + "   ".join(fila_str))


class RulesN:
    def __init__(self, geometry: TriangleGeometry) -> None:
        self.geometry: TriangleGeometry = geometry
        self.rules: dict[int, tuple[tuple[int, int], ...]] = self._build_rules()

    def _build_rules(self) -> dict[int, tuple[tuple[int, int], ...]]:
        """Convierte cada linea de subtriangulo en 2 saltos, agrupados por origen"""

        # {0: [(1, 3), (2, 5)], ...} Lista
        rules: dict[int, list[tuple[int, int]]] = {}
        triangles: list[tuple[int, int, int]] = self.geometry.get_subtriangles()

        for triangle in triangles:
            origen, medio, destino = triangle
            rules.setdefault(origen, []).append((medio, destino))
            rules.setdefault(destino, []).append((medio, origen))

        # {0: ((1, 3), (2, 5)), ...} Tupla
        return {k: tuple(v) for k, v in rules.items()}

    def moves_from(self, origen: int) -> tuple[tuple[int, int], ...]:
        """Saltos (medio,destino) posibles desde el origen"""
        return self.rules.get(origen, ())

    def valid_moves(self, pegs: int) -> list[tuple[int, int, int]]:
        """Saltos (origen, medio, destino) legales en el estado pegs"""

        saltos: tuple[tuple[int, int], ...] = ()
        res: list[tuple[int, int, int]] = []

        for origen in range(self.geometry.total_cells):
            if pegs & (1 << origen):
                saltos = self.moves_from(origen)
                for medio, destino in saltos:
                    if pegs & (1 << medio) and not (pegs & (1 << destino)):
                        res.append((origen, medio, destino))

        return res


"""
class BFSSolver:
    #Resuelve usando BFS + Bitmask. Encuentra TODAS las soluciones.

    def __init__(self, board: Board, rules: dict):
        self.board = board
        self.rules = rules

    def solve(self) -> list:
        initial_state = self._board_to_bitmask()
        queue = deque([(initial_state, [])])
        visited = {initial_state}
        all_solutions = []

        while queue:
            current_state, path = queue.popleft()

            if self._count_pegs_bitmask(current_state) == 1:
                all_solutions.append(path)
                continue

            for new_state, origin, delete, dest in self._get_valid_moves_bitmask(
                current_state
            ):
                if new_state not in visited:
                    visited.add(new_state)
                    queue.append((new_state, path + [(origin, delete, dest)]))

        return all_solutions if all_solutions else None
"""


class BFSSolver:
    def __init__(self, rules: RulesN):
        self.rules: RulesN = rules

    def solve(self, pegs: int) -> list[tuple[int, int, int]] | None:
        """Busca una secuencia de saltos que deje 1 ficha. None si no existe."""

        visited = {pegs}
        queue = deque([(pegs, [])])

        while queue:
            estado, camino = queue.popleft()
            if estado.bit_count() == 1:
                return

            for origen, borrar, destino in self.rules.valid_moves(estado):
                nuevo = aplicar_salto(estado, salto=salto)
                if nuevo not in visited:
                    visited.add(nuevo)
                    queue.append((nuevo, path[origen, borrar, destino]))

        if queue.count() == 0:
            print("No hay solucion")


class Game:
    def __init__(self, board: BoardN) -> None:
        self.board: BoardN = board

    def ask_initial_position(self) -> int:
        """Pide al usuario una posicion 1-based, la  valida y la devuelve 0-based."""
        max_pos = self.board.geometry.total_cells

        while True:
            try:
                init_pos = int(input(f"Posicion a eliminar[1-{max_pos}]:"))
                if not (1 <= init_pos <= max_pos):
                    print(f"Solo valores entre 1 y {max_pos} son permitidos.")
                    continue
                return init_pos - 1
            except ValueError:
                print("Entrada invalida. Por favor ingrese numeros validos.")

    def run(self) -> None:
        """Orquesta la partida: muestra, pide, quita la ficha muestra."""
        self.board.print_board()
        pos = self.ask_initial_position()
        self.board.remove(pos)
        self.board.print_board()


if __name__ == "__main__":
    rows = 4
    t = TriangleGeometry(rows=rows)
    b = BoardN(geometry=t)
    r = RulesN(t)
    s = BFSSolver(r)
    b.remove(0)
    solucion = s.solve(b.pegs)
    print(len(solucion))  # debe dar 13
    for salto in solucion:  # reproducirla en el tablero
        b.apply_move(salto)
    b.print_board()  # debe quedar una sola ficha
    print(b.count())  # 1
    # game = Game(b)

    # game.run()
