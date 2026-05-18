"""
Контроллер партии и адаптеры игроков.

Этот слой намеренно тонкий: правила остаются в ``chess_engine.engine``,
поиск - в ``chess_engine.search``, а UI только вызывает публичные методы
контроллера.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from ..engine import Board, Color, Move, MoveGenerator, START_FEN
from ..search.iterative_deepening import IterativeDeepeningSearcher
from ..search.move_ordering import MoveOrdering
from ..search.transposition_table import TranspositionTable


class GameStatus(Enum):
    """Состояние партии."""

    ACTIVE = "active"
    CHECKMATE = "checkmate"
    DRAW = "draw"


@dataclass(frozen=True)
class GameResult:
    """Снимок результата партии."""

    status: GameStatus
    winner: Color | None = None
    reason: str = ""


@dataclass(frozen=True)
class SearchSettings:
    """Настройки ИИ-игрока."""

    depth: int = 3
    time_limit_ms: float | None = None
    transposition_table_mb: int = 64


class Player(Protocol):
    """Минимальный контракт игрока."""

    color: Color

    def choose_move(self, game: GameController) -> Move | None:
        """Вернуть следующий ход или ``None``, если игрок ход не выбирает."""


@dataclass(frozen=True)
class HumanPlayer:
    """Маркер живого игрока: ход приходит из UI/CLI через ``play_uci``."""

    color: Color

    def choose_move(self, game: GameController) -> Move | None:
        return None


class EnginePlayer:
    """ИИ-игрок поверх существующего alpha-beta поиска."""

    def __init__(self, color: Color, settings: SearchSettings | None = None):
        self.color = color
        self.settings = settings or SearchSettings()
        self.tt = TranspositionTable(size_mb=self.settings.transposition_table_mb)

    def choose_move(self, game: GameController) -> Move | None:
        if game.board.side_to_move != self.color:
            return None

        ordering = MoveOrdering(game.board)
        searcher = IterativeDeepeningSearcher(game.board, self.tt, ordering)

        if self.settings.time_limit_ms is not None:
            move = searcher.search(
                time_limit_ms=self.settings.time_limit_ms,
                max_depth=self.settings.depth,
                verbose=False,
            )
        else:
            move, _ = searcher.search_fixed_depth(self.settings.depth, verbose=False)

        if move is not None:
            return game.resolve_uci(move.to_uci())

        legal_moves = game.legal_moves()
        return legal_moves[0] if legal_moves else None

    def reset(self) -> None:
        self.tt.clear()


class GameController:
    """Use-case слой шахматной партии."""

    def __init__(
        self,
        fen: str = START_FEN,
        white: Player | None = None,
        black: Player | None = None,
    ):
        self.board = Board(fen)
        self.players: dict[Color, Player] = {
            Color.WHITE: white or HumanPlayer(Color.WHITE),
            Color.BLACK: black or EnginePlayer(Color.BLACK),
        }
        self.moves: list[Move] = []

    @property
    def side_to_move(self) -> Color:
        return self.board.side_to_move

    def legal_moves(self) -> list[Move]:
        return list(MoveGenerator(self.board).generate_legal())

    def legal_uci_moves(self) -> list[str]:
        return [move.to_uci() for move in self.legal_moves()]

    def resolve_uci(self, uci: str) -> Move | None:
        normalized = uci.strip().lower()
        for move in self.legal_moves():
            if move.to_uci() == normalized:
                return move
        return None

    def play_uci(self, uci: str) -> Move:
        move = self.resolve_uci(uci)
        if move is None:
            raise ValueError(f"Illegal move: {uci}")
        self.play_move(move)
        return move

    def play_move(self, move: Move) -> None:
        if not self.board.make_move(move):
            raise ValueError(f"Illegal move: {move.to_uci()}")
        self.moves.append(move)

    def play_engine_turn(self) -> Move | None:
        player = self.players[self.side_to_move]
        move = player.choose_move(self)
        if move is None:
            return None
        self.play_move(move)
        return move

    def result(self) -> GameResult:
        is_over, reason = self.board.is_game_over()
        if not is_over:
            return GameResult(GameStatus.ACTIVE)
        if reason == "checkmate":
            winner = Color.BLACK if self.side_to_move == Color.WHITE else Color.WHITE
            return GameResult(GameStatus.CHECKMATE, winner=winner, reason=reason)
        return GameResult(GameStatus.DRAW, reason=reason)

    def reset(self, fen: str = START_FEN) -> None:
        self.board = Board(fen)
        self.moves.clear()
        for player in self.players.values():
            reset = getattr(player, "reset", None)
            if callable(reset):
                reset()
