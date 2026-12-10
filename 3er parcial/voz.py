"""Interfaz de voz: dictar reglas, hechos o preguntas por micrófono y que el sistema responda en voz.

    voz -> texto :  SpeechRecognition   (usa el reconocimiento de Google: necesita internet)
    texto -> voz :  pyttsx3             (funciona sin internet)

Instalación:   pip install SpeechRecognition pyttsx3 pyaudio
               (si pyaudio no se instala en tu equipo:  pip install sounddevice)
"""
import array
import importlib.util
import math
import os
import re
import subprocess
import sys

import encadenamiento as ce

IDIOMA = "es-MX"          # idioma del reconocimiento; también sirve "es-ES"
VELOCIDAD_VOZ = 170       # palabras por minuto aproximadas al hablar


class ErrorVoz(Exception):
    """Problema de voz con un mensaje listo para mostrar al usuario."""


def _hay(modulo):
    return importlib.util.find_spec(modulo) is not None


# ============================================================
# Disponibilidad
# ============================================================
def estado_reconocimiento():
    """(ok, mensaje) para poder dictar."""
    if not _hay("speech_recognition"):
        return False, "Falta SpeechRecognition. Instálalo con:  pip install SpeechRecognition"
    if not (_hay("pyaudio") or _hay("sounddevice")):
        return False, ("No hay forma de acceder al micrófono. Instala una de estas:\n"
                       "   pip install pyaudio\n   pip install sounddevice")
    return True, ""


def estado_voz():
    """(ok, mensaje) para poder hablar."""
    if not _hay("pyttsx3"):
        return False, "Falta pyttsx3 para hablar. Instálalo con:  pip install pyttsx3"
    return True, ""


# ============================================================
# Voz -> texto
# ============================================================
def recortar_voz(trozos, seg_por_trozo, espera_inicio=8.0, silencio_final=1.0, limite=15.0):
    """Corta una grabación (trozos de audio int16) desde que se empieza a hablar hasta ~1 s de silencio.
    Devuelve bytes con la voz, o None si nadie habló. No necesita librerías externas."""
    ruido, previos, voz, silencio, t = [], [], bytearray(), 0.0, 0.0
    umbral, hablando = None, False
    for trozo in trozos:
        t += seg_por_trozo
        a = array.array("h")
        a.frombytes(trozo)
        nivel = math.sqrt(sum(x * x for x in a) / len(a)) if len(a) else 0.0
        if umbral is None:                                   # primeros 0.4 s: ruido ambiente
            ruido.append(nivel)
            if len(ruido) * seg_por_trozo >= 0.4:
                umbral = max(3 * (sum(ruido) / len(ruido)), 400.0)
            continue
        if not hablando:
            previos = (previos + [trozo])[-2:]
            if nivel > umbral:
                hablando = True
                voz.extend(b"".join(previos))
                silencio = 0.0
            elif t >= espera_inicio:
                return None
        else:
            voz.extend(trozo)
            silencio = silencio + seg_por_trozo if nivel <= umbral else 0.0
            if silencio >= silencio_final or t >= limite + espera_inicio:
                break
    return bytes(voz) if hablando else None


def _grabar_con_sounddevice(timeout, limite):
    import queue
    import sounddevice as sd
    tasa, seg = 16000, 0.1
    cola = queue.Queue()

    def trozos():
        with sd.RawInputStream(samplerate=tasa, channels=1, dtype="int16",
                               blocksize=int(tasa * seg), callback=lambda d, f, t, s: cola.put(bytes(d))):
            while True:
                yield cola.get()

    datos = recortar_voz(trozos(), seg, espera_inicio=timeout, limite=limite)
    return datos, tasa


