# Comesolo: guía del código

Esta guía explica cómo está construido `main.py`, para estudiarlo o para portarlo a otro lenguaje. El detalle de cada función está en los docstrings y comentarios de `main.py`; aquí está la vista general.

## 1. El juego

- El tablero es un triángulo de 15 celdas (5 filas), todas con ficha al inicio.
- El jugador quita una ficha para crear el primer hueco.
- Un **salto** mueve una ficha (*origen*) en línea recta sobre una ficha vecina (*medio*) hasta un hueco (*destino*), y la ficha del medio se retira.
- Cada salto quita exactamente una ficha. La meta es dejar solo una.

Desde cualquiera de los 15 huecos iniciales existe solución, y siempre tiene 13 saltos (de 14 fichas a 1).

## 2. Cómo se ejecuta

```bash
python main.py
```

1. Se muestra el tablero lleno y se pide una posición del 1 al 15 (`0` sale).
2. Se quita esa ficha.
3. El solver busca una solución.
4. Se muestra cada paso (`Paso n: A salta sobre B y cae en C`) con el tablero resultante.

## 3. Numeración de las celdas

Internamente las celdas van de 0 a 14 (al usuario se le muestran de 1 a 15):

```
            0
          1   2
        3   4   5
      6   7   8   9
    10  11  12  13  14
```

Cada celda también tiene coordenadas `(fila, columna)`, donde la fila `i` tiene `i + 1` columnas:

| Conversión | Fórmula | Ejemplo |
|---|---|---|
| `(i, j)` → índice | `i*(i+1)/2 + j` | `(3, 1)` → `7` |
| índice → `(i, j)` | buscar la mayor fila `i` con `i*(i+1)/2 <= índice`; `j = índice - i*(i+1)/2` | `7` → `(3, 1)` |
| total de celdas | `(rows+1)*(rows+2)/2` | `rows=4` → `15` |

`rows` es el índice de la **última** fila (0-based), no la cantidad de filas.

## 4. El estado: un entero como mapa de bits

El tablero completo se guarda en **un solo entero**: el bit `n` vale 1 si la celda `n` tiene ficha.

```
tablero lleno            0b111111111111111   (15 unos)
sin ficha en la celda 0  0b111111111111110
```

| Operación | Expresión | Para qué |
|---|---|---|
| máscara de la celda `n` | `1 << n` | entero con solo el bit `n` encendido |
| ¿hay ficha en `n`? | `pegs & (1 << n) != 0` | consultar |
| vaciar `n` | `pegs & ~(1 << n)` | quitar ficha |
| llenar `n` | `pegs \| (1 << n)` | poner ficha |
| tablero lleno | `(1 << total) - 1` | estado inicial |
| fichas restantes | `pegs.bit_count()` | contar bits en 1 |

Así un estado es barato de copiar y comparar, y se puede guardar en un conjunto (`set`) para recordar qué posiciones ya se exploraron.

## 5. Arquitectura

Cada pieza tiene una sola responsabilidad y recibe sus dependencias por el constructor (**inyección de dependencias**):

```
                 TriangleGeometry
                 (forma del triángulo)
                  │               │
                  ▼               ▼
               BoardN           RulesN
         (estado + dibujo)  (saltos posibles/legales)
                  │               │
                  │               ▼
                  │           BFSSolver
                  │       (búsqueda de solución)
                  ▼               ▼
                       Game
             (pide datos, muestra pasos)

  aplicar_salto(pegs, salto): función pura usada por BoardN y BFSSolver
```

| Pieza | Responsabilidad | Depende de | No hace |
|---|---|---|---|
| `Salto` | tipo `(origen, medio, destino)` | — | — |
| `aplicar_salto` | calcula el estado tras un salto | — | validar el salto |
| `TriangleGeometry` | tamaño, conversiones, líneas de salto | — | saber dónde hay fichas |
| `BoardN` | guarda el estado de la partida y lo dibuja | geometría | reglas, `input()` |
| `RulesN` | saltos posibles y legales | geometría | guardar estado |
| `BFSSolver` | busca una solución | reglas | imprimir, tocar el tablero |
| `Game` | interacción con el usuario | tablero, solver | lógica del juego |
| `__main__` | crea y conecta todo | todo | — |

## 6. Cómo se generan los saltos

Todo salto ocurre sobre un lado de algún **sub-triángulo** de 3 filas. Para cada vértice `(f, c)` de las filas que tienen 2 filas debajo:

