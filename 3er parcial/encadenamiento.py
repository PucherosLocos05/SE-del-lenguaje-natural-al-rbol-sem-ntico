"""Encadenamiento hacia adelante (dirigido por los datos) y hacia atrás (dirigido por el objetivo).

Qué reglas sirven para encadenar (formas "si ... entonces ..."):
    - Hechos:  p,  ¬p,  p ∧ q  (conjunción de letras o letras negadas)
    - Reglas:  CONDICIÓN → CONCLUSIÓN
          CONDICIÓN  = letras o letras negadas unidas con ∧ y ∨          ej.  (r ∨ p)
          CONCLUSIÓN = letras o letras negadas unidas con ∧              ej.  s,  ¬s,  q ∧ r
    - Dobles implicaciones  A ↔ B  se usan como A → B y B → A (si cada lado sirve).
Lo demás (por ejemplo  Q ∨ R  como hecho) no dice qué es verdadero, y se avisa que no se puede usar.
"""
from parser_nl import texto_formula, es_literal, letras_de


def lit_texto(letra, valor):
    return letra if valor else "¬" + letra


def vf(valor):
    return "V" if valor else "F"


# ---------------- Clasificación de la base ----------------
class ReglaSi:
    def __init__(self, etiqueta, antecedente, consecuentes, origen):
        self.etiqueta = etiqueta            # "R1", "R3→", ...
        self.antecedente = antecedente      # fórmula con var/not/and/or
        self.consecuentes = consecuentes    # [(letra, valor), ...]
        self.origen = origen                # etiqueta de la regla de la biblioteca (R1, R2...)

    @property
    def texto(self):
        ant = texto_formula(self.antecedente)
        if self.antecedente[0] in ("and", "or"):
            ant = f"({ant})"
        con = " ∧ ".join(lit_texto(l, v) for l, v in self.consecuentes)
        return f"{ant} → {con}"


class BaseChain:
    def __init__(self):
        self.hechos = {}        # letra -> (valor, etiqueta de la regla que lo declara)
        self.conflictos = []    # textos: hechos que se contradicen entre sí
        self.reglas = []        # [ReglaSi]
        self.no_usables = []    # [(etiqueta, texto, motivo)]


def _literales(f):
    """[(letra, valor)] si f es una letra, letra negada o conjunción de ellas; si no, None."""
    if f[0] == "var":
        return [(f[1], True)]
    if f[0] == "not" and f[1][0] == "var":
        return [(f[1][1], False)]
    if f[0] == "and":
        a, b = _literales(f[1]), _literales(f[2])
        return a + b if a is not None and b is not None else None
    return None


def _es_condicion(f):
    if f[0] == "var":
        return True
    if f[0] == "not":
        return f[1][0] == "var"
    if f[0] in ("and", "or"):
        return _es_condicion(f[1]) and _es_condicion(f[2])
    return False


def _motivo(f):
    t = f[0]
    if t == "or":
        return "es una disyunción: dice que al menos una es verdadera, pero no cuál, así que no sirve como hecho ni como conclusión"
    if t == "not":
        return "es la negación de algo compuesto"
    return "tiene una forma que el encadenamiento no maneja"