def escuchar(timeout=8, limite=15):
    """Graba por el micrófono y devuelve el texto dictado (en minúsculas, como lo da el reconocedor)."""
    ok, mensaje = estado_reconocimiento()
    if not ok:
        raise ErrorVoz(mensaje)
    import speech_recognition as sr
    r = sr.Recognizer()
    try:
        if _hay("pyaudio"):
            with sr.Microphone() as fuente:
                r.adjust_for_ambient_noise(fuente, duration=0.5)
                audio = r.listen(fuente, timeout=timeout, phrase_time_limit=limite)
        else:
            datos, tasa = _grabar_con_sounddevice(timeout, limite)
            if datos is None:
                raise ErrorVoz("No escuché nada. Presiona el botón y habla cerca del micrófono.")
            audio = sr.AudioData(datos, tasa, 2)
        return r.recognize_google(audio, language=IDIOMA).strip()
    except ErrorVoz:
        raise
    except sr.WaitTimeoutError:
        raise ErrorVoz("No escuché nada. Presiona el botón y habla cerca del micrófono.")
    except sr.UnknownValueError:
        raise ErrorVoz("No entendí lo que dijiste. Intenta de nuevo, más despacio y más cerca del micrófono.")
    except sr.RequestError as e:
        raise ErrorVoz(f"No pude conectarme al servicio de reconocimiento de voz (se necesita internet): {e}")
    except OSError as e:
        raise ErrorVoz(f"No pude usar el micrófono (¿está conectado y con permiso?): {e}")


# ============================================================
# Texto -> voz  (en un proceso aparte: evita problemas de hilos con pyttsx3 en Windows)
# ============================================================
_CODIGO_TTS = r"""
import re, sys, pyttsx3
texto, velocidad = sys.argv[1], int(sys.argv[2])
motor = pyttsx3.init()
elegida = None
for v in motor.getProperty('voices'):
    huella = ((getattr(v, 'name', '') or '') + ' ' + str(getattr(v, 'id', '')) + ' '
              + str(getattr(v, 'languages', ''))).lower()
    if 'spanish' in huella or 'español' in huella or re.search(r'(?<![a-z])es[-_][a-z]{2}', huella):
        elegida = v.id
        break
if elegida:
    motor.setProperty('voice', elegida)
motor.setProperty('rate', velocidad)
motor.say(texto)
motor.runAndWait()
"""

_proceso = None


def hablar(texto):
    """Dice `texto` en voz alta sin bloquear. Devuelve (ok, mensaje)."""
    global _proceso
    ok, mensaje = estado_voz()
    if not ok:
        return False, mensaje
    detener()
    texto = limpiar_para_voz(texto)
    if not texto:
        return True, ""
    banderas = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        _proceso = subprocess.Popen([sys.executable, "-c", _CODIGO_TTS, texto, str(VELOCIDAD_VOZ)],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    creationflags=banderas, env=os.environ.copy())
    except OSError as e:
        return False, f"No pude iniciar la voz: {e}"
    return True, ""


def detener():
    global _proceso
    if _proceso is not None and _proceso.poll() is None:
        _proceso.terminate()
    _proceso = None


# ============================================================
# Limpieza de lo dictado
# ============================================================
def limpiar_dictado(texto):
    """Arregla detalles típicos del reconocedor: «sí llueve…» en vez de «si llueve…», «sí y sólo sí»."""
    t = texto.strip().lower()
    t = re.sub(r"\bs[ií] y s[oó]lo s[ií]\b", "si y solo si", t)
    t = re.sub(r"^s[ií]\b", "si", t)
    return re.sub(r"\s+", " ", t)


def limpiar_pregunta(texto):
    """«¿es verdad que voy a trabajar?» -> «voy a trabajar»."""
    t = limpiar_dictado(texto).strip(" ¿?")
    t = re.sub(r"^(?:es (?:cierto|verdad) que|se puede demostrar que|puedo demostrar que|"
               r"demuestra que|demostrar que)\s+", "", t)
    return t.strip(" ¿?")


def limpiar_para_voz(texto):
    """Quita símbolos que el sintetizador no sabe leer."""
    t = re.sub(r"\bR(\d+)[→←]?", r"regla \1", texto)          # R3→ y R3 se leen «regla 3»
    t = (t.replace("«", "").replace("»", "").replace("¿", "").replace("?", "")
         .replace("→", " entonces ").replace("↔", " si y solo si ").replace("∧", " y ")
         .replace("∨", " o ").replace("¬", "no "))
    t = re.sub(r"[✓✕○↳—•]", " ", t)
    t = re.sub(r"\s*\n+\s*", ". ", t)
    return re.sub(r"\s+", " ", t).strip()


# ============================================================
# Frases que el sistema dice
# ============================================================
def _lit_hablado(letra, valor, sig):
    s = sig.get(letra, letra)
    return s if valor else f"no {s}"


