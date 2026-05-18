"""
Функция оценки позиции для шахматного движка.
Оценивает позицию с точки зрения белых (положительная = преимущество белых).
"""

from typing import Final

from ..engine.constants import (
    Color,
    Piece,
    PieceType,
    get_piece_color,
    get_piece_type,
    FILE_A,
    FILE_H,
    RANK_2,
    RANK_3,
    RANK_4,
    RANK_5,
    RANK_6,
    RANK_7,
)
from ..engine.bitboard import BitBoard, PAWN_ATTACKS_WHITE, PAWN_ATTACKS_BLACK
from ..engine.board import Board
from .piece_square_tables import (
    PAWN_PST, PAWN_PST_BLACK,
    KNIGHT_PST, KNIGHT_PST_BLACK,
    BISHOP_PST, BISHOP_PST_BLACK,
    ROOK_PST, ROOK_PST_BLACK,
    QUEEN_PST, QUEEN_PST_BLACK,
    KING_MID_PST, KING_MID_PST_BLACK,
    KING_END_PST, KING_END_PST_BLACK,
    get_pst_value,
)


# Веса фигур
PIECE_WEIGHTS: Final[dict[PieceType, int]] = {
    PieceType.PAWN: 100,
    PieceType.KNIGHT: 320,
    PieceType.BISHOP: 330,
    PieceType.ROOK: 500,
    PieceType.QUEEN: 900,
    PieceType.KING: 20000,
    PieceType.NONE: 0,
}

# Бонусы за пару слонов
BISHOP_PAIR_BONUS: Final[int] = 30

# Штрафы и бонусы для пешек
ISOLATED_PAWN_PENALTY: Final[int] = -15
DOUBLED_PAWN_PENALTY: Final[int] = -20
PASSED_PAWN_BONUS: Final[list[int]] = [0, 0, 5, 10, 20, 35, 60, 100]  # По рангам

# Мобильность
KNIGHT_MOBILITY_BONUS: Final[list[int]] = [0, 2, 5, 8, 10, 12, 14, 15, 16, 16, 16, 16, 16, 16, 16, 16]
BISHOP_MOBILITY_BONUS: Final[list[int]] = [0, 2, 5, 7, 9, 10, 11, 12, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13]
ROOK_MOBILITY_BONUS: Final[list[int]] = [0, 2, 4, 6, 8, 10, 11, 12, 13, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14]

# Безопасность короля
KING_SHELTER_BONUS: Final[int] = 5
KING_STORM_SHIELD_BONUS: Final[int] = 3


