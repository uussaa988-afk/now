import streamlit as st
import pandas as pd
import numpy as np
import os
import sys


# Определяем папку EXE
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Excel рядом с программой
DATA_PATH = os.path.join(BASE_DIR, 'avito.xlsx')


@st.cache_data
def load_data(path):
    # Загружаем данные
    df = pd.read_excel(path)

    # Парсинг координат (lat;lon) для отображения на карте
    if 'Координаты' in df.columns:
        coords = df['Координаты'].astype(str).str.split(';', expand=True)
        if coords.shape[1] == 2:
            df['lat'] = pd.to_numeric(coords[0], errors='coerce')
            df['lon'] = pd.to_numeric(coords[1], errors='coerce')

    # Очистка колонки "Цена"
    if 'Цена' in df.columns:
        df['Цена'] = pd.to_numeric(df['Цена'], errors='coerce')

    # Парсинг названия, например: "1-к. квартира, 35 м², 9/10 эт."
    if 'Название' in df.columns:
        # Извлекаем количество комнат
        rooms = df['Название'].str.extract(r'(?i)(\d+)-к|Студия', expand=False)
        df['Комнаты'] = rooms.fillna('Студия/Другое')

        # Извлекаем площадь
        area = df['Название'].str.extract(r'(?i)(\d+[.,]?\d*)\s*м²', expand=False)
        df['Площадь'] = pd.to_numeric(area.str.replace(',', '.'), errors='coerce')

        # Извлекаем этаж
        floor = df['Название'].str.extract(r'(?i)(\d+)/\d+\s*эт', expand=False)
        df['Этаж'] = pd.to_numeric(floor, errors='coerce')

    return df

# Настройка страницы


st.set_page_config(layout="wide", page_title="Аналитика Недвижимости Avito")

st.title("Анализ цен на недвижимость (Avito)")

st.markdown("""
Это приложение отображает актуальные объявления о недвижимости.
Слева вы можете настроить фильтры для поиска подходящих объектов.
""")

with st.spinner('Загрузка данных...'):
    try:
        df = load_data(DATA_PATH)
    except Exception as e:
        st.error(f"Ошибка при загрузке данных: {e}")
        st.stop()

# --- БОКОВАЯ ПАНЕЛЬ (ФИЛЬТРЫ) ---
st.sidebar.header("Фильтры")

# Фильтр по цене
if 'Цена' in df.columns and not df['Цена'].isna().all():
    min_price = int(df['Цена'].min(skipna=True))
    max_price = int(df['Цена'].max(skipna=True))

    if min_price == max_price:
        max_price = min_price + 1000

    price_range = st.sidebar.slider(
        "Стоимость (руб.)",
        min_value=min_price,
        max_value=max_price,
        value=(min_price, max_price),
        step=1000,
        format="%d ₽"
    )
    df_filtered = df[(df['Цена'] >= price_range[0]) & (df['Цена'] <= price_range[1])]
else:
    df_filtered = df

# Фильтр по комнатам
if 'Комнаты' in df.columns:
    rooms_options = sorted(df['Комнаты'].astype(str).unique())
    selected_rooms = st.sidebar.multiselect(
        "Количество комнат",
        options=rooms_options,
        default=rooms_options
    )
    if selected_rooms:
        df_filtered = df_filtered[df_filtered['Комнаты'].astype(str).isin(selected_rooms)]

# Фильтр по площади
if 'Площадь' in df.columns and not df['Площадь'].isna().all():
    min_area = float(df['Площадь'].min(skipna=True))
    max_area = float(df['Площадь'].max(skipna=True))
    if pd.notna(min_area) and pd.notna(max_area) and min_area < max_area:
        area_range = st.sidebar.slider(
            "Площадь (м²)",
            min_value=min_area,
            max_value=max_area,
            value=(min_area, max_area)
        )
        df_filtered = df_filtered[(df_filtered['Площадь'] >= area_range[0]) & (df_filtered['Площадь'] <= area_range[1])]

st.sidebar.markdown(f"**Найдено объектов:** {len(df_filtered)}")

