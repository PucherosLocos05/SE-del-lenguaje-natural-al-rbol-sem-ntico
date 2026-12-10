"""Verificación automática del programa. Ejecuta:  python verificar.py

Compara el programa contra respuestas conocidas y contra un método independiente
(probar todas las combinaciones de V/F). No necesita ventana ni tkinter.
"""
import itertools
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from parser_nl import Biblioteca, analizar_base, texto_formula, letras_de, interpretar_meta
import encadenamiento as ce
import voz
from tableau import Tableau, ArbolDemasiadoGrande, literal, formatear_asignacion

resultados = []
RUTA_TEMPORAL = os.path.join(tempfile.gettempdir(), "_verificar_biblioteca.json")


def chequear(nombre, ok, detalle=""):
    resultados.append(ok)
    print(f"  {'✓' if ok else '✗ FALLA'}  {nombre}" + (f"   → {detalle}" if (detalle and not ok) else ""))


def seccion(titulo):
    print(f"\n{titulo}")


def evaluar(f, a):
    t = f[0]
    if t == "var":
        return a[f[1]]
    if t == "not":
        return not evaluar(f[1], a)
    x, y = evaluar(f[1], a), evaluar(f[2], a)
    return {"and": x and y, "or": x or y, "imp": (not x) or y, "iff": x == y}[t]


# ============================================================
seccion("1. TRADUCCIÓN DEL ESPAÑOL A FÓRMULAS (el parser)")
casos = [
    ("Si voy a trabajar entonces gano dinero", "p → q"),
    ("Llueve y hace frío", "p ∧ q"),
    ("Voy al cine o me quedo en casa", "p ∨ q"),
    ("No llueve", "¬p"),
    ("Comeré si y solo si la comida está buena", "p ↔ q"),
    ("Es de día", "p"),
    ("No es cierto que llueva y haga frío", "¬(p ∧ q)"),
    ("Si llueve y hace frío entonces me quedo en casa", "(p ∧ q) → r"),
    ("Si no llueve entonces voy al parque", "¬p → q"),
    ("Si hay sol o hace calor entonces voy a la alberca", "(p ∨ q) → r"),
    ("Apruebo sii estudio", "p ↔ q"),
    ("La lámpara no funciona", "¬p"),
    ("El caballero no usa la espada o la princesa huye", "¬p ∨ q"),
    ("Si la princesa no se salva entonces el dragón gana", "¬p → q"),
    ("Llueve y no hace frío", "p ∧ ¬q"),
    ("No es de día", "¬p"),
]
for frase, esperado in casos:
    b = Biblioteca()
    r = b.agregar(frase)
    obtenido = texto_formula(r.lineas[0].formula) if r.lineas and r.lineas[0].formula else "(error)"
    chequear(f"«{frase}»  =  {esperado}", obtenido == esperado, f"obtuvo {obtenido}")

seccion("2. ÁTOMOS: misma idea = misma letra, y la negación no crea átomos nuevos")
b = Biblioteca()
b.agregar("Si voy a trabajar entonces gano dinero\nNo voy a trabajar\nVoy a trabajar o estudio")
chequear("«voy a trabajar» en tres reglas es siempre la misma letra (p)",
         [l for l, t in b.atomos].count("p") == 1 and b.atomos[0][1] == "voy a trabajar")
chequear("«No voy a trabajar» se guarda como ¬p, no como átomo nuevo",
         texto_formula(b.reglas[1]["formula"]) == "¬p" and len(b.atomos) == 3,
         f"átomos: {b.atomos}")
b = Biblioteca()
b.agregar("Comeré si y solo si la comida está buena\nSi comere entonces estoy feliz")
chequear("«Comeré» y «comere» (con y sin acento) son el mismo átomo", len(b.atomos) == 3, f"{b.atomos}")

b = Biblioteca()
b.agregar("Si hay luz, entonces la lámpara funciona.\nHay luz.\nLa lámpara no funciona..")
chequear("«La lámpara no funciona» es ¬(la lámpara funciona): no crea un átomo nuevo (caso de la captura)",
         len(b.atomos) == 2 and texto_formula(b.reglas[2]["formula"]) == "¬q", f"{b.atomos}")
