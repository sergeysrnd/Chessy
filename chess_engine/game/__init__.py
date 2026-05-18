"""
Слой управления шахматной партией.

Модуль не содержит UI-кода: он связывает правила, ввод ходов и игроков
так, чтобы одну и ту же партию можно было запускать из CLI или GUI.
"""

from .controller import (
    EnginePlayer,
    GameController,
    GameResult,
    GameStatus,
    HumanPlayer,
    Player,
    SearchSettings,
)

__all__ = [
    "EnginePlayer",
    "GameController",
    "GameResult",
    "GameStatus",
    "HumanPlayer",
    "Player",
    "SearchSettings",
]
