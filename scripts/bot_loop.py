#!/usr/bin/env python3
"""
BOT DE TELEGRAM SIEMPRE ESCUCHANDO (unos 50 minutos por vuelta; al terminar se vuelve a lanzar solo).

- Botones ✅ / ❌ de productos nuevos → guarda tu decisión al momento y te contesta.
- Botón «🚫 No retirar» de los productos que no venden → el producto se queda (si no lo pulsas, a las 48 h se oculta).
- Botón «🚫 No publicar» de las publicaciones de redes → la cancela para siempre, cambia el mensaje a «Cancelada»
  y lo guarda en GitHub en ese mismo momento. Si no lo pulsas, la publicación sale sola a las 2 horas
  (después de pasar la revisión automática).
- Mensajes de texto → el asistente te entiende y hace lo que pides (ocultar, mostrar, mover, diseños nuevos…).
- Fotos y archivos → se dejan en cola para el buzón de la tienda (diseños, productos, exportaciones).
Cada pocos minutos guarda los cambios en GitHub.
"""

import json
import os
import subprocess
import sys
import time
import traceback
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dz_common import ROOT, env, load_json, save_json, telegram, tg_ready  # noqa: E402

RUN_SECONDS = int(os.environ.get("BOT_SEGUNDOS", "3000"))
LATIDO_SEGUNDOS = 600  # menos que los 900 s que espera telegram_inbox.py


def log(m):
    print(f"[bot] {m}", flush=True)


def heartbeat():
    save_json("bot_loop.json", {"vivo": int(time.time())})


def dispatch(workflow):
    token, repo = os.environ.get("GITHUB_TOKEN", ""), os.environ.get("GITHUB_REPOSITORY", "")
    if not token or not repo:
        return
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches",
                                     data=json.dumps({"ref": "main"}).encode(), method="POST",
                                     headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                              "User-Agent": "dpf-bot"})
        urllib.request.urlopen(req, timeout=30).read()
    except Exception as e:
        log(f"no pude lanzar {workflow}: {str(e)[:100]}")


def git_save(msg):
    try:
        if not subprocess.run(["git", "status", "--porcelain", "data"], cwd=ROOT, capture_output=True, text=True).stdout.strip():
            return
        subprocess.run(["git", "add", "-A", "data"], cwd=ROOT)
        subprocess.run(["git", "commit", "-q", "-m", msg], cwd=ROOT)
        subprocess.run(["git", "stash", "-u", "-q"], cwd=ROOT)
        for i in range(5):
            if subprocess.run(["git", "pull", "--rebase", "-X", "theirs", "-q"], cwd=ROOT).returncode == 0 and \
                    subprocess.run(["git", "push", "-q"], cwd=ROOT).returncode == 0:
                return
            subprocess.run(["git", "rebase", "--abort"], cwd=ROOT, capture_output=True)
            time.sleep(5 * (i + 1))
    except Exception as e:
        log(f"guardar: {str(e)[:100]}")


def on_button(q, me):
    import aprobacion
    data = q.get("data") or ""
    if str((q.get("from") or {}).get("id")) != me:
        return
    if data.startswith("veto:ret:"):  # botón «🚫 No retirar» de productos que no venden
        on_retirada_button(data, q.get("message") or {}, me, q)
        return
    text = aprobacion.decide(data)
    try:
        telegram("answerCallbackQuery", {"callback_query_id": q["id"], "text": text[:190]})
    except Exception:
        pass
    msg = q.get("message") or {}
    if ":post:" in data:  # publicaciones de redes: botón «🚫 No publicar» (y botones antiguos)
        on_post_button(data, msg, me, text)
        return
    try:  # quita los botones y deja escrita la decisión
        mark = "✅ APROBADO" if data.startswith("si") else "❌ DESCARTADO"
        if msg.get("caption") is not None:
            telegram("editMessageCaption", {"chat_id": me, "message_id": msg.get("message_id"),
                                            "caption": (mark + "\n\n" + msg.get("caption", ""))[:1000]})
        else:
            telegram("editMessageText", {"chat_id": me, "message_id": msg.get("message_id"),
                                         "text": (mark + "\n\n" + msg.get("text", ""))[:4000]})
    except Exception:
        pass
    telegram("sendMessage", {"chat_id": me, "text": text})


def on_retirada_button(data, msg, me, q):
    """«🚫 No retirar»: el producto se queda en la tienda; se guarda ya en GitHub para que el motor diario lo respete."""
    import retirada
    text = retirada.decide(data)
    try:
        telegram("answerCallbackQuery", {"callback_query_id": q["id"], "text": text[:190]})
    except Exception:
        pass
    est = retirada.estado_de(data.split(":", 2)[2])
    mark = {"vetada": "🚫 No se retira", "retirada": "Ya estaba oculto"}.get(est)
    if mark:
        try:  # quita el botón y deja escrito cómo quedó
            telegram("editMessageCaption", {"chat_id": me, "message_id": msg.get("message_id"),
                                            "caption": (mark + "\n\n" + msg.get("caption", ""))[:1000]})
        except Exception:
            pass
    if est == "vetada":
        git_save("Bot de Telegram: producto que se queda con «No retirar»")
    telegram("sendMessage", {"chat_id": me, "text": text})


