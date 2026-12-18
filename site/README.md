# Sitio Nexora Air (estilo AutoPlayOut)

Sitio estático de tres páginas inspirado en [autoplayout.com](https://autoplayout.com/)
y su sección de software libre, con la información técnica de OpenMix tomada del
repositorio [neri2tech/OpenMix](https://github.com/neri2tech/OpenMix).

## Páginas

| Ruta | Contenido |
|---|---|
| `index.html` | Landing: hero, KPIs, diagrama de flujo en 5 pasos, herramientas, banda partner OpenMix, casos de canal y CTA. |
| `freesoft/openmix/index.html` | Página de OpenMix: características (switcher PVW/PGM, 5 destinos RTMP/SRT, grabación dual, overlays, audio, control remoto :8088), stack, tabla de descargas v0.1.0 con checksums y descargo legal. |
| `planificador/index.html` | **Planificador Anual** — genera 365 días de películas, series y novelas. |

## El Planificador Anual

- **Franjas horarias** configurables (hora, tipo, nombre, días de la semana, orden).
- **Reglas:** gap mínimo entre repeticiones de película, novelas secuenciales o en
  rotación, semana de descanso entre novelas, estreno de fin de semana y doble
  sesión del domingo.
- **Vistas:** calendario anual con leyenda de color, detalle por día, tabla
  filtrable (búsqueda, tipo, mes, repeticiones), catálogo editable y estadísticas.
- **Exportación:** CSV (UTF-8 con BOM, separador `;` para Excel en español) y
  JSON con metadatos, reglas, franjas, catálogo y programación completa.
- Los cambios se guardan en `localStorage` (`nexora-planner-v1`).

Por defecto el motor planifica **2027 con 6 franjas**: 722 episodios de novela,
418 de serie y 730 películas ≈ **2138 horas** (validado en
`_smoke_test.js`, que comprueba cobertura de 365 días, gap de películas y
orden lineal de episodios).

## Ejecutar

```bash
python3 -m http.server 8080 --directory site
# → http://localhost:8080
```

No hay build ni dependencias: HTML + CSS + JS puro.
