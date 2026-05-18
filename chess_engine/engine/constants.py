"""
Константы и типы данных для шахматного движка.
Определяет фигуры, цвета, направления и другие базовые константы.
"""

from enum import IntEnum
from typing import Final


class Color(IntEnum):
    """Цвета фигур."""
    WHITE = 0
    BLACK = 1


class PieceType(IntEnum):
    """Типы шахматных фигур."""
    PAWN = 0
    KNIGHT = 1
    BISHOP = 2
    ROOK = 3
    QUEEN = 4
    KING = 5
    NONE = 6


class Piece(IntEnum):
    """Фигуры с учётом цвета."""
    WHITE_PAWN = 1
    WHITE_KNIGHT = 2
    WHITE_BISHOP = 3
    WHITE_ROOK = 4
    WHITE_QUEEN = 5
    WHITE_KING = 6
    BLACK_PAWN = 7
    BLACK_KNIGHT = 8
    BLACK_BISHOP = 9
    BLACK_ROOK = 10
    BLACK_QUEEN = 11
    BLACK_KING = 12
    NONE = 0


class MoveFlag(IntEnum):
    """Типы ходов."""
    NORMAL = 0
    PROMOTION = 1
    EN_PASSANT = 2
    CASTLING_KING = 3
    CASTLING_QUEEN = 4
    CAPTURE = 5  # Для пометки взятий


# Направления для фигур
DIRECTIONS_KNIGHT: Final[tuple[int, ...]] = (-17, -15, -10, -6, 6, 10, 15, 17)
DIRECTIONS_BISHOP: Final[tuple[int, ...]] = (-9, -7, 7, 9)
DIRECTIONS_ROOK: Final[tuple[int, ...]] = (-8, -1, 1, 8)
DIRECTIONS_QUEEN: Final[tuple[int, ...]] = (-9, -8, -7, -1, 1, 7, 8, 9)
DIRECTIONS_KING: Final[tuple[int, ...]] = (-9, -8, -7, -1, 1, 7, 8, 9)

# Веса фигур для оценки
PIECE_VALUES: Final[dict[Piece, int]] = {
    Piece.WHITE_PAWN: 100,
    Piece.WHITE_KNIGHT: 320,
    Piece.WHITE_BISHOP: 330,
    Piece.WHITE_ROOK: 500,
    Piece.WHITE_QUEEN: 900,
    Piece.WHITE_KING: 20000,
    Piece.BLACK_PAWN: 100,
    Piece.BLACK_KNIGHT: 320,
    Piece.BLACK_BISHOP: 330,
    Piece.BLACK_ROOK: 500,
    Piece.BLACK_QUEEN: 900,
    Piece.BLACK_KING: 20000,
    Piece.NONE: 0,
}

# Строковые представления фигур
PIECE_SYMBOLS: Final[dict[Piece, str]] = {
    Piece.WHITE_PAWN: 'P',
    Piece.WHITE_KNIGHT: 'N',
    Piece.WHITE_BISHOP: 'B',
    Piece.WHITE_ROOK: 'R',
    Piece.WHITE_QUEEN: 'Q',
    Piece.WHITE_KING: 'K',
    Piece.BLACK_PAWN: 'p',
    Piece.BLACK_KNIGHT: 'n',
    Piece.BLACK_BISHOP: 'b',
    Piece.BLACK_ROOK: 'r',
    Piece.BLACK_QUEEN: 'q',
    Piece.BLACK_KING: 'k',
    Piece.NONE: '.',
}

# Начальная позиция FEN
START_FEN: Final[str] = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

# Размер доски
BOARD_SIZE: Final[int] = 8
SQUARE_COUNT: Final[int] = 64

# Маски для файлов
FILE_A: Final[int] = 0x0101010101010101
FILE_B: Final[int] = 0x0202020202020202
FILE_C: Final[int] = 0x0404040404040404
FILE_D: Final[int] = 0x0808080808080808
FILE_E: Final[int] = 0x1010101010101010
FILE_F: Final[int] = 0x2020202020202020
FILE_G: Final[int] = 0x4040404040404040
FILE_H: Final[int] = 0x8080808080808080

# Маски для рядов
RANK_1: Final[int] = 0xFF
RANK_2: Final[int] = 0xFF00
RANK_3: Final[int] = 0xFF0000
RANK_4: Final[int] = 0xFF000000
RANK_5: Final[int] = 0xFF00000000
RANK_6: Final[int] = 0xFF0000000000
RANK_7: Final[int] = 0xFF000000000000
RANK_8: Final[int] = 0xFF00000000000000


def get_piece_type(piece: Piece) -> PieceType:
    """Получить тип фигуры из полной фигуры."""
    if piece == Piece.NONE:
        return PieceType.NONE
    value = int(piece)
    if value <= 6:
        return PieceType(value - 1)
    else:
        return PieceType(value - 7)


def get_piece_color(piece: Piece) -> Color:
    """Получить цвет фигуры."""
    if piece == Piece.NONE:
        return Color.WHITE  # По умолчанию
    return Color.BLACK if int(piece) > 6 else Color.WHITE


def piece_to_symbol(piece: Piece) -> str:
    """Получить строковое представление фигуры."""
    return PIECE_SYMBOLS.get(piece, '.')
