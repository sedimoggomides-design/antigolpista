from flask import Flask, request, jsonify, send_from_directory, session, redirect, url_for
import os
import json
import base64
from datetime import datetime
from pathlib import Path

app = Flask(__name__, static_folder="static", static_url_path="/static")
app.secret_key = "troque_esta_chave_por_uma_bem_forte"

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
UPLOADS_DIR = BASE_DIR / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)

LOG_FILE = BASE_DIR / "registros.json"
PDF_FILE = "CRLV.pdf"  # coloque aqui o nome exato do seu PDF


def carregar_registros():
    if LOG_FILE.exists():
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return []
    return []


def salvar_registros(registros):
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(registros, f, ensure_ascii=False, indent=2)


@app.route("/")
def index():
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/upload", methods=["POST"])
def upload():
    try:
        data = request.get_json(silent=True)

        if not data:
            return jsonify({"ok": False, "erro": "JSON inválido ou ausente."}), 400

        foto_data = data.get("foto")
        latitude = data.get("latitude")
        longitude = data.get("longitude")
        horario_cliente = data.get("horario_cliente")

        if not foto_data or "," not in foto_data:
            return jsonify({"ok": False, "erro": "Foto inválida."}), 400

        _, encoded = foto_data.split(",", 1)
        img_bytes = base64.b64decode(encoded)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        nome_arquivo = f"selfie_{timestamp}.png"
        caminho_arquivo = UPLOADS_DIR / nome_arquivo

        with open(caminho_arquivo, "wb") as f:
            f.write(img_bytes)

        forwarded_for = request.headers.get("X-Forwarded-For", "")
        ip = forwarded_for.split(",")[0].strip() if forwarded_for else request.remote_addr

        registro = {
            "arquivo": nome_arquivo,
            "caminho": str(caminho_arquivo),
            "ip": ip,
            "user_agent": request.headers.get("User-Agent"),
            "latitude": latitude,
            "longitude": longitude,
            "horario_cliente": horario_cliente,
            "horario_servidor": datetime.now().isoformat()
        }

        registros = carregar_registros()
        registros.append(registro)
        salvar_registros(registros)

        session["verificado"] = True
        session["arquivo_liberado"] = PDF_FILE

        return jsonify({
            "ok": True,
            "redirect_url": "/documento"
        })

    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500


@app.route("/documento")
def documento():
    if not session.get("verificado"):
        return redirect(url_for("index"))

    arquivo = session.get("arquivo_liberado", PDF_FILE)
    caminho_pdf = BASE_DIR / arquivo

    if not caminho_pdf.exists():
        return "PDF não encontrado.", 404

    return send_from_directory(BASE_DIR, arquivo)


@app.route("/logout_documento")
def logout_documento():
    session.pop("verificado", None)
    session.pop("arquivo_liberado", None)
    return redirect(url_for("index"))


@app.route("/teste_imagens")
def teste_imagens():
    return {
        "static_existe": STATIC_DIR.exists(),
        "arquivos_static": [p.name for p in STATIC_DIR.iterdir()] if STATIC_DIR.exists() else []
    }


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)