import streamlit as st
import geopandas as gpd
import folium
from folium.plugins import HeatMap
from streamlit_folium import st_folium
import plotly.express as px

st.set_page_config(page_title="SIG Riesgo Incendios - Bolivia", layout="wide")

st.title("🔥 Visor SIG: Priorización de Riesgo por Incendios y Exposición Poblacional")
st.markdown("Identificación de municipios críticos según frecuencia de focos de calor, población (Censo 2024) y presión demográfica.")

@st.cache_data
def cargar_datos():
    gdf = gpd.read_file("salida/riesgo_municipal.geojson")
    focos = gpd.read_file("datos/Focos_Calor_Oct_Dic_2020.shp").to_crs("EPSG:4326")
    return gdf, focos

gdf, focos = cargar_datos()

# Filtros laterales
st.sidebar.header("Filtros de Análisis")
deptos = ["Todos"] + sorted(gdf['LEVEL_1'].dropna().unique().tolist())
depto_sel = st.sidebar.selectbox("Departamento:", deptos)
umbral = st.sidebar.slider("Índice de Riesgo mínimo:", 0, 100, 15)
ver_heatmap = st.sidebar.checkbox("Mostrar Mapa de Calor (Focos)", value=True)

gdf_filtrado = gdf if depto_sel == "Todos" else gdf[gdf['LEVEL_1'] == depto_sel]
gdf_criticos = gdf_filtrado[gdf_filtrado['INDICE_RIESGO'] >= umbral].sort_values(by='INDICE_RIESGO', ascending=False)

# Indicadores Clave (KPIs)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Municipios Priorizados", len(gdf_criticos))
c2.metric("Población Expuesta (2024)", f"{int(gdf_criticos['Pob_2024'].sum()):,}")
c3.metric("Focos de Calor Detectados", f"{int(gdf_criticos['TOTAL_FOCOS'].sum()):,}")
c4.metric("Densidad Media (hab/km²)", f"{gdf_criticos['DENSIDAD_POB'].mean():.1f}")

col_mapa, col_graf = st.columns([1.4, 1])

with col_mapa:
    st.subheader("Mapa de Priorización Municipal")
    centro = [gdf_filtrado.geometry.centroid.y.mean(), gdf_filtrado.geometry.centroid.x.mean()]
    m = folium.Map(
        location=centro,
        zoom_start=5,
        tiles="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        attr="OpenStreetMap"
    )
    folium.Choropleth(
        geo_data=gdf_filtrado,
        data=gdf_filtrado,
        columns=['GEOCODE', 'INDICE_RIESGO'],
        key_on='feature.properties.GEOCODE',
        fill_color='YlOrRd',
        fill_opacity=0.7,
        line_opacity=0.3,
        legend_name='Índice de Riesgo Compuesto (0-100)'
    ).add_to(m)

    folium.GeoJson(
        gdf_filtrado,
        style_function=lambda x: {'fillColor': 'transparent', 'color': 'transparent'},
        tooltip=folium.GeoJsonTooltip(
            fields=['Nombre', 'LEVEL_1', 'INDICE_RIESGO', 'TOTAL_FOCOS', 'Pob_2024', 'DENSIDAD_POB'],
            aliases=['Municipio:', 'Departamento:', 'Índice Riesgo:', 'Focos de Calor:', 'Población 2024:', 'Densidad (hab/km²):'],
            localize=True
        )
    ).add_to(m)

    if ver_heatmap and not focos.empty:
        muestra = focos.sample(min(len(focos), 5000))
        heat_data = [[row.geometry.y, row.geometry.x] for _, row in muestra.iterrows()]
        HeatMap(heat_data, radius=12, blur=15, name="Densidad de Focos").add_to(m)

    folium.LayerControl().add_to(m)
    st_folium(m, width=700, height=500, returned_objects=[])

with col_graf:
    st.subheader("Relación Fuego vs. Población (Censo 2024)")
    fig = px.scatter(
        gdf_filtrado,
        x="TOTAL_FOCOS",
        y="Pob_2024",
        size="DENSIDAD_POB",
        color="INDICE_RIESGO",
        hover_name="Nombre",
        color_continuous_scale="YlOrRd",
        labels={
            "TOTAL_FOCOS": "Frecuencia de Focos de Calor",
            "Pob_2024": "Población Total (2024)",
            "DENSIDAD_POB": "Densidad (hab/km²)"
        }
    )
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Top 10 Municipios Prioritarios")
    tabla_top = gdf_criticos[['Nombre', 'LEVEL_1', 'INDICE_RIESGO', 'TOTAL_FOCOS', 'Pob_2024', 'DENSIDAD_POB']].head(10)
    st.dataframe(tabla_top.style.format({
        'INDICE_RIESGO': '{:.1f}',
        'Pob_2024': '{:,.0f}',
        'DENSIDAD_POB': '{:.1f}'
    }), use_container_width=True)