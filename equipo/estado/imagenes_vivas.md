# Comprobador de fotos

**ERROR: ValueError: unknown url type: 'assets/verified/wish4/creatine.jpg'**

## Acciones
- Revisar el motor imagenes_vivas: ValueError

```
e/runner/work/dazpremiumfit-store/dazpremiumfit-store/equipo/nucleo.py", line 190, in http
    req = urllib.request.Request(url, method=metodo, data=datos, headers={"User-Agent": "Mozilla/5.0 (compatible; equipo-web/1.0)", **(cabeceras or {})})
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/urllib/request.py", line 318, in __init__
    self.full_url = url
    ^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/urllib/request.py", line 344, in full_url
    self._parse()
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/urllib/request.py", line 373, in _parse
    raise ValueError("unknown url type: %r" % self.full_url)
ValueError: unknown url type: 'assets/verified/wish4/creatine.jpg'

```

— Podium · Guardia, equipo de BETELGEUSE (DAZ Premium Fit)
