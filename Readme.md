
### Triangulo

            0
          1   2
        3   4   5
      6   7   8   9
    10  11  12  13  14

### Triangulo

                         P0   P1     P2      P3         P4        P5
#### [                          P0+i    P1+1   P1+i+1     P2+i+1     P4+1
#### 0 [0, 1, 2, 3, 4, 5]  [ 0, 0+1=1, 1+1=2, 1+1+1= 3,  2+1+1= 4,  4+1= 5]
#### 1 [1, 3, 4, 6, 7, 8]  [ 1, 1+2=3, 3+1=4, 3+2+1= 6,  4+2+1= 7,  7+1= 8]
#### 2 [2, 4, 5, 7, 8, 9]  [ 2, 2+2=4, 4+1=5, 4+2+1= 7,  5+2+1= 8,  8+1= 9]
#### 3 [3, 6, 7,10,11,12]  [ 3, 3+3=6, 6+1=7, 6+3+1=10,  7+3+1=11, 11+1=12]
#### 4 [4, 7, 8,11,12,13]  [ 4, 4+3=7, 7+1=8, 7+3+1=11,  8+3+1=12, 12+1=13]
#### 5 [5, 8, 9,12,13,14]  [ 5, 5+3=8, 8+1=9, 8+3+1=12,  9+3+1=13, 13+1=14]
#### ]

         P0-0
       P1-1  P2-2      P3 = P1+i+1
     P3-3  P4-4  P5-5    P4 = P2+i+1

   [0, 1, 3], [0, 2, 5], [3, 4, 5]]


 [
 0 [0, 1, 2, 3, 4, 5]
  0  1   3
 [P0,P1,P3]
 [


  0 {[1,3],[2,5]}
  3 {[1,0],[4,5]}
  5 {[2,0],[4,3]}


## Algoritmos posibles para resolver el juego

Datos de este tablero (15 celdas), medidos con el código actual:

- Como máximo hay 2^15 = 32 768 estados; desde un hueco inicial solo se alcanzan unos pocos miles.
- **Todas las soluciones miden exactamente 13 saltos**, porque cada salto quita una ficha (de 14 a 1). Por eso "camino más corto" u "óptimo" no significan nada aquí.
- Hay muchas soluciones distintas por hueco inicial: 29 760 desde las esquinas (1, 11, 15), 85 258 desde 4, 6 y 13, 1 550 desde el centro (5, 8, 9) y 14 880 desde las demás.
- BFS contra DFS (los 15 huecos): BFS explora entre 1651 y 4233 estados (~184 ms en total); DFS explora entre 19 y 816 (~19 ms).

### 1. Backtracking (búsqueda con retroceso) ✅ siguiente paso

- Cómo funciona: es un DFS recursivo. Prueba un salto, sigue, y si se atora retrocede y prueba el siguiente.
- Pros: simple, garantiza encontrar solución si existe y es ~10 veces más rápido que el BFS actual. También es la base para ver soluciones distintas:
  - con orden aleatorio (`random.shuffle`, con un `random.Random` inyectado para poder fijar la semilla), da una solución diferente en cada partida;
  - como generador (`yield`) sin `visited`, da todas las soluciones.
- Contras: "no aprende" solo si no se memoiza. Guardar los **estados muertos** (los que ya se comprobó que no tienen solución) evita recalcularlos.
- Versión con pila: es el mismo `solve()` del BFS, cambiando `popleft()` (cola, FIFO) por `pop()` (pila, LIFO).

### 2. Q-Learning (aprendizaje por refuerzo, tabular) 🎓 buen ejercicio

- Cómo funciona: aprende una tabla Q que mapea (estado, acción) → valor, jugando muchas partidas.
- Pros: aquí la tabla **es pequeña** (miles de estados, pocos saltos por estado), así que es viable sin librerías. Lo aprendido se puede **verificar** contra la búsqueda exacta, porque se sabe qué estados tienen solución.
- Contras: innecesario para resolver, porque la búsqueda tarda milisegundos. La recompensa es escasa (solo se sabe si se ganó al final), y eso hace lento el aprendizaje.

### 3. Deep Q-Network (DQN), con red neuronal ⚠️ excesivo aquí

- Cómo funciona: una red neuronal aproxima los valores Q en lugar de la tabla.
- Pros: tiene sentido cuando la tabla no cabe en memoria (tableros mucho más grandes) o para aprender redes neuronales.
- Contras: la tabla del tablero de 15 celdas cabe de sobra. Requiere PyTorch o TensorFlow, lo que rompe la regla de "solo biblioteca estándar". Conviene hacer antes el Q-Learning tabular, porque es la misma idea.

### 4. Monte Carlo Tree Search (MCTS) 🎲 interesante como experimento

- Cómo funciona: construye el árbol de búsqueda usando simulaciones aleatorias (jugar saltos al azar hasta el final) para evaluar movimientos.
- Pros: brilla en espacios enormes o juegos contra un rival (AlphaGo). Aquí sirve para estadísticas: qué porcentaje de partidas aleatorias se gana, o qué primer salto tiene más probabilidad de éxito.
- Contras: no aporta para resolver, porque el espacio se puede explorar completo. Es más complejo de implementar.

### 5. A* con heurística 🤔 corregido

- La nota original proponía la heurística "número de fichas restantes". **No sirve:** desde cualquier estado faltan exactamente `fichas - 1` saltos, así que la heurística vale lo mismo para todas las opciones y no ayuda a elegir. A* degenera en BFS.
- "Encuentra la solución óptima" tampoco aporta, porque todas las soluciones miden 13.
- Lo que sí funciona es una heurística que estime **qué tan probable es que un tablero tenga salida**: penalizar fichas aisladas (sin vecinas) o fichas atrapadas en esquinas. Eso es búsqueda voraz "mejor primero" (*greedy best-first*), no A* estricto.
- Ejercicio: comparar cuántos estados explora contra el DFS.

### Orden recomendado

1. Backtracking/DFS (con pila y recursivo), comparado con BFS, más un contrato `Solver` (`typing.Protocol` o `abc.ABC`) para que `Game` acepte cualquier solver (polimorfismo).
2. Soluciones distintas: orden aleatorio con `Random` inyectado, y "jugar otra vez" en `Game` (el tablero debe poder reiniciarse). Después, todas las soluciones con un generador y memoización.
3. Mejor primero con heurística.
4. MCTS / simulaciones aleatorias.
5. Q-Learning tabular.
6. DQN, solo si se quiere aprender redes neuronales.
