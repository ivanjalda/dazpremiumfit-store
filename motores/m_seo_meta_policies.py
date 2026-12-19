# -*- coding: utf-8 -*-
"""DAZ Premium Fit · Meta descripción en la sección policies (motor seo_meta_policies, generado por la fábrica el 2026-12-19; solo este negocio)."""
import re
import json
import os
from base import motor, titulo_de, meta_desc
import util_fab as U
import perfil


@motor(id="seo_meta_policies", rol="Jefa de SEO", desc="Meta descripción en la sección policies", fuente="HTML del sitio", freq="semanal")
def seo_meta_policies(ctx):
    SECCION = 'policies'
    pags = U.paginas_de(ctx, SECCION)
    malos = [rel for rel, h in sorted(pags.items()) if len(meta_desc(h)) < 50]
    if malos:
        return U.resultado("aviso", "%d páginas sin meta descripción útil en %s" % (len(malos), SECCION),
                           ["Escribir una meta descripción de 70-155 caracteres, única por página"], malos, n=len(malos))
    return U.resultado("ok", "Meta descripción presente en %d páginas de %s" % (len(pags), SECCION), n=0)
