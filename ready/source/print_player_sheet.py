"""Generate the handwritten player sheet for all current table sizes."""
import argparse
from pathlib import Path

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

OUTPUT = Path(__file__).resolve().parents[1] / "print/player_sheet_universal_A4.pdf"


def draw_sheet(output, font_dir):
    pdfmetrics.registerFont(TTFont("Sheet", str(font_dir / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("SheetBold", str(font_dir / "DejaVuSans-Bold.ttf")))
    page = canvas.Canvas(str(output), pagesize=landscape(A4), invariant=True)
    page.setTitle("Пир четырёх печатей - универсальный лист игрока")

    def text(x, y, label, size=8.6, bold=False, centered=False):
        page.setFont("SheetBold" if bold else "Sheet", size)
        page.setFillGray(0)
        draw = page.drawCentredString if centered else page.drawString
        draw(x * mm, y * mm, label)

    def line(x1, y1, x2, y2, weight=0.38):
        page.setStrokeGray(0)
        page.setLineWidth(weight)
        page.line(x1 * mm, y1 * mm, x2 * mm, y2 * mm)

    def grid(x, top, widths, headings, rows, height, header=7):
        edges = [x]
        for width in widths:
            edges.append(edges[-1] + width)
        body = top - header
        bottom = body - len(rows) * height
        for edge in edges:
            line(edge, top, edge, bottom)
        line(x, top, edges[-1], top, 0.65)
        line(x, body, edges[-1], body, 0.65)
        for left, right, heading in zip(edges, edges[1:], headings):
            lines = heading.split("\n")
            baseline = top - (header + 2.7) / 2 + (len(lines) - 1) * 1.55
            for index, label in enumerate(lines):
                assert pdfmetrics.stringWidth(label, "SheetBold", 8) < (right - left - 1) * mm, label
                text((left + right) / 2, baseline - index * 3.1, label, 8, bold=True, centered=True)
        for i, label in enumerate(rows, start=1):
            row_bottom = body - i * height
            if label:
                text(x + 1.35, row_bottom + (height - 2.7) / 2, label)
            line(x, row_bottom, edges[-1], row_bottom)
        return bottom

    left, right = 9, 183
    text(left, 194, "ПИР ЧЕТЫРЁХ ПЕЧАТЕЙ", 17, bold=True)
    text(left, 188, "ЛИЧНЫЙ ЛИСТ ИГРОКА", 8.3, bold=True)
    text(107, 194, "Код сценария", 9)
    line(131, 194, 174, 194)
    text(183, 194, "Игрок №", 9)
    line(199, 194, 213, 194)
    text(222, 194, "Печать", 9)
    line(235, 194, 288, 194)
    line(9, 184, 288, 184, 0.75)

    text(left, 177, "Подачи и торги", 12, bold=True)
    text(left, 172, "Запишите номера победителей. Кто ел, отметьте после записи тайных эффектов.", 8.15)
    widths = [7, 31, 17, 33.2, 19, *([5.6] * 8), 17]
    guest_start = left + sum(widths[:5])
    guest_end = guest_start + sum(widths[5:13])
    line(guest_start, 164, guest_start, 169)
    line(guest_end, 164, guest_end, 169)
    line(guest_start, 169, guest_end, 169)
    text((guest_start + guest_end) / 2, 165.5, "Кто ел", 8, bold=True, centered=True)
    line(guest_end, 169, 178, 169)
    line(178, 164, 178, 169)
    text((guest_end + 178) / 2, 165.5, "Финал", 8, bold=True, centered=True)
    grid(
        left, 164, widths,
        ["№", "Блюдо", "Мои\nставки", "Победители / цены", "Мой\nэффект", *"ABCDEFGH", "Итог\nблюда"],
        [str(number) for number in range(1, 16)], 9.25, header=9.5,
    )
    text(left, 9.4, "Эффект +1 / −1 / 0. В финале сложите эффекты блюда и прибавьте сумму каждому, кто ел.", 8.25)

    text(right, 177, "Роли заказа", 12, bold=True)
    roles = ["Наниматель", "Главная цель", "Первая второстепенная цель", "Вторая второстепенная цель", "Союзник нанимателя"]
    grid(right, 172, [49, 20, 22, 14], ["Роль", "Версии\n(буквы)", "Примета\nи подача", "Гость"], roles, 7.35, header=9)

    text(right, 122, "Гости", 12, bold=True)
    grid(right, 118, [12, 28, 49, 16], ["Буква", "Имя", "Наблюдения", "Итог\nгостя"], list("ABCDEFGH"), 6.3, header=9)

    text(right, 53.5, "Повороты и заметки", 12, bold=True)
    grid(right, 49.5, [18, 87], ["Перед №", "Что изменилось / какое письмо открыть"], [""] * 3, 6.7)
    text(right, 17, "Свободная заметка", 8.6, bold=True)
    line(right + 34, 16.65, 288, 16.65)
    line(right, 9, 288, 9)

    page.showPage()
    page.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-dir", type=Path, default=Path("/usr/share/fonts/truetype/dejavu"))
    args = parser.parse_args()
    draw_sheet(OUTPUT, args.font_dir)


if __name__ == "__main__":
    main()
