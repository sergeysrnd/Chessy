"""
Bitboard - представление шахматной доски с помощью 64-битных чисел.
Каждый бит соответствует клетке доски.
"""

from typing import Final

from .constants import FILE_A, FILE_H, RANK_1, RANK_8


class BitBoard:
    """
    Класс для работы с битовыми досками.
    Предоставляет статические методы для битовых операций.
    """

    # Преобразование координат в индекс бита (0-63)
    # a1 = 0, b1 = 1, ..., h8 = 63
    @staticmethod
    def square_to_bit(file: int, rank: int) -> int:
        """Преобразовать координаты клетки в битовую маску."""
        return 1 << (rank * 8 + file)

    @staticmethod
    def bit_to_square(bit: int) -> tuple[int, int]:
        """Преобразовать бит в координаты (file, rank)."""
        idx = bit.bit_length() - 1
        return idx % 8, idx // 8

    @staticmethod
    def pop_count(board: int) -> int:
        """Подсчитать количество установленных битов (population count)."""
        return bin(board).count('1')

    @staticmethod
    def pop_lsb(board: int) -> int:
        """Удалить младший установленный бит и вернуть его индекс."""
        lsb = board & -board
        idx = lsb.bit_length() - 1
        return idx

    @staticmethod
    def get_lsb(board: int) -> int:
        """Получить младший установленный бит."""
        return board & -board

    @staticmethod
    def iterate_bits(board: int) -> list[int]:
        """Итерировать по всем установленным битам, возвращая индексы."""
        indices = []
        b = board
        while b:
            lsb = b & -b
            indices.append(lsb.bit_length() - 1)
            b ^= lsb
        return indices

    @staticmethod
    def shift_north(board: int) -> int:
        """Сдвинуть биты на 1 клетку вверх (на север)."""
        return (board << 8) & 0xFFFFFFFFFFFFFFFF

    @staticmethod
    def shift_south(board: int) -> int:
        """Сдвинуть биты на 1 клетку вниз (на юг)."""
        return board >> 8

    @staticmethod
    def shift_east(board: int) -> int:
        """Сдвинуть биты на 1 клетку вправо (на восток)."""
        return (board << 1) & 0xFFFFFFFFFFFFFFFF

    @staticmethod
    def shift_west(board: int) -> int:
        """Сдвинуть биты на 1 клетку влево (на запад)."""
        return board >> 1

    @staticmethod
    def shift_ne(board: int) -> int:
        """Сдвинуть биты на 1 клетку на северо-восток."""
        return (board << 9) & 0xFFFFFFFFFFFFFFFF

    @staticmethod
    def shift_nw(board: int) -> int:
        """Сдвинуть биты на 1 клетку на северо-запад."""
        return (board << 7) & 0xFFFFFFFFFFFFFFFF

    @staticmethod
    def shift_se(board: int) -> int:
        """Сдвинуть биты на 1 клетку на юго-восток."""
        return board >> 7

    @staticmethod
    def shift_sw(board: int) -> int:
        """Сдвинуть биты на 1 клетку на юго-запад."""
        return board >> 9

    @staticmethod
    def fill_north(board: int) -> int:
        """Заполнить биты на север от установленных."""
        b = board
        b |= b << 8
        b |= b << 16
        b |= b << 32
        return b & 0xFFFFFFFFFFFFFFFF

    @staticmethod
    def fill_south(board: int) -> int:
        """Заполнить биты на юг от установленных."""
        b = board
        b |= b >> 8
        b |= b >> 16
        b |= b >> 32
        return b

    @staticmethod
    def get_file(file_idx: int) -> int:
        """Получить маску файла (вертикали)."""
        return FILE_A << file_idx

    @staticmethod
    def get_rank(rank_idx: int) -> int:
        """Получить маску ранга (горизонтали)."""
        return RANK_1 << (rank_idx * 8)

    @staticmethod
    def is_attacked_by_pawn(board: int, square: int, is_white: bool) -> bool:
        """Проверить, атакована ли клетка пешками."""
        if is_white:
            # Белые пешки атакуют на север-восток и север-запад
            attacks = (board << 7) | (board << 9)
        else:
            # Чёрные пешки атакуют на юг-восток и юг-запад
            attacks = (board >> 7) | (board >> 9)
        return bool(attacks & (1 << square))

    @staticmethod
    def mask_square(square: int) -> int:
        """Получить маску для одной клетки."""
        return 1 << square

    @staticmethod
    def between_squares(sq1: int, sq2: int) -> int:
        """Получить маску клеток между двумя клетками (для дальнобойных фигур)."""
        file1, rank1 = sq1 % 8, sq1 // 8
        file2, rank2 = sq2 % 8, sq2 // 8

        df = file2 - file1
        dr = rank2 - rank1

        if df == 0:  # Вертикаль
            step = 8 if dr > 0 else -8
            start = min(sq1, sq2) + step
            end = max(sq1, sq2)
        elif dr == 0:  # Горизонталь
            step = 1 if df > 0 else -1
            start = min(sq1, sq2) + step
            end = max(sq1, sq2)
        elif abs(df) == abs(dr):  # Диагональ
            step = 9 if df > 0 and dr > 0 else (7 if df < 0 and dr > 0 else (-7 if df > 0 and dr < 0 else -9))
            start = min(sq1, sq2) + abs(step)
            end = max(sq1, sq2)
        else:
            return 0  # Клетки не на одной линии

        mask = 0
        pos = start
        while pos < end:
            mask |= 1 << pos
            pos += abs(step) if step != 0 else 1

        return mask


# Предрасчитанные таблицы атак для коней
KNIGHT_ATTACKS: Final[list[int]] = [0] * 64

# Предрасчитанные таблицы атак для королей
KING_ATTACKS: Final[list[int]] = [0] * 64

# Предрасчитанные таблицы атак для пешек
PAWN_ATTACKS_WHITE: Final[list[int]] = [0] * 64
PAWN_ATTACKS_BLACK: Final[list[int]] = [0] * 64


def init_attack_tables() -> None:
    """Инициализировать предрасчитанные таблицы атак."""
    for square in range(64):
        file, rank = square % 8, square // 8

        # Конь
        knight_moves = [
            (file - 2, rank - 1), (file - 2, rank + 1),
            (file - 1, rank - 2), (file - 1, rank + 2),
            (file + 1, rank - 2), (file + 1, rank + 2),
            (file + 2, rank - 1), (file + 2, rank + 1),
        ]
        for f, r in knight_moves:
            if 0 <= f < 8 and 0 <= r < 8:
                KNIGHT_ATTACKS[square] |= 1 << (r * 8 + f)

        # Король
        king_moves = [
            (file - 1, rank - 1), (file, rank - 1), (file + 1, rank - 1),
            (file - 1, rank), (file + 1, rank),
            (file - 1, rank + 1), (file, rank + 1), (file + 1, rank + 1),
        ]
        for f, r in king_moves:
            if 0 <= f < 8 and 0 <= r < 8:
                KING_ATTACKS[square] |= 1 << (r * 8 + f)

        # Пешки
        for f, r in [(file - 1, rank + 1), (file + 1, rank + 1)]:
            if 0 <= f < 8 and 0 <= r < 8:
                PAWN_ATTACKS_WHITE[square] |= 1 << (r * 8 + f)

        for f, r in [(file - 1, rank - 1), (file + 1, rank - 1)]:
            if 0 <= f < 8 and 0 <= r < 8:
                PAWN_ATTACKS_BLACK[square] |= 1 << (r * 8 + f)


# Инициализация таблиц при импорте
init_attack_tables()
