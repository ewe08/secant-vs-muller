"""Оформление результатов эксперимента в автономный HTML-отчёт."""

import platform
from html import escape
from pathlib import Path
from statistics import mean, median
from string import Template


def fmt(x, digits=2):
    return f"{x:.{digits}f}".replace(".", ",")


def compact(x):
    return f"{x:.6g}".replace(".", ",")


def scientific(x):
    if x == 0:
        return "0"
    mantissa, power = f"{x:.1e}".split("e")
    return f"{mantissa.replace('.', ',')}·10<sup>{int(power)}</sup>"


def common(rows):
    return [pair for *_, pair in rows if all(r.status == "OK" for r, _ in pair)]


def stats(pairs, index):
    side = [pair[index] for pair in pairs]
    iterations = [r.iterations for r, _ in side]
    return (mean(iterations), median(iterations), mean(r.calls for r, _ in side),
            mean(time for _, time in side), median(time for _, time in side))


def overview(rows, pairs):
    columns = [stats(pairs, i) for i in range(2)]
    labels = ["Итерации, среднее", "Итерации, медиана", "Вызовы функции, среднее",
              "Время, мкс, среднее", "Время, мкс, медиана"]
    lines = []
    for label, (first, second) in zip(labels, zip(*columns)):
        lines.append(f"<tr><td>{label}</td><td>{fmt(first)}</td><td>{fmt(second)}</td></tr>")
    wins = [sum(pair[i][0].status == "OK" for *_, pair in rows) for i in range(2)]
    return (f"<tr><td>Найден заданный корень, все опыты</td><td>{wins[0]} из {len(rows)}</td>"
            f"<td>{wins[1]} из {len(rows)}</td></tr>" + "".join(lines))


def by_start(rows):
    items = []
    for number in range(1, 6):
        pairs = common([row for row in rows if row[4] == number])
        bars = []
        for i in range(2):
            value = stats(pairs, i)[0]
            bars.append(f'<div><i style="width:{value * 10:.3f}%"></i>{fmt(value)}</div>')
        items.append(f'<div class="group"><span>{number*20}%</span><div>{"".join(bars)}</div>'
                     f'<small>{len(pairs)} пар</small></div>')
    return "".join(items)


def function_stats(rows):
    for offset in range(0, len(rows), 5):
        group = rows[offset:offset+5]
        name, lo, hi, root = group[0][:4]
        pairs = common(group)
        a, b = [stats(pairs, i) for i in range(2)]
        yield name, lo, hi, root, len(pairs), a, b


def summary(rows):
    lines = []
    for name, lo, hi, root, count, a, b in function_stats(rows):
        values = [name, f"[{compact(lo)} ; {compact(hi)}]", fmt(root, 8), str(count),
                  fmt(a[0]), fmt(b[0]), fmt(a[3]), fmt(b[3])]
        lines.append("<tr>" + "".join(f"<td>{v}</td>" for v in values) + "</tr>")
    return "".join(lines)


def function_chart(functions):
    # У числа шагов и времени разные шкалы, у обоих методов одна точка отсчёта.
    metrics = (0, 3)
    maxima = {i: max(max(a[i], b[i]) for *_, a, b in functions) for i in metrics}
    lines = []
    for name, *_, a, b in functions:
        cells = []
        for i in metrics:
            bars = []
            for value in (a[i], b[i]):
                width = 100 * value / maxima[i]
                bars.append(f'<div><i style="width:{width:.2f}%"></i><span>{fmt(value)}</span></div>')
            cells.append(f'<td>{"".join(bars)}</td>')
        lines.append(f'<tr><td>{escape(name)}</td>{"".join(cells)}</tr>')
    return "".join(lines)


def detail_pages(rows):
    pages = []
    for offset in range(0, len(rows), 25):
        lines = []
        for name, lo, hi, root, number, nodes, pair in rows[offset:offset+25]:
            if number == 1:
                lines.append(f'<tr class="sub"><th colspan="10">{name} = 0'
                             f'　·　α ≈ {fmt(root, 11)}　·　h = {compact((hi-lo)/10)}</th></tr>')
            cells = [str(number), " / ".join(map(compact, nodes))]
            for result, time in pair:
                status = escape(result.status)
                point = fmt(result.x, 10)
                if result.status == "Другой корень":
                    point = '<b class="fail">≈ 0 *</b>'
                elif result.status != "OK":
                    point = f'<b class="fail">{status}</b>'
                residual = scientific(result.residual) if result.status in ("OK", "Другой корень") else "—"
                cells.extend([point, residual, str(result.iterations), fmt(time)])
            lines.append("<tr>" + "".join(f"<td>{v}</td>" for v in cells) + "</tr>")
        pages.append(f"""
        <section class="detail" id="d{offset//25+1}">
        <header>Математическое моделирование <span>Протокол расчётов　/　{offset//25+1} из 3</span></header>
        <h2>Опыты {offset+1}–{offset+25}</h2>
        <p>Узлы указаны от старого к новому. Секущая использует два последних.
        В каждой группе столбцов приведены приближение, невязка, число шагов и время в мкс.</p>
        <div class="scroll"><table><thead>
        <tr><th colspan="2">Старт</th><th colspan="4" class="s">Секущие</th><th colspan="4" class="m">Мюллер</th></tr>
        <tr><th>№</th><th>u / v / w</th><th>x</th><th>|f(x)|</th><th>k</th><th>мкс</th>
        <th>x</th><th>|f(x)|</th><th>k</th><th>мкс</th></tr></thead>
        <tbody>{''.join(lines)}</tbody></table></div>
        <footer>D &lt; 0 означает остановку до получения нового действительного приближения.
        Звёздочкой отмечен корень вне отрезка. Невязки вычислены до округления x.</footer>
        </section>""")
    return "".join(pages)


def make_report(rows, eps, limit, series, repeats):
    pairs = common(rows)
    a, b = [stats(pairs, i) for i in range(2)]
    faster = "секущих" if a[3] < b[3] else "Мюллера"
    less = sum(right.iterations < left.iterations for (left, _), (right, _) in pairs)
    max_error = max(abs(r.x - root) for _, _, _, root, _, _, pair in rows
                    for r, _ in pair if r.status == "OK")
    template = Template(Path(__file__).with_name("template.html").read_text(encoding="utf-8"))
    return template.substitute(
        count=len(pairs), overview=overview(rows, pairs), chart=by_start(rows),
        functions=summary(rows), comparison=function_chart(list(function_stats(rows))),
        details=detail_pages(rows),
        saved=fmt(100 * (1 - b[0]/a[0]), 1), faster=faster, less=less,
        ties=sum(left.iterations == right.iterations for (left, _), (right, _) in pairs),
        negative=sum(pair[1][0].status == "D < 0" for *_, pair in rows),
        max_error=scientific(max_error),
        eps=scientific(eps), limit=limit, series=series, repeats=repeats,
        system=f"Python {platform.python_version()}, {platform.system()} {platform.machine()}")
