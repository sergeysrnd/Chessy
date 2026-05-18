"""
Представление хода в шахматном движке.
Кодирует ход в компактном 16-битном формате.
"""

from dataclasses import dataclass
from typing import Final, Optional

from .constants import MoveFlag, Piece, PieceType, get_piece_type


@dataclass
class Move:
    """
    Представление шахматного хода.
    
    Формат хранения:
    - Биты 0-5: исходная клетка (0-63)
    - Биты 6-11: целевая клетка (0-63)
    - Биты 12-14: флаг хода (тип)
    - Биты 15-17: тип фигуры превращения
    """

    from_sq: int  # Исходная клетка (0-63)
    to_sq: int    # Целевая клетка (0-63)
    flag: MoveFlag = MoveFlag.NORMAL
    promotion_piece: Optional[PieceType] = None

    def encode(self) -> int:
        """Закодировать ход в 16-битное целое число."""
        encoded = self.from_sq | (self.to_sq << 6) | (int(self.flag) << 12)
        if self.promotion_piece is not None:
            encoded |= int(self.promotion_piece) << 15
        return encoded

    @classmethod
    def decode(cls, encoded: int) -> 'Move':
        """Декодировать ход из 16-битного целого числа."""
        from_sq = encoded & 0x3F
        to_sq = (encoded >> 6) & 0x3F
        flag = MoveFlag((encoded >> 12) & 0x7)
        promotion_piece = None
        if flag == MoveFlag.PROMOTION:
            piece_type = (encoded >> 15) & 0x7
            promotion_piece = PieceType(piece_type)
        return cls(from_sq, to_sq, flag, promotion_piece)

    def __eq__(self, other: object) -> bool:
        """Проверка равенства ходов."""
        if not isinstance(other, Move):
            return False
        return (self.from_sq == other.from_sq and
                self.to_sq == other.to_sq and
                self.flag == other.flag and
                self.promotion_piece == other.promotion_piece)

    def __hash__(self) -> int:
        """Хеш хода для использования в множествах и словарях."""
        return hash((self.from_sq, self.to_sq, self.flag, self.promotion_piece))

    def __repr__(self) -> str:
        """Строковое представление хода."""
        from_file = chr(ord('a') + self.from_sq % 8)
        from_rank = str(self.from_sq // 8 + 1)
        to_file = chr(ord('a') + self.to_sq % 8)
        to_rank = str(self.to_sq // 8 + 1)

        suffix = ''
        if self.flag == MoveFlag.PROMOTION and self.promotion_piece:
            suffix = self.promotion_piece.name[0].lower()
        elif self.flag == MoveFlag.CASTLING_KING:
            suffix = ' (O-O)'
        elif self.flag == MoveFlag.CASTLING_QUEEN:
            suffix = ' (O-O-O)'
        elif self.flag == MoveFlag.EN_PASSANT:
            suffix = ' (e.p.)'

        return f"{from_file}{from_rank}{to_file}{to_rank}{suffix}"

    def to_uci(self) -> str:
        """Преобразовать ход в формат UCI."""
        from_file = chr(ord('a') + self.from_sq % 8)
        from_rank = str(self.from_sq // 8 + 1)
        to_file = chr(ord('a') + self.to_sq % 8)
        to_rank = str(self.to_sq // 8 + 1)
        promotion = ''
        if self.flag == MoveFlag.PROMOTION and self.promotion_piece:
            promotion = {
                PieceType.QUEEN: 'q',
                PieceType.ROOK: 'r',
                PieceType.BISHOP: 'b',
                PieceType.KNIGHT: 'n',
            }.get(self.promotion_piece, '')
        return f"{from_file}{from_rank}{to_file}{to_rank}{promotion}"

    @classmethod
    def from_uci(cls, uci: str) -> Optional['Move']:
        """Создать ход из UCI строки."""
        if len(uci) < 4:
            return None

        from_file = ord(uci[0]) - ord('a')
        from_rank = int(uci[1]) - 1
        to_file = ord(uci[2]) - ord('a')
        to_rank = int(uci[3]) - 1

        from_sq = from_rank * 8 + from_file
        to_sq = to_rank * 8 + to_file

        flag = MoveFlag.NORMAL
        promotion_piece = None

        if len(uci) >= 5:
            promo_char = uci[4].lower()
            flag = MoveFlag.PROMOTION
            if promo_char == 'q':
                promotion_piece = PieceType.QUEEN
            elif promo_char == 'r':
                promotion_piece = PieceType.ROOK
            elif promo_char == 'b':
                promotion_piece = PieceType.BISHOP
            elif promo_char == 'n':
                promotion_piece = PieceType.KNIGHT

        return cls(from_sq, to_sq, flag, promotion_piece)


# Специальные ходы для рокировок
KING_CASTLE_MOVE: Final[Move] = Move(4, 6, MoveFlag.CASTLING_KING)  # e1-g1
QUEEN_CASTLE_MOVE: Final[Move] = Move(4, 2, MoveFlag.CASTLING_QUEEN)  # e1-c1

# Для чёрных
BLACK_KING_CASTLE_MOVE: Final[Move] = Move(60, 62, MoveFlag.CASTLING_KING)  # e8-g8
BLACK_QUEEN_CASTLE_MOVE: Final[Move] = Move(60, 58, MoveFlag.CASTLING_QUEEN)  # e8-c8
