"""Verifica las reglas de consistencia entre las capas del dataset (amistad, flujo y cascadas).
Ejecucion (desde la raiz del proyecto):   python scripts/validar_consistencia.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from redsocial import datos  # noqa: E402


def main():
    red = datos.cargar()
    total = 0
    for regla, revisados, violaciones in red.verificar():
        total += violaciones
        print(f"{'OK ' if violaciones == 0 else 'ERR'} | {regla}: {revisados} revisados, {violaciones} violaciones")
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
