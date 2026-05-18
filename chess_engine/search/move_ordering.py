"""
Move Ordering - упорядочивание ходов для улучшения alpha-beta отсечения.
Правильное упорядочивание ходов критически важно для эффективности поиска.
"""

from typing import Optional

from ..engine.constants import Color, Piece, PieceType, get_piece_color, get_piece_type, PIECE_VALUES
from ..engine.board import Board
from ..engine.move import Move, MoveFlag
from ..engine.move_generator import MoveGenerator


class MoveOrdering:
    """
    Система упорядочивания ходов.
    
    Приоритеты ходов (от лучшего к худшему):
    1. Ход из transposition table
    2. Взятия (MVV-LVA: Most Valuable Victim - Least Valuable Attacker)
    3. Шахи
    4. Killer moves (ходы, давшие отсечение на этой глубине)
    5. History heuristic (история успешных ходов)
    6. Остальные ходы
    """

    def __init__(self, board: Board):
        """Инициализировать упорядочиватель для доски."""
        self.board = board

        # Таблица истории: [piece][to_square] -> score
        self.history: list[list[int]] = [[0] * 64 for _ in range(13)]

        # Killer moves: [depth][0,1] -> move
        self.killer_moves: list[list[Optional[Move]]] = []

        # Counter moves: [last_piece][last_to][current_piece] -> move
        self.counter_moves: dict[tuple[int, int, int], Move] = {}

        # MVV-LVA таблица: [attacker_type][victim_type] -> score
        self.mvv_lva: list[list[int]] = [[0] * 7 for _ in range(7)]
        self._init_mvv_lva()

    def _init_mvv_lva(self) -> None:
        """Инициализировать таблицу MVV-LVA."""
        # Веса фигур для MVV-LVA
        piece_weights = [0, 100, 320, 330, 500, 900, 20000]  # PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING

        for attacker in range(1, 7):
            for victim in range(1, 7):
                # MVV-LVA: жертва * 10 - атакующий
                self.mvv_lva[attacker][victim] = victim * 10 - attacker

    def add_killer_depth(self, depth: int) -> None:
        """Добавить глубину для killer moves."""
        while len(self.killer_moves) <= depth:
            self.killer_moves.append([None, None])

    def add_killer_move(self, move: Move, depth: int) -> None:
        """Добавить killer move на глубину."""
        if depth >= len(self.killer_moves):
            self.add_killer_depth(depth)

        # Сдвигаем существующие killer moves
        if self.killer_moves[depth][0] != move:
            self.killer_moves[depth][1] = self.killer_moves[depth][0]
            self.killer_moves[depth][0] = move

    def is_killer_move(self, move: Move, depth: int) -> bool:
        """Проверить, является ли ход killer move."""
        if depth >= len(self.killer_moves):
            return False
        return (self.killer_moves[depth][0] == move or
                self.killer_moves[depth][1] == move)

    def update_history(self, move: Move, depth: int, is_good: bool) -> None:
        """
        Обновить историю ходов.
        
        Args:
            move: Ход
            depth: Глубина поиска
            is_good: True если ход дал отсечение
        """
        piece = self.board.pieces[move.from_sq]
        if piece == Piece.NONE:
            return

        piece_type = get_piece_type(piece)
        bonus = depth * depth if is_good else -(depth * depth)

        self.history[int(piece)][move.to_sq] += bonus
        # Ограничиваем значения
        self.history[int(piece)][move.to_sq] = max(-100000, min(100000, self.history[int(piece)][move.to_sq]))

    def score_move(self, move: Move, tt_move: Optional[Move] = None, depth: int = 0) -> int:
        """
        Оценить ход для сортировки.
        
        Args:
            move: Ход для оценки
            tt_move: Ход из transposition table
            depth: Текущая глубина поиска
            
        Returns:
            Score (чем больше, тем лучше ход)
        """
        score = 0

        # 1. Ход из TT
        if tt_move is not None and move == tt_move:
            return 10000000

        # 2. Взятия (MVV-LVA)
        captured = self.board.pieces[move.to_sq]
        if captured != Piece.NONE or move.flag == MoveFlag.EN_PASSANT:
            attacker_type = get_piece_type(self.board.pieces[move.from_sq])
            if captured != Piece.NONE:
                victim_type = get_piece_type(captured)
            else:  # En passant
                victim_type = PieceType.PAWN

            score = 1000000 + self.mvv_lva[int(attacker_type)][int(victim_type)]
            return score

        # 3. Превращение пешки
        if move.flag == MoveFlag.PROMOTION:
            if move.promotion_piece == PieceType.QUEEN:
                score = 900000
            elif move.promotion_piece == PieceType.ROOK:
                score = 800000
            elif move.promotion_piece == PieceType.BISHOP:
                score = 700000
            else:  # KNIGHT
                score = 600000
            return score

        # 4. Killer moves
        if depth < len(self.killer_moves):
            if self.killer_moves[depth][0] == move:
                return 500000
            if self.killer_moves[depth][1] == move:
                return 400000

        # 5. Counter moves
        # (упрощённо, можно расширить)

        # 6. History heuristic
        piece = self.board.pieces[move.from_sq]
        if piece != Piece.NONE:
            score = self.history[int(piece)][move.to_sq]

        # 7. Шахи (проверяем отдельно)
        # Это требует симуляции хода, поэтому делаем только для тихого поиска

        return score

    def order_moves(
        self,
        moves: list[Move],
        tt_move: Optional[Move] = None,
        depth: int = 0
    ) -> list[Move]:
        """
        Упорядочить ходы по убыванию scores.
        
        Args:
            moves: Список ходов
            tt_move: Ход из transposition table
            depth: Текущая глубина
            
        Returns:
            Упорядоченный список ходов
        """
        # Вычисляем scores для всех ходов
        scored_moves = []
        for move in moves:
            score = self.score_move(move, tt_move, depth)
            scored_moves.append((score, move))

        # Сортируем по убыванию
        scored_moves.sort(key=lambda x: x[0], reverse=True)

        return [move for _, move in scored_moves]

    def get_see_score(self, move: Move) -> int:
        """
        Static Exchange Evaluation - оценка размена.
        
        Вычисляет материальный результат серии взятий на клетке.
        """
        # Упрощённая SEE
        attacker = self.board.pieces[move.from_sq]
        victim = self.board.pieces[move.to_sq]

        if attacker == Piece.NONE:
            return 0

        attacker_value = PIECE_VALUES.get(attacker, 0)
        victim_value = PIECE_VALUES.get(victim, 0)

        # Базовая оценка: ценность жертвы - ценность атакующего
        return victim_value - attacker_value // 10


