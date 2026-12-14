"""Generate the single-page A4 player sheet for handwriting."""
import argparse
from pathlib import Path

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

OUTPUT = Path(__file__).resolve().parents[1] / "print/player_sheet_role_notes_A4.pdf"


def draw_sheet(output, font_dir):
    pdfmetrics.registerFont(TTFont("Sheet", str(font_dir / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("SheetBold", str(font_dir / "DejaVuSans-Bold.ttf")))
    page = canvas.Canvas(str(output), pagesize=landscape(A4), invariant=True)
    page.setTitle("Пир четырёх печатей - лист игрока с подсказками по ролям")

    def text(x, y, label, size=9, bold=False, centered=False):
        page.setFont("SheetBold" if bold else "Sheet", size)
        page.setFillGray(0)
        draw = page.drawCentredString if centered else page.drawString
        draw(x * mm, y * mm, label)

    def line(x1, y1, x2, y2, weight=0.4, gray=0):
        page.setStrokeGray(gray)
        page.setLineWidth(weight)
        page.line(x1 * mm, y1 * mm, x2 * mm, y2 * mm)

    def fill(left, top, right, bottom, gray):
        page.setFillGray(gray)
        page.rect(left * mm, bottom * mm, (right - left) * mm, (top - bottom) * mm, fill=1, stroke=0)

    def centered(label, left, right, top, height, size=9, bold=True):
        labels = label.split("\n")
        baseline = top - height / 2 - size / (3 * mm) + (len(labels) - 1) * 1.65
        font = "SheetBold" if bold else "Sheet"
        for row, value in enumerate(labels):
            assert pdfmetrics.stringWidth(value, font, size) < (right - left - 1.5) * mm, value
            text((left + right) / 2, baseline - row * 3.3, value, size, bold, centered=True)

    def grid(left, top, widths, headings, labels, row_height, header_height=0):
        edges = [left]
        for width in widths:
            edges.append(edges[-1] + width)
        right = edges[-1]
        body_top = top - header_height
        bottom = body_top - row_height * len(labels)
        if headings:
            fill(left, top, right, body_top, 0.94)
            for x1, x2, heading in zip(edges, edges[1:], headings):
                centered(heading, x1, x2, top, header_height)
            line(left, body_top, right, body_top, 0.65)
        for i, label in enumerate(labels):
            row_top = body_top - i * row_height
            centered(label, left, edges[1], row_top, row_height, size=10)
            line(left, row_top - row_height, right, row_top - row_height)
        for x in edges:
            line(x, top, x, bottom)
        line(left, top, right, top, 0.65)

    left, matrix_left, right = 9, 100, 288
    text(left, 196, "ПИР ЧЕТЫРЁХ ПЕЧАТЕЙ", 16, bold=True)
    for title, start, field_left, field_right in [
        ("Игрок", 145, 156, 169),
        ("Печать", 174, 187, 229),
        ("Код", 236, 245, right),
    ]:
        text(start, 196, title)
        line(field_left, 195.5, field_right, 195.5)
    line(left, 191, right, 191, 0.75)

    top = 182
    text(left, 186, "Блюда и торги", 12, bold=True)
    grid(left, top, [8.5, 48, 26.5], ["№", "Кто заплатил / сколько", "Моё\nдействие"],
         [str(n) for n in range(1, 16)], 10.8, header_height=11)

    text(matrix_left, 186, "Гости и интересы", 12, bold=True)
    label_right = matrix_left + 40
    guest_width = 10
    guest_edges = [label_right + number * guest_width for number in range(9)]
    notes_left = guest_edges[-1]
    header_height = 8
    role_height = 10
    interest_height = 7.4
    total_height = 8
    roles = ("Наниматель", "Главная цель", "Втор. цель 1", "Втор. цель 2", "Союзник нанимателя")
    role_bottom = top - header_height - len(roles) * role_height
    total_top = role_bottom - 6 * interest_height
    bottom = total_top - total_height

    fill(matrix_left, top, right, top - header_height, 0.94)
    fill(matrix_left, top - header_height, label_right, total_top, 0.97)
    fill(matrix_left, total_top, notes_left, bottom, 0.94)
    text(matrix_left + 1.7, top - 5.1, "Гость №", bold=True)
    for number, (x1, x2) in enumerate(zip(guest_edges, guest_edges[1:]), 1):
        centered(str(number), x1, x2, top, header_height, size=10)
    text(notes_left + 2, top - 5.1, "Подсказки по ролям", bold=True)
    line(matrix_left, top - header_height, right, top - header_height, 0.65)
    for i, role in enumerate(roles):
        row_top = top - header_height - i * role_height
        assert pdfmetrics.stringWidth(role, "Sheet", 8.7) < (label_right - matrix_left - 3.4) * mm, role
        text(matrix_left + 1.7, row_top - 6, role, 8.7)
        for offset in (4, 8):
            line(notes_left + 2, row_top - offset, right - 2, row_top - offset, weight=0.3, gray=0.72)
        line(matrix_left, row_top - role_height, right, row_top - role_height, 0.65 if i == len(roles) - 1 else 0.4)

    for number in range(1, 7):
        row_top = role_bottom - (number - 1) * interest_height
        text(matrix_left + 1.7, row_top - 4.7, f"Игрок {number}", 8.7)
        line(matrix_left, row_top - interest_height, notes_left, row_top - interest_height)
    text(matrix_left + 1.7, total_top - 5.1, "Итог по гостю", bold=True)
    text(notes_left + 2, role_bottom - 5, "Заметки по партии", bold=True)
    for offset in range(11, int(role_bottom - bottom), 6):
        line(notes_left + 2, role_bottom - offset, right - 2, role_bottom - offset, weight=0.3, gray=0.72)
    for x in [matrix_left, *guest_edges, right]:
        line(x, top, x, bottom)
    line(matrix_left, top, right, top, 0.65)
    line(matrix_left, bottom, right, bottom, 0.65)

    text(matrix_left, 65, "Наблюдения по гостям", 12, bold=True)
    grid(matrix_left, 61, [8.5, 83.5], [], ["1", "2", "3", "4"], 13)
    grid(196, 61, [8.5, 83.5], [], ["5", "6", "7", "8"], 13)

    page.showPage()
    page.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-dir", type=Path, default=Path("/usr/share/fonts/truetype/dejavu"))
    args = parser.parse_args()
    draw_sheet(OUTPUT, args.font_dir)


if __name__ == "__main__":
    main()