b = Biblioteca()
b.agregar("El dragón duerme\nEl dragón no duerme")
chequear("«duerme» y «no duerme» comparten la misma letra", len(b.atomos) == 1, f"{b.atomos}")

seccion("3. FRASES NO VÁLIDAS (no deben guardar nada)")
for mala in ["Si llueve", "llueve y", "no", "si y solo si", "Si llueve entonces", "Hola mundo y"]:
    b = Biblioteca()
    b.agregar("Llueve y hace frío")
    antes = (list(b.atomos), len(b.reglas))
    r = b.agregar(mala)
    chequear(f"«{mala}» se rechaza y no guarda variables ni reglas",
             bool(r.errores) and (list(b.atomos), len(b.reglas)) == antes)

seccion("4. BIBLIOTECA (guardar, reutilizar y detectar repetidos)")
b = Biblioteca()
r1 = b.agregar("Si llueve entonces me quedo en casa")
chequear("primera frase: 2 variables NUEVAS y 1 regla NUEVA",
         list(r1.atomos.values()) == [True, True] and list(r1.reglas.values()) == [True])
r2 = b.agregar("Si llueve y hace frío entonces me quedo en casa")
chequear("segunda frase reutiliza «llueve» y «me quedo en casa» (YA EXISTÍAN) y solo «hace frío» es nueva",
         sorted(r2.atomos.values()) == [False, False, True])
r3 = b.agregar("Si llueve entonces me quedo en casa")
chequear("repetir una frase completa no duplica la regla (YA EXISTÍA)",
         list(r3.reglas.values()) == [False] and len(b.reglas) == 2)
b.guardar(RUTA_TEMPORAL)
c = Biblioteca()
c.cargar(RUTA_TEMPORAL)
chequear("guardar y cargar en JSON deja la misma biblioteca", c.atomos == b.atomos and c.reglas == b.reglas)
b.eliminar_regla(1)
chequear("al eliminar una regla se borran las variables que ya nadie usa",
         [t for _, t in b.atomos] == ["llueve", "me quedo en casa"], f"{b.atomos}")

seccion("5. TABLEAU: respuestas conocidas")
def correr(texto):
    base = analizar_base(texto)
    return base, Tableau(base.reglas)

base, t = correr("Si hay dragón entonces el caballero usa la espada\n"
                 "Si el caballero usa la espada entonces la princesa se salva\nHay dragón")
asigs = [formatear_asignacion(t.asignacion(h), base.letras) for h in t.ramas_abiertas()]
chequear("dragón → espada → princesa, con dragón: única solución p=V, q=V, r=V",
         asigs == ["p = V, q = V, r = V"], f"{asigs}")

base, t = correr("Si hay dragón entonces el caballero usa la espada\n"
                 "Si el caballero usa la espada entonces la princesa se salva\nHay dragón\n"
                 "No es cierto que la princesa se salva")
chequear("agregar «la princesa NO se salva» vuelve inconsistente la base (todas las ramas se cierran)",
         not t.satisfacible and not t.ramas_abiertas())

base, t = correr("Si llueve entonces me mojo\nLlueve\nNo me mojo")
chequear("modus ponens contradicho: p→q, p, ¬q se cierra", not t.satisfacible)

base, t = correr("Si hay luz, entonces la lámpara funciona.\nHay luz.\nLa lámpara no funciona..")
chequear("caso de la captura (luz → lámpara, hay luz, la lámpara no funciona): INSATISFACIBLE",
         not t.satisfacible and len(base.atomos) == 2)

base, t = correr("Llueve y no llueve")
chequear("una contradicción sola (p ∧ ¬p) cierra todas sus ramas", not t.satisfacible)

base, t = correr("Llueve o no llueve")
chequear("una tautología (p ∨ ¬p) no cierra ninguna rama", len(t.ramas_abiertas()) == 2)

