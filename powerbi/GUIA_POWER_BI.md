# Guía: armar el dashboard en Power BI Desktop

Tiempo estimado: entre 1 y 2 horas. Todo lo que hay que escribir ya está listo en esta carpeta, así que la mayoría de los pasos son copiar y pegar.

Archivos que vas a usar:
- `powerbi/theme.json`: colores y tipografía del reporte.
- `powerbi/power_query.m`: código para cargar las 4 tablas.
- `powerbi/measures.dax`: las 14 medidas DAX.
- `data/processed/*.csv`: los datos ya limpios (modelo estrella).

---

## 1. Descargar el proyecto

1. En GitHub, abre el repositorio y haz clic en **Code → Download ZIP**.
2. Descomprime el ZIP en `Documentos`. Debe quedar una carpeta como
   `C:\Users\<tu usuario>\Documents\costa-rica-tourism-analytics-main\`.
3. Copia la ruta completa de la carpeta `data\processed\`. La vas a necesitar en el paso 3.

## 2. Aplicar el tema

Abre Power BI Desktop y crea un reporte en blanco. Después ve a **Vista → Temas → Buscar temas** y selecciona `powerbi/theme.json`.

## 3. Cargar los datos con Power Query

1. Ve a **Inicio → Transformar datos**. Se abre el editor de Power Query.
2. Crea el parámetro de la carpeta: **Administrar parámetros → Nuevo parámetro**.
   - Nombre: `DataFolder`
   - Tipo: Texto
   - Valor actual: la ruta que copiaste, **terminada en `\`**. Por ejemplo:
     `C:\Users\IGaming\Documents\costa-rica-tourism-analytics-main\data\processed\`
3. Para cada una de las 4 tablas (`dim_date`, `dim_country`, `dim_entry_point`, `fact_arrivals`):
   - **Nuevo origen → Consulta en blanco**.
   - **Editor avanzado**: borra lo que trae y pega el bloque correspondiente de `power_query.m`, desde `let` hasta `Typed`.
   - Cambia el nombre de la consulta al de la tabla (panel derecho, "Nombre").
4. Haz clic en **Cerrar y aplicar**.

✅ Comprobación: `fact_arrivals` debe tener **27 496 filas** y `dim_country` **74**. Puedes verlo en la vista de tabla.

## 4. Modelo

Abre la **Vista de modelo** (el ícono de las tablas conectadas, a la izquierda).

1. Revisa que existan estas 3 relaciones. Si falta alguna, créala arrastrando la columna de una tabla a la otra:
   - `fact_arrivals[date_id]` → `dim_date[date_id]`
   - `fact_arrivals[country_id]` → `dim_country[country_id]`
   - `fact_arrivals[entry_point_id]` → `dim_entry_point[entry_point_id]`

   Las tres deben ser de **varios a uno (*:1)**, con dirección de filtro **única**.
2. Oculta las columnas de ID de `fact_arrivals`: clic derecho → *Ocultar en la vista de informe*.
3. Define el orden correcto de las columnas de texto. En la vista de tabla, selecciona la columna y ve a **Herramientas de columnas → Ordenar por columna**:
   - `dim_date[month_name]` y `dim_date[month_short]`, por `month`
   - `dim_country[region_es]`, por `region_sort`
   - `dim_entry_point[entry_point_name]`, por `sort_order`
4. Selecciona `dim_country[country_en]` y, en **Herramientas de columnas → Categoría de datos**, elige **País o región**. Esto es necesario para el mapa.

## 5. Medidas

1. Crea una tabla para guardar las medidas: **Inicio → Especificar datos**, nombre `_Measures`, y **Cargar**.
2. Con `_Measures` seleccionada, ve a **Modelado → Nueva medida** y pega cada medida de `measures.dax`. Se pegan de una en una, desde el nombre hasta antes de la siguiente línea en blanco con `//`.
3. Formato de cada medida (menú **Herramientas de medición**):
   - `Arrivals`, `Arrivals PY`, `Arrivals 2019`, `Arrivals R12M`, `Air Arrivals`, `Land Arrivals`: número entero con separador de miles.
   - Las que terminan en `%`: porcentaje con 1 decimal.
   - `Seasonality Index`: número entero.
