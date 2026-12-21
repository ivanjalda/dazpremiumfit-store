# -*- coding: utf-8 -*-
"""DAZ Premium Fit · Open Graph para compartir en redes en la sección policies (motor open_graph_policies, generado por la fábrica el 2026-12-21; solo este negocio)."""
import re
import json
import os
from base import motor, titulo_de, meta_desc
import util_fab as U
import perfil


@motor(id="open_graph_policies", rol="Jefa de SEO", desc="Open Graph para compartir en redes en la sección policies", fuente="HTML del sitio", freq="semanal")
def open_graph_policies(ctx):
    SECCION = 'policies'
    pags = U.paginas_de(ctx, SECCION)
    malos = []
    for rel, h in sorted(pags.items()):
        if not re.search(r'(?i)property=["\']og:title', h or "") or not re.search(r'(?i)property=["\']og:image', h or ""):
            malos.append(rel)
    if malos:
        return U.resultado("aviso", "%d páginas sin Open Graph completo en %s" % (len(malos), SECCION),
                           ["Añadir og:title y og:image para que se vean bien al compartir"], malos, n=len(malos))
    return U.resultado("ok", "Open Graph completo en %s" % SECCION, n=0)
