"""
Шахматный движок - основной пакет.
"""

from .constants import (
    Color,
    Piece,
    PieceType,
    MoveFlag,
    PIECE_VALUES,
    START_FEN,
    get_piece_color,
    get_piece_type,
    piece_to_symbol,
)
from .bitboard import BitBoard
from .move import Move
from .board import Board
from .zobrist import Zobrist
from .move_generator import MoveGenerator
from .perft import perft, perft_divide

__all__ = [
    'Color',
    'Piece',
    'PieceType',
    'MoveFlag',
    'PIECE_VALUES',
    'START_FEN',
    'get_piece_color',
    'get_piece_type',
    'piece_to_symbol',
    'BitBoard',
    'Move',
    'Board',
    'Zobrist',
    'MoveGenerator',
    'perft',
    'perft_divide',
]