def clasificar(reglas):
    """reglas: [("R1", formula), ...] -> BaseChain"""
    base = BaseChain()
    for etiqueta, f in reglas:
        lits = _literales(f)
        if lits is not None:                                   # hecho(s)
            for letra, valor in lits:
                if letra in base.hechos and base.hechos[letra][0] != valor:
                    prev = base.hechos[letra]
                    base.conflictos.append(
                        f"{etiqueta} dice {lit_texto(letra, valor)} pero {prev[1]} dice {lit_texto(letra, prev[0])}")
                else:
                    base.hechos.setdefault(letra, (valor, etiqueta))
            continue
        if f[0] == "imp":
            A, C = f[1], f[2]
            if _es_condicion(A) and _literales(C) is not None:
                base.reglas.append(ReglaSi(etiqueta, A, _literales(C), etiqueta))
            elif not _es_condicion(A):
                base.no_usables.append((etiqueta, texto_formula(f),
                                        "la condición (antes del →) tiene una forma que no se puede evaluar con hechos"))
            else:
                base.no_usables.append((etiqueta, texto_formula(f),
                                        "lo que concluye (después del →) no es una letra ni una conjunción de letras"))
            continue
        if f[0] == "iff":
            hubo = False
            for X, Y, marca in ((f[1], f[2], "→"), (f[2], f[1], "←")):
                if _es_condicion(X) and _literales(Y) is not None:
                    base.reglas.append(ReglaSi(etiqueta + marca, X, _literales(Y), etiqueta))
                    hubo = True
            if not hubo:
                base.no_usables.append((etiqueta, texto_formula(f),
                                        "ningún lado del ↔ sirve como condición y conclusión a la vez"))
            continue
        base.no_usables.append((etiqueta, texto_formula(f), _motivo(f)))
    return base


# ---------------- Evaluación de condiciones (V / F / desconocido) ----------------
def evaluar_condicion(f, valores):
    """True, False o None (desconocido) según los valores conocidos."""
    t = f[0]
    if t == "var":
        return valores.get(f[1])
    if t == "not":
        v = valores.get(f[1][1])
        return None if v is None else (not v)
    a, b = evaluar_condicion(f[1], valores), evaluar_condicion(f[2], valores)
    if t == "and":
        if a is False or b is False:
            return False
        return True if (a is True and b is True) else None
    if t == "or":
        if a is True or b is True:
            return True
        return False if (a is False and b is False) else None


def _soporte(f, valores):
    """[(letra, valor)] que hacen verdadera la condición f (lo que justifica el disparo)."""
    t = f[0]
    if t == "var":
        return [(f[1], True)]
    if t == "not":
        return [(f[1][1], False)]
    if t == "and":
        return _soporte(f[1], valores) + _soporte(f[2], valores)
    for h in (f[1], f[2]):                       # "or": basta el primer lado verdadero
        if evaluar_condicion(h, valores) is True:
            return _soporte(h, valores)
    return []


def _porque(f, valores):
    vistos = []
    for par in _soporte(f, valores):
        if par not in vistos:
            vistos.append(par)
    return ", ".join(f"{l} es {vf(v)}" for l, v in vistos)


# ---------------- Encadenamiento hacia adelante ----------------
class ResultadoAdelante:
    def __init__(self):
        self.valores = {}        # letra -> bool (hechos + deducidos)
        self.origen = {}         # letra -> "dato" o etiqueta de la regla que lo dedujo
        self.pasos = []          # dicts: ronda, n, regla, porque, nuevos, conocidos
        self.conflicto = None
        self.alcanzado = None    # None si no hubo objetivo
        self.paso_objetivo = None
        self.no_disparadas = []  # [(ReglaSi, motivo)]