base, t = correr("Apruebo si y solo si estudio\nEstudio")
asigs = [formatear_asignacion(t.asignacion(h), base.letras) for h in t.ramas_abiertas()]
chequear("p↔q con q verdadera: apruebo debe ser V", asigs == ["p = V, q = V"], f"{asigs}")

# ============================================================
seccion("6. TABLEAU vs MÉTODO INDEPENDIENTE (todas las combinaciones V/F)")
random.seed(2024)
LETRAS = list("pqrs")


def aleatoria(d):
    if d == 0 or random.random() < 0.25:
        return ("var", random.choice(LETRAS))
    t = random.choice(["not", "and", "or", "imp", "iff"])
    if t == "not":
        return ("not", aleatoria(d - 1))
    return (t, aleatoria(d - 1), aleatoria(d - 1))


probadas = fallas = omitidas = estructura_mal = 0
for _ in range(2000):
    reglas = [(f"R{k + 1}", aleatoria(3)) for k in range(random.randint(1, 4))]
    try:
        t = Tableau(reglas)
    except ArbolDemasiadoGrande:
        omitidas += 1
        continue
    probadas += 1
    verdad = {v for v in itertools.product([True, False], repeat=4)
              if all(evaluar(f, dict(zip(LETRAS, v))) for _, f in reglas)}
    del_arbol = set()
    for h in t.ramas_abiertas():
        asig = t.asignacion(h)
        libres = [l for l in LETRAS if l not in asig]
        for comb in itertools.product([True, False], repeat=len(libres)):
            a = dict(asig)
            a.update(zip(libres, comb))
            del_arbol.add(tuple(a[l] for l in LETRAS))
    if del_arbol != verdad or t.satisfacible != bool(verdad):
        fallas += 1
    # estructura: ramas abiertas solo con literales/aplicadas y sin letra+negación; cerradas con contradicción real
    ok_est = True
    for h in t.hojas():
        ruta = t.camino(h)
        if h.cerrada:
            letra, a, b_ = h.contradiccion
            ok_est &= t.nodos[a - 1].formula == ("var", letra) and t.nodos[b_ - 1].formula == ("not", ("var", letra))
        else:
            vistos = set()
            for n in ruta:
                lit = literal(n.formula)
                if lit is None:
                    ok_est &= n.aplicada is not None
                else:
                    ok_est &= (lit[0], not lit[1]) not in vistos
                    vistos.add(lit)
    estructura_mal += (not ok_est)
chequear(f"{probadas} bases aleatorias: las ramas abiertas coinciden EXACTO con las combinaciones que hacen verdaderas todas las reglas",
         fallas == 0, f"{fallas} discrepancias")
chequear("estructura del árbol: ramas abiertas solo con letras (o fórmulas ya aplicadas) y sin letra+negación; ramas cerradas con contradicción real",
         estructura_mal == 0, f"{estructura_mal} árboles mal formados")
print(f"        (se omitieron {omitidas} bases por ser árboles de más de 1500 nodos)")

seccion("7. TABLAS DE VERDAD DE LOS CONECTIVOS (si existe sistema_logica.py)")
try:
    from sistema_logica import OPERACIONES
    esperado = {
        "¬": {(True,): False, (False,): True},
        "∧": {(True, True): True, (True, False): False, (False, True): False, (False, False): False},
        "∨": {(True, True): True, (True, False): True, (False, True): True, (False, False): False},
        "⇒": {(True, True): True, (True, False): False, (False, True): True, (False, False): True},
        "⇔": {(True, True): True, (True, False): False, (False, True): False, (False, False): True},
    }
    for op, tabla in esperado.items():
        chequear(f"tabla de verdad de {op}", all(OPERACIONES[op](*k) == v for k, v in tabla.items()))
except ImportError:
    print("  (se omite: no está sistema_logica.py en la carpeta)")

seccion("8. ENCADENAMIENTO HACIA ADELANTE Y HACIA ATRÁS")
# Base del pizarrón: P (dato), P→Q, Q∨R, (R∨P)→S    (p=estudio q=apruebo r=descanso s=me divierto)
b = Biblioteca()
b.agregar("Estudio\nSi estudio entonces apruebo\nApruebo o descanso\nSi descanso o estudio entonces me divierto")
base_pz = ce.clasificar(b.reglas_para_tableau())
res = ce.encadenar_adelante(base_pz)
chequear("adelante (pizarrón): con P = V se deducen Q = V y S = V",
         res.valores == {"p": True, "q": True, "s": True}, f"{res.valores}")