def _lista(elementos):
    elementos = list(elementos)
    if len(elementos) <= 1:
        return "".join(elementos)
    return ", ".join(elementos[:-1]) + " y " + elementos[-1]


def decir_error(texto, error):
    return limpiar_para_voz(f"No pude guardar la frase {texto}. {error}")


def decir_regla_guardada(texto, res, tab):
    """res: ResultadoAgregar de la biblioteca; tab: Tableau de la base completa (o None)."""
    nuevas = sum(res.atomos.values())
    partes = [f"Guardé: {texto}."]
    if res.reglas and not any(res.reglas.values()):
        partes.append("Esa regla ya existía.")
    if nuevas:
        partes.append(f"{nuevas} variable{'s' if nuevas > 1 else ''} nueva{'s' if nuevas > 1 else ''}.")
    elif res.atomos:
        partes.append("No hay variables nuevas.")
    if tab is not None:
        partes.append("La base es consistente." if tab.satisfacible
                      else "Atención: la base es inconsistente.")
    return limpiar_para_voz(" ".join(partes))


def decir_analisis(n_reglas, tab, errores):
    if errores:
        n = len(errores)
        return f"Hay {n} frase{'s' if n > 1 else ''} no válida{'s' if n > 1 else ''}. No se guardaron."
    if tab is None:
        return f"Analicé {n_reglas} reglas y hechos."
    if tab.satisfacible:
        k = len(tab.ramas_abiertas())
        ramas = "una rama abierta" if k == 1 else f"{k} ramas abiertas"
        return f"Analicé {n_reglas} reglas y hechos. La base es consistente y tiene {ramas}."
    return f"Analicé {n_reglas} reglas y hechos. La base es inconsistente: ninguna combinación cumple todas las reglas."


def decir_atras(reglas, meta, significados, pregunta):
    base = ce.clasificar(reglas)
    sig = dict(significados or [])
    frase = limpiar_pregunta(pregunta)
    if base.conflictos:
        return "Los hechos se contradicen entre sí, así que la base es inconsistente."
    prueba = ce.encadenar_atras(base, meta)
    if not prueba.ok:
        return limpiar_para_voz(f"No se puede demostrar que {frase}. Eso no significa que sea falso; "
                                "solo que no se deduce de lo que sé.")
    hechos, usadas = [], []
    ce._usados(prueba, hechos, usadas)
    texto = f"Sí, se puede demostrar que {frase}. "
    if usadas:
        numeros = [re.sub(r"[^0-9]", "", e) for e in reversed(list(dict.fromkeys(usadas)))]
        texto += (f"Se usa la regla {numeros[0]}. " if len(numeros) == 1
                  else "Se usan las reglas " + _lista(numeros) + ". ")
    else:
        texto += "Es un hecho conocido. "
    if hechos:
        texto += "A partir de: " + "; ".join(_lit_hablado(l, v, sig) for l, v in dict.fromkeys(hechos)) + "."
    return limpiar_para_voz(texto)


def decir_adelante(reglas, meta, significados):
    base = ce.clasificar(reglas)
    sig = dict(significados or [])
    if base.conflictos:
        return "Los hechos se contradicen entre sí, así que la base es inconsistente."
    if not base.hechos:
        return "No tengo hechos, así que no puedo deducir nada. Agrega hechos primero."
    res = ce.encadenar_adelante(base, meta)
    if res.conflicto:
        return limpiar_para_voz(f"Encontré una contradicción con {res.pasos[-1]['regla'].etiqueta}. "
                                "La base es inconsistente.")
    nuevos = [l for l in res.valores if res.origen[l] != "dato"]
    n = len(res.pasos)
    if not n:
        texto = "Ninguna regla se pudo disparar con los hechos que tengo."
    else:
        texto = f"Disparé {n} regla{'s' if n > 1 else ''}. "
        texto += ("Deduje que " + "; ".join(_lit_hablado(l, res.valores[l], sig) for l in nuevos) + "."
                  if nuevos else "No hubo hechos nuevos.")
    if meta is not None:
        texto += " La meta " + ("se alcanzó." if res.alcanzado else "no se pudo deducir.")
    return limpiar_para_voz(texto)
