"""
Zobrist hashing для быстрого хеширования шахматных позиций.
Используется в transposition table и для определения повторений.
"""

import random
from typing import Final

from .constants import Color, Piece, PieceType, get_piece_color, get_piece_type
from .move import MoveFlag


class Zobrist:
    """
    Класс для Zobrist hashing.
    
    Генерирует случайные числа для каждой комбинации:
    - Фигура на клетке (12 фигур * 64 клетки)
    - Сторона хода (1 бит)
    - Права на рокировку (4 бита)
    - En passant файл (8 файлов)
    """

    # Таблицы случайных чисел
    PIECE_TABLE: Final[list[list[int]]] = [[0] * 64 for _ in range(12)]  # [piece][square]
    SIDE_TO_MOVE: int = 0
    CASTLING_TABLE: list[int] = [0] * 16  # 4 бита для castling rights
    EN_PASSANT_TABLE: list[int] = [0] * 8  # 8 файлов

    @classmethod
    def init_tables(cls) -> None:
        """Инициализировать таблицы случайных чисел."""
        random.seed(0x12345678)  # Фиксированный seed для воспроизводимости

        # Фигуры на клетках
        for piece in range(12):
            for square in range(64):
                cls.PIECE_TABLE[piece][square] = random.getrandbits(64)

        # Сторона хода
        cls.SIDE_TO_MOVE = random.getrandbits(64)

        # Права на рокировку
        for i in range(16):
            cls.CASTLING_TABLE[i] = random.getrandbits(64)

        # En passant файлы
        for i in range(8):
            cls.EN_PASSANT_TABLE[i] = random.getrandbits(64)

    @classmethod
    def compute_hash(cls, board) -> int:
        """
        Вычислить хеш для позиции на доски.
        
        Args:
            board: Объект Board
            
        Returns:
            64-битный хеш позиции
        """
        hash_value = 0

        # Добавляем все фигуры
        for square in range(64):
            piece = board.pieces[square]
            if piece != Piece.NONE:
                piece_idx = int(piece) - 1  # Piece начинается с 1
                hash_value ^= cls.PIECE_TABLE[piece_idx][square]

        # Сторона хода
        if board.side_to_move == Color.BLACK:
            hash_value ^= cls.SIDE_TO_MOVE

        # Права на рокировку
        hash_value ^= cls.CASTLING_TABLE[board.castling_rights]

        # En passant
        if board.en_passant_square >= 0:
            ep_file = board.en_passant_square % 8
            hash_value ^= cls.EN_PASSANT_TABLE[ep_file]

        return hash_value

    @classmethod
    def update_move(
        cls,
        old_hash: int,
        piece: Piece,
        from_sq: int,
        to_sq: int,
        captured: Piece,
        old_ep: int,
        new_ep: int,
        castling_rights: int,
        piece_color: Color
    ) -> int:
        """
        Обновить хеш после хода.
        
        Args:
            old_hash: Старый хеш
            piece: Двигаемая фигура
            from_sq: Исходная клетка
            to_sq: Целевая клетка
            captured: Взятая фигура (или NONE)
            old_ep: Старая en passant клетка
            new_ep: Новая en passant клетка
            castling_rights: Текущие права на рокировку
            piece_color: Цвет двигающей стороны
            
        Returns:
            Новый хеш
        """
        hash_value = old_hash
        piece_idx = int(piece) - 1

        # Убираем фигуру со старой клетки
        hash_value ^= cls.PIECE_TABLE[piece_idx][from_sq]

        # Добавляем фигуру на новую клетку
        # (будет обновлено после превращения пешки, если есть)
        hash_value ^= cls.PIECE_TABLE[piece_idx][to_sq]

        # Убираем взятую фигуру
        if captured != Piece.NONE:
            captured_idx = int(captured) - 1
            hash_value ^= cls.PIECE_TABLE[captured_idx][to_sq]

        # En passant взятие - убираем пешку
        # (обрабатывается отдельно в board.py)

        # Обновление en passant
        if old_ep >= 0:
            old_ep_file = old_ep % 8
            hash_value ^= cls.EN_PASSANT_TABLE[old_ep_file]
        if new_ep >= 0:
            new_ep_file = new_ep % 8
            hash_value ^= cls.EN_PASSANT_TABLE[new_ep_file]

        # Смена стороны хода
        hash_value ^= cls.SIDE_TO_MOVE

        # Обновление castling rights обрабатывается отдельно

        return hash_value

    @classmethod
    def update_castle(cls, old_hash: int, piece_color: Color, flag: MoveFlag) -> int:
        """
        Обновить хеш после рокировки.
        
        Args:
            old_hash: Старый хеш
            piece_color: Цвет рокирующейся стороны
            flag: Тип рокировки
            
        Returns:
            Новый хеш
        """
        hash_value = old_hash

        # Смена стороны хода
        hash_value ^= cls.SIDE_TO_MOVE

        return hash_value

    @classmethod
    def update_piece(cls, hash_value: int, piece: Piece, square: int, add: bool) -> int:
        """
        Обновить хеш при добавлении/удалении фигуры.
        
        Args:
            hash_value: Текущий хеш
            piece: Фигура
            square: Клетка
            add: True для добавления, False для удаления
            
        Returns:
            Обновлённый хеш
        """
        piece_idx = int(piece) - 1
        if add:
            return hash_value ^ cls.PIECE_TABLE[piece_idx][square]
        else:
            return hash_value ^ cls.PIECE_TABLE[piece_idx][square]


# Инициализация таблиц при импорте
Zobrist.init_tables()