chequear("«Q ∨ R» se marca como no utilizable (no dice cuál es verdadera) y R no se deduce",
         [x[0] for x in base_pz.no_usables] == ["R3"] and "r" not in res.valores)
chequear("adelante con objetivo S: se alcanza", ce.encadenar_adelante(base_pz, ("s", True)).alcanzado is True)
chequear("adelante con objetivo R: no se alcanza", ce.encadenar_adelante(base_pz, ("r", True)).alcanzado is False)
chequear("atrás: S se demuestra (usa R4 y el hecho P; descarta R)", ce.encadenar_atras(base_pz, ("s", True)).ok)
chequear("atrás: Q se demuestra", ce.encadenar_atras(base_pz, ("q", True)).ok)
chequear("atrás: R no se puede demostrar", not ce.encadenar_atras(base_pz, ("r", True)).ok)
chequear("atrás: ¬P no se puede demostrar (P es un hecho verdadero)", not ce.encadenar_atras(base_pz, ("p", False)).ok)

b = Biblioteca()
b.agregar("Si hay luz entonces la lámpara funciona\nHay luz\nLa lámpara no funciona")
res = ce.encadenar_adelante(ce.clasificar(b.reglas_para_tableau()))
chequear("adelante detecta la contradicción de la lámpara (concluye q pero se sabía ¬q)", res.conflicto is not None)

b = Biblioteca()
b.agregar("Llueve\nNo llueve")
chequear("dos hechos que se contradicen se detectan", bool(ce.clasificar(b.reglas_para_tableau()).conflictos))

b = Biblioteca()
b.agregar("Si llueve entonces no salgo\nLlueve\nSi no salgo entonces me quedo en casa")
base_n = ce.clasificar(b.reglas_para_tableau())
res = ce.encadenar_adelante(base_n)
chequear("conclusiones negativas: llueve ⇒ ¬salgo ⇒ me quedo en casa",
         res.valores == {"p": True, "q": False, "r": True}, f"{res.valores}")
chequear("atrás con meta negativa: ¬salgo se demuestra", ce.encadenar_atras(base_n, ("q", False)).ok)

b = Biblioteca()
b.agregar("Si a entonces b\nSi b entonces a")
chequear("ciclos (a→b, b→a) no hacen que atrás se cuelgue",
         not ce.encadenar_atras(ce.clasificar(b.reglas_para_tableau()), ("p", True)).ok)

# Comprobación fuerte: contra todas las combinaciones V/F, con bases aleatorias
random.seed(11)
L5 = list("pqrst")


def _lit():
    v = ("var", random.choice(L5))
    return v if random.random() < .65 else ("not", v)


def _cond(d=2):
    if d == 0 or random.random() < .5:
        return _lit()
    return (random.choice(["and", "or"]), _cond(d - 1), _cond(d - 1))


def _regla():
    r = random.random()
    if r < .25:
        return _lit() if random.random() < .8 else ("and", _lit(), _lit())
    if r < .75:
        return ("imp", _cond(), _lit() if random.random() < .8 else ("and", _lit(), _lit()))
    if r < .85:
        return ("iff", _cond(1), _cond(1))
    if r < .93:
        return ("or", _lit(), _lit())
    return ("imp", _cond(), ("or", _lit(), _lit()))


probadas = f_correccion = f_acuerdo = 0
for _ in range(3000):
    reglas = [(f"R{i + 1}", _regla()) for i in range(random.randint(1, 6))]
    base = ce.clasificar(reglas)
    res = ce.encadenar_adelante(base)
    if base.conflictos or res.conflicto:
        continue
    probadas += 1
    modelos = [dict(zip(L5, v)) for v in itertools.product([True, False], repeat=5)
               if all(evaluar(f, dict(zip(L5, v))) for _, f in reglas)]
    if modelos:
        f_correccion += sum(1 for l, v in res.valores.items() if not all(m[l] == v for m in modelos))
    for l in L5:
        for v in (True, False):
            if ce.encadenar_atras(base, (l, v)).ok != (res.valores.get(l) == v):
                f_acuerdo += 1