def encadenar_adelante(base, objetivo=None):
    """Dispara las reglas cuya condición se cumple, hasta que no salga nada nuevo.
    objetivo = (letra, valor) opcional: se detiene en cuanto se deduce."""
    res = ResultadoAdelante()
    for letra, (valor, _) in base.hechos.items():
        res.valores[letra] = valor
        res.origen[letra] = "dato"
    if objetivo is not None:
        res.alcanzado = res.valores.get(objetivo[0]) == objetivo[1]
        if res.alcanzado:
            res.paso_objetivo = 0
    disparadas, ronda, n = set(), 0, 0
    avanzo = True
    while avanzo and not res.alcanzado and res.conflicto is None:
        avanzo, ronda = False, ronda + 1
        for i, r in enumerate(base.reglas):
            if i in disparadas or evaluar_condicion(r.antecedente, res.valores) is not True:
                continue
            disparadas.add(i)
            n += 1
            paso = {"ronda": ronda, "n": n, "regla": r, "nuevos": [], "conocidos": [],
                    "porque": _porque(r.antecedente, res.valores), "conflicto": None}
            for letra, valor in r.consecuentes:
                if letra in res.valores:
                    if res.valores[letra] != valor:
                        paso["conflicto"] = (f"{r.etiqueta} concluye {lit_texto(letra, valor)}, "
                                             f"pero ya se sabía {lit_texto(letra, res.valores[letra])}")
                        res.conflicto = paso["conflicto"]
                    else:
                        paso["conocidos"].append((letra, valor))
                else:
                    res.valores[letra] = valor
                    res.origen[letra] = r.etiqueta
                    paso["nuevos"].append((letra, valor))
                    avanzo = True
            res.pasos.append(paso)
            if res.conflicto is not None:
                break
            if objetivo is not None and res.valores.get(objetivo[0]) == objetivo[1]:
                res.alcanzado, res.paso_objetivo = True, n
                break
    if objetivo is not None and not res.alcanzado:
        res.alcanzado = False
    for i, r in enumerate(base.reglas):
        if i not in disparadas:
            v = evaluar_condicion(r.antecedente, res.valores)
            if v is False:
                motivo = "su condición es falsa con lo que se sabe"
            else:
                faltan = [l for l in letras_de(r.antecedente) if l not in res.valores]
                motivo = ("su condición no se puede decidir: faltan datos de " + ", ".join(faltan)) if faltan \
                    else "su condición no se cumple"
            res.no_disparadas.append((r, motivo))
    return res


# ---------------- Encadenamiento hacia atrás ----------------
class Prueba:
    """Nodo del árbol de demostración."""

    def __init__(self, tipo, texto, ok=False, nota="", hijos=None, meta=None):
        self.tipo = tipo        # "meta", "regla", "y", "o"
        self.texto = texto
        self.ok = ok
        self.nota = nota
        self.hijos = hijos if hijos is not None else []
        self.meta = meta        # (letra, valor) en nodos "meta"


def _condicion(f, hechos, reglas, pila):
    if f[0] == "var":
        return _meta(f[1], True, hechos, reglas, pila)
    if f[0] == "not":
        return _meta(f[1][1], False, hechos, reglas, pila)
    if f[0] == "and":
        nodo = Prueba("y", "Deben cumplirse todas (∧)", True)
        for h in (f[1], f[2]):
            p = _condicion(h, hechos, reglas, pila)
            nodo.hijos.append(p)
            if not p.ok:
                nodo.ok = False
                break
        return nodo
    nodo = Prueba("o", "Basta con una (∨)", False)          # "or"
    for h in (f[1], f[2]):
        p = _condicion(h, hechos, reglas, pila)
        nodo.hijos.append(p)
        if p.ok:
            nodo.ok = True
            break
    return nodo


def _meta(letra, valor, hechos, reglas, pila):
    texto = f"Meta {lit_texto(letra, valor)}"
    if letra in hechos:
        if hechos[letra][0] == valor:
            return Prueba("meta", texto, True, f"es un hecho conocido ({lit_texto(letra, valor)})", meta=(letra, valor))
        return Prueba("meta", texto, False,
                      f"ya se sabe lo contrario ({letra} = {vf(hechos[letra][0])})", meta=(letra, valor))
    if (letra, valor) in pila:
        return Prueba("meta", texto, False, "ciclo: ya se está intentando demostrar esta misma meta", meta=(letra, valor))
    candidatas = [r for r in reglas if (letra, valor) in r.consecuentes]
    if not candidatas:
        return Prueba("meta", texto, False, "no es un hecho y ninguna regla lo concluye", meta=(letra, valor))
    nodo = Prueba("meta", texto, False, "", meta=(letra, valor))
    for r in candidatas:
        cond = _condicion(r.antecedente, hechos, reglas, pila | {(letra, valor)})
        regla = Prueba("regla", f"Regla {r.etiqueta}: {r.texto}", cond.ok, "", [cond])
        nodo.hijos.append(regla)
        if cond.ok:
            nodo.ok, nodo.nota = True, f"se concluye con {r.etiqueta}"
            break
    if not nodo.ok:
        nodo.nota = "ninguna regla permitió demostrarla"
    return nodo