4. Borra la columna vacía que trae `_Measures`. Al hacerlo, Power BI la muestra arriba con el ícono de calculadora.

## 6. Página 1: "Resumen"

| Elemento | Configuración |
|---|---|
| Título (cuadro de texto) | "Turismo internacional en Costa Rica, 2017-2026" |
| Tarjeta con la medida `Data Through` | debajo del título, en letra pequeña |
| Segmentación `dim_date[year]` | estilo desplegable, selección única |
| Segmentación `dim_country[region_es]` | estilo desplegable |
| 4 tarjetas | `Arrivals`, `YoY %`, `Recovery vs 2019 %`, `LIR Share %` |
| Gráfico de líneas | Eje X: `dim_date[date]` (sin jerarquía: clic en la flecha → *date*); Y: `Arrivals`; Leyenda: `dim_entry_point[mode]` |
| Gráfico de barras horizontales | Eje Y: `dim_country[region_es]`; X: `Arrivals` |

En el gráfico de líneas, quita la segmentación de año (**Formato → Editar interacciones → Ninguno**) para que siempre muestre toda la serie.

## 7. Página 2: "Mercados"

| Elemento | Configuración |
|---|---|
| Mapa | Ubicación: `dim_country[country_en]`; Tamaño de burbuja: `Arrivals`. Si el mapa no aparece, actívalo en **Archivo → Opciones → Seguridad → Usar objetos visuales de mapa y de mapa coroplético**. |
| Barras horizontales "Top 10 mercados" | Eje Y: `dim_country[country_es]`; X: `Arrivals`; en el panel de filtros: `country_es` → **N superior = 10** por `Arrivals`; filtro `is_residual_group = 0`; información sobre herramientas: `YoY %` y `Recovery vs 2019 %` |
| Matriz | Filas: `region_es` → `country_es`; Valores: `Arrivals`, `YoY %`, `Recovery vs 2019 %`, `Share of Total %` |
| Segmentación | `dim_date[year]` |

En la matriz, aplica formato condicional a `YoY %`: **Color de fuente → Reglas**, con verde si es mayor que 0 y rojo si es menor que 0.

## 8. Página 3: "Temporada y puntos de entrada"

| Elemento | Configuración |
|---|---|
| Columnas "Estacionalidad" | Eje X: `dim_date[month_name]`; Y: `Seasonality Index`. Filtro de este objeto visual: `year` **no es** 2020, 2021 ni 2026 (los años de pandemia y el año incompleto distorsionan el patrón). |
| Columnas 100 % apiladas | Eje X: `dim_date[year]` (como texto o sin resumir); Y: `Arrivals`; Leyenda: `dim_entry_point[entry_point_name]` |
| Tabla | `country_es`, `Arrivals`, `High Season Share %`; filtro `year = 2025`; orden descendente por `Arrivals` |
| Tarjeta | `High Season Share %` |

## 9. Comprobar que todo está bien

Con la segmentación en **2025** y sin otros filtros, las tarjetas deben mostrar:

| Medida | Valor esperado |
|---|---|
| Arrivals | 2 943 991 |
| YoY % | 0,8 % |
| Recovery vs 2019 % | 93,8 % |
| LIR Share % | 30,7 % |
| High Season Share % | 51,9 % |

Con **2026**: `Arrivals` = 2 454 330 y `YoY %` = 4,5 %. Esta última es la comparación contra enero-octubre de 2025, porque así está construida la medida.

Si algún valor no coincide, lo más probable es una relación mal creada (paso 4) o un formato de número.

## 10. Guardar y enviarme

1. Guarda el archivo como `costa_rica_tourism.pbix` en la carpeta `powerbi` del proyecto.
2. Toma una captura de pantalla de cada página (tecla Windows + Shift + S) y guárdalas como `dashboard_resumen.png`, `dashboard_mercados.png` y `dashboard_temporada.png`.
3. Exporta también un PDF: **Archivo → Exportar → Exportar a PDF**.
4. Envíame el `.pbix`, las 3 capturas y el PDF. Yo los subo al repositorio y actualizo el README.
