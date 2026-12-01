"""Revisa tu workflow del Ejercicio 2 antes de hacer push. Correlo desde la
raiz del repositorio:

    python laboratorios/semana-15-sesion-01/comprobar_ci.py .github/workflows/ejercicio2_ci.yml

Lee el archivo como texto: no reemplaza a GitHub Actions, solo te avisa si a
un TODO le falta algo. Imprime OK o revisa por cada TODO. No lo modifiques.
"""

import os
import re
import sys


def comprobar(numero, condicion):
    if condicion:
        print(f"TODO {numero}: OK")
    else:
        print(f"TODO {numero}: revisa")


def bloque(texto, clave, sangria):
    """Las lineas que estan debajo de "clave:" con mas sangria que ella."""
    lineas = texto.splitlines()
    for i, linea in enumerate(lineas):
        if re.match(" " * sangria + re.escape(clave) + r":\s*$", linea):
            cuerpo = []
            for siguiente in lineas[i + 1:]:
                if siguiente.strip() and len(siguiente) - len(siguiente.lstrip()) <= sangria:
                    break
                cuerpo.append(siguiente)
            return "\n".join(cuerpo)
    return None


if __name__ == "__main__":
    if len(sys.argv) != 2 or not os.path.exists(sys.argv[1]):
        sys.exit("Uso: python laboratorios/semana-15-sesion-01/comprobar_ci.py .github/workflows/ejercicio2_ci.yml")
    ruta = sys.argv[1]
    with open(ruta, encoding="utf-8") as archivo:
        texto = re.sub(r"#.*", "", archivo.read())

    disparadores = bloque(texto, "on", 0) or ""
    nombre = os.path.basename(ruta)
    comprobar(1, bloque(disparadores, "push", 2) is not None
              and bloque(disparadores, "pull_request", 2) is not None
              and disparadores.count("laboratorios/semana-15-sesion-01/") >= 2
              and disparadores.count(nombre) >= 2)

    trabajos = bloque(texto, "jobs", 0) or ""
    rapidas = bloque(trabajos, "rapidas", 2) or ""
    comprobar(2, re.search(r"pytest\s+-m\s+[\"']not e2e[\"']", rapidas) is not None)

    punta = bloque(trabajos, "punta_a_punta", 2) or ""
    comprobar(3, re.search(r"needs:\s*\[?\s*rapidas", punta) is not None
              and re.search(r"pytest\s+-m\s+[\"']?e2e", punta) is not None
              and "actions/checkout" in punta
              and "setup-python" in punta)
