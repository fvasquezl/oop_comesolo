from itertools import groupby
from readline import append_history_file

#     0 1 2 3 4
#   + ---------
# 0 | 0
# 1 | 0 1
# 2 | 0 1 2
# 3 | 0 1 2 3
# 4 | 0 1 2 3 4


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
        self.pegs = self.pegs & ~(1 << pos)

    def apply_move(self, origen: int, medio: int, destino: int):
        """Aplica salto:origen y medio quedan vacios, destino se llena"""
        self.pegs &= ~(1 << origen)
        self.pegs &= ~(1 << medio)
        self.pegs |= 1 << destino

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
# NOTA: si se reactiva este bloque, faltan los imports:
#   from collections import deque
#   from random import choice
#   import time

class Board:
    def __init__(self, rows: int):
        self.rows: int = rows
        self.cells: list[str] = []
        self.cells_length: int = self.rows * (self.rows + 1) // 2
        self.initialize_cells()

    def initialize_cells(self, default_value: str = "1"):
        self.cells = [default_value] * self.cells_length

    def print_cells(self):
        start_pos = 0
        for i in range(self.rows):
            end_pos = start_pos + i + 1
            values = self.cells[start_pos:end_pos]
            row_str = [
                f"\033[33m{value}\033[0m" if value == "0" else value for value in values
            ]
            print("  " * (self.rows - i) + "   ".join(row_str))
            start_pos = end_pos

    def apply_move(self, origin: int, delete: int, destination: int):
        self.cells[origin] = "0"
        self.cells[delete] = "0"
        self.cells[destination] = "1"


class Rules:
    def __init__(self, rows: int):
        self.total_rows: int = rows
        self.triangle_depth: int = 3
        self.max_rows: int = self.total_rows - self.triangle_depth + 1
        self.rules = self.find_rules()

    def generate_all_sub_triangle_rules(self) -> list:
        all_rules_list = []

        # i: Renglón de inicio (P0)
        for i in range(1, self.max_rows + 1):
            # 1. Calcular el valor del primer elemento en el renglón 'i' (T_{i-1})
            start_of_row = (i - 1) * i // 2

            # j: Columna de inicio (P0)
            for j in range(i):
                # 2. Definir los 6 puntos del sub-triángulo
                P0 = start_of_row + j
                P1 = P0 + i
                P2 = P1 + 1
                P3 = P1 + i + 1  # (P1 + i + 1)
                P4 = P2 + i + 1  # (P2 + i + 1)
                P5 = P4 + 1

                # 3. Generar las 6 reglas de salto (3 de ida, 3 de vuelta)
                lines = [
                    (P0, P1, P3),
                    (P3, P1, P0),  # Vertical
                    (P0, P2, P5),
                    (P5, P2, P0),  # Diagonal Derecha
                    (P3, P4, P5),
                    (P5, P4, P3),  # Horizontal/Base
                ]

                all_rules_list.extend(lines)

        return all_rules_list

    def find_rules(self) -> dict:
        all_rules_list = self.generate_all_sub_triangle_rules()
        all_rules_dict = {}

        # 1. Recolección y Eliminación de Duplicados
        for origin, delete, destination in all_rules_list:
            movement = [delete, destination]

            if origin not in all_rules_dict:
                all_rules_dict[origin] = []

            if movement not in all_rules_dict[origin]:
                all_rules_dict[origin].append(movement)

        # 2. Ordenamiento Final
        for origin in all_rules_dict:
            all_rules_dict[origin].sort()

        return dict(sorted(all_rules_dict.items()))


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

    def _board_to_bitmask(self) -> int:
        #Convierte el tablero a bitmask.
        bitmask = 0
        for i, cell in enumerate(self.board.cells):
            if cell == "1":
                bitmask |= 1 << i
        return bitmask

    def _count_pegs_bitmask(self, bitmask: int) -> int:
        #Cuenta bits encendidos.
        return bin(bitmask).count("1")

    def _get_valid_moves_bitmask(self, bitmask: int) -> list:
        #Obtiene movimientos válidos para un estado bitmask.
        valid_moves = []
        for origin, rules in self.rules.items():
            if bitmask & (1 << origin):
                for delete, destination in rules:
                    has_delete = bitmask & (1 << delete)
                    has_dest = bitmask & (1 << destination)

                    if has_delete and not has_dest:
                        new_bitmask = bitmask
                        new_bitmask &= ~(1 << origin)
                        new_bitmask &= ~(1 << delete)
                        new_bitmask |= 1 << destination
                        valid_moves.append((new_bitmask, origin, delete, destination))
        return valid_moves


class Comesolo:
    def __init__(self, rows: int):
        self.board = Board(rows)
        self.rules = Rules(rows).rules
        self.create_board()

    def create_board(self):
        max_pos = self.board.cells_length
        while True:
            try:
                init_pos = int(input(f"Posicion a eliminar[1-{max_pos}]:"))
                if not (1 <= init_pos <= max_pos):
                    raise IndexError
                self.board.cells[init_pos - 1] = "0"
                break
            except ValueError:
                print("Entrada invalida. Por favor ingrese numeros validos.")
            except IndexError:
                print(f"Solo valores entre 1 y {max_pos} son permitidos.")
            except Exception as e:  # Catch any other unexpected errors
                print(f"Un error inesperado se ha generado: {e}")
                print("Intente de nuevo.")

        self.board.print_cells()

    def solve(self):
        #Encuentra todas las soluciones óptimas y ejecuta una aleatoriamente
        print("\nBuscando todas las soluciones óptimas...")
        solver = BFSSolver(self.board, self.rules)
        solutions = solver.solve()

        if solutions is None:
            print("No se encontró solución para esta configuración.")
            return False

        print(
            f"Se encontraron {len(solutions)} soluciones óptimas de {len(solutions[0])} movimientos."
        )
        solution = choice(solutions)
        print("Ejecutando una solución aleatoria...\n")
        time.sleep(0.5)

        for origin, delete, destination in solution:
            self.board.apply_move(origin, delete, destination)
            print(f"Movimiento: {origin} -> {destination} (Elimina {delete})")
            self.board.print_cells()
            time.sleep(0.5)

        pegs_left = self.board.cells.count("1")
        print(f"\n¡Puzzle resuelto! Fichas restantes: {pegs_left}")
        return True

"""


class Solver:
    def __init__(self, rules: RulesN):
        self.rules: RulesN = rules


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
    b.remove(0)  # quitas la punta, como haría el jugador
    print(r.valid_moves(b.pegs))  # → debería dar [(3, 1, 0), (5, 2, 0)]

    # game = Game(b)

    # game.run()