# --- ОСНОВНОЙ КОНТЕНТ ---

tab_main, tab_analysis = st.tabs(["Основная информация", "Аналитика"])

with tab_main:
    # Основные метрики
    st.subheader("Общая статистика")
    col1, col2, col3 = st.columns(3)
    col1.metric("Средняя цена", f"{df_filtered['Цена'].mean():,.0f} ₽" if 'Цена' in df_filtered and not df_filtered.empty else "Н/Д")
    col2.metric("Медианная цена", f"{df_filtered['Цена'].median():,.0f} ₽" if 'Цена' in df_filtered and not df_filtered.empty else "Н/Д")
    col3.metric("Средняя площадь", f"{df_filtered['Площадь'].mean():.1f} м²" if 'Площадь' in df_filtered and not df_filtered.empty else "Н/Д")

    # Карта
    st.subheader("Объекты на карте")
    if 'lat' in df_filtered.columns and 'lon' in df_filtered.columns:
        map_data = df_filtered.dropna(subset=['lat', 'lon'])
        if not map_data.empty:
            st.map(map_data[['lat', 'lon']])
        else:
            st.info("Нет данных с координатами для отображения на карте.")

    # Таблица данных
    st.subheader("Список недвижимости")
    display_cols = ['Название', 'Цена', 'Адрес пользователя', 'Площадь', 'Этаж', 'Описание']
    actual_cols = [c for c in display_cols if c in df_filtered.columns]

    if not df_filtered.empty:
        st.dataframe(
            df_filtered[actual_cols].style.format({'Цена': '{:,.0f} ₽', 'Площадь': '{:.1f}'}),
            width='stretch',
            height=300
        )
    else:
        st.info("По заданным фильтрам ничего не найдено.")

    # Галерея объектов
    st.subheader("Галерея объектов (первые 10)")
    for idx, row in df_filtered.head(10).iterrows():
        with st.container():
            col_img, col_info = st.columns([1, 3])

            with col_img:
                if 'Изображения' in row and pd.notna(row['Изображения']):
                    images = str(row['Изображения']).split(';')
                    valid_img = next((img for img in images if img.startswith('http')), None)
                    if valid_img:
                        st.image(valid_img, width="stretch")
                    else:
                        st.write("Нет фото")
                else:
                    st.write("Нет фото")

            with col_info:
                title = row.get('Название', 'Без названия')
                st.markdown(f"### {title}")

                price = row.get('Цена', 0)
                st.markdown(f"**Цена:** {price:,.0f} ₽")

                address = row.get('Адрес пользователя', '')
                st.markdown(f"**Адрес:** {address}")

                desc = str(row.get('Описание', ''))
                st.write(desc[:250] + ("..." if len(desc) > 250 else ""))

                if 'URL' in row and pd.notna(row['URL']):
                    st.markdown(f"[Ссылка на Avito]({row['URL']})")

            st.divider()

