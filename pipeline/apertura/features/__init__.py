"""Construcción de variables explicativas disponibles antes de cada corte."""

from .dataset import DatosHistoricos, construir_dataset, verificar_sin_futuro

__all__ = ["DatosHistoricos", "construir_dataset", "verificar_sin_futuro"]