def encadenar_atras(base, objetivo):
    """Intenta demostrar `objetivo` = (letra, valor) retrocediendo hasta los hechos."""
    return _meta(objetivo[0], objetivo[1], base.hechos, base.reglas, frozenset())


def _usados(n, hechos, reglas):
    if not n.ok:
        return
    if n.tipo == "meta":
        if n.hijos:
            _usados(n.hijos[-1], hechos, reglas)
        else:
            hechos.append(n.meta)
    elif n.tipo == "regla":
        reglas.append(n.texto.split(":")[0].replace("Regla ", ""))
        _usados(n.hijos[0], hechos, reglas)
    elif n.tipo == "y":
        for h in n.hijos:
            _usados(h, hechos, reglas)
    else:
        _usados(n.hijos[-1], hechos, reglas)


def lineas_prueba(nodo, nivel=0):
    """[(texto, 'si'|'no')] del árbol de demostración, con sangría."""
    sang = "    " * nivel
    marca = "✓" if nodo.ok else "✕"
    if nodo.tipo == "meta":
        txt = f"{sang}{marca} {nodo.texto}" + (f" — {nodo.nota}" if nodo.nota else "")
    elif nodo.tipo == "regla":
        txt = f"{sang}↳ {marca} {nodo.texto}"
    else:
        txt = f"{sang}{marca} {nodo.texto}:"
    lineas = [(txt + "\n", "si" if nodo.ok else "no")]
    for h in nodo.hijos:
        lineas += lineas_prueba(h, nivel + 1)
    return lineas


# ---------------- Textos para mostrar ----------------
def _resumen_base(base):
    partes = []
    hechos = ", ".join(f"{l} = {vf(v)}" for l, (v, _) in base.hechos.items()) or "(ninguno)"
    partes.append(("Hechos conocidos:  " + hechos + "\n", "mono"))
    partes.append(("Reglas utilizables:\n", None))
    if not base.reglas:
        partes.append(("   (ninguna)\n", "mono"))
    for r in base.reglas:
        partes.append((f"   {r.etiqueta}:  {r.texto}\n", "mono"))
    if base.no_usables:
        partes.append(("Reglas que no se pueden usar para encadenar (se ignoran):\n", None))
        for et, txt, motivo in base.no_usables:
            partes.append((f"   {et}:  {txt}   — {motivo}\n", "mono"))
    partes.append(("\n", None))
    return partes


def _leyenda(significados):
    if not significados:
        return []
    partes = [("Proposiciones:\n", "regla")]
    for letra, texto in significados:
        partes.append((f"   {letra} = {texto}\n", "mono"))
    partes.append(("\n", None))
    return partes


def _descr(letra, valor, significados):
    sig = dict(significados or []).get(letra)
    if sig is None:
        return lit_texto(letra, valor)
    return f"{lit_texto(letra, valor)}  («{sig}» es {'verdadero' if valor else 'falso'})"


