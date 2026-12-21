# MOTORES — DAZ Premium Fit

Equipo **Equipo de Motores · DAZ Premium Fit**. Total: **84 motores reales** de la fábrica (tope 200). Corren juntos cada noche (`motores/ejecutar.py`, workflow `fabrica-motores.yml`). Trabajan solo dentro de este negocio; no tocan precios ni pagos y no publican nada solos.

| # | Motor | Rol | Qué vigila | Frecuencia | Último estado |
|---|---|---|---|---|---|
| 1 | datos_frescos | Analista de Datos | Datos que llevan demasiado tiempo sin actualizarse | diaria | ok · Los datos con fecha están frescos (<=10 días) |
| 2 | datos_validos | Analista de Datos | Archivos de datos con JSON válido | diaria | ok · Todos los data/*.json son JSON válido |
| 3 | duplicados_producto | Analista de Datos | Productos con identificador repetido | semanal | ok · No hay productos duplicados |
| 4 | enlaces_externos_https | Ingeniería Web | Enlaces que usan http:// en vez de https:// | semanal | pendiente ·  |
| 5 | enlaces_rotos_about | Ingeniería Web | Enlaces internos rotos en la sección about | diaria | ok · Sin enlaces internos rotos en about |
| 6 | enlaces_rotos_contact | Ingeniería Web | Enlaces internos rotos en la sección contact | diaria | ok · Sin enlaces internos rotos en contact |
| 7 | enlaces_rotos_equipo | Ingeniería Web | Enlaces internos rotos en la sección equipo | diaria | ok · Sin enlaces internos rotos en equipo |
| 8 | enlaces_rotos_es | Ingeniería Web | Enlaces internos rotos en la sección es | diaria | aviso · 9 enlaces internos rotos en es |
| 9 | enlaces_rotos_find | Ingeniería Web | Enlaces internos rotos en la sección find | diaria | aviso · 19 enlaces internos rotos en find |
| 10 | enlaces_rotos_p | Ingeniería Web | Enlaces internos rotos en la sección p | diaria | ok · Sin enlaces internos rotos en p |
| 11 | enlaces_rotos_policies | Ingeniería Web | Enlaces internos rotos en la sección policies | diaria | ok · Sin enlaces internos rotos en policies |
| 12 | enlaces_rotos_raiz | Ingeniería Web | Enlaces internos rotos en la sección (raíz) | diaria | aviso · 1 enlaces internos rotos en (raíz) |
| 13 | enlaces_rotos_shop | Ingeniería Web | Enlaces internos rotos en la sección shop | diaria | aviso · 9 enlaces internos rotos en shop |
| 14 | enlaces_rotos_tiktok | Ingeniería Web | Enlaces internos rotos en la sección tiktok | diaria | ok · Sin enlaces internos rotos en tiktok |
| 15 | favicon | Ingeniería Web | Favicon declarado en todas las páginas | mensual | pendiente ·  |
| 16 | feed_valido | Analista de Datos | Feeds RSS/Atom con XML válido | semanal | pendiente ·  |
| 17 | fichas_completas | Analista de Conversión | Fichas de producto completas (nombre, descripción, imagen) | diaria | aviso · 1445 productos con ficha incompleta |
| 18 | h1_unico_about | Jefa de SEO | Un H1 único por página en la sección about | semanal | ok · Un H1 por página en about |
| 19 | h1_unico_contact | Jefa de SEO | Un H1 único por página en la sección contact | semanal | pendiente ·  |
| 20 | h1_unico_equipo | Jefa de SEO | Un H1 único por página en la sección equipo | semanal | pendiente ·  |
| 21 | h1_unico_es | Jefa de SEO | Un H1 único por página en la sección es | semanal | aviso · 1 páginas sin un H1 único en es |
| 22 | h1_unico_find | Jefa de SEO | Un H1 único por página en la sección find | semanal | pendiente ·  |
| 23 | h1_unico_p | Jefa de SEO | Un H1 único por página en la sección p | semanal | pendiente ·  |
| 24 | h1_unico_policies | Jefa de SEO | Un H1 único por página en la sección policies | semanal | pendiente ·  |
| 25 | h1_unico_raiz | Jefa de SEO | Un H1 único por página en la sección (raíz) | semanal | pendiente ·  |
| 26 | h1_unico_shop | Jefa de SEO | Un H1 único por página en la sección shop | semanal | pendiente ·  |
| 27 | h1_unico_tiktok | Jefa de SEO | Un H1 único por página en la sección tiktok | semanal | pendiente ·  |
| 28 | img_alt_about | Ingeniería Web | Imágenes con texto alternativo en la sección about | semanal | pendiente ·  |
| 29 | img_alt_contact | Ingeniería Web | Imágenes con texto alternativo en la sección contact | semanal | pendiente ·  |
| 30 | img_alt_equipo | Ingeniería Web | Imágenes con texto alternativo en la sección equipo | semanal | ok · Todas las imágenes con alt en equipo |
| 31 | img_alt_es | Ingeniería Web | Imágenes con texto alternativo en la sección es | semanal | pendiente ·  |
| 32 | img_alt_find | Ingeniería Web | Imágenes con texto alternativo en la sección find | semanal | pendiente ·  |
| 33 | img_alt_p | Ingeniería Web | Imágenes con texto alternativo en la sección p | semanal | pendiente ·  |
| 34 | img_alt_policies | Ingeniería Web | Imágenes con texto alternativo en la sección policies | semanal | pendiente ·  |
| 35 | img_alt_raiz | Ingeniería Web | Imágenes con texto alternativo en la sección (raíz) | semanal | pendiente ·  |
| 36 | img_alt_shop | Ingeniería Web | Imágenes con texto alternativo en la sección shop | semanal | pendiente ·  |
| 37 | img_alt_tiktok | Ingeniería Web | Imágenes con texto alternativo en la sección tiktok | semanal | pendiente ·  |
| 38 | jsonld_about | Jefa de SEO | Datos estructurados (schema.org) en la sección about | semanal | pendiente ·  |
| 39 | jsonld_contact | Jefa de SEO | Datos estructurados (schema.org) en la sección contact | semanal | pendiente ·  |
| 40 | jsonld_equipo | Jefa de SEO | Datos estructurados (schema.org) en la sección equipo | semanal | pendiente ·  |
| 41 | jsonld_es | Jefa de SEO | Datos estructurados (schema.org) en la sección es | semanal | pendiente ·  |
| 42 | jsonld_find | Jefa de SEO | Datos estructurados (schema.org) en la sección find | semanal | pendiente ·  |
| 43 | jsonld_p | Jefa de SEO | Datos estructurados (schema.org) en la sección p | semanal | pendiente ·  |
| 44 | jsonld_policies | Jefa de SEO | Datos estructurados (schema.org) en la sección policies | semanal | aviso · 6 páginas sin datos estructurados en policies |
| 45 | jsonld_raiz | Jefa de SEO | Datos estructurados (schema.org) en la sección (raíz) | semanal | pendiente ·  |
| 46 | jsonld_shop | Jefa de SEO | Datos estructurados (schema.org) en la sección shop | semanal | ok · Datos estructurados presentes en shop |
| 47 | jsonld_tiktok | Jefa de SEO | Datos estructurados (schema.org) en la sección tiktok | semanal | aviso · 1 páginas sin datos estructurados en tiktok |
| 48 | lang_html | Cumplimiento y Transparencia | Atributo lang en <html> de todas las páginas | mensual | pendiente ·  |
| 49 | metas_duplicadas | Jefa de SEO | Meta descripciones repetidas en varias páginas | semanal | pendiente ·  |
| 50 | open_graph_about | Jefa de SEO | Open Graph para compartir en redes en la sección about | semanal | aviso · 1 páginas sin Open Graph completo en about |
| 51 | open_graph_contact | Jefa de SEO | Open Graph para compartir en redes en la sección contact | semanal | aviso · 1 páginas sin Open Graph completo en contact |
| 52 | open_graph_equipo | Jefa de SEO | Open Graph para compartir en redes en la sección equipo | semanal | aviso · 1 páginas sin Open Graph completo en equipo |
| 53 | open_graph_es | Jefa de SEO | Open Graph para compartir en redes en la sección es | semanal | ok · Open Graph completo en es |
| 54 | open_graph_find | Jefa de SEO | Open Graph para compartir en redes en la sección find | semanal | ok · Open Graph completo en find |
| 55 | open_graph_p | Jefa de SEO | Open Graph para compartir en redes en la sección p | semanal | aviso · 1 páginas sin Open Graph completo en p |
| 56 | open_graph_policies | Jefa de SEO | Open Graph para compartir en redes en la sección policies | semanal | aviso · 6 páginas sin Open Graph completo en policies |
| 57 | open_graph_raiz | Jefa de SEO | Open Graph para compartir en redes en la sección (raíz) | semanal | aviso · 3 páginas sin Open Graph completo en (raíz) |
| 58 | open_graph_shop | Jefa de SEO | Open Graph para compartir en redes en la sección shop | semanal | ok · Open Graph completo en shop |
| 59 | precios_sanos | Analista de Datos | Precios del catálogo dentro de un rango coherente (solo aviso) | diaria | aviso · 1445 productos con precio dudoso (solo aviso: no se cambia ningún precio ni Stripe) |
| 60 | robots_sitemap | Cumplimiento y Transparencia | robots.txt presente y con el sitemap indicado | semanal | pendiente ·  |
| 61 | seo_meta_about | Jefa de SEO | Meta descripción en la sección about | semanal | pendiente ·  |
| 62 | seo_meta_contact | Jefa de SEO | Meta descripción en la sección contact | semanal | pendiente ·  |
| 63 | seo_meta_equipo | Jefa de SEO | Meta descripción en la sección equipo | semanal | pendiente ·  |
| 64 | seo_meta_es | Jefa de SEO | Meta descripción en la sección es | semanal | pendiente ·  |
| 65 | seo_meta_find | Jefa de SEO | Meta descripción en la sección find | semanal | pendiente ·  |
| 66 | seo_meta_p | Jefa de SEO | Meta descripción en la sección p | semanal | pendiente ·  |
| 67 | seo_meta_policies | Jefa de SEO | Meta descripción en la sección policies | semanal | pendiente ·  |
| 68 | seo_meta_raiz | Jefa de SEO | Meta descripción en la sección (raíz) | semanal | pendiente ·  |
| 69 | seo_meta_shop | Jefa de SEO | Meta descripción en la sección shop | semanal | pendiente ·  |
| 70 | seo_meta_tiktok | Jefa de SEO | Meta descripción en la sección tiktok | semanal | pendiente ·  |
| 71 | seo_titulos_about | Jefa de SEO | Títulos <title> mejorables en la sección about | semanal | pendiente ·  |
| 72 | seo_titulos_contact | Jefa de SEO | Títulos <title> mejorables en la sección contact | semanal | pendiente ·  |
| 73 | seo_titulos_equipo | Jefa de SEO | Títulos <title> mejorables en la sección equipo | semanal | pendiente ·  |
| 74 | seo_titulos_es | Jefa de SEO | Títulos <title> mejorables en la sección es | semanal | pendiente ·  |
| 75 | seo_titulos_find | Jefa de SEO | Títulos <title> mejorables en la sección find | semanal | pendiente ·  |
| 76 | seo_titulos_p | Jefa de SEO | Títulos <title> mejorables en la sección p | semanal | ok · Títulos correctos en 30 páginas de p |
| 77 | seo_titulos_policies | Jefa de SEO | Títulos <title> mejorables en la sección policies | semanal | ok · Títulos correctos en 6 páginas de policies |
| 78 | seo_titulos_raiz | Jefa de SEO | Títulos <title> mejorables en la sección (raíz) | semanal | pendiente ·  |
| 79 | seo_titulos_shop | Jefa de SEO | Títulos <title> mejorables en la sección shop | semanal | pendiente ·  |
| 80 | seo_titulos_tiktok | Jefa de SEO | Títulos <title> mejorables en la sección tiktok | semanal | pendiente ·  |
| 81 | sitemap_cobertura | Jefa de SEO | Páginas públicas que faltan en el sitemap | semanal | pendiente ·  |
| 82 | sitemap_huerfanos | Jefa de SEO | URLs del sitemap que ya no tienen página | semanal | pendiente ·  |
| 83 | titulos_duplicados | Jefa de SEO | Títulos repetidos en varias páginas | semanal | pendiente ·  |
| 84 | viewport | Ingeniería Web | Meta viewport para móvil en todas las páginas | mensual | pendiente ·  |
