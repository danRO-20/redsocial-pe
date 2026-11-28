import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from redsocial import datos  # noqa: E402


@pytest.fixture(scope="session")
def red_original():
    return datos.cargar()


@pytest.fixture
def red(red_original):
    """Copia independiente para cada prueba (las ediciones no se filtran entre pruebas)."""
    return red_original.copiar()
