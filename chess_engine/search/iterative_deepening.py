"""
Iterative Deepening - итеративное углубление поиска.
Позволяет искать на всё большую глубину с возможностью остановки по времени.
"""

import time
from dataclasses import dataclass
from typing import Optional

from ..engine.board import Board
from ..engine.move import Move
from .transposition_table import TranspositionTable
from .move_ordering import MoveOrdering
from .minimax import Searcher, MATE_SCORE


@dataclass
class SearchInfo:
    """
    Информация о поиске.
    
    Атрибуты:
        depth: Текущая глубина
        score: Оценка
        best_move: Лучший ход
        nodes: Количество просмотренных узлов
        time_ms: Время поиска в миллисекундах
        nps: Узлов в секунду
        pv: Principal variation (лучшие ходы)
        is_mate: True если найден мат
    """
    depth: int
    score: int
    best_move: Optional[Move]
    nodes: int
    time_ms: float
    nps: float
    pv: list[Move]
    is_mate: bool = False

    def __str__(self) -> str:
        """Строковое представление для вывода."""
        if self.is_mate:
            mate_in = (MATE_SCORE - abs(self.score)) // 2 + 1
            sign = '-' if self.score < 0 else ''
            score_str = f"#{sign}{mate_in}"
        else:
            score_str = f"{self.score / 100:.2f}"

        pv_str = ' '.join(move.to_uci() for move in self.pv[:5])

        return (
            f"info depth {self.depth} score {score_str} "
            f"nodes {self.nodes} time {int(self.time_ms)} "
            f"nps {int(self.nps)} pv {pv_str}"
        )


