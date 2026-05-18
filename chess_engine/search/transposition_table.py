"""
Transposition Table - таблица транспозиций для кэширования результатов поиска.
Позволяет избежать повторного анализа одинаковых позиций.
"""

from dataclasses import dataclass
from typing import Optional

from ..engine.move import Move


class EntryFlag:
    """Типы записей в таблице транспозиций."""
    EXACT = 0      # Точная оценка (alpha < value < beta)
    LOWER_BOUND = 1  # Нижняя граница (value >= beta)
    UPPER_BOUND = 2  # Верхняя граница (value <= alpha)


@dataclass
class TTEntry:
    """
    Запись в таблице транспозиций.
    
    Атрибуты:
        key: Zobrist хеш позиции
        depth: Глубина поиска
        value: Оценка позиции
        flag: Тип записи (EXACT, LOWER_BOUND, UPPER_BOUND)
        best_move: Лучший ход из этой позиции
        static_eval: Статическая оценка позиции (для истории)
    """
    key: int
    depth: int
    value: int
    flag: int
    best_move: Optional[Move]
    static_eval: Optional[int] = None


class TranspositionTable:
    """
    Таблица транспозиций с прямой адресацией.
    
    Использует Zobrist хеш для индексации.
    Размер таблицы - степень двойки для быстрого вычисления индекса.
    """

    def __init__(self, size_mb: int = 64):
        """
        Инициализировать таблицу транспозиций.
        
        Args:
            size_mb: Размер таблицы в мегабайтах
        """
        # Размер записи: 8 (key) + 1 (depth) + 4 (value) + 1 (flag) + 2 (move) + 4 (eval) = ~20 байт
        # Для простоты используем dict
        self.entries: dict[int, TTEntry] = {}
        self.size_mb = size_mb
        self.max_entries = (size_mb * 1024 * 1024) // 24  # Примерно

        # Статистика
        self.lookups = 0
        self.hits = 0
        self.collisions = 0

    def store(
        self,
        key: int,
        depth: int,
        value: int,
        flag: int,
        best_move: Optional[Move],
        static_eval: Optional[int] = None
    ) -> None:
        """
        Сохранить запись в таблицу.
        
        Args:
            key: Zobrist хеш позиции
            depth: Глубина поиска
            value: Оценка позиции
            flag: Тип записи
            best_move: Лучший ход
            static_eval: Статическая оценка
        """
        # Проверяем, есть ли уже запись с таким ключом
        existing = self.entries.get(key)

        if existing is not None:
            # Заменяем только если новая запись глубже или это точная оценка
            if depth >= existing.depth or flag == EntryFlag.EXACT:
                self.entries[key] = TTEntry(key, depth, value, flag, best_move, static_eval)
            else:
                # Сохраняем лучший ход из новой записи
                if best_move is not None:
                    self.entries[key] = TTEntry(
                        key, existing.depth, existing.value, existing.flag,
                        best_move, existing.static_eval
                    )
        else:
            # Новая запись
            if len(self.entries) >= self.max_entries:
                # Очистка при переполнении (удаляем половину записей)
                self._clear_half()

            self.entries[key] = TTEntry(key, depth, value, flag, best_move, static_eval)

    def lookup(self, key: int) -> Optional[TTEntry]:
        """
        Найти запись в таблице.
        
        Args:
            key: Zobrist хеш позиции
            
        Returns:
            Запись или None
        """
        self.lookups += 1
        entry = self.entries.get(key)
        if entry is not None:
            self.hits += 1
        return entry

    def get_best_move(self, key: int) -> Optional[Move]:
        """Получить лучший ход для позиции."""
        entry = self.lookup(key)
        if entry is not None:
            return entry.best_move
        return None

    def get_exact_value(self, key: int, depth: int) -> Optional[tuple[int, Move]]:
        """
        Получить точное значение, если доступно.
        
        Args:
            key: Zobrist хеш
            depth: Требуемая глубина
            
        Returns:
            (value, best_move) или None
        """
        entry = self.lookup(key)
        if entry is not None and entry.depth >= depth and entry.flag == EntryFlag.EXACT:
            return (entry.value, entry.best_move)
        return None

    def get_alpha_beta_hint(
        self,
        key: int,
        depth: int,
        alpha: int,
        beta: int
    ) -> Optional[tuple[int, int, int, Optional[Move]]]:
        """
        Получить подсказку для alpha-beta из таблицы.
        
        Args:
            key: Zobrist хеш
            depth: Требуемая глубина
            alpha: Текущая alpha
            beta: Текущая beta
            
        Returns:
            (new_alpha, new_beta, value, best_move) или None если нужно искать
        """
        entry = self.lookup(key)
        if entry is None or entry.depth < depth:
            return None

        # Используем сохранённое значение
        if entry.flag == EntryFlag.EXACT:
            return (entry.value, entry.value, entry.value, entry.best_move)
        elif entry.flag == EntryFlag.LOWER_BOUND:
            # Значение >= beta, можем поднять alpha
            if entry.value >= beta:
                return (max(alpha, entry.value), beta, entry.value, entry.best_move)
        elif entry.flag == EntryFlag.UPPER_BOUND:
            # Значение <= alpha, можем опустить beta
            if entry.value <= alpha:
                return (alpha, min(beta, entry.value), entry.value, entry.best_move)

        return None

    def _clear_half(self) -> None:
        """Очистить половину таблицы (удаляем записи с меньшей глубиной)."""
        if not self.entries:
            return

        # Сортируем по глубине и удаляем половину с меньшей глубиной
        sorted_entries = sorted(self.entries.items(), key=lambda x: x[1].depth)
        to_remove = len(sorted_entries) // 2

        for i in range(to_remove):
            del self.entries[sorted_entries[i][0]]

    def clear(self) -> None:
        """Очистить всю таблицу."""
        self.entries.clear()
        self.lookups = 0
        self.hits = 0
        self.collisions = 0

    def get_statistics(self) -> dict:
        """Получить статистику использования таблицы."""
        hit_rate = self.hits / self.lookups if self.lookups > 0 else 0
        return {
            'entries': len(self.entries),
            'max_entries': self.max_entries,
            'lookups': self.lookups,
            'hits': self.hits,
            'hit_rate': hit_rate,
            'size_mb': self.size_mb,
        }

    def __len__(self) -> int:
        """Количество записей в таблице."""
        return len(self.entries)

    def __contains__(self, key: int) -> bool:
        """Проверить наличие ключа в таблице."""
        return key in self.entries