def on_post_button(data, msg, me, text):
    """«🚫 No publicar»: el mensaje pasa a «Cancelada» y se guarda ya en GitHub (para que no salga)."""
    import aprobacion
    slot = data.split(":", 2)[2]
    est = aprobacion.estado_post(slot)
    mark = {"cancelada": "🚫 Cancelada", "fallida": "🚫 Cancelada",
            "publicada": "✅ Ya publicada"}.get(est)
    if mark:
        try:  # quita el botón y deja escrito cómo quedó
            if msg.get("caption") is not None:
                telegram("editMessageCaption", {"chat_id": me, "message_id": msg.get("message_id"),
                                                "caption": (mark + "\n\n" + msg.get("caption", ""))[:1000]})
            else:
                telegram("editMessageText", {"chat_id": me, "message_id": msg.get("message_id"),
                                             "text": (mark + "\n\n" + msg.get("text", ""))[:4000]})
        except Exception:
            pass
    if est == "cancelada":
        git_save("Bot de Telegram: publicación cancelada con «No publicar»")
    telegram("sendMessage", {"chat_id": me, "text": text})


def on_customer(m, me):
    """Mensaje de un cliente (no del dueño): respuesta al momento y, si hace falta, aviso al dueño."""
    import atencion_cliente as ac
    chat = (m.get("chat") or {})
    if chat.get("type") != "private":
        return
    text = (m.get("text") or m.get("caption") or "").strip()
    user = m.get("from") or {}
    lang = user.get("language_code") or ""
    if not text and (m.get("photo") or m.get("document")):
        text = "(foto/archivo)"
    answer, al_dueno = ac.responder(text, lang)
    telegram("sendMessage", {"chat_id": chat.get("id"), "text": answer, "disable_web_page_preview": "true"})
    if text.lower().startswith("/start club"):  # nueva suscripción: el dueño quiere saberlo
        name = " ".join(x for x in (user.get("first_name"), user.get("last_name")) if x)
        telegram("sendMessage", {"chat_id": me, "text": f"🎉 Nuevo miembro del Club DPF (Telegram): {name or 'sin nombre'}"})
        return
    if al_dueno:
        name = " ".join(x for x in (user.get("first_name"), user.get("last_name")) if x)
        motivo = "Pide revisar un pedido / devolución / reembolso" if any(
            k in ac.temas(text) for k in ("devolucion", "pedido")) else "El asistente no supo contestar"
        telegram("sendMessage", {"chat_id": me, "text": ac.aviso_dueno(chat.get("id"), name, text, motivo)})
        if m.get("photo") or m.get("document"):
            try:
                telegram("forwardMessage", {"chat_id": me, "from_chat_id": chat.get("id"), "message_id": m.get("message_id")})
            except Exception:
                pass


def on_message(m, me):
    if str((m.get("chat") or {}).get("id")) != me:
        on_customer(m, me)
        return
    rep = (m.get("reply_to_message") or {}).get("text") or ""
    if rep:
        import atencion_cliente as ac
        dest = ac.destino_de_respuesta(rep)
        if dest and (m.get("text") or "").strip():
            telegram("sendMessage", {"chat_id": dest, "text": m["text"].strip()})
            telegram("sendMessage", {"chat_id": me, "text": "✅ Enviado al cliente."})
            return
    if m.get("photo") or m.get("document") or m.get("video"):
        q = load_json("tg_cola.json", {"mensajes": []})
        q["mensajes"].append(m)
        save_json("tg_cola.json", q)
        telegram("sendMessage", {"chat_id": me, "text": "📥 Recibido. Lo proceso en la próxima vuelta de la tienda (máx. 1 hora)."})
        return
    text = (m.get("text") or "").strip()
    if not text:
        return
    try:
        telegram("sendChatAction", {"chat_id": me, "action": "typing"})
    except Exception:
        pass
    try:
        import asistente
        answer = asistente.responder(text)
    except Exception as e:
        answer = f"He tenido un problema entendiendo eso ({str(e)[:80]}). Prueba a decírmelo de otra forma."
    for i in range(0, len(answer or ""), 3900):
        telegram("sendMessage", {"chat_id": me, "text": answer[i:i + 3900], "disable_web_page_preview": "true"})


def main():
    if not tg_ready():
        log("Sin Telegram configurado.")
        return 0
    me = str(env("TELEGRAM_CHAT_ID"))
    try:
        telegram("deleteWebhook", {})
    except Exception:
        pass
    state = load_json("telegram_state.json", {"offset": 0})
    end, last_save = time.time() + RUN_SECONDS, time.time()
    last_beat = time.time()
    heartbeat()
    while time.time() < end:
        try:
            ups = telegram("getUpdates", {"offset": state.get("offset", 0), "timeout": 25,
                                          "allowed_updates": '["message","callback_query"]'}).get("result", [])
        except Exception as e:
            log(f"Telegram: {str(e)[:100]}")
            time.sleep(10)
            continue
        for u in ups:
            state["offset"] = u["update_id"] + 1
            save_json("telegram_state.json", state)
            try:
                if u.get("callback_query"):
                    on_button(u["callback_query"], me)
                elif u.get("message"):
                    on_message(u["message"], me)
            except Exception:
                log(traceback.format_exc()[-400:])
        # El latido («sigo vivo») solo se renueva cada 10 min: telegram_inbox.py lo da por bueno 15 min.
        # Antes se guardaba cada 2,5 min aunque no hubiera nada nuevo: ~24 commits por hora y,
        # con cada uno, la web entera se volvía a publicar. Tus botones y mensajes se siguen
        # guardando al momento (cada 2,5 min como mucho), porque esos sí cambian los datos.
        if time.time() - last_beat > LATIDO_SEGUNDOS:
            heartbeat()
            last_beat = time.time()
        if time.time() - last_save > 150:
            git_save("Bot de Telegram: tus decisiones y mensajes")
            last_save = time.time()
    heartbeat()
    git_save("Bot de Telegram: tus decisiones y mensajes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
