"""
Класс шахматной доски.
Реализует представление позиции, правила и состояние игры.
"""

if __package__ in (None, ""):
    # Позволяет запускать файл напрямую:
    # python3 chess_engine/engine/board.py
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "chess_engine.engine"

from dataclasses import dataclass
from typing import Optional

from .constants import (
    Color,
    Piece,
    PieceType,
    START_FEN,
    get_piece_color,
    get_piece_type,
    piece_to_symbol,
    FILE_A,
    FILE_H,
    RANK_1,
    RANK_8,
)
from .bitboard import BitBoard, KING_ATTACKS, KNIGHT_ATTACKS, PAWN_ATTACKS_WHITE, PAWN_ATTACKS_BLACK
from .move import Move, MoveFlag


@dataclass(frozen=True)
class MoveState:
    """Компактное состояние, достаточное для отмены одного хода."""

    move: Move
    changed_squares: tuple[tuple[int, Piece], ...]
    side_to_move: Color
    castling_rights: int
    en_passant_square: int
    halfmove_clock: int
    fullmove_number: int
    zobrist_key: int
    position_history_len: int
    move_history_len: int


class Board:
    """
    Шахматная доска с использованием bitboards.
    
    Атрибуты:
        pieces: Массив фигур на каждой клетке (64 элемента)
        white_pieces: Bitboards для белых фигур по типам
        black_pieces: Bitboards для чёрных фигур по типам
        side_to_move: Чей сейчас ход
        castling_rights: Права на рокировку (битовая маска)
        en_passant_square: Клетка для взятия на проходе (-1 если нет)
        halfmove_clock: Счётчик ходов для правила 50 ходов
        fullmove_number: Номер полного хода
        zobrist_key: Хеш текущей позиции
    """

    # Маски для castling rights
    CASTLING_WK: int = 1      # Белая короткая рокировка
    CASTLING_WQ: int = 2      # Белая длинная рокировка
    CASTLING_BK: int = 4      # Чёрная короткая рокировка
    CASTLING_BQ: int = 8      # Чёрная длинная рокировка

    def __init__(self, fen: str = START_FEN):
        """Инициализировать доску из FEN строки."""
        # Bitboards для каждой фигуры по цвету
        self.white_pieces: list[int] = [0] * 6  # [PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING]
        self.black_pieces: list[int] = [0] * 6

        # Массив фигур на доске
        self.pieces: list[Piece] = [Piece.NONE] * 64

        # Состояние игры
        self.side_to_move: Color = Color.WHITE
        self.castling_rights: int = 0
        self.en_passant_square: int = -1
        self.halfmove_clock: int = 0
        self.fullmove_number: int = 1

        # Хеш позиции
        self.zobrist_key: int = 0

        # История для повторений
        self.position_history: list[int] = []

        # История ходов
        self.move_history: list[Move] = []

        # Стек компактных состояний для отмены ходов
        self._state_stack: list[MoveState] = []

        # Загрузить позицию
        self.load_fen(fen)

    def load_fen(self, fen: str) -> None:
        """Загрузить позицию из FEN строки."""
        # Сброс
        self.white_pieces = [0] * 6
        self.black_pieces = [0] * 6
        self.pieces = [Piece.NONE] * 64

        parts = fen.split()
        position = parts[0]

        # Парсинг позиции
        rank = 7
        file = 0
        for char in position:
            if char == '/':
                rank -= 1
                file = 0
            elif char.isdigit():
                file += int(char)
            else:
                is_white = char.isupper()
                piece_type = self._char_to_piece_type(char.lower())
                square = rank * 8 + file

                piece = self._piece_type_to_piece(piece_type, is_white)
                self.pieces[square] = piece

                if is_white:
                    self.white_pieces[piece_type] |= (1 << square)
                else:
                    self.black_pieces[piece_type] |= (1 << square)

                file += 1

        # Парсинг стороны хода
        if len(parts) > 1 and parts[1] == 'b':
            self.side_to_move = Color.BLACK
        else:
            self.side_to_move = Color.WHITE

        # Парсинг прав на рокировку
        self.castling_rights = 0
        if len(parts) > 2:
            castling = parts[2]
            if 'K' in castling:
                self.castling_rights |= self.CASTLING_WK
            if 'Q' in castling:
                self.castling_rights |= self.CASTLING_WQ
            if 'k' in castling:
                self.castling_rights |= self.CASTLING_BK
            if 'q' in castling:
                self.castling_rights |= self.CASTLING_BQ

        # Парсинг взятия на проходе
        self.en_passant_square = -1
        if len(parts) > 3 and parts[3] != '-':
            ep_file = ord(parts[3][0]) - ord('a')
            ep_rank = int(parts[3][1]) - 1
            self.en_passant_square = ep_rank * 8 + ep_file

        # Парсинг счётчиков
        self.halfmove_clock = int(parts[4]) if len(parts) > 4 else 0
        self.fullmove_number = int(parts[5]) if len(parts) > 5 else 1

        # Вычисление хеша
        self._update_zobrist()

        # Сохранение в историю
        self.position_history = [self.zobrist_key]
        self.move_history = []
        self._state_stack = []

    def _char_to_piece_type(self, char: str) -> PieceType:
        """Преобразовать символ в тип фигуры."""
        mapping = {
            'p': PieceType.PAWN,
            'n': PieceType.KNIGHT,
            'b': PieceType.BISHOP,
            'r': PieceType.ROOK,
            'q': PieceType.QUEEN,
            'k': PieceType.KING,
        }
        return mapping.get(char, PieceType.NONE)

    def _piece_type_to_piece(self, piece_type: PieceType, is_white: bool) -> Piece:
        """Преобразовать тип фигуры в полную фигуру."""
        if is_white:
            return Piece(piece_type.value + 1)
        else:
            return Piece(piece_type.value + 7)

    def _update_zobrist(self) -> None:
        """Обновить хеш позиции (вызывается из zobrist.py)."""
        # Импортируем здесь для избежания циклического импорта
        from .zobrist import Zobrist
        self.zobrist_key = Zobrist.compute_hash(self)

    def get_piece(self, square: int) -> Piece:
        """Получить фигуру на клетке."""
        return self.pieces[square]

    def get_piece_at(self, file: int, rank: int) -> Piece:
        """Получить фигуру на координатах."""
        return self.pieces[rank * 8 + file]

    def set_piece(self, square: int, piece: Piece) -> None:
        """Установить фигуру на клетку."""
        old_piece = self.pieces[square]

        # Удалить старую фигуру из bitboards
        if old_piece != Piece.NONE:
            old_color = get_piece_color(old_piece)
            old_type = get_piece_type(old_piece)
            if old_color == Color.WHITE:
                self.white_pieces[old_type] &= ~(1 << square)
            else:
                self.black_pieces[old_type] &= ~(1 << square)

        # Установить новую фигуру
        self.pieces[square] = piece

        if piece != Piece.NONE:
            new_color = get_piece_color(piece)
            new_type = get_piece_type(piece)
            if new_color == Color.WHITE:
                self.white_pieces[new_type] |= (1 << square)
            else:
                self.black_pieces[new_type] |= (1 << square)

    def get_bitboard(self, piece_type: PieceType, color: Color) -> int:
        """Получить bitboard для типа фигуры и цвета."""
        if color == Color.WHITE:
            return self.white_pieces[piece_type]
        else:
            return self.black_pieces[piece_type]

    def get_all_pieces(self, color: Color) -> int:
        """Получить bitboard всех фигур цвета."""
        if color == Color.WHITE:
            bb = 0
            for pieces in self.white_pieces:
                bb |= pieces
            return bb
        else:
            bb = 0
            for pieces in self.black_pieces:
                bb |= pieces
            return bb

    def get_empty_squares(self) -> int:
        """Получить bitboard пустых клеток."""
        occupied = self.get_all_pieces(Color.WHITE) | self.get_all_pieces(Color.BLACK)
        return (~occupied) & 0xFFFFFFFFFFFFFFFF

    def get_king_square(self, color: Color) -> int:
        """Получить позицию короля."""
        king_bb = self.get_bitboard(PieceType.KING, color)
        if king_bb:
            return BitBoard.pop_lsb(king_bb)
        return -1

    def is_square_attacked(self, square: int, by_color: Color) -> bool:
        """Проверить, атакована ли клетка фигурами цвета."""
        # Пешки
        pawn_bb = self.get_bitboard(PieceType.PAWN, by_color)
        if by_color == Color.WHITE:
            if pawn_bb & PAWN_ATTACKS_BLACK[square]:
                return True
        else:
            if pawn_bb & PAWN_ATTACKS_WHITE[square]:
                return True

        # Кони
        knight_bb = self.get_bitboard(PieceType.KNIGHT, by_color)
        if knight_bb & KNIGHT_ATTACKS[square]:
            return True

        # Король
        king_bb = self.get_bitboard(PieceType.KING, by_color)
        if king_bb & KING_ATTACKS[square]:
            return True

        # Слоны и ферзи (диагонали)
        bishop_bb = self.get_bitboard(PieceType.BISHOP, by_color)
        queen_bb = self.get_bitboard(PieceType.QUEEN, by_color)
        diag_attacks = self._get_diagonal_attacks(square)
        if (bishop_bb | queen_bb) & diag_attacks:
            return True

        # Ладьи и ферзи (вертикали/горизонтали)
        rook_bb = self.get_bitboard(PieceType.ROOK, by_color)
        straight_attacks = self._get_straight_attacks(square)
        if (rook_bb | queen_bb) & straight_attacks:
            return True

        return False

    def _get_diagonal_attacks(self, square: int) -> int:
        """Получить клетки, атакуемые по диагоналям из клетки."""
        file, rank = square % 8, square // 8
        attacks = 0

        # 4 диагональных направления
        directions = [(-1, -1), (-1, 1), (1, -1), (1, 1)]

        for df, dr in directions:
            f, r = file + df, rank + dr
            while 0 <= f < 8 and 0 <= r < 8:
                attacks |= (1 << (r * 8 + f))
                # Если есть фигура, останавливаемся
                if self.pieces[r * 8 + f] != Piece.NONE:
                    break
                f += df
                r += dr

        return attacks

    def _get_straight_attacks(self, square: int) -> int:
        """Получить клетки, атакуемые по вертикалям/горизонталям."""
        file, rank = square % 8, square // 8
        attacks = 0

        # 4 прямолинейных направления
        directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]

        for df, dr in directions:
            f, r = file + df, rank + dr
            while 0 <= f < 8 and 0 <= r < 8:
                attacks |= (1 << (r * 8 + f))
                if self.pieces[r * 8 + f] != Piece.NONE:
                    break
                f += df
                r += dr

        return attacks

    def is_in_check(self, color: Color) -> bool:
        """Проверить, находится ли король цвета под шахом."""
        king_square = self.get_king_square(color)
        if king_square < 0:
            return False
        enemy_color = Color.BLACK if color == Color.WHITE else Color.WHITE
        return self.is_square_attacked(king_square, enemy_color)

    def make_move(self, move: Move) -> bool:
        """
        Сделать ход на доске.
        Возвращает True если ход легален.
        """
        # Проверяем, есть ли фигура на исходной клетке
        piece = self.pieces[move.from_sq]
        if piece == Piece.NONE:
            return False

        piece_color = get_piece_color(piece)
        if piece_color != self.side_to_move:
            return False

        # Сохраняем компактное состояние для отмены
        move_state = self._create_move_state(move)

        # Проверка на рокировку
        if move.flag == MoveFlag.CASTLING_KING or move.flag == MoveFlag.CASTLING_QUEEN:
            if not self._try_castle(move):
                self._restore_move_state(move_state)
                return False
        else:
            # Обычный ход
            if not self._make_normal_move(move):
                self._restore_move_state(move_state)
                return False

        # Проверяем, не под шахом ли свой король после хода
        if self.is_in_check(piece_color):
            self._restore_move_state(move_state)
            return False

        # Хеш обновляется в _make_normal_move и _try_castle

        # Сохраняем состояние для публичной отмены хода
        self._state_stack.append(move_state)

        # Сохраняем ход в историю
        self.move_history.append(move)

        # Сохраняем позицию в историю повторений
        self.position_history.append(self.zobrist_key)

        return True

    def _create_move_state(self, move: Move) -> MoveState:
        """Создать компактный снимок клеток и полей, которые меняет ход."""
        squares = [move.from_sq, move.to_sq]
        piece = self.pieces[move.from_sq]
        piece_color = get_piece_color(piece)

        if move.flag == MoveFlag.EN_PASSANT:
            squares.append(move.to_sq + (-8 if piece_color == Color.WHITE else 8))
        elif move.flag in (MoveFlag.CASTLING_KING, MoveFlag.CASTLING_QUEEN):
            if piece_color == Color.WHITE:
                squares.extend((4, 7, 6, 5) if move.flag == MoveFlag.CASTLING_KING else (4, 0, 2, 3))
            else:
                squares.extend((60, 63, 62, 61) if move.flag == MoveFlag.CASTLING_KING else (60, 56, 58, 59))

        changed_squares = tuple((square, self.pieces[square]) for square in dict.fromkeys(squares))
        return MoveState(
            move=Move(move.from_sq, move.to_sq, move.flag, move.promotion_piece),
            changed_squares=changed_squares,
            side_to_move=self.side_to_move,
            castling_rights=self.castling_rights,
            en_passant_square=self.en_passant_square,
            halfmove_clock=self.halfmove_clock,
            fullmove_number=self.fullmove_number,
            zobrist_key=self.zobrist_key,
            position_history_len=len(self.position_history),
            move_history_len=len(self.move_history),
        )

    def _restore_move_state(self, state: MoveState) -> None:
        """Восстановить состояние до хода из компактного снимка."""
        for square, piece in state.changed_squares:
            self.set_piece(square, piece)

        self.side_to_move = state.side_to_move
        self.castling_rights = state.castling_rights
        self.en_passant_square = state.en_passant_square
        self.halfmove_clock = state.halfmove_clock
        self.fullmove_number = state.fullmove_number
        self.zobrist_key = state.zobrist_key
        del self.position_history[state.position_history_len:]
        del self.move_history[state.move_history_len:]

    def _make_normal_move(self, move: Move) -> bool:
        """Сделать обычный ход (не рокировку)."""
        piece = self.pieces[move.from_sq]
        piece_type = get_piece_type(piece)
        piece_color = get_piece_color(piece)
        captured = self.pieces[move.to_sq]

        # Обновление halfmove clock
        if piece_type == PieceType.PAWN or captured != Piece.NONE:
            self.halfmove_clock = 0
        else:
            self.halfmove_clock += 1

        # Обновление fullmove number
        if piece_color == Color.BLACK:
            self.fullmove_number += 1

        # Взятие на проходе
        if move.flag == MoveFlag.EN_PASSANT:
            ep_pawn_square = move.to_sq + (-8 if piece_color == Color.WHITE else 8)
            self.set_piece(ep_pawn_square, Piece.NONE)
            self.halfmove_clock = 0

        # Превращение пешки
        if move.flag == MoveFlag.PROMOTION:
            new_piece = self._piece_type_to_piece(move.promotion_piece, piece_color == Color.WHITE)
            self.set_piece(move.from_sq, Piece.NONE)
            self.set_piece(move.to_sq, new_piece)
        else:
            self.set_piece(move.from_sq, Piece.NONE)
            self.set_piece(move.to_sq, piece)

        # Обновление прав на рокировку
        self._update_castling_rights(piece, move.from_sq, captured, move.to_sq)

        # Обновление en passant
        self.en_passant_square = -1
        if piece_type == PieceType.PAWN:
            if abs(move.to_sq - move.from_sq) == 16:  # Двойной ход пешки
                ep_square = (move.from_sq + move.to_sq) // 2
                self.en_passant_square = ep_square

        # Смена стороны хода
        self.side_to_move = Color.BLACK if self.side_to_move == Color.WHITE else Color.WHITE

        # Полный пересчёт сохраняет корректность для рокировочных прав,
        # en passant, превращений и взятий на проходе.
        self._update_zobrist()

        return True

    def _try_castle(self, move: Move) -> bool:
        """Попытаться сделать рокировку."""
        piece = self.pieces[move.from_sq]
        piece_color = get_piece_color(piece)

        # Проверка прав на рокировку
        if piece_color == Color.WHITE:
            if move.flag == MoveFlag.CASTLING_KING:
                if not (self.castling_rights & self.CASTLING_WK):
                    return False
                # Проверка на атакованные клетки
                if (self.is_square_attacked(4, Color.BLACK) or
                    self.is_square_attacked(5, Color.BLACK) or
                    self.is_square_attacked(6, Color.BLACK)):
                    return False
                # Проверка на пустые клетки
                if self.pieces[5] != Piece.NONE or self.pieces[6] != Piece.NONE:
                    return False
                # Перемещение короля и ладьи
                self.set_piece(4, Piece.NONE)
                self.set_piece(7, Piece.NONE)
                self.set_piece(6, Piece.WHITE_KING)
                self.set_piece(5, Piece.WHITE_ROOK)
                move.from_sq = 4
                move.to_sq = 6
            else:  # CASTLING_QUEEN
                if not (self.castling_rights & self.CASTLING_WQ):
                    return False
                if (self.is_square_attacked(4, Color.BLACK) or
                    self.is_square_attacked(3, Color.BLACK) or
                    self.is_square_attacked(2, Color.BLACK)):
                    return False
                if self.pieces[1] != Piece.NONE or self.pieces[2] != Piece.NONE or self.pieces[3] != Piece.NONE:
                    return False
                self.set_piece(4, Piece.NONE)
                self.set_piece(0, Piece.NONE)
                self.set_piece(2, Piece.WHITE_KING)
                self.set_piece(3, Piece.WHITE_ROOK)
                move.from_sq = 4
                move.to_sq = 2
        else:  # Чёрные
            if move.flag == MoveFlag.CASTLING_KING:
                if not (self.castling_rights & self.CASTLING_BK):
                    return False
                if (self.is_square_attacked(60, Color.WHITE) or
                    self.is_square_attacked(61, Color.WHITE) or
                    self.is_square_attacked(62, Color.WHITE)):
                    return False
                if self.pieces[61] != Piece.NONE or self.pieces[62] != Piece.NONE:
                    return False
                self.set_piece(60, Piece.NONE)
                self.set_piece(63, Piece.NONE)
                self.set_piece(62, Piece.BLACK_KING)
                self.set_piece(61, Piece.BLACK_ROOK)
                move.from_sq = 60
                move.to_sq = 62
            else:  # CASTLING_QUEEN
                if not (self.castling_rights & self.CASTLING_BQ):
                    return False
                if (self.is_square_attacked(60, Color.WHITE) or
                    self.is_square_attacked(59, Color.WHITE) or
                    self.is_square_attacked(58, Color.WHITE)):
                    return False
                if self.pieces[57] != Piece.NONE or self.pieces[58] != Piece.NONE or self.pieces[59] != Piece.NONE:
                    return False
                self.set_piece(60, Piece.NONE)
                self.set_piece(56, Piece.NONE)
                self.set_piece(58, Piece.BLACK_KING)
                self.set_piece(59, Piece.BLACK_ROOK)
                move.from_sq = 60
                move.to_sq = 58

        self.halfmove_clock += 1
        if piece_color == Color.BLACK:
            self.fullmove_number += 1
        self.en_passant_square = -1

        if piece_color == Color.WHITE:
            self.castling_rights &= ~(self.CASTLING_WK | self.CASTLING_WQ)
        else:
            self.castling_rights &= ~(self.CASTLING_BK | self.CASTLING_BQ)

        # Смена стороны хода
        self.side_to_move = Color.BLACK if self.side_to_move == Color.WHITE else Color.WHITE

        self._update_zobrist()

        return True

    def _update_castling_rights(
        self,
        piece: Piece,
        from_sq: int,
        captured: Piece,
        to_sq: int,
    ) -> None:
        """Обновить права на рокировку после хода."""
        piece_type = get_piece_type(piece)
        piece_color = get_piece_color(piece)

        # Если король походил, теряем все права этого цвета
        if piece_type == PieceType.KING:
            if piece_color == Color.WHITE:
                self.castling_rights &= ~(self.CASTLING_WK | self.CASTLING_WQ)
            else:
                self.castling_rights &= ~(self.CASTLING_BK | self.CASTLING_BQ)

        # Если ладья походила или была взята
        if piece_type == PieceType.ROOK:
            if piece_color == Color.WHITE:
                if from_sq == 0:
                    self.castling_rights &= ~self.CASTLING_WQ
                if from_sq == 7:
                    self.castling_rights &= ~self.CASTLING_WK
            else:
                if from_sq == 56:
                    self.castling_rights &= ~self.CASTLING_BQ
                if from_sq == 63:
                    self.castling_rights &= ~self.CASTLING_BK

        if captured == Piece.WHITE_ROOK:
            if to_sq == 0:
                self.castling_rights &= ~self.CASTLING_WQ
            elif to_sq == 7:
                self.castling_rights &= ~self.CASTLING_WK
        elif captured == Piece.BLACK_ROOK:
            if to_sq == 56:
                self.castling_rights &= ~self.CASTLING_BQ
            elif to_sq == 63:
                self.castling_rights &= ~self.CASTLING_BK

    def unmake_move(self, move: Optional[Move] = None) -> None:
        """Отменить последний ход."""
        if not self._state_stack:
            return

        last_move = self.move_history[-1] if self.move_history else None
        if move is not None and last_move is not None and move != last_move:
            raise ValueError(
                f"Cannot unmake {move.to_uci()}: last move is {last_move.to_uci()}"
            )

        state = self._state_stack.pop()
        self._restore_move_state(state)

    def is_draw(self) -> bool:
        """Проверить на ничью."""
        # Пат
        if not self.is_in_check(self.side_to_move):
            from .move_generator import MoveGenerator
            mg = MoveGenerator(self)
            if not mg.has_legal_moves():
                return True

        # Правило 50 ходов
        if self.halfmove_clock >= 100:
            return True

        # Трёхкратное повторение
        if self.position_history.count(self.zobrist_key) >= 3:
            return True

        return False

    def is_checkmate(self) -> bool:
        """Проверить на мат."""
        if not self.is_in_check(self.side_to_move):
            return False

        from .move_generator import MoveGenerator
        mg = MoveGenerator(self)
        return not mg.has_legal_moves()

    def is_game_over(self) -> tuple[bool, str]:
        """
        Проверить на окончание игры.
        Возвращает (is_over, reason).
        """
        if self.is_checkmate():
            return True, "checkmate"
        if self.is_draw():
            return True, "draw"
        return False, ""

    def get_fen(self) -> str:
        """Получить FEN строку текущей позиции."""
        # Позиция
        position = ""
        for rank in range(7, -1, -1):
            empty = 0
            for file in range(8):
                piece = self.pieces[rank * 8 + file]
                if piece == Piece.NONE:
                    empty += 1
                else:
                    if empty > 0:
                        position += str(empty)
                        empty = 0
                    position += piece_to_symbol(piece)
            if empty > 0:
                position += str(empty)
            if rank > 0:
                position += "/"

        # Сторона хода
        side = 'w' if self.side_to_move == Color.WHITE else 'b'

        # Рокировка
        castling = ""
        if self.castling_rights & self.CASTLING_WK:
            castling += "K"
        if self.castling_rights & self.CASTLING_WQ:
            castling += "Q"
        if self.castling_rights & self.CASTLING_BK:
            castling += "k"
        if self.castling_rights & self.CASTLING_BQ:
            castling += "q"
        if not castling:
            castling = "-"

        # En passant
        ep = "-"
        if self.en_passant_square >= 0:
            ep_file = chr(ord('a') + self.en_passant_square % 8)
            ep_rank = str(self.en_passant_square // 8 + 1)
            ep = f"{ep_file}{ep_rank}"

        return f"{position} {side} {castling} {ep} {self.halfmove_clock} {self.fullmove_number}"

    def __repr__(self) -> str:
        """Текстовое представление доски."""
        result = []
        for rank in range(7, -1, -1):
            row = f"{rank + 1} "
            for file in range(8):
                piece = self.pieces[rank * 8 + file]
                row += piece.to_char() if hasattr(piece, 'to_char') else str(piece)
                row += " "
            result.append(row)
        result.append("  a b c d e f g h")
        return "\n".join(result)
