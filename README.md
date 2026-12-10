# Motor de inferencia en lenguaje natural — 3er parcial

**Sistemas Expertos** · Del lenguaje natural al árbol semántico

Jesus Antonio Baez Ortega 23310372

Programa en Python con ventana gráfica (tkinter) que recibe **reglas y hechos escritos en español**, los traduce a **lógica proposicional**, construye su **árbol semántico** (tableau) y razona con ellos mediante **encadenamiento hacia adelante** y **encadenamiento hacia atrás**. Todo se puede manejar también **por voz**.

Esta carpeta (`3er-parcial/`) contiene las extensiones del 3er parcial sobre el motor del 2do parcial.

---

## Qué hace

| Función | Descripción |
|---|---|
| **Traducción del español** | Convierte frases como «Si llueve entonces me mojo» en fórmulas con letras (`p → q`). La misma frase siempre es la misma letra, y «no X» es la negación de X. |
| **Biblioteca de variables y reglas** | Guarda átomos y reglas mientras el programa está abierto. Detecta lo repetido (`YA EXISTÍA`) y no guarda nada de una frase inválida. |
| **Árbol semántico** | Un árbol por cada regla y otro para la base completa, con ramas abiertas y cerradas. Informa si la base es **insatisfacible (inconsistente)** o en qué condiciones se cumplen todas las reglas. |
| **Encadenamiento hacia adelante** | Parte de los hechos, dispara las reglas en orden y explica por qué se dispara cada una. |
| **Encadenamiento hacia atrás** | Recibe una **meta escrita en español** («¿voy a trabajar?») y dice si se puede demostrar, mostrando la cadena de reglas y submetas. |
| **Interfaz de voz** | Dictar reglas, hechos o preguntas por micrófono; el sistema responde en voz. |

---

## Archivos

```
3er-parcial/
├── interfaz_tableau.py   ← la ventana: es el archivo que se ejecuta
├── parser_nl.py          ← español → fórmulas, letras p, q, r… y biblioteca
├── tableau.py            ← árbol semántico (reglas de expansión, cierre de ramas, dibujo)
├── encadenamiento.py     ← encadenamiento hacia adelante y hacia atrás
├── voz.py                ← micrófono (voz → texto) y altavoz (texto → voz)
├── verificar.py          ← pruebas automáticas
└── requirements.txt      ← librerías de la interfaz de voz
```

Los cinco primeros archivos dependen entre sí: deben estar **en la misma carpeta**.

---

## Instalación

Requiere **Python 3.10 o superior** con **tkinter** (viene incluido con Python en Windows y macOS; en Linux: `sudo apt install python3-tk`).

El motor, el árbol y los encadenamientos **no necesitan librerías externas**. Solo la voz las necesita:

```bash
pip install -r requirements.txt
```

Esto instala:

