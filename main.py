
# -*- coding: utf-8 -*-
"""
Лабораторная работа №6
Тема: Алгоритмы сортировки и бинарного поиска
Вариант N = 34
"""

from random import Random
from time import perf_counter

SEED = 34  # номер варианта — используется как seed для воспроизводимости

# ---------- 6.1. Сортировка вставками ----------
def insertion_sort(values):
    """Возвращает НОВЫЙ список, отсортированный по возрастанию.
    Исходный список не изменяется."""
    result = values[:]
    for i in range(1, len(result)):
        key = result[i]
        j = i - 1
        while j >= 0 and result[j] > key:
            result[j + 1] = result[j]
            j -= 1
        result[j + 1] = key
    return result


# ---------- 6.2. Бинарный поиск ----------
def binary_search(sorted_values, target):
    """Возвращает индекс target в отсортированном списке или -1."""
    left, right = 0, len(sorted_values) - 1
    while left <= right:
        middle = (left + right) // 2
        value = sorted_values[middle]
        if value == target:
            return middle
        if value < target:
            left = middle + 1
        else:
            right = middle - 1
    return -1


# ---------- 7.1. Трассировка бинарного поиска ----------
def binary_search_trace(a, target, verbose=True):
    left, right = 0, len(a) - 1
    step = 0
    while left <= right:
        middle = (left + right) // 2
        if verbose:
            print(f"  шаг {step}: left={left}, middle={middle}, "
                  f"right={right}, a[middle]={a[middle]}")
        if a[middle] == target:
            return middle
        if a[middle] < target:
            left = middle + 1
        else:
            right = middle - 1
        step += 1
    if verbose:
        print(f"  не найдено (left={left}, right={right})")
    return -1


# ---------- 7.2. Линейный поиск для сравнения ----------
def linear_search(values, target):
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1


# ---------- 7.3. lower_bound / upper_bound ----------
def lower_bound(a, target):
    """Индекс первого элемента, не меньшего target (>= target)."""
    left, right = 0, len(a)
    while left < right:
        middle = (left + right) // 2
        if a[middle] < target:
            left = middle + 1
        else:
            right = middle
    return left


def upper_bound(a, target):
    """Индекс первого элемента, строго большего target (> target)."""
    left, right = 0, len(a)
    while left < right:
        middle = (left + right) // 2
        if a[middle] <= target:
            left = middle + 1
        else:
            right = middle
    return left


# ---------- 6.3. Контрольные тесты ----------
def check_algorithms():
    tests = [
        [7], [3, 1, 2], [1, 2, 3], [3, 2, 1],
        [5, 1, 5, 2, 5], [-2, 0, -1, 4], [],
    ]
    for data in tests:
        original_copy = data[:]
        expected = sorted(data)
        actual = insertion_sort(data)
        assert actual == expected, f"sort fail: {data}"
        assert data == original_copy, f"исходный список изменён: {data}"

    data = [-10, -3, 0, 4, 4, 9, 20]
    assert binary_search(data, -10) != -1
    assert binary_search(data, 4) != -1
    assert binary_search(data, 100) == -1
    assert binary_search([], 5) == -1

    # lower_bound / upper_bound
    a = [1, 2, 2, 2, 5, 8]
    assert lower_bound(a, 2) == 1
    assert upper_bound(a, 2) == 4
    assert lower_bound(a, 3) == 4
    assert upper_bound(a, 3) == 4
    assert lower_bound(a, 9) == 6
    assert upper_bound(a, 9) == 6

    print("Контрольные тесты пройдены ✔")


# ---------- 7.1 демонстрация трассировки ----------
def trace_demo():
    print("\n--- Трассировка бинарного поиска ---")
    arr = [3, 8, 12, 17, 21, 25, 30]
    print(f"Массив: {arr}")
    print("Поиск 21:")
    idx = binary_search_trace(arr, 21)
    print(f"Результат: {idx}\n")
    print("Поиск 20 (отсутствует):")
    idx = binary_search_trace(arr, 20)
    print(f"Результат: {idx}\n")


# ---------- 8. Замеры производительности ----------
def benchmark():
    rng = Random(SEED)

    print("N; insertion_sort_ms; sorted_ms; binary_1000_ms; "
          "linear_1000_ms")
    for n in (100, 1000, 5000, 10000):
        data = [rng.randint(-10**6, 10**6) for _ in range(n)]

        # --- сортировка вставками ---
        start = perf_counter()
        ordered = insertion_sort(data)
        insertion_ms = (perf_counter() - start) * 1000

        # --- встроенная сортировка (эталон) ---
        start = perf_counter()
        sorted(data)
        builtin_ms = (perf_counter() - start) * 1000

        # --- 1000 бинарных поисков ---
        queries = [rng.choice(ordered) for _ in range(1000)]
        start = perf_counter()
        for t in queries:
            binary_search(ordered, t)
        bin_ms = (perf_counter() - start) * 1000

        # --- 1000 линейных поисков (для наглядности) ---
        # для N=10000 может быть медленно, но терпимо (~10^7 операций)
        start = perf_counter()
        for t in queries:
            linear_search(ordered, t)
        lin_ms = (perf_counter() - start) * 1000

        print(f"{n}; {insertion_ms:.3f}; {builtin_ms:.3f}; "
              f"{bin_ms:.3f}; {lin_ms:.3f}")


# ---------- Сравнение поведения на разных типах данных ----------
def benchmark_data_types():
    print("\n--- Поведение insertion_sort на разных наборах ---")
    print("N; тип; insertion_sort_ms")
    rng = Random(SEED)
    for n in (1000, 5000, 10000):
        random_data = [rng.randint(-10**6, 10**6) for _ in range(n)]
        sorted_data = list(range(n))
        reversed_data = list(range(n, 0, -1))

        for name, arr in (("случайный", random_data),
                          ("отсортированный", sorted_data),
                          ("обратный", reversed_data)):
            t = []
            for _ in range(3):
                start = perf_counter()
                insertion_sort(arr)
                t.append((perf_counter() - start) * 1000)
            print(f"{n}; {name}; {min(t):.3f} (min из 3)")


# ---------- main ----------
if __name__ == "__main__":
    print(f"=== Лабораторная работа №6, вариант N={SEED} ===\n")
    check_algorithms()
    trace_demo()
    benchmark()
    benchmark_data_types()
    print("\nГотово.")