```
              (f, c)
        (f+1, c)   (f+1, c+1)
  (f+2, c)   (f+2, c+1)   (f+2, c+2)
```

Sus 3 lados son líneas de salto:

- izquierdo: `(f,c) → (f+1,c) → (f+2,c)`
- derecho: `(f,c) → (f+1,c+1) → (f+2,c+2)`
- base: `(f+2,c) → (f+2,c+1) → (f+2,c+2)`

Con 15 celdas hay 6 vértices, que dan 18 líneas. Cada línea `(a, m, b)` permite 2 saltos (`a→b` y `b→a`, ambos comiendo `m`), lo que da **36 saltos** en total.

Se guardan como `{origen: ((medio, destino), ...)}`. Un salto es **legal** si origen y medio tienen ficha y destino está vacío.

## 7. El solver (BFS)

```
solve(inicio):
    visitados = {inicio}
    cola = [(inicio, [])]                  # (estado, saltos hechos)
    mientras la cola no esté vacía:
        (estado, camino) = sacar el primero de la cola
        si estado tiene 1 ficha: devolver camino
        para cada salto legal en estado:
            nuevo = aplicar_salto(estado, salto)
            si nuevo no está en visitados:
                agregar nuevo a visitados
                agregar (nuevo, camino + [salto]) al final de la cola
    devolver "sin solución"
```

- Desde el hueco 0 explora unos 3000 estados.
- `camino + [salto]` crea una lista nueva. Los estados hermanos comparten el `camino` del padre, así que modificarlo en el lugar mezclaría sus saltos.
- Como toda solución tiene 13 saltos, BFS no gana nada por buscar el camino más corto. Una búsqueda en profundidad (DFS/backtracking) es una alternativa natural.

## 8. Guía para portar

| Python en `main.py` | Qué es | Equivalentes |
|---|---|---|
| `int` como bitmask | entero sin límite de tamaño | `uint32_t`/`uint64_t` (C/C++), `long` (Java), `u64` (Rust), `number` o `BigInt` (JS). 15 o 21 celdas caben en 32 bits; hasta 64 celdas, en 64 bits |
| `int.bit_count()` | contar bits en 1 | `__builtin_popcount` (C), `std::popcount` (C++20), `Long.bitCount` (Java), `.count_ones()` (Rust) |
| `type Salto = tuple[int, int, int]` | alias de tipo | `struct`/`record`/`data class` con 3 enteros, o arreglo de 3 |
| `dict[int, tuple[...]]` | diccionario origen → saltos | `HashMap`/`std::unordered_map`/`Map`, o un arreglo de listas indexado por celda |
| `deque` | cola FIFO | `std::deque`/`std::queue`, `ArrayDeque`, `VecDeque`, un arreglo con índice de lectura |
| `set[int]` | conjunto de estados vistos | `HashSet`/`std::unordered_set`/`Set`; o un arreglo de `bool` de tamaño `2^celdas` (32768 para 15) |
| `X \| None` | valor opcional | `Optional<T>`, `std::optional`, `Option<T>`, `null` |
| `groupby` | agrupar celdas por fila | dos bucles anidados: fila `i` de 0 a `rows`, columna `j` de 0 a `i` |
| `\033[33m` | color ANSI | opcional, se puede omitir |
| `if __name__ == "__main__"` | punto de entrada | `main()` |

Orden recomendado para portar (cada paso se puede probar solo):

1. `TriangleGeometry`: comprobar que `coord_to_index` e `index_to_coord` son inversas y que hay 18 líneas.
2. `aplicar_salto` y `RulesN`: comprobar que hay 36 saltos y que, sin la ficha 0, `valid_moves` da `(3,1,0)` y `(5,2,0)`.
3. `BoardN`: dibujar el tablero.
4. `BFSSolver`: desde el hueco 0, la solución debe tener 13 saltos.
5. `Game`.

## 9. Ideas para practicar

- Atrapar más casos de entrada, o aceptar una letra para salir.
- Dejar que el usuario juegue a mano, validando cada salto con `valid_moves`.
- Implementar un solver DFS/backtracking y comparar su velocidad con el BFS.
- Contar **todas** las soluciones, o encontrar los finales donde la última ficha queda en la misma celda del hueco inicial.
- Probar con `rows=5` (21 celdas) y otros tamaños.
