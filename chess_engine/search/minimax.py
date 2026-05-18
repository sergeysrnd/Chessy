"""
Minimax алгоритм с Alpha-Beta отсечением и Negamax формулировкой.
Основной поисковый алгоритм шахматного движка.
"""

from typing import Optional, Tuple

from ..engine.constants import Color, Piece, get_piece_color
from ..engine.board import Board
from ..engine.move import Move
from ..engine.move_generator import MoveGenerator
from .transposition_table import TranspositionTable, EntryFlag
from .move_ordering import MoveOrdering, MovePicker


# Специальные значения оценки
MATE_SCORE: int = 100000
MAX_SCORE: int = 99999
MIN_SCORE: int = -99999


class Searcher:
    """
    Поисковый движок с Negamax + Alpha-Beta.
    
    Особенности:
    - Negamax формулировка (упрощает код)
    - Alpha-Beta отсечение
    - Quiescence search (для избежания horizon effect)
    - Transposition table
    - Move ordering
    - Killer moves
    - History heuristic
    """

    def __init__(
        self,
        board: Board,
        tt: TranspositionTable,
        ordering: Optional[MoveOrdering] = None
    ):
        """
        Инициализировать поисковик.
        
        Args:
            board: Доска
            tt: Таблица транспозиций
            ordering: Система упорядочивания ходов
        """
        self.board = board
        self.tt = tt
        self.ordering = ordering or MoveOrdering(board)

        # Статистика
        self.nodes_searched = 0
        self.quiescence_nodes = 0

        # Ограничения поиска
        self.max_nodes = 1000000
        self.stop_search = False

    def search(
        self,
        depth: int,
        alpha: int = MIN_SCORE,
        beta: int = MAX_SCORE,
        ply: int = 0
    ) -> Tuple[int, Optional[Move]]:
        """
        Negamax поиск с Alpha-Beta отсечением.
        
        Args:
            depth: Оставшаяся глубина поиска
            alpha: Нижняя граница
            beta: Верхняя граница
            ply: Текущий ply (глубина от корня)
            
        Returns:
            (оценка, лучший ход)
        """
        # Проверка на остановку
        if self.stop_search or self.nodes_searched >= self.max_nodes:
            return (0, None)

        self.nodes_searched += 1

        # Проверка на окончание игры
        is_check = self.board.is_in_check(self.board.side_to_move)

        if depth == 0:
            # Переходим в quiescence search
            return (self._quiescence(alpha, beta, ply), None)

        # Проверка transposition table
        tt_entry = self.tt.lookup(self.board.zobrist_key)
        tt_move = tt_entry.best_move if tt_entry else None

        if tt_entry and tt_entry.depth >= depth:
            # Можем использовать сохранённое значение
            if tt_entry.flag == EntryFlag.EXACT:
                return (tt_entry.value, tt_entry.best_move)
            elif tt_entry.flag == EntryFlag.LOWER_BOUND:
                if tt_entry.value >= beta:
                    return (tt_entry.value, tt_entry.best_move)
            elif tt_entry.flag == EntryFlag.UPPER_BOUND:
                if tt_entry.value <= alpha:
                    return (tt_entry.value, tt_entry.best_move)

        # Генерация ходов
        mg = MoveGenerator(self.board)
        moves = list(mg.generate_legal())

        if not moves:
            # Нет ходов - мат или пат
            if is_check:
                return (-MATE_SCORE + ply, None)  # Мат
            else:
                return (0, None)  # Пат

        # Упорядочивание ходов
        moves = self.ordering.order_moves(moves, tt_move, depth)

        # Добавляем killer moves для этой глубины
        self.ordering.add_killer_depth(depth)

        best_move = None
        best_score = MIN_SCORE
        original_alpha = alpha

        # Поиск по всем ходам
        for move in moves:
            # Делаем ход
            if not self.board.make_move(move):
                continue

            # Рекурсивный поиск
            score, _ = self.search(depth - 1, -beta, -alpha, ply + 1)
            score = -score  # Negamax

            # Отменяем ход
            self.board.unmake_move(move)

            # Проверка на остановку
            if self.stop_search:
                return (0, None)

            # Alpha-Beta отсечение
            if score > best_score:
                best_score = score
                best_move = move

                if score > alpha:
                    alpha = score

                if alpha >= beta:
                    # Beta отсечение
                    self.ordering.update_history(move, depth, True)
                    self.ordering.add_killer_move(move, depth)
                    break

        # Обновляем историю для тихих ходов
        if best_move and best_score <= original_alpha:
            self.ordering.update_history(best_move, depth, False)

        # Сохраняем в transposition table
        if not self.stop_search:
            if best_score <= original_alpha:
                flag = EntryFlag.UPPER_BOUND
            elif best_score >= beta:
                flag = EntryFlag.LOWER_BOUND
            else:
                flag = EntryFlag.EXACT

            self.tt.store(
                self.board.zobrist_key,
                depth,
                best_score,
                flag,
                best_move
            )

        return (best_score, best_move)

    def _quiescence(
        self,
        alpha: int,
        beta: int,
        ply: int
    ) -> int:
        """
        Quiescence search - поиск только взятий для стабильной оценки.
        
        Избегает horizon effect, продолжая поиск на "неспокойных" позициях.
        
        Args:
            alpha: Нижняя граница
            beta: Верхняя граница
            ply: Текущий ply
            
        Returns:
            Оценка позиции
        """
        # Проверка на остановку
        if self.stop_search or self.quiescence_nodes >= self.max_nodes:
            return alpha

        self.quiescence_nodes += 1

        # Статическая оценка
        stand_pat = self._static_eval()

        if stand_pat >= beta:
            return beta

        if alpha < stand_pat:
            alpha = stand_pat

        # Генерируем только взятия
        mg = MoveGenerator(self.board)
        captures = list(mg.generate_captures())

        # Упорядочиваем взятия (MVV-LVA)
        captures = self.ordering.order_moves(captures, depth=ply)

        for move in captures:
            # SEE - отбрасываем заведомо плохие взятия
            see_score = self.ordering.get_see_score(move)
            if see_score < 0:
                continue

            # Делаем ход
            if not self.board.make_move(move):
                continue

            # Рекурсивный поиск
            score = -self._quiescence(-beta, -alpha, ply + 1)

            # Отменяем ход
            self.board.unmake_move(move)

            if self.stop_search:
                return alpha

            if score >= beta:
                return beta

            if score > alpha:
                alpha = score

        return alpha

    def _static_eval(self) -> int:
        """
        Статическая оценка текущей позиции.
        
        Returns:
            Оценка с точки зрения стороны хода
        """
        from ..evaluation.evaluation import evaluate_board

        score = evaluate_board(self.board)

        # Возвращаем с точки зрения стороны хода
        if self.board.side_to_move == Color.WHITE:
            return score
        else:
            return -score

    def reset_statistics(self) -> None:
        """Сбросить статистику поиска."""
        self.nodes_searched = 0
        self.quiescence_nodes = 0
        self.stop_search = False

    def get_statistics(self) -> dict:
        """Получить статистику поиска."""
        return {
            'nodes': self.nodes_searched,
            'quiescence_nodes': self.quiescence_nodes,
            'total_nodes': self.nodes_searched + self.quiescence_nodes,
        }
