import re
import fitz  # PyMuPDF

def create_acroform_template(
    input_pdf: str,
    output_template_pdf: str,
    extra_width: float = 180.0,
):
  doc = fitz.open(input_pdf)

  for page in doc:
    page_text = page.get_text("text")
    placeholders = set(re.findall(r"\{\{[^{}]+\}\}", page_text))

    fields_to_create = []
    for ph in placeholders:
      rects = page.search_for(ph)
      field_name = ph.strip("{}").strip()
      for rect in rects:
        fields_to_create.append((rect, field_name))
        page.add_redact_annot(rect, fill=(1, 1, 1))

    if fields_to_create:
      page.apply_redactions()

    for rect, field_name in fields_to_create:
      field_rect = fitz.Rect(
          rect.x0,
          rect.y0,
          min(rect.x1 + extra_width, page.rect.width - 20),
          rect.y1,
      )

      widget = fitz.Widget()
      widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
      widget.field_name = field_name
      widget.rect = field_rect
      widget.border_width = 0
      widget.fill_color = None
      page.add_widget(widget)

  doc.save(output_template_pdf, garbage=4, deflate=True)
  doc.close()

if __name__ == "__main__":
  create_acroform_template("templates/SertificateTemplate.pdf", "acroform_template.pdf")
  print("Шаблон создан: acroform_template.pdf")
