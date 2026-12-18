# -*- coding: utf-8 -*-
"""DAZ Premium Fit · Títulos <title> mejorables en la sección policies (motor seo_titulos_policies, generado por la fábrica el 2026-12-18; solo este negocio)."""
import re
import json
import os
from base import motor, titulo_de, meta_desc
import util_fab as U
import perfil


@motor(id="seo_titulos_policies", rol="Jefa de SEO", desc="Títulos <title> mejorables en la sección policies", fuente="HTML del sitio", freq="semanal")
def seo_titulos_policies(ctx):
    SECCION = 'policies'
    pags = U.paginas_de(ctx, SECCION)
    malos = []
    for rel, h in sorted(pags.items()):
        t = titulo_de(h)
        if not t:
            malos.append(rel + " (sin título)")
        elif len(t) < 15:
            malos.append(rel + " (título muy corto)")
        elif len(t) > 65:
            malos.append("%s (título largo, %d)" % (rel, len(t)))
    if malos:
        return U.resultado("aviso", "%d páginas con el título mejorable en %s" % (len(malos), SECCION),
                           ["Dejar un <title> único de 15-65 caracteres con la palabra clave"], malos, n=len(malos))
    return U.resultado("ok", "Títulos correctos en %d páginas de %s" % (len(pags), SECCION), n=0)
