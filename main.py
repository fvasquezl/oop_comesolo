"""Comesolo: solitario de fichas en un tablero triangular (Peg Solitaire).

Reglas del juego
----------------
- El tablero es un triangulo de celdas; al inicio TODAS tienen ficha.
- El jugador quita una ficha para dejar el primer hueco.
- Un movimiento ("salto") toma una ficha (origen), la hace saltar en linea
  recta sobre una ficha vecina (medio) y la deja en un hueco vacio (destino).
  La ficha del medio se "come" (se retira del tablero).
- Cada salto quita exactamente una ficha. El objetivo es dejar solo una.

Organizacion del codigo (de lo mas basico a lo mas alto)
--------------------------------------------------------
1. ``Salto`` / ``aplicar_salto``: el tipo de un movimiento y la unica funcion
   que sabe como cambia el estado al saltar.
2. ``TriangleGeometry``: matematica pura del triangulo (cuantas celdas hay,
   conversion indice <-> (fila, columna), lineas donde se puede saltar).
3. ``BoardN``: el estado de UNA partida (que celdas tienen ficha) y su dibujo.
4. ``RulesN``: que saltos existen en el triangulo y cuales son legales en un
   estado dado.
5. ``Solver`` (contrato) y sus implementaciones ``BFSSolver`` / ``DFSSolver``:
   buscan una secuencia de saltos que deje una sola ficha.
6. ``Game``: interaccion con el usuario (pedir datos, mostrar resultados).
7. ``__main__``: construye todas las piezas, elige el solver y las conecta
   (raiz de composicion).

Cada clase recibe en su constructor los objetos que necesita (inyeccion de
dependencias) en lugar de crearlos ella misma. Asi cada pieza se puede
entender, probar y reemplazar por separado.

Representacion del estado: bitmask
----------------------------------
El estado del tablero es UN SOLO entero (``int``). El bit ``n`` del entero
vale 1 si la celda ``n`` tiene ficha y 0 si esta vacia. Ejemplo con 15 celdas:

    tablero lleno           -> 0b111111111111111  (15 unos)
    sin la ficha de la celda 0 -> 0b111111111111110

Operaciones de bits usadas en todo el archivo (equivalentes en C/Java/JS/Rust):

    1 << n            un entero con SOLO el bit n encendido ("mascara" de n)
    pegs & (1 << n)   distinto de 0 si la celda n tiene ficha (consultar)
    pegs & ~(1 << n)  apaga el bit n (vaciar la celda n)
    pegs | (1 << n)   enciende el bit n (poner ficha en n)
    pegs.bit_count()  cuantos bits valen 1 (= cuantas fichas quedan)

Ventajas: copiar el estado es copiar un numero, compararlo es comparar dos
numeros y se puede guardar en un ``set`` para recordar estados ya vistos.
Al portar: 15 o 21 celdas caben en un entero de 32 bits; hasta 64 celdas
caben en un entero de 64 bits (``uint64_t``, ``long``, ``u64``). Python no
tiene limite, otros lenguajes si.

Numeracion de las celdas (indice plano, 0-based)
------------------------------------------------
Las celdas se numeran fila por fila, de izquierda a derecha::

            0
          1   2
        3   4   5
      6   7   8   9
    10  11  12  13  14

Y la misma celda vista como (fila, columna)::

        columna
          0 1 2 3 4
        + ---------
      0 | 0
    f 1 | 0 1
    i 2 | 0 1 2
    l 3 | 0 1 2 3
    a 4 | 0 1 2 3 4

La fila ``i`` tiene ``i + 1`` celdas. Internamente todo es 0-based; solo lo
que se le muestra al usuario se convierte a 1-based (de 1 a 15).
"""

# deque: insercion/extraccion O(1) en ambos extremos (cola del BFS, pila del DFS).
from collections import deque

# Generator: solo se usa para anotar el tipo de una expresion generadora.
from collections.abc import Generator

# groupby: agrupa elementos consecutivos con la misma clave (para las filas).
from itertools import groupby
from typing import Protocol

# Un salto es la terna (origen, medio, destino), cada una un indice plano:
#   origen  -> celda donde esta la ficha que se mueve
#   medio   -> celda de la ficha que se come
#   destino -> celda vacia donde cae la ficha
# `type X = ...` (Python 3.12+) solo le da un NOMBRE al tipo; para el
# verificador de tipos es exactamente tuple[int, int, int].
# Al portar: un struct/record de 3 enteros, o un arreglo de 3 enteros.
type Salto = tuple[int, int, int]


