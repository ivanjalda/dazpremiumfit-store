"""IndexNow: avisa gratis a Bing (y a Yandex, Seznam, Naver…) de las páginas nuevas de dazpremiumfit.com.

Uso en publicar-web.yml:
  python3 scripts/indexnow.py antes    → guarda la lista de páginas que hay publicadas ahora
  python3 scripts/indexnow.py despues  → tras publicar, avisa solo de las páginas nuevas
                                          (la primera vez, de todas)
Sin cuentas ni claves secretas: la clave pública es el archivo 70af835c3f3dbd6931add967a8eb17af.txt de la raíz.
"""
import json, os, re, sys, urllib.request

KEY = "70af835c3f3dbd6931add967a8eb17af"
HOST = "dazpremiumfit.com"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TMP = "/tmp/indexnow_antes.json"


def live(path):
    try:
        with urllib.request.urlopen(f"https://{HOST}/{path}", timeout=20) as r:
            return r.read().decode("utf-8", "ignore")
    except Exception:
        return ""


def urls(xml):
    return set(re.findall(r"<loc>([^<]+)</loc>", xml or ""))


def main(paso):
    if paso == "antes":
        data = {"urls": sorted(urls(live("sitemap.xml"))), "key_live": live(f"{KEY}.txt").strip() == KEY}
        json.dump(data, open(TMP, "w"))
        print(f"IndexNow: {len(data['urls'])} páginas publicadas ahora")
        return
    antes = json.load(open(TMP)) if os.path.exists(TMP) else {"urls": [], "key_live": False}
    nuevas = urls(open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read())
    lista = sorted(nuevas if not antes["key_live"] else nuevas - set(antes["urls"]))
    lista = [u for u in lista if u.startswith(f"https://{HOST}/")][:10000]
    if not lista:
        print("IndexNow: sin páginas nuevas"); return
    body = json.dumps({"host": HOST, "key": KEY, "keyLocation": f"https://{HOST}/{KEY}.txt", "urlList": lista}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body,
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"IndexNow: {len(lista)} páginas avisadas (respuesta {r.status})")
    except Exception as e:  # nunca para la publicación de la web
        print(f"IndexNow: aviso no enviado ({e})")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "despues")
