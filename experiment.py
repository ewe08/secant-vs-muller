"""Сравнение методов секущих и Мюллера. Запуск: python3 experiment.py"""

import argparse
import math
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from time import perf_counter_ns


EPS = 1e-10
LIMIT = 100
SERIES = 9
REPEATS = 300

# Функция и отрезок, на котором выделен один корень.
PROBLEMS = [
    ("x² − 2", lambda x: x*x - 2, 1, 2),
    ("x³ − x − 2", lambda x: x**3 - x - 2, 1, 2),
    ("x⁴ − 3", lambda x: x**4 - 3, 1, 2),
    ("x⁵ + x − 1", lambda x: x**5 + x - 1, 0, 1),
    ("x⁷ − 5", lambda x: x**7 - 5, 0.5, 2),
    ("cos x − x", lambda x: math.cos(x) - x, 0, 1),
    ("sin x − 0,5", lambda x: math.sin(x) - 0.5, 0, 1.5),
    ("tan x − 2x", lambda x: math.tan(x) - 2*x, 0.8, 1.4),
    ("exp(x) − 3", lambda x: math.exp(x) - 3, 0, 2),
    ("exp(−x) − x", lambda x: math.exp(-x) - x, 0, 1),
    ("x exp(x) − 2", lambda x: x * math.exp(x) - 2, 0, 1.5),
    ("ln x + x − 2", lambda x: math.log(x) + x - 2, 0.5, 2.5),
    ("√x + x − 3", lambda x: math.sqrt(x) + x - 3, 0.5, 3),
    ("1/x − x²", lambda x: 1/x - x*x, 0.4, 2),
    ("arctan x − 1", lambda x: math.atan(x) - 1, 0, 3),
]


def secant_step(v, fv, w, fw):
    """Пересечение прямой через две точки с осью x."""
    if fw == fv:
        raise ValueError("Горизонтальная секущая")
    return w - fw * (w - v) / (fw - fv)


def muller_step(u, fu, v, fv, w, fw):
    """Шесть чисел — три пары (x, f(x)) от самой старой к новой."""
    if u == v or v == w or u == w:
        raise ValueError("Совпали узлы интерполяции")
    if fw == 0:
        return w

    # Полином Лагранжа в координате t = x − w. Коэффициенты
    # той же параболы удобно находить через разделённые разности.
    left = (fv - fu) / (v - u)
    right = (fw - fv) / (w - v)
    a = (right - left) / (w - u)
    b = right + a * (w - v)
    c = fw
    if a == 0:
        return secant_step(v, fv, w, fw)
    discriminant = b*b - 4*a*c
    if discriminant < 0:
        raise ValueError("D < 0")
    # Знак даёт больший модуль знаменателя и меньший по модулю шаг.
    denominator = b + math.copysign(math.sqrt(discriminant), b)
    if denominator == 0:
        raise ValueError("Нулевой знаменатель")
    return w - 2*c / denominator


@dataclass
class Result:
    x: float
    residual: float
    iterations: int
    calls: int
    status: str


def solve(f, nodes, step):
    """Начальные вычисления учитываются. Один новый вызов f на шаг."""
    values = []
    calls = iterations = 0
    x = residual = math.nan
    try:
        for node in nodes:
            calls += 1
            value = f(node)
            if not math.isfinite(value):
                raise ValueError("Неконечное значение функции")
            values.extend((node, value))
            x, residual = node, abs(value)
            if residual <= EPS:
                return Result(x, residual, 0, calls, "OK")

        for _ in range(LIMIT):
            candidate = step(*values)
            if not math.isfinite(candidate):
                raise ValueError("Неконечное приближение")
            if candidate == x:
                raise ValueError("Шаг округлился до нуля")
            calls += 1
            value = f(candidate)
            if not math.isfinite(value):
                raise ValueError("Неконечное значение функции")
            iterations += 1
            x, residual = candidate, abs(value)
            if residual <= EPS:
                return Result(x, residual, iterations, calls, "OK")
            values = values[2:] + [x, value]
        status = "Лимит итераций"
    except OverflowError:
        status = "Переполнение"
    except ZeroDivisionError:
        status = "Деление на ноль"
    except ValueError as error:
        status = "Вне области определения" if str(error) == "math domain error" else str(error)
    return Result(x, residual, iterations, calls, status)


def reference(f, lo, hi):
    """Независимая проверка методом бисекции вне замера времени."""
    flo = f(lo)
    if flo * f(hi) >= 0:
        raise ValueError("Нужна смена знака на концах отрезка")
    for _ in range(100):
        mid = (lo + hi) / 2
        fm = f(mid)
        if fm == 0 or mid in (lo, hi):
            return mid
        if flo * fm < 0:
            hi = mid
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2


def benchmark(f, nodes):
    runs = [(f, nodes[1:], secant_step), (f, nodes, muller_step)]
    results = [solve(*args) for args in runs]
    samples = [[], []]
    for series in range(SERIES):
        for index in ((0, 1) if series % 2 == 0 else (1, 0)):
            args = runs[index]
            start = perf_counter_ns()
            for _ in range(REPEATS):
                solve(*args)
            elapsed = perf_counter_ns() - start
            samples[index].append(elapsed / REPEATS / 1000)
    return [(result, median(times)) for result, times in zip(results, samples)]


def experiment():
    rows = []
    for name, f, lo, hi in PROBLEMS:
        root = reference(f, lo, hi)
        h = (hi - lo) / 10
        for number in range(1, 6):
            nodes = tuple(lo + i*h for i in range(2*number - 2, 2*number + 1))
            pair = benchmark(f, nodes)
            for result, _ in pair:
                if result.status == "OK" and not lo <= result.x <= hi:
                    result.status = "Другой корень"
            rows.append((name, lo, hi, root, number, nodes, pair))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step", nargs=6, type=float, metavar=("U", "FU", "V", "FV", "W", "FW"),
                        help="Один шаг Мюллера по трём точкам графика")
    args = parser.parse_args()
    if args.step:
        try:
            if not all(map(math.isfinite, args.step)):
                parser.error("Требуются конечные числа")
            answer = muller_step(*args.step)
            if not math.isfinite(answer):
                parser.error("Неконечное приближение")
            print(f"x_next = {answer:.15g}")
        except (ValueError, ArithmeticError) as error:
            parser.error(str(error))
    else:
        from report import make_report

        data = experiment()
        output = Path(__file__).with_name("report.html")
        output.write_text(make_report(data, EPS, LIMIT, SERIES, REPEATS), encoding="utf-8")
        print(f"Отчёт сохранён в {output}")