def aplicar_salto(pegs: int, salto: Salto) -> int:
    """Devuelve el estado que resulta de aplicar ``salto`` al estado ``pegs``.

    Es una funcion pura: no modifica nada, solo calcula y devuelve un entero
    nuevo (los ``int`` de Python son inmutables). Es el UNICO lugar del
    programa que sabe como cambian los bits al saltar; tanto el tablero
    (``BoardN``) como los solvers (``BFSSolver``, ``DFSSolver``) la reutilizan.

    No verifica que el salto sea legal: eso es trabajo de
    ``RulesN.valid_moves``.

    Ejemplo (celdas 3 -> 1 -> 0, con el hueco en 0):
        antes:   0 vacia, 1 llena, 3 llena
        despues: 0 llena, 1 vacia, 3 vacia
    """

    origen, medio, destino = salto  # desempaquetar la terna

    pegs &= ~(1 << origen)  # vacia origen (la ficha se va de ahi)
    pegs &= ~(1 << medio)  # vacia medio (la ficha comida)
    pegs |= 1 << destino  # llena destino (la ficha llega aqui)

    return pegs


class TriangleGeometry:
    """Geometria pura del tablero triangular; no sabe nada de fichas.

    Responde preguntas que dependen SOLO de la forma del triangulo:
    cuantas celdas hay, como convertir entre indice plano y (fila, columna),
    y en que lineas de 3 celdas se puede saltar.

    Ojo con ``rows``: es el indice (0-based) de la ULTIMA fila, no la
    cantidad de filas. ``rows=4`` -> filas 0..4 -> 5 filas -> 15 celdas.
    """

    # Un salto recorre 3 celdas en linea (origen, medio, destino), o sea
    # avanza 2 posiciones. Por eso cada sub-triangulo abarca 2 filas hacia
    # abajo de su vertice. Es constante de clase (no del constructor) porque
    # los desplazamientos de get_subtriangles() estan escritos para 2.
    JUMP_SPAN: int = 2

    def __init__(self, rows: int = 4) -> None:
        self.rows: int = rows
        # Numero triangular: 1 + 2 + ... + (rows + 1) celdas.
        # rows=4 -> 5 * 6 / 2 = 15.  (// es division entera)
        self.total_cells: int = (self.rows + 1) * (self.rows + 2) // 2
        # Vertices posibles de un sub-triangulo: todas las celdas de las
        # filas 0..rows-JUMP_SPAN (debajo de ellas debe haber 2 filas mas).
        last_vertex_row: int = self.rows - self.JUMP_SPAN
        # Tambien es un numero triangular. Si el tablero tiene menos de 3
        # filas no cabe ningun salto y el resultado es 0.
        # rows=4 -> last_vertex_row=2 -> 3 * 4 / 2 = 6 sub-triangulos.
        self.subtriangles_no: int = (
            (last_vertex_row + 1) * (last_vertex_row + 2) // 2
            if last_vertex_row >= 0
            else 0
        )

    def get_subtriangles(self) -> list[tuple[int, int, int]]:
        """Devuelve todas las lineas de 3 celdas donde se puede saltar.

        Idea: todo salto ocurre sobre un lado de algun "sub-triangulo" de
        3 filas. Para cada vertice (f, c), el sub-triangulo es::

                      (f, c)
                (f+1, c)  (f+1, c+1)
            (f+2, c)  (f+2, c+1)  (f+2, c+2)

        y sus 3 lados son las 3 lineas devueltas para ese vertice:
          - izquierdo: (f, c)   -> (f+1, c)   -> (f+2, c)
          - derecho:   (f, c)   -> (f+1, c+1) -> (f+2, c+2)
          - base:      (f+2, c) -> (f+2, c+1) -> (f+2, c+2)

        Cada terna se devuelve como indices planos (extremo, medio, extremo).
        Ningun lado se repite entre sub-triangulos, y juntos cubren todas las
        lineas posibles. Con 15 celdas: 6 vertices x 3 lados = 18 lineas.
        """
        triangles: list[tuple[int, int, int]] = []
        # f recorre las filas que pueden ser vertice; c cada columna de esa
        # fila (la fila f tiene f + 1 celdas, de ahi range(f + 1)).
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
        """Convierte un indice plano (0, 1, 2...) en (fila, columna).

        La fila ``row`` empieza en el indice ``row * (row + 1) / 2`` (la
        cantidad de celdas de todas las filas anteriores). Se busca la fila
        avanzando hasta que la siguiente ya empiece despues de ``pos``; la
        columna es la distancia desde el inicio de esa fila.

        Ejemplo: pos=7 -> fila 3 (empieza en 6) -> columna 7 - 6 = 1.
        Lanza IndexError si ``pos`` no es una celda del triangulo.
        Es la inversa de ``coord_to_index``.
        """
        if not 0 <= pos < self.total_cells:
            raise IndexError(f"Indice {pos} fuera de rango [0, {self.total_cells - 1}]")
        row = 0
        # (row + 1) * (row + 2) // 2 es donde empieza la fila row + 1.
        while (row + 1) * (row + 2) // 2 <= pos:
            row += 1
        col = pos - row * (row + 1) // 2
        return (row, col)

    def coord_to_index(self, i: int, j: int) -> int:
        """Convierte (fila ``i``, columna ``j``) en el indice plano.

        indice = (celdas de las filas anteriores) + columna
               = i * (i + 1) / 2 + j

        Ejemplo: (3, 1) -> 3 * 4 / 2 + 1 = 7.
        Lanza IndexError si la coordenada cae fuera del triangulo
        (fila fuera de 0..rows, o columna mayor que la fila).
        Es la inversa de ``index_to_coord``.
        """
        if not (0 <= i <= self.rows and 0 <= j <= i):
            raise IndexError(f"Coordenada ({i}, {j}) fuera del triangulo")
        return j + i * (i + 1) // 2