chequear(f"{probadas} bases aleatorias: todo lo que el encadenamiento deduce es verdad en TODAS las soluciones (no inventa nada)",
         f_correccion == 0, f"{f_correccion} fallas")
chequear(f"{probadas} bases aleatorias: encadenamiento hacia adelante y hacia atrás llegan siempre a las mismas conclusiones",
         f_acuerdo == 0, f"{f_acuerdo} discrepancias")

seccion("9. FORMATO PEDIDO EN EL ENUNCIADO (adelante con «porque», atrás con meta en español)")
b = Biblioteca()
b.agregar("Si es lunes entonces tengo turno\n"
          "Si tengo turno y no estoy enfermo entonces voy a trabajar\nEs lunes\nNo estoy enfermo")
reglas_t = b.reglas_para_tableau()


def _txt(partes):
    return "".join(t for t, _ in partes)


salida = _txt(ce.texto_adelante(reglas_t, None, b.atomos))
chequear("adelante muestra «R1 se dispara porque p es V → q = V»", "R1 (p → q) se dispara porque p es V → q = V" in salida)
chequear("adelante muestra el orden: R1 primero y R2 después, con sus motivos (incluida una letra falsa)",
         salida.index("Paso 1: R1") < salida.index("Paso 2: R2") and "porque q es V, r es F → s = V" in salida)
m, e = interpretar_meta("¿Voy a trabajar?", b.tabla)
chequear("la meta «¿Voy a trabajar?» escrita en español se entiende como s = V", (m, e) == (("s", True), None), f"{m} {e}")
m, e = interpretar_meta("¿No voy a trabajar?", b.tabla)
chequear("«¿No voy a trabajar?» se entiende como s = F", (m, e) == (("s", False), None), f"{m} {e}")
m, e = interpretar_meta("¿Voy a la playa?", b.tabla)
chequear("una meta que no está en la base se rechaza con un mensaje claro", m is None and "no aparece" in e)
m, e = interpretar_meta("¿llueve y nieva?", b.tabla)
chequear("una meta compuesta («y», «o») se rechaza", m is None and e is not None)
salida = _txt(ce.texto_atras(reglas_t, ("s", True), b.atomos, "¿voy a trabajar?"))
chequear("atrás responde «SÍ se puede demostrar» y muestra la cadena de reglas R1 → R2",
         "SÍ se puede demostrar" in salida and "Cadena de reglas: R1 → R2" in salida)
chequear("atrás muestra las submetas (tengo turno, no estoy enfermo)",
         "Meta q — se concluye con R1" in salida and "Meta ¬r — es un hecho conocido" in salida)
salida = _txt(ce.texto_atras(reglas_t, ("s", False), b.atomos, "¿no voy a trabajar?"))
chequear("atrás responde «NO se puede demostrar» cuando no hay con qué probarla", "NO se puede demostrar" in salida)

seccion("10. INTERFAZ DE VOZ (sin micrófono ni altavoz: con piezas simuladas)")
import array
import json
import math
import time
import types

chequear("«sí llueve entonces me mojo» (con tilde, como a veces lo escribe el reconocedor) se arregla",
         voz.limpiar_dictado("Sí llueve entonces me mojo") == "si llueve entonces me mojo")
chequear("«sí y sólo sí» dictado se arregla a «si y solo si»",
         voz.limpiar_dictado("apruebo sí y sólo sí estudio") == "apruebo si y solo si estudio")
chequear("la pregunta «¿Es verdad que voy a trabajar?» se reduce a «voy a trabajar»",
         voz.limpiar_pregunta("¿Es verdad que voy a trabajar?") == "voy a trabajar")
