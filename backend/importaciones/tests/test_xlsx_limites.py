"""Ejercicio 2 (Excel): un .xlsx subido por cualquiera es un ZIP de XML, y se lee con límites."""

import io
import zipfile

import openpyxl
import pytest
from openpyxl import Workbook

from importaciones import lectores


def test_el_xml_lo_lee_defusedxml():
    """openpyxl usa defusedxml si está instalado: entidades externas y "billion laughs", rechazadas."""
    assert openpyxl.DEFUSEDXML is True


def test_una_bomba_zip_se_rechaza_antes_de_abrirla():
    contenido = io.BytesIO()
    with zipfile.ZipFile(contenido, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", b"0" * (lectores.MAX_DESCOMPRIMIDO + 1))  # se comprime a unos KB
    assert len(contenido.getvalue()) < 1024 * 1024
    with pytest.raises(lectores.ExtractoNoValido, match="demasiado grande"):
        lectores.leer_xlsx(contenido.getvalue())


def test_demasiadas_filas_se_rechazan(monkeypatch):
    monkeypatch.setattr(lectores, "MAX_FILAS", 50)
    libro = Workbook(write_only=True)
    hoja = libro.create_sheet()
    hoja.append(["Fecha", "Concepto", "Importe"])
    for d in range(60):
        hoja.append([f"{d % 28 + 1:02d}/10/2026", "CAFE", "-1,50"])
    salida = io.BytesIO()
    libro.save(salida)
    with pytest.raises(lectores.ExtractoNoValido, match="más de 50 filas"):
        lectores.leer_xlsx(salida.getvalue())