class BoardN:
    """Estado de una partida (que celdas tienen ficha) y su dibujo en consola.

    No crea su propia geometria: la recibe en el constructor (inyeccion de
    dependencias). No sabe de reglas ni pide datos al usuario; solo guarda
    el estado, lo modifica cuando se le indica y lo muestra.
    """

    def __init__(self, geometry: TriangleGeometry) -> None:
        self.geometry: TriangleGeometry = geometry
        # Todas las celdas llenas: (1 << n) - 1 son n bits en 1.
        # Con 15 celdas: (1 << 15) - 1 = 0b111111111111111.
        self.pegs: int = (1 << self.geometry.total_cells) - 1

    def has_peg(self, pos: int) -> bool:
        """Indica si hay ficha en el indice plano ``pos`` (0-based)."""
        return bool(self.pegs & (1 << pos))

    def remove(self, pos: int):
        """Quita la ficha de la celda ``pos`` (apaga su bit)."""
        self.pegs = self.pegs & ~(1 << pos)  # apaga el bit en (pos)

    def apply_move(self, salto: Salto):
        """Aplica ``salto`` al tablero: origen y medio quedan vacios, destino lleno.

        Delega el calculo en ``aplicar_salto`` y guarda el resultado.
        No comprueba que el salto sea legal.
        """

        self.pegs = aplicar_salto(self.pegs, salto)

    def count(self) -> int:
        """Devuelve cuantas fichas quedan (bits en 1)."""
        return self.pegs.bit_count()

    def print_board(self):
        """Dibuja el triangulo: ``1`` = ficha, ``0`` amarillo = hueco.

        Pasos:
        1. Genera, para cada celda, la terna (fila, columna, indice).
        2. ``groupby`` junta las celdas consecutivas de la misma fila.
        3. Cada fila se sangra con 2 espacios por cada fila que falta hasta
           la ultima; asi se forma el triangulo. Las celdas se separan con
           3 espacios.

        ``\\033[33m ... \\033[0m`` son codigos ANSI: pintan de amarillo y
        luego restauran el color. Al portar, se pueden omitir sin problema.
        """
        # Expresion generadora: produce las ternas una a una, bajo demanda,
        # sin construir una lista completa. El `*` desempaqueta (fila, col)
        # dentro de la nueva tupla: (fila, col, pos).
        celdas: Generator[tuple[int, int, int], None, None] = (
            (*self.geometry.index_to_coord(pos=pos), pos)
            for pos in range(self.geometry.total_cells)
        )
        print()
        # groupby devuelve (clave, grupo); la clave es c[0] = la fila.
        # Funciona porque las celdas ya vienen ordenadas por fila.
        for fila, grupo in groupby(celdas, key=lambda c: c[0]):
            fila_str: list[str] = [
                "1" if self.has_peg(pos) else "\033[33m0\033[0m"
                for (_, _, pos) in grupo
            ]
            print("  " * (self.geometry.rows - fila) + "   ".join(fila_str))


