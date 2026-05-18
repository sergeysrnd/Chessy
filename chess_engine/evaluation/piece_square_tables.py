"""
Piece-Square Tables для позиционной оценки.
Таблицы содержат бонусы/штрафы для фигур на разных клетках доски.
"""

from typing import Final


# Piece-Square таблицы для белых (для чёрных зеркально отражаются)
# Формат: 8x8 таблица, индекс = rank * 8 + file

# Пешки - предпочитают центр и продвижение вперёд
PAWN_PST: Final[list[int]] = [
    0,   0,   0,   0,   0,   0,   0,   0,
    50,  50,  50,  50,  50,  50,  50,  50,
    10,  10,  20,  30,  30,  20,  10,  10,
    5,   5,  10,  25,  25,  10,   5,   5,
    0,   0,   0,  20,  20,   0,   0,   0,
    5,  -5, -10,   0,   0, -10,  -5,   5,
    5,  10,  10, -20, -20,  10,  10,   5,
    0,   0,   0,   0,   0,   0,   0,   0,
]

# Кони - предпочитают центр и форпосты
KNIGHT_PST: Final[list[int]] = [
    -50, -40, -30, -30, -30, -30, -40, -50,
    -40, -20,   0,   0,   0,   0, -20, -40,
    -30,   0,  10,  15,  15,  10,   0, -30,
    -30,   5,  15,  20,  20,  15,   5, -30,
    -30,   0,  15,  20,  20,  15,   0, -30,
    -30,   5,  10,  15,  15,  10,   5, -30,
    -40, -20,   0,   5,   5,   0, -20, -40,
    -50, -40, -30, -30, -30, -30, -40, -50,
]

# Слоны - предпочитают центр и длинные диагонали
BISHOP_PST: Final[list[int]] = [
    -20, -10, -10, -10, -10, -10, -10, -20,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -10,   0,   5,  10,  10,   5,   0, -10,
    -10,   5,   5,  10,  10,   5,   5, -10,
    -10,   0,  10,  10,  10,  10,   0, -10,
    -10,  10,  10,  10,  10,  10,  10, -10,
    -10,   5,   0,   0,   0,   0,   5, -10,
    -20, -10, -10, -10, -10, -10, -10, -20,
]

# Ладьи - предпочитают открытые линии и 7-ю горизонталь
ROOK_PST: Final[list[int]] = [
    0,   0,   0,   0,   0,   0,   0,   0,
    5,  10,  10,  10,  10,  10,  10,   5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    -5,   0,   0,   0,   0,   0,   0,  -5,
    0,   0,   0,   5,   5,   0,   0,   0,
]

# Ферзи - предпочитают центр и активность
QUEEN_PST: Final[list[int]] = [
    -20, -10, -10,  -5,  -5, -10, -10, -20,
    -10,   0,   0,   0,   0,   0,   0, -10,
    -10,   0,   5,   5,   5,   5,   0, -10,
    -5,   0,   5,   5,   5,   5,   0,  -5,
    0,   0,   5,   5,   5,   5,   0,  -5,
    -10,   5,   5,   5,   5,   5,   0, -10,
    -10,   0,   5,   0,   0,   0,   0, -10,
    -20, -10, -10,  -5,  -5, -10, -10, -20,
]

# Король - мидшпиль (предпочитает безопасность)
KING_MID_PST: Final[list[int]] = [
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -20, -30, -30, -40, -40, -30, -30, -20,
    -10, -20, -20, -20, -20, -20, -20, -10,
    20,  20,   0,   0,   0,   0,  20,  20,
    20,  30,  10,   0,   0,  10,  30,  20,
]

# Король - эндшпиль (предпочитает центр и активность)
KING_END_PST: Final[list[int]] = [
    -50, -40, -30, -20, -20, -30, -40, -50,
    -30, -20, -10,   0,   0, -10, -20, -30,
    -30, -10,  20,  30,  30,  20, -10, -30,
    -30, -10,  30,  40,  40,  30, -10, -30,
    -30, -10,  30,  40,  40,  30, -10, -30,
    -30, -10,  20,  30,  30,  20, -10, -30,
    -30, -30,   0,   0,   0,   0, -30, -30,
    -50, -30, -30, -30, -30, -30, -30, -50,
]


def mirror_square(square: int) -> int:
    """
    Отразить клетку по вертикали (для чёрных фигур).
    a1 -> a8, b2 -> b7, и т.д.
    """
    return 56 - (square // 8) * 8 + (square % 8)


def get_pst_value(piece_type_index: int, square: int, is_white: bool, is_endgame: float = 0.0) -> int:
    """
    Получить позиционную оценку для фигуры на клетке.
    
    Args:
        piece_type_index: Индекс типа фигуры (0=PAWN, 1=KNIGHT, ..., 5=KING)
        square: Клетка (0-63)
        is_white: Цвет фигуры
        is_endgame: Коэффициент эндшпиля (0.0 = мидшпиль, 1.0 = эндшпиль)
        
    Returns:
        Позиционная оценка
    """
    # Выбор таблицы
    tables = [
        PAWN_PST,
        KNIGHT_PST,
        BISHOP_PST,
        ROOK_PST,
        QUEEN_PST,
        None,  # Король обрабатывается отдельно
    ]

    if piece_type_index == 5:  # Король
        # Интерполяция между мидшпилем и эндшпилем
        mid_val = KING_MID_PST[square] if is_white else KING_MID_PST[mirror_square(square)]
        end_val = KING_END_PST[square] if is_white else KING_END_PST[mirror_square(square)]
        return int(mid_val * (1 - is_endgame) + end_val * is_endgame)

    table = tables[piece_type_index]
    if table is None:
        return 0

    # Для чёрных отражаем позицию
    if is_white:
        return table[square]
    else:
        return table[mirror_square(square)]


# Таблицы для быстрой оценки (предварительно перевёрнутые для чёрных)
PAWN_PST_BLACK: Final[list[int]] = [PAWN_PST[mirror_square(i)] for i in range(64)]
KNIGHT_PST_BLACK: Final[list[int]] = [KNIGHT_PST[mirror_square(i)] for i in range(64)]
BISHOP_PST_BLACK: Final[list[int]] = [BISHOP_PST[mirror_square(i)] for i in range(64)]
ROOK_PST_BLACK: Final[list[int]] = [ROOK_PST[mirror_square(i)] for i in range(64)]
QUEEN_PST_BLACK: Final[list[int]] = [QUEEN_PST[mirror_square(i)] for i in range(64)]
KING_MID_PST_BLACK: Final[list[int]] = [KING_MID_PST[mirror_square(i)] for i in range(64)]
KING_END_PST_BLACK: Final[list[int]] = [KING_END_PST[mirror_square(i)] for i in range(64)]
