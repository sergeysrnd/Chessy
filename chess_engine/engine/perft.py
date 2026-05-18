"""Perft helpers for validating legal move generation."""

from __future__ import annotations

from .board import Board
from .move_generator import MoveGenerator


def perft(board: Board, depth: int) -> int:
    """Return the number of legal leaf nodes reachable at ``depth`` plies."""
    if depth < 0:
        raise ValueError("depth must be non-negative")
    if depth == 0:
        return 1

    nodes = 0
    for move in MoveGenerator(board).generate_legal():
        if board.make_move(move):
            nodes += perft(board, depth - 1)
            board.unmake_move(move)
    return nodes


def perft_divide(board: Board, depth: int) -> dict[str, int]:
    """Return per-root-move perft counts, keyed by UCI move."""
    if depth <= 0:
        raise ValueError("depth must be positive")

    result: dict[str, int] = {}
    for move in MoveGenerator(board).generate_legal():
        if board.make_move(move):
            result[move.to_uci()] = perft(board, depth - 1)
            board.unmake_move(move)
    return result