class RulesN:
    """Reglas de salto del triangulo.

    Depende solo de la geometria, nunca guarda el estado de una partida:
    los metodos que necesitan saber donde hay fichas reciben ``pegs`` como
    argumento. Por eso el mismo objeto sirve para cualquier tablero del
    mismo tamano, y el solver puede consultarlo con miles de estados.
    """

    def __init__(self, geometry: TriangleGeometry) -> None:
        self.geometry: TriangleGeometry = geometry
        # Se calcula una sola vez al crear el objeto.
        self.rules: dict[int, tuple[tuple[int, int], ...]] = self._build_rules()

    def _build_rules(self) -> dict[int, tuple[tuple[int, int], ...]]:
        """Construye el diccionario ``{origen: ((medio, destino), ...)}``.

        Cada linea (a, m, b) de ``get_subtriangles`` permite 2 saltos, uno en
        cada sentido: a -> b comiendo m, y b -> a comiendo m. Ambos se
        guardan bajo su celda de origen. Con 15 celdas: 18 lineas x 2 =
        36 saltos.

        Primero se acumulan en listas (que se pueden ampliar) y al final se
        convierten en tuplas (inmutables) para que nadie pueda alterar las
        reglas desde fuera. El guion bajo inicial indica que es un metodo
        de uso interno.
        """

        # {0: [(1, 3), (2, 5)], ...} Lista
        rules: dict[int, list[tuple[int, int]]] = {}
        triangles: list[tuple[int, int, int]] = self.geometry.get_subtriangles()

        for triangle in triangles:
            origen, medio, destino = triangle
            # setdefault(k, []) devuelve la lista de k, creandola vacia si
            # aun no existe; luego se le agrega el salto.
            rules.setdefault(origen, []).append((medio, destino))  # ida
            rules.setdefault(destino, []).append((medio, origen))  # vuelta

        # {0: ((1, 3), (2, 5)), ...} Tupla
        return {k: tuple(v) for k, v in rules.items()}

    def moves_from(self, origen: int) -> tuple[tuple[int, int], ...]:
        """Saltos ``(medio, destino)`` que la geometria permite desde ``origen``.

        No mira el estado del tablero: son los saltos *posibles*, no los
        *legales*. Devuelve una tupla vacia si la celda no tiene saltos.
        """
        return self.rules.get(origen, ())

    def valid_moves(self, pegs: int) -> list[Salto]:
        """Saltos ``(origen, medio, destino)`` legales en el estado ``pegs``.

        Un salto es legal si:
          - origen tiene ficha (es la que se mueve),
          - medio tiene ficha (es la que se come),
          - destino esta vacio (es donde cae).

        Ejemplo: tablero lleno salvo la celda 0 -> [(3, 1, 0), (5, 2, 0)].
        Con el tablero completamente lleno no hay ningun salto legal: [].
        """

        res: list[Salto] = []

        for origen in range(self.geometry.total_cells):
            if pegs & (1 << origen):  # solo celdas con ficha pueden saltar
                for medio, destino in self.moves_from(origen):
                    if pegs & (1 << medio) and not (pegs & (1 << destino)):
                        res.append((origen, medio, destino))

        return res


class Solver(Protocol):
    """Contrato que debe cumplir cualquier solver (``BFSSolver``, ``DFSSolver``...).

    Un ``Protocol`` no tiene codigo: solo describe una "forma". Cualquier
    clase que tenga un metodo ``solve(pegs) -> list[Salto] | None`` cuenta
    como ``Solver``, aunque no herede de esta clase ni la mencione
    (tipado estructural o *duck typing*: "si camina como pato, es pato").

    Gracias a esto ``Game`` recibe ``solver: Solver`` y llama
    ``self.solver.solve(...)`` sin saber que algoritmo hay detras
    (polimorfismo). Quien decide cual usar es ``__main__``.

    Al portar: equivale a una ``interface`` en Java/C#/TypeScript o a un
    ``trait`` en Rust (alla si hay que declarar que la clase la implementa).
    """

    def solve(self, pegs: int) -> list[Salto] | None: ...


