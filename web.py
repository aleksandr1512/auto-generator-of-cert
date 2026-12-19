import streamlit as st
from gen_certs import generate_merged_pdf


def main() -> None:
    st.set_page_config(page_title="Генератор сертификатов", layout="centered")
    st.title("Генератор сертификатов")

    uploaded_excel = st.file_uploader("Загрузите таблицу Excel (.xlsx)", type=["xlsx"])

    program_title = st.text_input(
        "Название мероприятия",
        placeholder="Например: Инженерные каникулы",
    )
    event_title = st.text_input(
        "Номинация",
        placeholder="Например: Создание 3D-модели новогодней елки",
    )

    col1, col2 = st.columns(2)
    start_date = col1.date_input("Дата начала", value=None)
    end_date = col2.date_input("Дата окончания", value=None)

    if st.button("Сформировать общий PDF", type="primary"):
        if not uploaded_excel:
            st.warning("Сначала загрузите файл Excel.")
            return

        with st.spinner("Генерируем сертификаты..."):
            try:
                pdf_bytes, total_pages = generate_merged_pdf(
                    excel_file=uploaded_excel,
                    start_date=start_date,
                    end_date=end_date,
                    event_title=event_title,
                    program_title=program_title,
                )
            except ValueError as err:
                st.warning(str(err))
                return
            except Exception as err:
                st.exception(err)
                return

        st.success(f"Готово! Сформировано сертификатов: {total_pages}.")
        st.download_button(
            label="Скачать общий PDF",
            data=pdf_bytes,
            file_name="certificates.pdf",
            mime="application/pdf",
        )


if __name__ == "__main__":
    main()
