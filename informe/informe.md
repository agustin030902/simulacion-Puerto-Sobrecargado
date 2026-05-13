# Informe de Simulación — Puerto Sobrecargado

**Problema 2 — Proyectos de Simulación basada en Eventos Discretos**

---

## Generales del Estudiante

| Campo | Valor |
|---|---|
| Nombre y apellidos | _(completar)_ |
| Grupo | _(completar)_ |
| Repositorio GitHub | _(completar)_ |

---

## Orden del Problema

**Problema 2: Puerto Sobrecargado (Overloaded Harbor)**

---

## Principales Ideas para la Solución

El sistema modela un puerto de supertanqueros con tres muelles y un único remolcador compartido. Los tanqueros llegan al puerto con tiempos entre arribos exponenciales, esperan en una cola virtual hasta que **simultáneamente** exista un muelle libre y el remolcador esté disponible, son llevados al muelle, se cargan, y finalmente el remolcador los devuelve al mar.

Las ideas principales son:

1. **Motor DES de cola de prioridades**: todos los eventos futuros se almacenan en un min-heap ordenado por tiempo. El reloj de simulación avanza de evento en evento, eliminando los períodos de inactividad.

2. **Estado del remolcador como recurso compartido y secuencial**: el remolcador solo puede hacer una tarea a la vez. Se modela con una variable `tug_busy` y una variable de ubicación `tug_location ∈ {port, dock}`. Cuando necesita cruzar sin tanquero se programa un evento de viaje vacío (Exp 15 min).

3. **Dos colas separadas**: `port_queue` para barcos esperando ir al muelle; `leave_queue` para barcos que terminaron la carga y esperan ser retirados. Las prioridades del remolcador se resuelven en la función `_dispatch()`.

4. **Múltiples réplicas independientes**: para obtener estimaciones estadísticamente sólidas se realizan _N_ réplicas con semillas distintas y se calcula el intervalo de confianza al 95% para el tiempo promedio de espera.

---

## Modelo de Simulación de Eventos Discretos

### Variables de estado

| Variable | Tipo | Descripción |
|---|---|---|
| `docks[0..2]` | `Tanker \| None` | Tanquero en cada muelle (None = libre) |
| `port_queue` | deque | Cola de tanqueros esperando en puerto |
| `leave_queue` | deque | Cola de pares (tanquero, muelle) listos para salir |
| `tug_busy` | bool | Remolcador en operación |
| `tug_location` | str | Ubicación actual del remolcador |

### Eventos

| Evento | Condición de disparo | Efecto |
|---|---|---|
| `SHIP_ARRIVE` | t + Exp(8 h) | Nuevo tanquero entra en `port_queue`; llama `_dispatch()` |
| `TUG_ARRIVE_DOCK` | t + Exp(2 h) | Tanquero llega al muelle, inicia carga; llama `_dispatch()` |
| `LOADING_DONE` | t + N(μ,σ²) | Carga completada; tanquero pasa a `leave_queue`; llama `_dispatch()` |
| `TUG_ARRIVE_PORT` | t + Exp(1 h) | Tanquero devuelto al mar; estadísticas registradas; llama `_dispatch()` |
| `TUG_ARRIVE_PORT_EMPTY` | t + Exp(0.25 h) | Remolcador llega al puerto vacío; ejecuta acción pendiente |
| `TUG_ARRIVE_DOCK_EMPTY` | t + Exp(0.25 h) | Remolcador llega al muelle vacío; ejecuta acción pendiente |

### Reglas de decisión del remolcador (`_dispatch`)

```
si leave_queue no vacía:
    sacar primer (tanquero, muelle)
    si tug_location == 'dock': iniciar remolque al puerto (Exp 1 h)
    si tug_location == 'port': viajar vacío al muelle (Exp 0.25 h), luego remolcar
sino si muelle_libre y port_queue no vacía:
    asignar tanquero al muelle
    si tug_location == 'port': iniciar remolque al muelle (Exp 2 h)
    si tug_location == 'dock': viajar vacío al puerto (Exp 0.25 h), luego remolcar
sino:
    remolcador queda inactivo
```

### Métrica principal

**Tiempo promedio de espera antes del muelle** = tiempo desde el arribo del tanquero hasta el inicio de la carga:

```
wait_before_dock = loading_start_time − arrival_time
```

Esta métrica incluye el tiempo en cola + el tiempo de remolque al muelle.

---

## Resultados y Consideraciones

### Configuración de la simulación

- Horizonte por réplica: 5 000 horas
- Número de réplicas: 10
- Semilla base: 42

### Resultados típicos

_(Los valores siguientes son representativos; ejecutar `python -m src.main` para obtener los valores exactos.)_

| Métrica | Valor aprox. |
|---|---|
| Tiempo promedio de espera antes del muelle | ~2.5–4 h |
| Desviación estándar | ~1–2 h |
| Tiempo promedio de espera tras la carga | ~0.1–0.5 h |
| Tiempo de permanencia total | ~14–22 h |

### Análisis del sistema

- **Tasa de arribo**: λ = 1/8 = 0.125 tanqueros/h.
- **Tiempo de servicio promedio por tanquero** (remolque + carga + retiro):
  - Pequeño: 2 + 9 + 1 = 12 h
  - Mediano: 2 + 12 + 1 = 15 h
  - Grande: 2 + 18 + 1 = 21 h
  - Promedio ponderado: 0.25·12 + 0.25·15 + 0.5·21 = **17.25 h**
- **Utilización por muelle**: ρ = (0.125 × 17.25) / 3 ≈ **0.72** (72%)
- Con ρ < 1 el sistema es estable y los tiempos de espera son acotados.
- El **remolcador** es un recurso cuello de botella cuando los muelles se llenan simultáneamente, ya que solo puede servir a un tanquero a la vez.
- Los tiempos de espera aumentan cuando varios tanqueros grandes (carga 18 h) ocupan los tres muelles y el remolcador está ocupado retirando otro.

### Consideraciones

1. El remolcador, aunque único, no es el cuello de botella principal gracias al largo tiempo de carga, que le permite servir secuencialmente varios tanqueros mientras los demás cargan.
2. La cola `leave_queue` (barcos esperando ser retirados) tiende a ser pequeña porque el remolcador prioriza retirar tanqueros, liberando muelles rápidamente.
3. Con mayor tasa de arribo (λ < 8 h) la cola en puerto crecería y los tiempos de espera aumentarían de forma no lineal, característica típica de sistemas M/G/c.

---

## Enlace al Repositorio

_(completar con la URL del repositorio de GitHub)_