with tab_analysis:
    st.header("Методы анализа рынка недвижимости")

    # 1. Базовая статистика
    st.subheader("1. Базовая статистика")
    st.markdown("Для первичного анализа данных используются основные статистические показатели, позволяющие оценить уровень и разброс цен на рынке недвижимости.")
    if 'Цена' in df_filtered.columns and not df_filtered['Цена'].isna().all():
        prices = df_filtered['Цена'].dropna()
        n = len(prices)
        if n > 0:
            mean_price = prices.mean()
            variance_price = prices.var(ddof=0)

            st.markdown("**Среднее значение цены рассчитывается как:**")
            st.latex(r"\bar{x} = \frac{1}{n} \sum_{i=1}^{n} x_i")
            st.markdown("где $x_i$ — значение цены отдельного объекта недвижимости, $n$ — общее количество наблюдений.")
            st.write(f"Средняя цена: **{mean_price:,.2f} ₽**")

            st.markdown("**Для оценки разброса цен используется дисперсия:**")
            st.latex(r"\sigma^2 = \frac{1}{n} \sum_{i=1}^{n} (x_i - \bar{x})^2")
            st.markdown("Данный показатель характеризует степень отклонения цен от среднего значения.")
            st.write(f"Дисперсия цен: **{variance_price:,.2f}**")
        else:
            st.info("Нет данных для расчета.")
    else:
        st.info("Недостаточно данных для расчета базовой статистики.")

    st.divider()

    # 2. Цена за квадратный метр
    st.subheader("2. Цена за квадратный метр")
    st.markdown("Одним из ключевых показателей анализа рынка недвижимости является цена за квадратный метр.")
    if 'Цена' in df_filtered.columns and 'Площадь' in df_filtered.columns:
        valid_data = df_filtered.dropna(subset=['Цена', 'Площадь'])
        valid_data = valid_data[valid_data['Площадь'] > 0]
        if not valid_data.empty:
            valid_data['Цена_за_кв_м'] = valid_data['Цена'] / valid_data['Площадь']
            mean_sqm_price = valid_data['Цена_за_кв_м'].mean()

            st.markdown("**Расчёт производится по следующей формуле:**")
            st.latex(r"P_{m^2} = \frac{P}{S}")
            st.markdown("где $P$ — стоимость объекта недвижимости, $S$ — площадь объекта (в квадратных метрах).")
            st.write(f"Средняя цена за квадратный метр: **{mean_sqm_price:,.2f} ₽/м²**")

            st.markdown("- устранить влияние размера объекта на цену\n- проводить сопоставимый анализ\n- выявлять переоценённые и недооценённые предложения")
        else:
            st.info("Недостаточно данных для расчета цены за квадратный метр.")
    else:
        st.info("Отсутствуют колонки Цена или Площадь.")

    st.divider()

    # 3. Линейная регрессия
    st.subheader("3. Линейная регрессия")
    st.markdown("Для выявления зависимости между ценой недвижимости и её характеристиками применяется метод линейной регрессии.")
    if 'Цена' in df_filtered.columns and 'Площадь' in df_filtered.columns:
        reg_data = df_filtered.dropna(subset=['Цена', 'Площадь'])
        if len(reg_data) > 1:
            x = reg_data['Площадь'].values
            y = reg_data['Цена'].values

            x_mean = np.mean(x)
            y_mean = np.mean(y)

            numerator = np.sum((x - x_mean) * (y - y_mean))
            denominator = np.sum((x - x_mean)**2)

            if denominator != 0:
                a = numerator / denominator
                b = y_mean - a * x_mean

                st.markdown("**Общая модель линейной зависимости имеет вид:**")
                st.latex(r"y = ax + b")
                st.markdown("где $y$ — цена объекта, $x$ — фактор (площадь), $a$ — коэффициент регрессии, $b$ — свободный член.")

                st.write(f"Коэффициент регрессии (a): **{a:,.2f}**")
                st.write(f"Свободный член (b): **{b:,.2f}**")
                st.markdown(st.markdown(f"**Текущее уравнение:** $y = {a:,.2f} \\cdot x + {b:,.2f}$"))

                # Построение графика
                import altair as alt
                chart_data = pd.DataFrame({'Площадь': x, 'Цена': y})
                scatter = alt.Chart(chart_data).mark_circle(size=60, opacity=0.5).encode(
                    x=alt.X('Площадь', title='Площадь (м²)'),
                    y=alt.Y('Цена', title='Цена (₽)'),
                    tooltip=['Площадь', 'Цена']
                )

                line_x = np.array([x.min(), x.max()])
                line_y = a * line_x + b
                line_data = pd.DataFrame({'Площадь': line_x, 'Цена': line_y})

                line = alt.Chart(line_data).mark_line(color='red').encode(
                    x='Площадь',
                    y='Цена'
                )

                st.altair_chart(scatter + line, width="stretch")

            else:
                st.warning("Невозможно построить регрессию (отсутствует вариация площади).")
        else:
            st.info("Недостаточно данных для построения регрессии.")
    else:
        st.info("Отсутствуют колонки Цена или Площадь.")