| Librería | Para qué |
|---|---|
| [SpeechRecognition](https://pypi.org/project/SpeechRecognition/) | Voz → texto (usa el reconocimiento de Google: **requiere internet**) |
| [pyttsx3](https://pypi.org/project/pyttsx3/) | Texto → voz (funciona sin internet) |
| [sounddevice](https://pypi.org/project/sounddevice/) | Acceso al micrófono. Si prefieres PyAudio, instala `pyaudio` en su lugar. |

Si falta alguna librería, el programa **no falla**: indica qué instalar, y el resto funciona normal.

### Solución de problemas en Windows

- **«Python was not found; run without arguments to install from the Microsoft Store»**: Windows está usando un acceso directo de la Store en lugar de tu Python. Usa `py` en vez de `python` (por ejemplo `py -m pip install -r requirements.txt`) o desactiva los alias en *Configuración → Aplicaciones → Configuración avanzada de aplicaciones → Alias de ejecución de aplicaciones*.
- **`ModuleNotFoundError: No module named 'tableau'`** (o `parser_nl`, `encadenamiento`, `voz`): falta ese archivo en la carpeta, o ejecutaste el comando desde otra carpeta.
- **El micrófono no escucha o la voz habla en inglés**: revisa el micrófono predeterminado y las voces instaladas en *Configuración → Hora e idioma → Voz*. En `voz.py` puedes cambiar `IDIOMA = "es-MX"` por `"es-ES"`.

---

## Ejecución

Desde la carpeta `3er-parcial/`:

```bash
python interfaz_tableau.py
```

Para comprobar que todo está bien:

```bash
python verificar.py
```

Debe terminar con **«TODO BIEN ✓»** (84 comprobaciones; 89 si en la carpeta también está `sistema_logica.py`, del 2do parcial).

---

## Cómo se usa

### 1. Escribir reglas y hechos
En el cuadro de la izquierda escribe **una regla o un hecho por línea** y presiona **Analizar** (o `Ctrl+Enter`):

```
Si es lunes entonces tengo turno
Si tengo turno y no estoy enfermo entonces voy a trabajar
Es lunes
No estoy enfermo
```

| Texto en español | Símbolo |
|---|---|
| «y», «pero», «además», «tanto … como …» | ∧ |
| «o», «o bien … o …» | ∨ |
| «no», «no es cierto que», «es falso que» (también en medio: «la lámpara **no** funciona») | ¬ |
| «si … entonces …», «… implica …» | → |
| «… si y solo si …», «sii», «equivale a», «cuando y solo cuando» | ↔ |

El programa muestra la **tabla de átomos** (cada proposición simple con su letra) y las **reglas con su fórmula**:

| Letra | Significado |
|---|---|
| p | es lunes |
| q | tengo turno |
| r | estoy enfermo |
| s | voy a trabajar |

`R1: p → q` · `R2: (q ∧ ¬r) → s` · `R3: p` (hecho) · `R4: ¬r` (hecho)

### 2. La biblioteca
- Lo válido se **guarda** y se reutiliza; en las tablas aparece como `NUEVA, guardada` o `YA EXISTÍA`.
- Una **frase inválida** (por ejemplo «Si llueve», sin «entonces») se marca en rojo y **no guarda nada**.
- Botones: **Vaciar biblioteca**, **Eliminar regla seleccionada**, **Guardar biblioteca…** / **Cargar biblioteca…** (archivo `.json`) y un menú de **ejemplos**.

### 3. Árbol semántico
En la pestaña **Árbol semántico** el selector *Mostrar* permite ver:
- **Cada regla por separado** (un árbol por regla, sin mezclar variables),
- una **sola regla**, o
- la **base completa** (todas las reglas supuestas verdaderas a la vez).

Se aplican las reglas de expansión ∧, ¬∨, ¬→, ¬¬ (no ramifican) y ∨, →, ↔, ¬∧, ¬↔ (ramifican). Cada fórmula desarrollada se marca con **✓n** (paso n); las ramas con una letra y su negación se cierran con **✕** (rojo); las que quedan abiertas se marcan con **○** (verde).

La pestaña **Resultado** lista las ramas abiertas como asignaciones (`p = V, q = V, r = F…`) o informa que la base es **INSATISFACIBLE (inconsistente)**. La pestaña **Pasos del tableau** muestra el desarrollo paso a paso.

### 4. Encadenamiento hacia adelante
En la pestaña **Encadenamiento**, con la meta vacía, presiona **Encadenamiento hacia adelante**. Parte de los hechos, dispara cada regla cuya condición se cumple y muestra **el orden y el motivo**:

```
Paso 1: R1 (p → q) se dispara porque p es V → q = V
Paso 2: R2 ((q ∧ ¬r) → s) se dispara porque q es V, r es F → s = V
```

Si se escribe una meta, se detiene en cuanto la deduce. Si encuentra una contradicción (una regla que concluye lo contrario de lo que ya se sabe), lo avisa.

### 5. Encadenamiento hacia atrás
Escribe una **meta en español** en el campo *Meta* (con o sin ¿?, y puede llevar «no») y presiona **Encadenamiento hacia atrás**:

```
¿voy a trabajar?
```

El sistema responde **SÍ** o **NO se puede demostrar** y muestra el árbol de reglas y submetas que lo justifican:

```
✓ Meta s — se concluye con R2
    ↳ ✓ Regla R2: (q ∧ ¬r) → s
        ✓ Deben cumplirse todas (∧):
            ✓ Meta q — se concluye con R1
                ↳ ✓ Regla R1: p → q
                    ✓ Meta p — es un hecho conocido (p)
            ✓ Meta ¬r — es un hecho conocido (¬r)

Respuesta: SÍ se puede demostrar ✓
Cadena de reglas: R1 → R2
```

«No se puede demostrar» **no significa que sea falso**, solo que no se deduce de los hechos y reglas dados. También puedes elegir la meta de una lista de las proposiciones de la base.

**Reglas que sirven para encadenar:** hechos (`p`, `¬p`, `p ∧ q`) y reglas «condición → conclusión», donde la condición combina letras (o negadas) con ∧ y ∨, y la conclusión es una letra o una conjunción de letras. Una disyunción como hecho (`p ∨ q`) no dice cuál es verdadera, así que se avisa que no se puede usar para encadenar (sí se usa en el árbol semántico).

### 6. Interfaz de voz
En el cuadro **Voz** de la ventana:

| Botón | Qué hace |
|---|---|
| **Dictar regla o hecho** | Escucha una frase, la guarda en la biblioteca y responde en voz. Ej.: «si voy a trabajar entonces gano dinero» → *«Guardé: si voy a trabajar entonces gano dinero. 1 variable nueva. La base es consistente.»* |
| **Preguntar (meta)** | Escucha una pregunta y ejecuta el encadenamiento hacia atrás. Ej.: «gano dinero» → *«Sí, se puede demostrar que gano dinero. Se usan las reglas 1, 2 y 5. A partir de: es lunes; no estoy enfermo.»* |
| **Responder en voz** | Si está activado, los demás botones (Analizar y los dos encadenamientos) también hablan. |
| **Detener voz** / **Probar voz** | Corta lo que esté diciendo / comprueba el altavoz. |

Consejos: habla con frases cortas y con las mismas palabras que usaste al escribir las reglas, y espera a que el programa termine de hablar antes de volver a dictar.

---

## Ejemplos para probar

**A. Acertijo del dragón**
```
Si hay dragón entonces el caballero usa la espada
Si el caballero usa la espada entonces la princesa se salva
Hay dragón
```
Adelante: *«Disparé 2 reglas. Deduje que el caballero usa la espada; la princesa se salva.»* Atrás con `¿la princesa se salva?`: SÍ, con las reglas 1 y 2.

**B. Contradicción**
```
Si hay luz entonces la lámpara funciona
Hay luz
La lámpara no funciona
```
El árbol de la base completa cierra todas sus ramas (**INSATISFACIBLE**) y el encadenamiento hacia adelante avisa de la contradicción con la regla 1.

**C. Falta un dato**
```
Si llueve entonces me mojo
```
Con la meta `¿me mojo?` no se puede demostrar. Al agregar el hecho `Llueve`, sí: *«Se usa la regla 1. A partir de: llueve.»*

---

## Cómo funciona por dentro

```
Español ──(parser_nl)──► fórmulas con letras ──► biblioteca ──┬──► árbol semántico (tableau)
                                                              └──► encadenamiento adelante / atrás
Micrófono ──(voz)──► texto ─────────────► (mismo camino)            │
Altavoz   ◄──(voz)── frases habladas ◄─────────────────────────────┘
```

1. **Parser (`parser_nl.py`)**: reconoce con expresiones regulares las palabras clave («si… entonces», «y», «o», «no», «si y solo si»), parte la frase en operandos de forma recursiva y arma la fórmula. Cada proposición simple recibe una letra por orden de aparición; los acentos no cuentan.
2. **Árbol semántico (`tableau.py`)**: parte suponiendo verdaderas las reglas y desarrolla cada fórmula, primero las que no ramifican. Cierra una rama cuando contiene una letra y su negación. Las ramas abiertas son las condiciones en que se cumplen todas las reglas.
3. **Encadenamiento (`encadenamiento.py`)**: clasifica la biblioteca en hechos y reglas «si… entonces». Adelante dispara reglas hasta que no se deduzca nada nuevo; atrás retrocede desde la meta con detección de ciclos.
4. **Voz (`voz.py`)**: el dictado corre en un hilo aparte para no congelar la ventana, y el habla en un proceso aparte para evitar problemas de `pyttsx3` en Windows.

---

## Pruebas

`verificar.py` comprueba, sin necesidad de ventana, micrófono ni altavoz:

- la traducción de frases del español a fórmulas, los átomos y la negación en medio de la frase;
- que las frases inválidas no guarden nada y que la biblioteca reutilice y detecte lo repetido;
- el árbol semántico contra un método independiente (todas las combinaciones de V/F) con **cientos de bases de reglas aleatorias**;
- los encadenamientos: todo lo que deducen es verdad en todas las soluciones de la base, y adelante y atrás siempre llegan a las mismas conclusiones;
- el formato de las respuestas pedidas («R2 se dispara porque p es V → q = V») y la meta en español;
- la lógica de la voz (corte de la grabación, mensajes de error, frases habladas) con micrófono y altavoz simulados.

---

## Limitaciones conocidas

- **El español se interpreta con expresiones regulares**, no con comprensión real del lenguaje: funciona con frases sencillas. Una proposición que contenga «y» u «o» dentro («Romeo y Julieta se aman») se parte donde no debe.
- Palabras como «nunca», «jamás» o «tampoco» no se tratan como negación.
- La meta del encadenamiento hacia atrás debe escribirse igual que en las reglas (misma proposición, sin «y»/«o»).
- Si el árbol de la base completa supera los 1500 nodos, el programa avisa en lugar de dibujarlo.
- El reconocimiento de voz envía el audio al servicio de Google, por lo que necesita internet.
- La biblioteca vive en memoria mientras el programa está abierto; para conservarla, usa **Guardar biblioteca…**.