chequear("símbolos y etiquetas se pueden leer en voz alta (R1 → R2 = «regla 1 entonces regla 2»)",
         voz.limpiar_para_voz("R1 → R2 ✓") == "regla 1 entonces regla 2")


def _trozo(amp):
    return array.array("h", [int(amp * math.sin(i / 3)) for i in range(1600)]).tobytes()


_sil, _hab = _trozo(20), _trozo(6000)
recorte = voz.recortar_voz(iter([_sil] * 6 + [_hab] * 8 + [_sil] * 15), 0.1)
chequear("la grabación se corta al terminar de hablar (no graba los silencios largos)",
         recorte is not None and 1.5 < len(recorte) / 32000 < 2.5)
chequear("si nadie habla, no se manda nada a reconocer", voz.recortar_voz(iter([_sil] * 120), 0.1, espera_inicio=3.0) is None)

# errores del reconocedor -> mensajes claros
_sr = types.ModuleType("speech_recognition")


class _Espera(Exception): pass
class _NoEntendi(Exception): pass
class _Red(Exception): pass


_estado_sr = {"fallo": None}


class _Fuente:
    def __enter__(self): return self
    def __exit__(self, *a): return False


class _Reconocedor:
    def adjust_for_ambient_noise(self, f, duration=0): pass
    def listen(self, f, timeout=None, phrase_time_limit=None):
        if _estado_sr["fallo"] == "espera": raise _Espera()
        return "AUDIO"
    def recognize_google(self, audio, language=None):
        if _estado_sr["fallo"] == "no_entendi": raise _NoEntendi()
        if _estado_sr["fallo"] == "red": raise _Red("sin internet")
        return " Sí llueve entonces me mojo "


_sr.WaitTimeoutError, _sr.UnknownValueError, _sr.RequestError = _Espera, _NoEntendi, _Red
_sr.Recognizer, _sr.Microphone = _Reconocedor, _Fuente
sys.modules["speech_recognition"] = _sr
_hay_original = voz._hay
voz._hay = lambda modulo: True
try:
    _estado_sr["fallo"] = None
    chequear("el dictado devuelve el texto reconocido", voz.escuchar() == "Sí llueve entonces me mojo")
    for fallo, esperado in [("espera", "No escuché nada"), ("no_entendi", "No entendí"), ("red", "internet")]:
        _estado_sr["fallo"] = fallo
        try:
            voz.escuchar()
            mensaje = ""
        except voz.ErrorVoz as e:
            mensaje = str(e)
        chequear(f"fallo «{fallo}» del micrófono/servicio -> mensaje claro para el usuario", esperado in mensaje, mensaje)
finally:
    voz._hay = _hay_original
    sys.modules.pop("speech_recognition", None)

voz._hay = lambda modulo: False
try:
    ok_stt, msg_stt = voz.estado_reconocimiento()
    ok_tts, msg_tts = voz.estado_voz()
finally:
    voz._hay = _hay_original
chequear("sin las librerías, el programa dice qué instalar (pip install ...) en vez de fallar",
         not ok_stt and "pip install" in msg_stt and not ok_tts and "pip install" in msg_tts)

# hablar(): se lanza un proceso con pyttsx3 (falso) y elige la voz en español
_d = tempfile.mkdtemp()
_registro = os.path.join(_d, "registro.json")
with open(os.path.join(_d, "pyttsx3.py"), "w", encoding="utf-8") as _f:
    _f.write(f"""
import json
class V:
    def __init__(s, id, name): s.id, s.name, s.languages = id, name, []
class Motor:
    def __init__(s): s.p, s.dicho = {{}}, None
    def getProperty(s, n): return [V("TTS_MS_EN-US_ZIRA", "Microsoft Zira - English"), V("TTS_MS_ES-MX_SABINA", "Microsoft Sabina - Spanish (Mexico)")]
    def setProperty(s, k, v): s.p[k] = v
    def say(s, t): s.dicho = t
    def runAndWait(s): json.dump({{"dicho": s.dicho, "voz": s.p.get("voice")}}, open({_registro!r}, "w"))
def init(): return Motor()
""")
_ruta_antes, _pp_antes = list(sys.path), os.environ.get("PYTHONPATH")
sys.path.insert(0, _d)
os.environ["PYTHONPATH"] = _d
try:
    ok_habla, _ = voz.hablar("Sí, se puede demostrar. Se usan las reglas R1 → R2")
    for _ in range(80):
        if os.path.exists(_registro):
            break
        time.sleep(0.1)
    salio = json.load(open(_registro, encoding="utf-8")) if os.path.exists(_registro) else {}
