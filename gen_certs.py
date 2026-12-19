from dataclasses import dataclass
from datetime import date
import io
from pathlib import Path
from typing import Any

import fitz  # pip install pymupdf
import pandas as pd

# --- Конфигурация ---
BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_REL_PATH = Path("templates") / "SertificateTemplate.pdf"
TEXTBOX_WIDTH = 420

COL_PARTICIPANT = "Фамилия, имя участника 1"
COL_SCHOOL = "Название образовательного учреждения (кратко)"

PLACEHOLDER_PARTICIPANT = "{{Фамилия, имя участника 1}}"
PLACEHOLDER_SCHOOL = "{{Название образовательного учреждения (кратко)}}"
PLACEHOLDER_DATE = "02.01.-17.01.2026 г."
PLACEHOLDER_NOMINATION = "«Создание 3D-модели новогодней елки»"
PLACEHOLDER_PROGRAM = "«Инженерные каникулы»"


@dataclass(frozen=True)
class TextStyle:
    fontfile: str
    fontsize: int
    color: tuple[float, float, float] = (0.0, 0.0, 0.0)
    align: int = fitz.TEXT_ALIGN_LEFT


def find_font(filename: str) -> str:
    """Ищет файл шрифта в папке fonts относительно рабочей директории и скрипта."""
    search_dirs = [Path.cwd(), BASE_DIR, BASE_DIR.parent]
    candidates = [directory / "fonts" / filename for directory in search_dirs]

    for path in candidates:
        if path.exists():
            return str(path)

    checked = "\n".join(str(p) for p in candidates)
    raise FileNotFoundError(f"Шрифт '{filename}' не найден. Проверены пути:\n{checked}")


def get_template_path() -> Path:
    """Возвращает путь к PDF-шаблону сертификата."""
    candidates = [BASE_DIR / TEMPLATE_REL_PATH, Path.cwd() / TEMPLATE_REL_PATH]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError(f"Шаблон не найден: {TEMPLATE_REL_PATH}")


CERT_STYLES: dict[str, TextStyle] = {
    "participant": TextStyle(find_font("Gilroy-Light.otf"), fontsize=14, align=fitz.TEXT_ALIGN_LEFT),
    "school": TextStyle(find_font("Gilroy-Light.otf"), fontsize=14, align=fitz.TEXT_ALIGN_LEFT),
    "date": TextStyle(find_font("Gilroy-Light.otf"), fontsize=16, align=fitz.TEXT_ALIGN_LEFT),
    "nomination": TextStyle(find_font("Gilroy-ExtraBold.otf"), fontsize=18, align=fitz.TEXT_ALIGN_RIGHT),
    "program_title": TextStyle(find_font("Gilroy-ExtraBold.otf"), fontsize=18, align=fitz.TEXT_ALIGN_RIGHT),
}


def load_fonts(styles: dict[str, TextStyle]) -> dict[str, fitz.Font]:
    """Загружает уникальные объекты fitz.Font по путям из стилей."""
    unique_paths = {style.fontfile for style in styles.values()}
    return {path: fitz.Font(fontfile=path) for path in unique_paths}


def build_textbox(rect: fitz.Rect, max_width: int, fontsize: int, align: int) -> fitz.Rect:
    """Вычисляет прямоугольник для вставки многострочного текста."""
    top = rect.y0 - 2
    bottom = rect.y0 + fontsize * 6

    if align == fitz.TEXT_ALIGN_RIGHT:
        return fitz.Rect(rect.x1 - max_width, top, rect.x1, bottom)
    return fitz.Rect(rect.x0, top, rect.x0 + max_width, bottom)


def write_styled_text(
    page: fitz.Page,
    rect: fitz.Rect,
    text: str,
    style: TextStyle,
    font: fitz.Font,
    max_width: int | None,
) -> None:
    """Впечатывает текст на страницу с учетом стиля и выравнивания."""
    writer = fitz.TextWriter(page.rect)

    if max_width:
        box = build_textbox(rect, max_width, style.fontsize, style.align)
        writer.fill_textbox(box, text, font=font, fontsize=style.fontsize, align=style.align)
    else:
        baseline_y = rect.y1 - (rect.height * 0.2)
        writer.append((rect.x0, baseline_y), text, font=font, fontsize=style.fontsize)

    writer.write_text(page, color=style.color)


def fill_certificate_doc(
    template_path: Path,
    replacements: dict[str, tuple[str, str, int | None]],
    fonts: dict[str, fitz.Font],
    styles: dict[str, TextStyle] = CERT_STYLES,
) -> fitz.Document:
    """Создает в памяти заполненный PDF-документ одного сертификата."""
    doc = fitz.open(template_path)

    for page in doc:
        tasks: list[tuple[fitz.Rect, str, TextStyle, int | None]] = []

        for placeholder, (new_text, style_key, max_width) in replacements.items():
            if not new_text:
                continue
            for rect in page.search_for(placeholder):
                page.add_redact_annot(rect, fill=None)
                tasks.append((rect, str(new_text), styles[style_key], max_width))

        if not tasks:
            continue

        page.apply_redactions()

        for rect, text, style, max_width in tasks:
            write_styled_text(
                page=page,
                rect=rect,
                text=text,
                style=style,
                font=fonts[style.fontfile],
                max_width=max_width,
            )

    return doc


def format_date_range(start_date: date | None, end_date: date | None) -> str:
    """Форматирует период проведения мероприятия."""
    if start_date and end_date:
        return f"{start_date.strftime('%d.%m.%Y')} - {end_date.strftime('%d.%m.%Y')} г."
    return ""


def generate_merged_pdf(
    excel_file: Any,
    start_date: date | None = None,
    end_date: date | None = None,
    event_title: str = "",
    program_title: str = "",
) -> tuple[bytes, int]:
    """
    Генерирует единый многостраничный PDF со всеми сертификатами.
    Возвращает кортеж: (байты готового PDF, количество сформированных страниц).
    """
    df = pd.read_excel(excel_file).fillna("")

    missing_cols = [col for col in (COL_PARTICIPANT, COL_SCHOOL) if col not in df.columns]
    if missing_cols:
        raise ValueError(f"В таблице отсутствуют обязательные столбцы: {', '.join(missing_cols)}")

    template_path = get_template_path()
    fonts = load_fonts(CERT_STYLES)

    date_str = format_date_range(start_date, end_date)
    clean_nomination = str(event_title or "").strip()
    clean_program = str(program_title or "").strip()

    with fitz.open() as merged_doc:
        for _, row in df.iterrows():
            participant = str(row[COL_PARTICIPANT]).strip()
            if not participant:
                continue

            school = str(row[COL_SCHOOL]).strip()
            replacements = {
                PLACEHOLDER_PARTICIPANT: (participant, "participant", None),
                PLACEHOLDER_SCHOOL: (school, "school", TEXTBOX_WIDTH),
                PLACEHOLDER_DATE: (date_str, "date", None),
                PLACEHOLDER_NOMINATION: (clean_nomination, "nomination", TEXTBOX_WIDTH),
                PLACEHOLDER_PROGRAM: (clean_program, "program_title", TEXTBOX_WIDTH),
            }

            with fill_certificate_doc(template_path, replacements, fonts) as cert_doc:
                merged_doc.insert_pdf(cert_doc)

        page_count = merged_doc.page_count
        if page_count == 0:
            raise ValueError("В таблице не найдено ни одного участника.")

        buffer = io.BytesIO()
        merged_doc.save(buffer, garbage=4, deflate=True)
        return buffer.getvalue(), page_count
