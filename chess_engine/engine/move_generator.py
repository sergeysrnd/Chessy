"""
Генератор ходов для шахматного движка.
Использует bitboards для эффективной генерации ходов.
"""

from typing import Iterator

from .constants import (
    Color,
    Piece,
    PieceType,
    get_piece_color,
    get_piece_type,
    FILE_A,
    FILE_H,
    RANK_1,
    RANK_2,
    RANK_4,
    RANK_5,
    RANK_7,
    RANK_8,
)
from .bitboard import BitBoard, KNIGHT_ATTACKS, KING_ATTACKS, PAWN_ATTACKS_WHITE, PAWN_ATTACKS_BLACK
from .move import Move, MoveFlag
from .board import Board


class MoveGenerator:
    """
    Генератор шахматных ходов.
    
    Поддерживает:
    - Генерацию квази-легальных ходов (без проверки на шах)
    - Генерацию легальных ходов (с фильтрацией шаха)
    - Все специальные правила (рокировка, en passant, превращение)
    """

    def __init__(self, board: Board):
        """Инициализировать генератор для доски."""
        self.board = board

    def generate_quasi_legal(self) -> Iterator[Move]:
        """
        Генерировать квази-легальные ходы.
        Квази-легальные ходы не проверяют, остаётся ли король под шахом.
        """
        color = self.board.side_to_move
        enemy_color = Color.BLACK if color == Color.WHITE else Color.WHITE

        # Пешки
        yield from self._generate_pawn_moves(color)

        # Кони
        yield from self._generate_knight_moves(color)

        # Слоны
        yield from self._generate_bishop_moves(color)

        # Ладьи
        yield from self._generate_rook_moves(color)

        # Ферзи
        yield from self._generate_queen_moves(color)

        # Король
        yield from self._generate_king_moves(color)

    def generate_legal(self) -> Iterator[Move]:
        """
        Генерировать все легальные ходы.
        Фильтрует ходы, оставляющие короля под шахом.
        """
        for move in self.generate_quasi_legal():
            is_legal = self.board.make_move(move)
            if is_legal:
                self.board.unmake_move(move)

            if is_legal:
                yield move

    def has_legal_moves(self) -> bool:
        """Проверить, есть ли легальные ходы."""
        for _ in self.generate_legal():
            return True
        return False

    def _generate_pawn_moves(self, color: Color) -> Iterator[Move]:
        """Генерировать ходы пешками."""
        pawn_bb = self.board.get_bitboard(PieceType.PAWN, color)
        empty_bb = self.board.get_empty_squares()
        enemy_bb = self.board.get_all_pieces(Color.BLACK if color == Color.WHITE else Color.WHITE)

        if color == Color.WHITE:
            # Одиночный ход вперёд
            pushes = BitBoard.shift_north(pawn_bb) & empty_bb & ~RANK_8
            single_pushes = pushes

            # Двойной ход с начальной позиции
            double_pushes = BitBoard.shift_north(BitBoard.shift_north(pawn_bb & RANK_2) & empty_bb) & empty_bb & RANK_4

            # Атаки
            left_attacks = BitBoard.shift_nw(pawn_bb & ~FILE_A) & enemy_bb & ~RANK_8
            right_attacks = BitBoard.shift_ne(pawn_bb & ~FILE_H) & enemy_bb & ~RANK_8

            # Превращения
            promo_pushes = BitBoard.shift_north(pawn_bb & RANK_7) & empty_bb & RANK_8
            left_promo = BitBoard.shift_nw(pawn_bb & RANK_7 & ~FILE_A) & enemy_bb & RANK_8
            right_promo = BitBoard.shift_ne(pawn_bb & RANK_7 & ~FILE_H) & enemy_bb & RANK_8

            # En passant
            ep_bb = 0
            if self.board.en_passant_square >= 0:
                ep_bb = (1 << self.board.en_passant_square)
                ep_left = BitBoard.shift_nw(pawn_bb & RANK_5 & ~FILE_A) & ep_bb
                ep_right = BitBoard.shift_ne(pawn_bb & RANK_5 & ~FILE_H) & ep_bb

                for to_sq in BitBoard.iterate_bits(ep_left):
                    yield Move(to_sq - 7, self.board.en_passant_square, MoveFlag.EN_PASSANT)
                for to_sq in BitBoard.iterate_bits(ep_right):
                    yield Move(to_sq - 9, self.board.en_passant_square, MoveFlag.EN_PASSANT)

            # Обычные ходы
            for to_sq in BitBoard.iterate_bits(single_pushes):
                from_sq = to_sq - 8
                yield Move(from_sq, to_sq, MoveFlag.NORMAL)

            for to_sq in BitBoard.iterate_bits(double_pushes):
                from_sq = to_sq - 16
                yield Move(from_sq, to_sq, MoveFlag.NORMAL)

            for to_sq in BitBoard.iterate_bits(left_attacks):
                from_sq = to_sq - 7
                yield Move(from_sq, to_sq, MoveFlag.NORMAL)

            for to_sq in BitBoard.iterate_bits(right_attacks):
                from_sq = to_sq - 9
                yield Move(from_sq, to_sq, MoveFlag.NORMAL)

            # Превращения
            for piece_type in [PieceType.QUEEN, PieceType.ROOK, PieceType.BISHOP, PieceType.KNIGHT]:
                for to_sq in BitBoard.iterate_bits(promo_pushes):
                    from_sq = to_sq - 8
                    yield Move(from_sq, to_sq, MoveFlag.PROMOTION, piece_type)

                for to_sq in BitBoard.iterate_bits(left_promo):
                    from_sq = to_sq - 7
                    yield Move(from_sq, to_sq, MoveFlag.PROMOTION, piece_type)

                for to_sq in BitBoard.iterate_bits(right_promo):
                    from_sq = to_sq - 9
                    yield Move(from_sq, to_sq, MoveFlag.PROMOTION, piece_type)

        else:  # Чёрные
            # Одиночный ход вперёд
            pushes = BitBoard.shift_south(pawn_bb) & empty_bb & ~RANK_1
            single_pushes = pushes

            # Двойной ход с начальной позиции
            double_pushes = BitBoard.shift_south(BitBoard.shift_south(pawn_bb & RANK_7) & empty_bb) & empty_bb & RANK_5

            # Атаки
            left_attacks = BitBoard.shift_sw(pawn_bb & ~FILE_A) & enemy_bb & ~RANK_1
            right_attacks = BitBoard.shift_se(pawn_bb & ~FILE_H) & enemy_bb & ~RANK_1

            # Превращения
            promo_pushes = BitBoard.shift_south(pawn_bb & RANK_2) & empty_bb & RANK_1
            left_promo = BitBoard.shift_sw(pawn_bb & RANK_2 & ~FILE_A) & enemy_bb & RANK_1
            right_promo = BitBoard.shift_se(pawn_bb & RANK_2 & ~FILE_H) & enemy_bb & RANK_1

            # En passant
            ep_bb = 0
            if self.board.en_passant_square >= 0:
                ep_bb = (1 << self.board.en_passant_square)
                ep_left = BitBoard.shift_sw(pawn_bb & RANK_4 & ~FILE_A) & ep_bb
                ep_right = BitBoard.shift_se(pawn_bb & RANK_4 & ~FILE_H) & ep_bb

                for to_sq in BitBoard.iterate_bits(ep_left):
                    yield Move(to_sq + 9, self.board.en_passant_square, MoveFlag.EN_PASSANT)
                for to_sq in BitBoard.iterate_bits(ep_right):
                    yield Move(to_sq + 7, self.board.en_passant_square, MoveFlag.EN_PASSANT)

            # Обычные ходы
            for to_sq in BitBoard.iterate_bits(single_pushes):
                from_sq = to_sq + 8
                yield Move(from_sq, to_sq, MoveFlag.NORMAL)

            for to_sq in BitBoard.iterate_bits(double_pushes):
                from_sq = to_sq + 16
                yield Move(from_sq, to_sq, MoveFlag.NORMAL)

            for to_sq in BitBoard.iterate_bits(left_attacks):
                from_sq = to_sq + 9
                yield Move(from_sq, to_sq, MoveFlag.NORMAL)

            for to_sq in BitBoard.iterate_bits(right_attacks):
                from_sq = to_sq + 7
                yield Move(from_sq, to_sq, MoveFlag.NORMAL)

            # Превращения
            for piece_type in [PieceType.QUEEN, PieceType.ROOK, PieceType.BISHOP, PieceType.KNIGHT]:
                for to_sq in BitBoard.iterate_bits(promo_pushes):
                    from_sq = to_sq + 8
                    yield Move(from_sq, to_sq, MoveFlag.PROMOTION, piece_type)

                for to_sq in BitBoard.iterate_bits(left_promo):
                    from_sq = to_sq + 9
                    yield Move(from_sq, to_sq, MoveFlag.PROMOTION, piece_type)

                for to_sq in BitBoard.iterate_bits(right_promo):
                    from_sq = to_sq + 7
                    yield Move(from_sq, to_sq, MoveFlag.PROMOTION, piece_type)

    def _generate_knight_moves(self, color: Color) -> Iterator[Move]:
        """Генерировать ходы конями."""
        knight_bb = self.board.get_bitboard(PieceType.KNIGHT, color)
        enemy_bb = self.board.get_all_pieces(Color.BLACK if color == Color.WHITE else Color.WHITE)
        own_bb = self.board.get_all_pieces(color)

        for from_sq in BitBoard.iterate_bits(knight_bb):
            attacks = KNIGHT_ATTACKS[from_sq] & ~own_bb
            for to_sq in BitBoard.iterate_bits(attacks):
                flag = MoveFlag.CAPTURE if self.board.pieces[to_sq] != Piece.NONE else MoveFlag.NORMAL
                yield Move(from_sq, to_sq, flag)

    def _generate_bishop_moves(self, color: Color) -> Iterator[Move]:
        """Генерировать ходы слонами."""
        bishop_bb = self.board.get_bitboard(PieceType.BISHOP, color)
        own_bb = self.board.get_all_pieces(color)
        enemy_bb = self.board.get_all_pieces(Color.BLACK if color == Color.WHITE else Color.WHITE)
        all_occupied = own_bb | enemy_bb

        for from_sq in BitBoard.iterate_bits(bishop_bb):
            attacks = self._get_sliding_attacks(from_sq, [(-1, -1), (-1, 1), (1, -1), (1, 1)], all_occupied) & ~own_bb
            for to_sq in BitBoard.iterate_bits(attacks):
                flag = MoveFlag.CAPTURE if self.board.pieces[to_sq] != Piece.NONE else MoveFlag.NORMAL
                yield Move(from_sq, to_sq, flag)

    def _generate_rook_moves(self, color: Color) -> Iterator[Move]:
        """Генерировать ходы ладьями."""
        rook_bb = self.board.get_bitboard(PieceType.ROOK, color)
        own_bb = self.board.get_all_pieces(color)
        enemy_bb = self.board.get_all_pieces(Color.BLACK if color == Color.WHITE else Color.WHITE)
        all_occupied = own_bb | enemy_bb

        for from_sq in BitBoard.iterate_bits(rook_bb):
            attacks = self._get_sliding_attacks(from_sq, [(-1, 0), (1, 0), (0, -1), (0, 1)], all_occupied) & ~own_bb
            for to_sq in BitBoard.iterate_bits(attacks):
                flag = MoveFlag.CAPTURE if self.board.pieces[to_sq] != Piece.NONE else MoveFlag.NORMAL
                yield Move(from_sq, to_sq, flag)

    def _generate_queen_moves(self, color: Color) -> Iterator[Move]:
        """Генерировать ходы ферзями."""
        queen_bb = self.board.get_bitboard(PieceType.QUEEN, color)
        own_bb = self.board.get_all_pieces(color)
        enemy_bb = self.board.get_all_pieces(Color.BLACK if color == Color.WHITE else Color.WHITE)
        all_occupied = own_bb | enemy_bb

        directions = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]

        for from_sq in BitBoard.iterate_bits(queen_bb):
            attacks = self._get_sliding_attacks(from_sq, directions, all_occupied) & ~own_bb
            for to_sq in BitBoard.iterate_bits(attacks):
                flag = MoveFlag.CAPTURE if self.board.pieces[to_sq] != Piece.NONE else MoveFlag.NORMAL
                yield Move(from_sq, to_sq, flag)

    def _generate_king_moves(self, color: Color) -> Iterator[Move]:
        """Генерировать ходы королём."""
        king_square = self.board.get_king_square(color)
        if king_square < 0:
            return

        enemy_bb = self.board.get_all_pieces(Color.BLACK if color == Color.WHITE else Color.WHITE)
        own_bb = self.board.get_all_pieces(color)

        # Обычные ходы королём
        attacks = KING_ATTACKS[king_square] & ~own_bb
        for to_sq in BitBoard.iterate_bits(attacks):
            flag = MoveFlag.CAPTURE if self.board.pieces[to_sq] != Piece.NONE else MoveFlag.NORMAL
            yield Move(king_square, to_sq, flag)

        # Рокировка
        if color == Color.WHITE:
            # Короткая рокировка
            if (self.board.castling_rights & Board.CASTLING_WK and
                self.board.pieces[5] == Piece.NONE and
                self.board.pieces[6] == Piece.NONE and
                not self.board.is_square_attacked(4, Color.BLACK) and
                not self.board.is_square_attacked(5, Color.BLACK) and
                not self.board.is_square_attacked(6, Color.BLACK)):
                yield Move(4, 6, MoveFlag.CASTLING_KING)

            # Длинная рокировка
            if (self.board.castling_rights & Board.CASTLING_WQ and
                self.board.pieces[1] == Piece.NONE and
                self.board.pieces[2] == Piece.NONE and
                self.board.pieces[3] == Piece.NONE and
                not self.board.is_square_attacked(4, Color.BLACK) and
                not self.board.is_square_attacked(3, Color.BLACK) and
                not self.board.is_square_attacked(2, Color.BLACK)):
                yield Move(4, 2, MoveFlag.CASTLING_QUEEN)
        else:  # Чёрные
            # Короткая рокировка
            if (self.board.castling_rights & Board.CASTLING_BK and
                self.board.pieces[61] == Piece.NONE and
                self.board.pieces[62] == Piece.NONE and
                not self.board.is_square_attacked(60, Color.WHITE) and
                not self.board.is_square_attacked(61, Color.WHITE) and
                not self.board.is_square_attacked(62, Color.WHITE)):
                yield Move(60, 62, MoveFlag.CASTLING_KING)

            # Длинная рокировка
            if (self.board.castling_rights & Board.CASTLING_BQ and
                self.board.pieces[57] == Piece.NONE and
                self.board.pieces[58] == Piece.NONE and
                self.board.pieces[59] == Piece.NONE and
                not self.board.is_square_attacked(60, Color.WHITE) and
                not self.board.is_square_attacked(59, Color.WHITE) and
                not self.board.is_square_attacked(58, Color.WHITE)):
                yield Move(60, 58, MoveFlag.CASTLING_QUEEN)

    def _get_sliding_attacks(
        self,
        square: int,
        directions: list[tuple[int, int]],
        occupied: int
    ) -> int:
        """
        Получить атаки скользящей фигуры.
        
        Args:
            square: Клетка фигуры
            directions: Направления движения
            occupied: Bitboard занятых клеток
            
        Returns:
            Bitboard атакуемых клеток
        """
        file, rank = square % 8, square // 8
        attacks = 0

        for df, dr in directions:
            f, r = file + df, rank + dr
            while 0 <= f < 8 and 0 <= r < 8:
                target = r * 8 + f
                attacks |= (1 << target)
                if occupied & (1 << target):
                    break
                f += df
                r += dr

        return attacks

    def generate_captures(self) -> Iterator[Move]:
        """Генерировать только взятия (для quiet search)."""
        enemy_color = Color.BLACK if self.board.side_to_move == Color.WHITE else Color.WHITE

        for move in self.generate_quasi_legal():
            if self.board.pieces[move.to_sq] != Piece.NONE:
                yield move
            elif move.flag == MoveFlag.EN_PASSANT:
                yield move

    def generate_checks(self) -> Iterator[Move]:
        """Генерировать ходы, дающие шах."""
        for move in self.generate_legal():
            self.board.make_move(move)

            enemy_color = Color.BLACK if self.board.side_to_move == Color.WHITE else Color.WHITE
            gives_check = self.board.is_in_check(enemy_color)
            self.board.unmake_move(move)

            if gives_check:
                yield move
