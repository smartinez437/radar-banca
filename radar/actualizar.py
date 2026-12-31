"""Un solo comando para la tarea programada: si hay un mes nuevo, lo descarga, lo extrae y lo sube a GitHub.

GitHub hace el resto (.github/workflows/actualizar.yml): valida, prueba y regenera el tablero.
Con --revisar solo dice si hay un mes nuevo, sin descargar ni subir nada.
"""
import subprocess
import sys

import pandas as pd

from radar import descargar, extraer

ARCHIVOS = [f"datos/{n}.parquet" for n in ("saldos", "oficiales", "boletin")]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=descargar.RAIZ, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def ultimo_mes():
    return pd.to_datetime(pd.read_parquet(descargar.RAIZ / ARCHIVOS[0], columns=["fecha"])["fecha"].max()).date()


def main() -> None:
    revisar = "--revisar" in sys.argv
    if not revisar:
        if git("status", "--porcelain", "--untracked-files=no"):
            sys.exit("Esta copia tiene cambios sin guardar: no se actualiza.")
        git("pull", "--ff-only")
    tengo = ultimo_mes()
    nuevo = descargar.buscar(tengo)
    if not nuevo:
        print(f"Sin novedades: el último mes completo es {tengo:%m/%Y}.")
        return
    (anio, mes), archivos = nuevo
    print(f"Hay un mes nuevo: {mes:02}/{anio}, {len(archivos)} archivos.")
    if revisar:
        return
    descargar.bajar(archivos)
    try:
        extraer.main()
        if (ultimo_mes().year, ultimo_mes().month) != (anio, mes):
            sys.exit(f"Los archivos dicen {mes:02}/{anio}, pero traen datos hasta {ultimo_mes():%m/%Y}.")
        git("add", *ARCHIVOS)
        git("commit", "-m", f"Datos a {mes:02}/{anio}")
        git("push")
    except BaseException:
        # Se deja la copia como estaba para que el próximo intento empiece de cero.
        git("reset", "--hard", "@{upstream}")
        raise
    print("Datos en GitHub. El tablero se regenera allí.")


if __name__ == "__main__":
    main()