class IterativeDeepeningSearcher:
    """
    Поисковик с итеративным углублением.
    
    Последовательно увеличивает глубину поиска, используя
    результаты предыдущих итераций для улучшения move ordering.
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

        # Параметры поиска
        self.start_time: float = 0
        self.time_limit_ms: float = 5000
        self.max_depth: int = 100

        # Результаты
        self.best_move: Optional[Move] = None
        self.best_score: int = 0
        self.current_depth: int = 0

    def search(
        self,
        time_limit_ms: float = 5000,
        max_depth: int = 100,
        start_depth: int = 1,
        verbose: bool = True
    ) -> Optional[Move]:
        """
        Поиск с итеративным углублением.
        
        Args:
            time_limit_ms: Лимит времени в миллисекундах
            max_depth: Максимальная глубина
            start_depth: Начальная глубина
            
        Returns:
            Лучший найденный ход
        """
        self.start_time = time.time() * 1000
        self.time_limit_ms = time_limit_ms
        self.max_depth = max_depth

        self.best_move = None
        self.best_score = 0
        self.current_depth = start_depth

        searcher = Searcher(self.board, self.tt, self.ordering)

        last_completed_depth = 0

        # Итеративное углубление
        for depth in range(start_depth, max_depth + 1):
            # Проверка времени
            if self._time_elapsed() > self.time_limit_ms * 0.9:
                break

            self.current_depth = depth
            searcher.reset_statistics()

            # Поиск на текущей глубине
            score, move = searcher.search(depth, -MATE_SCORE, MATE_SCORE)

            # Проверка времени после поиска
            elapsed = self._time_elapsed()

            if move is not None:
                self.best_move = move
                self.best_score = score
                last_completed_depth = depth

                if verbose:
                    info = self._create_search_info(depth, score, move, searcher)
                    print(info)

                # Проверка на мат - можно остановиться раньше
                if abs(score) >= MATE_SCORE - 100:
                    break

            # Проверка на остановку по времени
            if elapsed > self.time_limit_ms:
                break

        return self.best_move

    def search_fixed_depth(
        self,
        depth: int,
        verbose: bool = True
    ) -> tuple[Optional[Move], int]:
        """
        Поиск на фиксированную глубину.
        
        Args:
            depth: Глубина поиска
            verbose: Выводить информацию
            
        Returns:
            (лучший ход, оценка)
        """
        self.start_time = time.time() * 1000
        self.max_depth = depth

        searcher = Searcher(self.board, self.tt, self.ordering)
        searcher.max_nodes = 10000000  # Большой лимит узлов

        score, move = searcher.search(depth, -MATE_SCORE, MATE_SCORE)

        self.best_move = move
        self.best_score = score

        if verbose:
            info = self._create_search_info(depth, score, move, searcher)
            print(info)

        return (move, score)

    def _time_elapsed(self) -> float:
        """Получить прошедшее время в миллисекундах."""
        return time.time() * 1000 - self.start_time

    def _create_search_info(
        self,
        depth: int,
        score: int,
        move: Move,
        searcher: Searcher
    ) -> SearchInfo:
        """Создать информацию о поиске."""
        elapsed = self._time_elapsed()
        stats = searcher.get_statistics()
        total_nodes = stats['total_nodes']
        nps = (total_nodes / elapsed * 1000) if elapsed > 0 else 0

        # Получаем PV
        pv = self._get_pv(depth)

        is_mate = abs(score) >= MATE_SCORE - 100

        return SearchInfo(
            depth=depth,
            score=score,
            best_move=move,
            nodes=total_nodes,
            time_ms=elapsed,
            nps=nps,
            pv=pv,
            is_mate=is_mate
        )

    def _get_pv(self, depth: int) -> list[Move]:
        """
        Получить Principal Variation - лучшие ходы из TT.
        
        Args:
            depth: Глубина для поиска PV
            
        Returns:
            Список ходов PV
        """
        pv = []
        board_copy = Board(self.board.get_fen())
        seen_positions = set()

        for _ in range(depth):
            zobrist = board_copy.zobrist_key

            if zobrist in seen_positions:
                break
            seen_positions.add(zobrist)

            entry = self.tt.lookup(zobrist)
            if entry is None or entry.best_move is None:
                break

            move = entry.best_move

            # Проверяем легальность хода
            if not board_copy.make_move(move):
                break

            board_copy.unmake_move(move)
            pv.append(move)

            # Делаем ход для продолжения PV
            board_copy.make_move(move)

        return pv

    def get_last_search_info(self) -> Optional[SearchInfo]:
        """Получить информацию о последнем поиске."""
        if self.best_move is None:
            return None

        elapsed = self._time_elapsed()
        nps = 0

        return SearchInfo(
            depth=self.current_depth,
            score=self.best_score,
            best_move=self.best_move,
            nodes=0,
            time_ms=elapsed,
            nps=nps,
            pv=[self.best_move]
        )

    def reset(self) -> None:
        """Сбросить состояние поисковика."""
        self.best_move = None
        self.best_score = 0
        self.current_depth = 0
        self.tt.clear()
        self.ordering = MoveOrdering(self.board)


class ChessAI:
    """
    Шахматный ИИ - высокоуровневый интерфейс для поиска ходов.
    """

    def __init__(self, board: Board, search_time_ms: float = 3000):
        """
        Инициализировать ИИ.
        
        Args:
            board: Доска
            search_time_ms: Время на поиск хода в миллисекундах
        """
        self.board = board
        self.search_time_ms = search_time_ms

        # Компоненты
        self.tt = TranspositionTable(size_mb=64)
        self.ordering = MoveOrdering(board)
        self.searcher = IterativeDeepeningSearcher(board, self.tt, self.ordering)

    def set_search_time(self, time_ms: float) -> None:
        """Установить время поиска."""
        self.search_time_ms = time_ms

    def get_best_move(self) -> Optional[Move]:
        """
        Получить лучший ход для текущей позиции.
        
        Returns:
            Лучший ход или None если нет ходов
        """
        return self.searcher.search(
            time_limit_ms=self.search_time_ms,
            max_depth=50
        )

    def get_best_move_fixed_depth(self, depth: int = 4) -> tuple[Optional[Move], int]:
        """
        Получить лучший ход на фиксированную глубину.
        
        Args:
            depth: Глубина поиска
            
        Returns:
            (ход, оценка)
        """
        return self.searcher.search_fixed_depth(depth)

    def reset(self) -> None:
        """Сбросить ИИ для новой игры."""
        self.tt.clear()
        self.ordering = MoveOrdering(self.board)
        self.searcher = IterativeDeepeningSearcher(self.board, self.tt, self.ordering)

    def analyze_position(self, depth: int = 4) -> SearchInfo:
        """
        Проанализировать позицию без совершения хода.
        
        Args:
            depth: Глубина анализа
            
        Returns:
            Информация об анализе
        """
        self.searcher.search_fixed_depth(depth, verbose=False)
        info = self.searcher.get_last_search_info()
        return info or SearchInfo(
            depth=depth,
            score=0,
            best_move=None,
            nodes=0,
            time_ms=0,
            nps=0,
            pv=[]
        )