class DFSSolver:
    """Busca una secuencia de saltos que deje una sola ficha.

    Usa busqueda en profundidad (DFS, *Depth-First Search*): sigue un
    camino hasta el fondo y, si no lleva a la meta, retrocede al ultimo
    punto donde quedaba otra opcion. Usa una pila LIFO.

    El codigo es el mismo que ``BFSSolver``; la unica diferencia es de que
    extremo se saca el siguiente estado: ``pop()`` (el mas reciente) en
    lugar de ``popleft()`` (el mas antiguo).

    Como toda solucion tiene 13 saltos, ir directo al fondo llega antes:
    en el tablero de 15 celdas explora decenas o cientos de estados contra
    miles del BFS (unas 7 veces mas rapido para los 15 huecos iniciales).
    La solucion que encuentra suele ser distinta a la del BFS.
    """

    def __init__(self, rules: RulesN):
        self.rules: RulesN = rules

    def solve(self, pegs: int) -> list[Salto] | None:
        """Devuelve la lista de saltos para pasar de ``pegs`` a 1 ficha, o None.

        Mismo algoritmo que ``BFSSolver.solve`` cambiando la cola por una
        pila: el ultimo estado agregado es el primero que se explora, asi
        que siempre se continua desde el estado mas profundo.
        """

        visited: set[int] = {pegs}
        # Cada elemento de la pila: (estado, saltos hechos para llegar a el).
        # Se usa deque por simetria con BFS; una list normal tambien sirve.
        stack: deque[tuple[int, list[Salto]]] = deque([(pegs, [])])

        while stack:
            estado, camino = stack.pop()  # LIFO: sale el mas reciente
            if estado.bit_count() == 1:
                return camino

            for salto in self.rules.valid_moves(pegs=estado):
                nuevo = aplicar_salto(pegs=estado, salto=salto)
                if nuevo not in visited:
                    visited.add(nuevo)
                    stack.append((nuevo, camino + [salto]))

        return None


class BFSSolver:
    """Busca una secuencia de saltos que deje una sola ficha.

    Usa busqueda en anchura (BFS, *Breadth-First Search*): explora los
    estados por "niveles" (todos los alcanzables con 1 salto, luego con 2,
    etc.) usando una cola FIFO.

    Trabaja con estados ``int`` (bitmasks), no con un ``BoardN``: asi cada
    estado es un valor barato de copiar, comparar y guardar en un ``set``.
    Solo busca; la legalidad la decide ``RulesN`` y el estado siguiente lo
    calcula ``aplicar_salto``.

    Nota: como cada salto quita exactamente una ficha, toda solucion desde
    14 fichas tiene 13 saltos. El "camino mas corto" que garantiza BFS no
    aporta nada aqui; una busqueda en profundidad (DFS/backtracking) seria
    una alternativa natural.
    """

    def __init__(self, rules: RulesN):
        self.rules: RulesN = rules

    def solve(self, pegs: int) -> list[Salto] | None:
        """Devuelve la lista de saltos para pasar de ``pegs`` a 1 ficha, o None.

        Algoritmo:
        1. La cola empieza con el par (estado inicial, camino vacio).
        2. Se saca el primer par de la cola.
        3. Si ese estado tiene 1 ficha, su camino es la solucion.
        4. Si no, para cada salto legal se calcula el estado nuevo; si nunca
           se habia visto, se marca como visto y se encola con el camino
           extendido con ese salto.
        5. Si la cola se vacia sin llegar a 1 ficha, no hay solucion: None.

        El conjunto ``visited`` evita procesar dos veces el mismo estado
        (se puede llegar a la misma posicion por caminos distintos). Para
        el tablero de 15 celdas se exploran unos 3000 estados.
        """

        visited: set[int] = {pegs}
        # Cada elemento de la cola: (estado, saltos hechos para llegar a el).
        queue: deque[tuple[int, list[Salto]]] = deque([(pegs, [])])

        while queue:
            estado, camino = queue.popleft()  # FIFO: sale el mas antiguo
            if estado.bit_count() == 1:
                return camino

            for salto in self.rules.valid_moves(pegs=estado):
                nuevo = aplicar_salto(pegs=estado, salto=salto)
                if nuevo not in visited:
                    visited.add(nuevo)
                    # `camino + [salto]` crea una lista NUEVA. No se usa
                    # camino.append(salto) porque todos los hijos de este
                    # estado comparten el mismo `camino`: modificarlo
                    # mezclaria los saltos de los hermanos.
                    queue.append((nuevo, camino + [salto]))

        return None