def texto_adelante(reglas, objetivo=None, significados=None):
    base = clasificar(reglas)
    partes = [("Encadenamiento hacia adelante (dirigido por los datos)\n", "titulo"),
              ("Parte de los hechos conocidos y dispara cada regla cuya condición se cumple, "
               "para ir deduciendo hechos nuevos.\n\n", None)]
    partes += _leyenda(significados)
    partes += _resumen_base(base)
    if base.conflictos:
        partes.append(("Los hechos se contradicen entre sí: " + "; ".join(base.conflictos)
                       + ". La base es inconsistente.\n", "mal"))
        return partes
    if not base.hechos:
        partes.append(("No hay hechos conocidos, así que ninguna regla puede dispararse. "
                       "Agrega hechos (por ejemplo «Hay luz»).\n", "mal"))
        return partes

    res = encadenar_adelante(base, objetivo)
    if objetivo is not None:
        partes.append((f"Meta: {_descr(*objetivo, significados)}  (se detiene al deducirla)\n\n", "regla"))
    ronda_prev = None
    for p in res.pasos:
        if p["ronda"] != ronda_prev:
            partes.append((f"Ronda {p['ronda']}\n", "regla"))
            ronda_prev = p["ronda"]
        r = p["regla"]
        linea = f"  Paso {p['n']}: {r.etiqueta} ({r.texto}) se dispara porque {p['porque']}"
        if p["nuevos"]:
            linea += " → " + ", ".join(f"{l} = {vf(v)}" for l, v in p["nuevos"])
        if p["conocidos"]:
            linea += "  (ya se sabía: " + ", ".join(f"{l} = {vf(v)}" for l, v in p["conocidos"]) + ")"
        partes.append((linea + "\n", "mono"))
        if p["conflicto"]:
            partes.append((f"  ✕ CONTRADICCIÓN: {p['conflicto']}. La base es inconsistente.\n", "mal"))
    if not res.pasos:
        partes.append(("Ninguna regla tiene su condición cumplida con los hechos iniciales.\n", None))

    partes.append(("\nHechos al terminar:\n", "regla"))
    for letra, valor in res.valores.items():
        partes.append((f"   {letra} = {vf(valor)}   ({'dato' if res.origen[letra] == 'dato' else 'deducido por ' + res.origen[letra]})\n", "mono"))
    if objetivo is not None:
        if res.alcanzado:
            donde = "ya era un dato" if res.paso_objetivo == 0 else f"en el paso {res.paso_objetivo}"
            partes.append((f"\nObjetivo {lit_texto(*objetivo)}: ALCANZADO {donde} ✓\n", "bien"))
        elif res.conflicto is None:
            partes.append((f"\nObjetivo {lit_texto(*objetivo)}: no se pudo deducir ✕ "
                           "(con estos hechos y reglas; no significa que sea falso)\n", "mal"))
    if res.no_disparadas and res.conflicto is None:
        partes.append(("\nReglas que no se dispararon:\n", None))
        for r, motivo in res.no_disparadas:
            partes.append((f"   {r.etiqueta} ({r.texto}): {motivo}\n", "mono"))
    return partes


def texto_atras(reglas, objetivo, significados=None, pregunta=None):
    base = clasificar(reglas)
    partes = [("Encadenamiento hacia atrás (dirigido por la meta)\n", "titulo"),
              ("Parte de lo que se quiere demostrar y retrocede: busca una regla que lo concluya y "
               "pide que se cumpla su condición (submetas), hasta llegar a hechos conocidos.\n\n", None)]
    partes += _leyenda(significados)
    partes += _resumen_base(base)
    if base.conflictos:
        partes.append(("Los hechos se contradicen entre sí: " + "; ".join(base.conflictos)
                       + ". La base es inconsistente.\n", "mal"))
        return partes
    if pregunta:
        partes.append((f"Pregunta: {pregunta}\n", "regla"))
    partes.append((f"Meta: {_descr(*objetivo, significados)}\n\n", "regla"))
    prueba = encadenar_atras(base, objetivo)
    partes += [(t, e) for t, e in lineas_prueba(prueba)]
    if prueba.ok:
        hechos, usadas = [], []
        _usados(prueba, hechos, usadas)
        partes.append((f"\nRespuesta: SÍ se puede demostrar ✓  {_descr(*objetivo, significados)}\n", "bien"))
        partes.append(("Cadena de reglas: " + " → ".join(reversed(list(dict.fromkeys(usadas)))) + "\n"
                       if usadas else "Es un hecho conocido: no hace falta ninguna regla.\n", "mono"))
        partes.append(("Hechos usados: " + ", ".join(lit_texto(l, v) for l, v in dict.fromkeys(hechos)) + "\n", "mono"))
    else:
        partes.append((f"\nRespuesta: NO se puede demostrar ✕  {_descr(*objetivo, significados)}\n", "mal"))
        partes.append(("Esto no significa que sea falso, solo que no se deduce de los hechos y reglas dados.\n", None))
    return partes