finally:
    voz.detener()
    sys.path[:] = _ruta_antes
    if _pp_antes is None:
        os.environ.pop("PYTHONPATH", None)
    else:
        os.environ["PYTHONPATH"] = _pp_antes
chequear("hablar() manda el texto limpio al sintetizador y elige una voz en español",
         ok_habla and salio.get("voz") == "TTS_MS_ES-MX_SABINA" and "regla 1 entonces regla 2" in salio.get("dicho", ""), f"{salio}")

# frases que el sistema dice
b = Biblioteca()
b.agregar("Si es lunes entonces tengo turno\n"
          "Si tengo turno y no estoy enfermo entonces voy a trabajar\nEs lunes\nNo estoy enfermo")
reglas_v = b.reglas_para_tableau()
dicho_si = voz.decir_atras(reglas_v, ("s", True), b.atomos, "¿voy a trabajar?")
chequear("responde en voz «Sí, se puede demostrar que voy a trabajar» y nombra las reglas 1 y 2",
         dicho_si.startswith("Sí, se puede demostrar que voy a trabajar") and "reglas 1 y 2" in dicho_si, dicho_si)
b_uno = Biblioteca()
b_uno.agregar("Si llueve entonces me mojo\nLlueve")
dicho_uno = voz.decir_atras(b_uno.reglas_para_tableau(), ("q", True), b_uno.atomos, "¿me mojo?")
chequear("con una sola regla dice «Se usa la regla 1» (singular)", "Se usa la regla 1." in dicho_uno, dicho_uno)
dicho_no = voz.decir_atras(reglas_v, ("s", False), b.atomos, "¿no voy a trabajar?")
chequear("responde en voz «No se puede demostrar…» y aclara que no significa que sea falso",
         dicho_no.startswith("No se puede demostrar que no voy a trabajar") and "no significa que sea falso" in dicho_no, dicho_no)
dicho_ad = voz.decir_adelante(reglas_v, None, b.atomos)
chequear("hacia adelante dice cuántas reglas disparó y qué dedujo",
         "Disparé 2 reglas" in dicho_ad and "voy a trabajar" in dicho_ad, dicho_ad)
b2 = Biblioteca()
r_guardada = b2.agregar("Si llueve entonces me mojo")
chequear("al dictar una regla dice «Guardé…» con el número de variables nuevas",
         voz.decir_regla_guardada("si llueve entonces me mojo", r_guardada, Tableau(b2.reglas_para_tableau())).startswith("Guardé: si llueve entonces me mojo. 2 variables nuevas"))
b3 = Biblioteca()
b3.agregar("Si hay luz entonces la lámpara funciona\nHay luz\nLa lámpara no funciona")
dicho_c = voz.decir_adelante(b3.reglas_para_tableau(), None, b3.atomos)
chequear("al encontrar una contradicción dice «con regla 1» (sin repetir la palabra regla)",
         "contradicción con regla 1." in dicho_c and "regla regla" not in dicho_c, dicho_c)
r_mala = Biblioteca().agregar("Si llueve")
chequear("al dictar una frase inválida dice que no la pudo guardar",
         voz.decir_error("si llueve", r_mala.errores[0].error).startswith("No pude guardar la frase si llueve"))

try:
    os.remove(RUTA_TEMPORAL)
except OSError:
    pass

# ============================================================
total, buenas = len(resultados), sum(resultados)
print("\n" + "=" * 60)
print(f"RESULTADO: {buenas} de {total} comprobaciones correctas")
print("TODO BIEN ✓" if buenas == total else "HAY FALLAS ✗ (revisa las líneas marcadas)")
sys.exit(0 if buenas == total else 1)