class Evaluation:
    """
    Функция оценки позиции.
    
    Учитывает:
    - Материал
    - Позицию фигур (piece-square tables)
    - Мобильность фигур
    - Структуру пешек (изолированные, сдвоенные, проходные)
    - Безопасность короля
    - Контроль центра
    - Пару слонов
    """

    def __init__(self, board: Board):
        """Инициализировать оценщик для доски."""
        self.board = board

    def evaluate(self) -> int:
        """
        Оценить текущую позицию.
        
        Returns:
            Оценка с точки зрения белых (положительная = преимущество белых)
        """
        # Быстрая оценка материала и позиции
        white_material = 0
        black_material = 0
        white_positional = 0
        black_positional = 0

        # Подсчёт материала и позиционной оценки
        for square in range(64):
            piece = self.board.pieces[square]
            if piece == Piece.NONE:
                continue

            piece_type = get_piece_type(piece)
            piece_color = get_piece_color(piece)
            weight = PIECE_WEIGHTS[piece_type]

            if piece_color == Color.WHITE:
                white_material += weight
                white_positional += self._get_piece_value(piece_type, square, True)
            else:
                black_material += weight
                black_positional += self._get_piece_value(piece_type, square, False)

        # Бонус за пару слонов
        white_bishops = BitBoard.pop_count(self.board.get_bitboard(PieceType.BISHOP, Color.WHITE))
        black_bishops = BitBoard.pop_count(self.board.get_bitboard(PieceType.BISHOP, Color.BLACK))

        if white_bishops >= 2:
            white_positional += BISHOP_PAIR_BONUS
        if black_bishops >= 2:
            black_positional += BISHOP_PAIR_BONUS

        # Структура пешек
        white_pawn_structure = self._evaluate_pawn_structure(Color.WHITE)
        black_pawn_structure = self._evaluate_pawn_structure(Color.BLACK)

        # Мобильность
        white_mobility = self._evaluate_mobility(Color.WHITE)
        black_mobility = self._evaluate_mobility(Color.BLACK)

        # Контроль центра
        white_center = self._evaluate_center(Color.WHITE)
        black_center = self._evaluate_center(Color.BLACK)

        # Безопасность короля
        white_king_safety = self._evaluate_king_safety(Color.WHITE)
        black_king_safety = self._evaluate_king_safety(Color.BLACK)

        # Общая оценка
        white_score = (
            white_material +
            white_positional +
            white_pawn_structure +
            white_mobility +
            white_center +
            white_king_safety
        )
        black_score = (
            black_material +
            black_positional +
            black_pawn_structure +
            black_mobility +
            black_center +
            black_king_safety
        )

        return white_score - black_score

    def _get_piece_value(self, piece_type: PieceType, square: int, is_white: bool) -> int:
        """Получить позиционную ценность фигуры."""
        return get_pst_value(piece_type.value, square, is_white)

    def _evaluate_pawn_structure(self, color: Color) -> int:
        """Оценить структуру пешек."""
        pawn_bb = self.board.get_bitboard(PieceType.PAWN, color)
        score = 0

        # Файлы пешек
        pawn_files = [0] * 8
        for square in BitBoard.iterate_bits(pawn_bb):
            file = square % 8
            pawn_files[file] += 1

        for file in range(8):
            count = pawn_files[file]

            # Сдвоенные пешки
            if count > 1:
                score += (count - 1) * DOUBLED_PAWN_PENALTY

            # Изолированные пешки
            left_file = file - 1 if file > 0 else None
            right_file = file + 1 if file < 7 else None

            has_neighbor = False
            if left_file is not None and pawn_files[left_file] > 0:
                has_neighbor = True
            if right_file is not None and pawn_files[right_file] > 0:
                has_neighbor = True

            if not has_neighbor and count > 0:
                score += ISOLATED_PAWN_PENALTY

        # Проходные пешки
        enemy_color = Color.BLACK if color == Color.WHITE else Color.WHITE
        enemy_pawn_bb = self.board.get_bitboard(PieceType.PAWN, enemy_color)

        for square in BitBoard.iterate_bits(pawn_bb):
            file = square % 8
            rank = square // 8

            # Проверка на проходную
            is_passed = True

            # Пешки противника на том же файле впереди
            if color == Color.WHITE:
                front_mask = ((1 << 56) - 1) ^ ((1 << ((rank + 1) * 8)) - 1)
                front_mask &= ((1 << (file + 1)) - 1) ^ ((1 << file) - 1)
                front_mask |= ((1 << 56) - 1) ^ ((1 << ((rank + 1) * 8)) - 1)
                front_mask &= ((1 << (file + 2)) - 1) ^ ((1 << (file + 1)) - 1) if file < 7 else 0
                front_mask |= ((1 << 56) - 1) ^ ((1 << ((rank + 1) * 8)) - 1)
                front_mask &= ((1 << file) - 1) ^ ((1 << (file - 1)) - 1) if file > 0 else 0

                # Упрощённая проверка
                for r in range(rank + 1, 8):
                    if enemy_pawn_bb & (1 << (r * 8 + file)):
                        is_passed = False
                        break
                    if file > 0 and enemy_pawn_bb & (1 << (r * 8 + file - 1)):
                        is_passed = False
                        break
                    if file < 7 and enemy_pawn_bb & (1 << (r * 8 + file + 1)):
                        is_passed = False
                        break
            else:
                for r in range(rank - 1, -1, -1):
                    if enemy_pawn_bb & (1 << (r * 8 + file)):
                        is_passed = False
                        break
                    if file > 0 and enemy_pawn_bb & (1 << (r * 8 + file - 1)):
                        is_passed = False
                        break
                    if file < 7 and enemy_pawn_bb & (1 << (r * 8 + file + 1)):
                        is_passed = False
                        break

            if is_passed:
                passed_rank = rank if color == Color.WHITE else (7 - rank)
                score += PASSED_PAWN_BONUS[passed_rank]

        return score

    def _evaluate_mobility(self, color: Color) -> int:
        """Оценить мобильность фигур."""
        score = 0
        enemy_color = Color.BLACK if color == Color.WHITE else Color.WHITE
        enemy_bb = self.board.get_all_pieces(enemy_color)
        empty_bb = self.board.get_empty_squares()

        # Кони
        knight_bb = self.board.get_bitboard(PieceType.KNIGHT, color)
        for square in BitBoard.iterate_bits(knight_bb):
            attacks = self._get_knight_attacks(square)
            mobility = BitBoard.pop_count(attacks & (enemy_bb | empty_bb))
            mobility = min(mobility, len(KNIGHT_MOBILITY_BONUS) - 1)
            score += KNIGHT_MOBILITY_BONUS[mobility]

        # Слоны
        bishop_bb = self.board.get_bitboard(PieceType.BISHOP, color)
        for square in BitBoard.iterate_bits(bishop_bb):
            attacks = self._get_bishop_attacks(square)
            mobility = BitBoard.pop_count(attacks & (enemy_bb | empty_bb))
            mobility = min(mobility, len(BISHOP_MOBILITY_BONUS) - 1)
            score += BISHOP_MOBILITY_BONUS[mobility]

        # Ладьи
        rook_bb = self.board.get_bitboard(PieceType.ROOK, color)
        for square in BitBoard.iterate_bits(rook_bb):
            attacks = self._get_rook_attacks(square)
            mobility = BitBoard.pop_count(attacks & (enemy_bb | empty_bb))
            mobility = min(mobility, len(ROOK_MOBILITY_BONUS) - 1)
            score += ROOK_MOBILITY_BONUS[mobility]

        return score

    def _evaluate_center(self, color: Color) -> int:
        """Оценить контроль центра."""
        score = 0

        # Центр: d4, e4, d5, e5
        center_squares = [27, 28, 35, 36]  # d4, e4, d5, e5
        extended_center = [18, 19, 20, 21, 26, 29, 34, 37, 42, 43, 44, 45]

        pieces_bb = self.board.get_all_pieces(color)

        for sq in center_squares:
            if pieces_bb & (1 << sq):
                score += 3

        for sq in extended_center:
            if pieces_bb & (1 << sq):
                score += 1

        # Атаки на центр
        for sq in center_squares:
            if self._is_square_attacked_by(sq, color):
                score += 1

        return score

    def _evaluate_king_safety(self, color: Color) -> int:
        """Оценить безопасность короля."""
        score = 0
        king_square = self.board.get_king_square(color)
        if king_square < 0:
            return 0

        king_file = king_square % 8
        king_rank = king_square // 8

        # Пешечное прикрытие
        if color == Color.WHITE:
            # Пешки перед королём
            for df in [-1, 0, 1]:
                file = king_file + df
                rank = king_rank + 1
                if 0 <= file < 8 and 0 <= rank < 8:
                    if self.board.pieces[rank * 8 + file] == Piece.WHITE_PAWN:
                        score += KING_SHELTER_BONUS
        else:
            for df in [-1, 0, 1]:
                file = king_file + df
                rank = king_rank - 1
                if 0 <= file < 8 and 0 <= rank < 8:
                    if self.board.pieces[rank * 8 + file] == Piece.BLACK_PAWN:
                        score += KING_SHELTER_BONUS

        # Открытые линии near короля (штраф)
        enemy_color = Color.BLACK if color == Color.WHITE else Color.WHITE
        enemy_rook_queen = (
            self.board.get_bitboard(PieceType.ROOK, enemy_color) |
            self.board.get_bitboard(PieceType.QUEEN, enemy_color)
        )

        # Проверка вертикалей
        for rank in range(8):
            sq = rank * 8 + king_file
            if self.board.pieces[sq] == Piece.NONE:
                # Открытая линия
                if enemy_rook_queen & self._get_file_mask(king_file):
                    score -= 5

        return score

    def _is_square_attacked_by(self, square: int, by_color: Color) -> bool:
        """Проверить, атакована ли клетка фигурами цвета."""
        return self.board.is_square_attacked(square, by_color)

    def _get_knight_attacks(self, square: int) -> int:
        """Получить атаки коня."""
        from ..engine.bitboard import KNIGHT_ATTACKS
        return KNIGHT_ATTACKS[square]

    def _get_bishop_attacks(self, square: int) -> int:
        """Получить атаки слона."""
        occupied = (
            self.board.get_all_pieces(Color.WHITE) |
            self.board.get_all_pieces(Color.BLACK)
        )
        return self._get_sliding_attacks(square, [(-1, -1), (-1, 1), (1, -1), (1, 1)], occupied)

    def _get_rook_attacks(self, square: int) -> int:
        """Получить атаки ладьи."""
        occupied = (
            self.board.get_all_pieces(Color.WHITE) |
            self.board.get_all_pieces(Color.BLACK)
        )
        return self._get_sliding_attacks(square, [(-1, 0), (1, 0), (0, -1), (0, 1)], occupied)

    def _get_sliding_attacks(
        self,
        square: int,
        directions: list[tuple[int, int]],
        occupied: int
    ) -> int:
        """Получить атаки скользящей фигуры."""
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

    def _get_file_mask(self, file: int) -> int:
        """Получить маску файла."""
        return (0x0101010101010101 << file) & 0xFFFFFFFFFFFFFFFF


def evaluate_board(board: Board) -> int:
    """
    Быстрая функция оценки позиции.
    
    Args:
        board: Объект доски
        
    Returns:
        Оценка с точки зрения белых
    """
    evaluator = Evaluation(board)
    return evaluator.evaluate()