class Game:
    """Interaccion con el usuario: pide datos y muestra resultados.

    Es la unica clase que usa ``input()`` durante la partida (``__main__``
    solo pregunta que algoritmo usar). Recibe el tablero y el solver ya
    construidos (inyeccion de dependencias) y solo los coordina; como el
    solver es de tipo ``Solver``, no sabe si es BFS o DFS.
    """

    def __init__(self, board: BoardN, solver: Solver) -> None:
        self.board: BoardN = board
        self.solver: Solver = solver

    def ask_initial_position(self) -> int | None:
        """Pide la celda a vaciar (1-based) y la devuelve 0-based.

        - ``0`` significa salir: devuelve None.
        - Ctrl+D (EOFError) o Ctrl+C (KeyboardInterrupt) tambien devuelven
          None, para salir sin mostrar un error.
        - Texto que no es numero o numeros fuera de rango: muestra un aviso
          y vuelve a preguntar.

        Devolver None en lugar de terminar el programa aqui deja que quien
        llama (``run``) decida que hacer.
        """
        max_pos: int = self.board.geometry.total_cells

        while True:  # se repite hasta obtener una respuesta valida
            try:
                # int() lanza ValueError si el texto no es un entero.
                init_pos: int = int(
                    input(f"Posicion a eliminar[1-{max_pos}], [0]Salir: ")
                )
                # El 0 se revisa ANTES del rango; si no, el rango lo
                # rechazaria como invalido.
                if init_pos == 0:
                    return None

                if not (1 <= init_pos <= max_pos):
                    print(f"Solo valores entre 1 y {max_pos} son permitidos.")
                    continue
                return init_pos - 1  # el usuario cuenta desde 1, el codigo desde 0
            except ValueError:
                print("Entrada invalida. Por favor ingrese numeros validos.")
            except (EOFError, KeyboardInterrupt):
                return None

    def run(self) -> None:
        """Juega una partida completa.

        1. Muestra el tablero lleno y pide la primera celda a vaciar.
        2. Quita esa ficha y muestra el tablero.
        3. Pide al solver una solucion.
        4. La reproduce salto a salto, mostrando el tablero tras cada uno.
        5. Informa cuantas fichas quedan.

        Usa "salidas tempranas" (``return``) en los casos especiales para
        que el camino normal no quede anidado. Tras ``if x is None: return``
        el verificador de tipos sabe que ``x`` ya no es None.
        """
        self.board.print_board()
        pos: int | None = self.ask_initial_position()

        if pos is None:
            print("Hasta Luego")
            return

        self.board.remove(pos)

        print(f"\nEliminamos la posicion {pos + 1}")
        self.board.print_board()

        # Al solver se le pasa el entero del estado, no el tablero.
        saltos: list[Salto] | None = self.solver.solve(self.board.pegs)
        if saltos is None:
            print("\nNo se encontro una solucion")
            return

        # enumerate(..., start=1) da pares (numero de paso, salto).
        for paso, salto in enumerate(saltos, start=1):
            self.board.apply_move(salto)
            origen, medio, destino = salto
            # +1 en cada indice para mostrarlo como lo cuenta el usuario.
            print(
                f"\n\nPaso {paso}: {origen + 1} salta sobre {medio + 1} y cae en {destino + 1}"
            )
            self.board.print_board()

        print(f"\nQueda(n) {self.board.count()} ficha(s)")


# Este bloque solo se ejecuta al correr `python main.py`, no al importar el
# modulo (por ejemplo `from main import RulesN` en otro archivo o en pruebas).
if __name__ == "__main__":
    # Raiz de composicion: aqui se crean todos los objetos y se conectan.
    # Cambiando `rows` se juega en un triangulo de otro tamano.
    rows = 4
    t: TriangleGeometry = TriangleGeometry(rows=rows)
    b: BoardN = BoardN(geometry=t)
    r: RulesN = RulesN(geometry=t)
    # Solo se declara el tipo, sin valor: `s` puede guardar cualquier
    # objeto que cumpla el contrato `Solver`. El `match` decide cual.
    s: Solver
    print("Algoritmo a utilizar")
    print("[1] BFS")
    print("[2] DFS")
    res = input("Elige una opción: ").strip()
    match res:
        case "1":
            s = BFSSolver(rules=r)  # por niveles (cola FIFO)
        case "2":
            s = DFSSolver(rules=r)  # por ramas (pila LIFO)
        case _:
            s = DFSSolver(rules=r)  # cualquier otra entrada: DFS por defecto

    game: Game = Game(board=b, solver=s)

    game.run()
