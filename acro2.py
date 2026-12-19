import fitz  # PyMuPDF

def fill_template_with_ttf(
    template_pdf: str,
    output_pdf: str,
    data: dict[str, str],
    field_styles: dict[str, tuple[str, float]],
    default_style: tuple[str, float],
):
  doc = fitz.open(template_pdf)

  for page in doc:
    # Собираем все поля на странице и сразу удаляем виджеты, чтобы не мешали
    widgets = list(page.widgets())
    for widget in widgets:
      field_name = widget.field_name
      rect = widget.rect
      page.delete_widget(widget)

      if field_name not in data:
        continue

      font_path, font_size = field_styles.get(field_name, default_style)
      text = str(data[field_name])

      # Вставляем текст напрямую нужным TTF-шрифтом.
      # rect.y1 - 2 ставит текст ровно на базовую линию исходной метки без обрезки снизу.
      page.insert_text(
          point=fitz.Point(rect.x0, rect.y1 - 2),
          text=text,
          fontsize=font_size,
          fontfile=font_path,
          fontname=f"F_{abs(hash(font_path))}",
          color=(0, 0, 0),
      )

  doc.save(output_pdf, garbage=4, deflate=True)
  doc.close()

if __name__ == "__main__":
  values = {
      "Название образовательного учреждения (кратко)": "ДОГОВОР ОКАЗАНИЯ УСЛУГ № 42",
      "Фамилия, имя участника 1": "Иванов Иван Иванович",
      "Мер1": "абвгд",
      "Мер2": "абвгд",
      "Сроки мероприятия": "абвгд"
  }

  styles = {
      "Фамилия, имя участника 1": ("fonts/Gilroy-Light.otf", 14.0),
      "Название образовательного учреждения (кратко)": ("fonts/Gilroy-Light.otf", 14.0),
      "Мер1": ("fonts/Gilroy-ExtraBold.otf", 18.0),
      "Мер2": ("fonts/Gilroy-ExtraBold.otf", 18.0),
      "Сроки мероприятия": ("fonts/Gilroy-Light.otf", 16.0),

  }

  fill_template_with_ttf(
      template_pdf="acroform_template.pdf",
      output_pdf="result.pdf",
      data=values,
      field_styles=styles,
      default_style=("fonts/Gilroy-Light.otf", 14.0),
  )
  print("Готово! Результат сохранён в result.pdf")