class MovePicker:
    """
    Итеративный выбор ходов с упорядочиванием.
    Генерирует ходы по одному в порядке убывания качества.
    """

    def __init__(
        self,
        board: Board,
        ordering: MoveOrdering,
        tt_move: Optional[Move] = None,
        depth: int = 0,
        only_captures: bool = False
    ):
        """
        Инициализировать выборщик ходов.
        
        Args:
            board: Доска
            ordering: Система упорядочивания
            tt_move: Ход из transposition table
            depth: Глубина поиска
            only_captures: Генерировать только взятия
        """
        self.board = board
        self.ordering = ordering
        self.tt_move = tt_move
        self.depth = depth
        self.only_captures = only_captures

        self.moves: list[Move] = []
        self.index = 0
        self.tt_move_done = False

        # Генерируем ходы
        self._generate_moves()

    def _generate_moves(self) -> None:
        """Сгенерировать и упорядочить ходы."""
        mg = MoveGenerator(self.board)

        if self.only_captures:
            self.moves = list(mg.generate_captures())
        else:
            self.moves = list(mg.generate_legal())

        # Упорядочиваем
        self.moves = self.ordering.order_moves(self.moves, self.tt_move, self.depth)

    def next(self) -> Optional[Move]:
        """Получить следующий лучший ход."""
        if self.index >= len(self.moves):
            return None

        move = self.moves[self.index]
        self.index += 1
        return move

    def has_next(self) -> bool:
        """Проверить, есть ли ещё ходы."""
        return self.index < len(self.moves)

    def __iter__(self):
        """Итератор по ходам."""
        return self

    def __next__(self) -> Move:
        """Следующий ход в итераторе."""
        move = self.next()
        if move is None:
            raise StopIteration
        return move
