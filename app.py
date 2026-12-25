"""Prueba local: contraseña seguida de un autenticador WebAuthn USB."""
import json
import os
import sqlite3
import time
from functools import wraps

from flask import Flask, jsonify, redirect, render_template_string, request, session
from werkzeug.security import check_password_hash, generate_password_hash
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

app = Flask(__name__)
app.secret_key = os.environ.get("WEBAUTHN_DEMO_SECRET", os.urandom(32))
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict")
DB = os.path.join(app.instance_path, "demo.db")
ORIGIN = "http://localhost:5000"
RP_ID = "localhost"
os.makedirs(app.instance_path, exist_ok=True)


def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS credentials (id BLOB PRIMARY KEY, user_id INTEGER NOT NULL, public_key BLOB NOT NULL, sign_count INTEGER NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id))")
    return conn


def user(uid):
    with db() as conn:
        return conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()


def credentials(uid):
    with db() as conn:
        return conn.execute("SELECT * FROM credentials WHERE user_id=?", (uid,)).fetchall()


def password_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("password_user"):
            return jsonify(error="Primero ingresá con contraseña"), 403
        return fn(*args, **kwargs)
    return wrapped


PAGE = r"""<!doctype html><html lang=es><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Asistente Pico FIDO</title>
<style>
body{font:17px/1.5 system-ui,sans-serif;max-width:620px;margin:2rem auto;padding:0 1rem;color:#192332;background:#f5f7fb}
main{background:white;border:1px solid #d9e0e9;border-radius:16px;padding:1.5rem;box-shadow:0 6px 25px #1923320d}
h1{font-size:1.7rem;margin-top:0}h2{font-size:1.2rem;margin:0 0 .5rem}.step{color:#445c79;font-weight:700}
input,button{font:inherit;padding:.7rem;border-radius:8px}input{display:block;box-sizing:border-box;width:100%;margin:.6rem 0;border:1px solid #a9b5c5}
button{border:0;background:#1767ca;color:white;cursor:pointer;margin:.5rem 0}button.secondary{background:#e8eef5;color:#192332}
.hint{background:#eaf3ff;border-left:4px solid #1767ca;padding:1rem;border-radius:6px}.ok{background:#e8f8ec;border-left:4px solid #138a43;padding:1rem;border-radius:6px}
#status{min-height:1.5em;font-weight:600}small{color:#52647b}
</style><main>
<h1>Asistente de prueba Pico FIDO</h1>
{% if notice %}<p class=hint>{{ notice }}</p>{% endif %}
{% if authenticated %}
<p class=step>Paso 4 de 4 · Acceso completo</p><p class=ok>Ingresaste con contraseña y Pico. El servidor verificó el PIN y la respuesta de la llave.</p>
<p><a href=/private>Comprobar acceso a la página protegida</a></p>
<form method=post action=/logout><button>Cerrar sesión y volver a probar</button></form>
{% elif not password_user %}
<p class=step>Paso 1 de 4 · Cuenta de prueba</p><p>Creá una cuenta nueva o ingresá con una que ya creaste aquí. Usá una contraseña de prueba, distinta de tus cuentas reales.</p>
<form method=post action=/create><h2>Crear cuenta</h2><input name=name placeholder="Nombre de prueba" autocomplete=username required><input type=password name=password placeholder="Contraseña de prueba (12 caracteres o más)" autocomplete=new-password required minlength=12><button>Crear cuenta</button></form>
<form method=post action=/password><h2>Ya tengo una cuenta de prueba</h2><input name=name placeholder="Nombre de prueba" autocomplete=username required><input type=password name=password placeholder="Contraseña de prueba" autocomplete=current-password required><button>Ingresar contraseña</button></form>
{% elif not registered %}
<p class=step>Paso 2 de 4 · Vincular la Pico</p><p>La contraseña fue aceptada. Ahora registrá esta Pico como segundo factor de esta cuenta de prueba.</p>
<p class=hint>Al abrirse el diálogo del navegador, elegí la llave USB si te pregunta. Si dice <strong>“Touch your security key”</strong>, presioná y soltá una vez <strong>BOOTSEL</strong> en la Pico. Si pide un PIN, escribilo en el diálogo del navegador.</p>
<button onclick="ceremony('register')">Registrar Pico ahora</button>
<form method=post action=/logout><button class=secondary>Volver al inicio</button></form>
{% elif just_registered %}
<p class=step>Paso 3 de 4 · Registro completo</p><p class=ok>La Pico quedó registrada. Cerrá sesión para probar un ingreso nuevo con contraseña y llave.</p>
<form method=post action=/logout><button>Cerrar sesión para probar el acceso</button></form>
{% else %}
<p class=step>Paso 3 de 4 · Probar el segundo factor</p><p>La Pico está registrada para esta cuenta de prueba. Terminá el acceso con ella.</p>
<p class=hint>Cuando el navegador pida tocar la llave, presioná y soltá <strong>BOOTSEL</strong>. Ingresá el PIN solo si el navegador lo solicita.</p>
<button onclick="ceremony('authenticate')">Continuar con la Pico</button>
<form method=post action=/logout><button class=secondary>Cerrar sesión para probar desde cero</button></form>
{% endif %}
<p id=status role=status aria-live=polite></p><small>Prueba local en este equipo. No uses cuentas reales.</small>
<script>
function decode(s){s=s.replace(/-/g,'+').replace(/_/g,'/');const b=atob(s);return Uint8Array.from(b,c=>c.charCodeAt(0))}
function encode(b){let s='';for(const c of new Uint8Array(b))s+=String.fromCharCode(c);return btoa(s).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'')}
async function ceremony(kind){
 const status=document.getElementById('status');
 try {
  status.textContent='Esperando al navegador y a la Pico. Presioná y soltá BOOTSEL cuando lo pida.';
  const o=await fetch('/'+kind+'/begin',{method:'POST'});const options=await o.json();if(!o.ok)throw Error(options.error);
  options.challenge=decode(options.challenge);
  if(kind==='register'){options.user.id=decode(options.user.id);options.excludeCredentials=(options.excludeCredentials||[]).map(c=>({...c,id:decode(c.id)}))}
  else options.allowCredentials=(options.allowCredentials||[]).map(c=>({...c,id:decode(c.id)}));
  const c=kind==='register'?await navigator.credentials.create({publicKey:options}):await navigator.credentials.get({publicKey:options});
  const response={id:c.id,rawId:encode(c.rawId),type:c.type,clientExtensionResults:c.getClientExtensionResults(),response:{clientDataJSON:encode(c.response.clientDataJSON)}};
  if(kind==='register'){response.response.attestationObject=encode(c.response.attestationObject);response.response.transports=c.response.getTransports?.()||[]}
  else {response.response.authenticatorData=encode(c.response.authenticatorData);response.response.signature=encode(c.response.signature);response.response.userHandle=c.response.userHandle?encode(c.response.userHandle):null}
  const v=await fetch('/'+kind+'/finish',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(response)});const result=await v.json();status.textContent=result.message||result.error;if(!v.ok)throw Error(result.error);window.location.reload();
 } catch(e){status.textContent=e.message}
}
</script></html>"""


@app.get("/")
def index():
    uid = session.get("password_user")
    return render_template_string(
        PAGE, password_user=bool(uid), authenticated=bool(session.get("authenticated")),
        registered=bool(credentials(uid)) if uid else False,
        just_registered=bool(session.get("just_registered")), notice=session.pop("notice", None),
    )


@app.post("/create")
def create():
    name = request.form.get("name", "").strip()
    password = request.form.get("password", "")
    if not name or len(password) < 12:
        return "Usuario y contraseña de al menos 12 caracteres requeridos", 400
    try:
        with db() as conn:
            result = conn.execute("INSERT INTO users(name,password_hash) VALUES(?,?)", (name, generate_password_hash(password)))
    except sqlite3.IntegrityError:
        session["notice"] = "Ese nombre ya existe. Ingresá con la contraseña de esa cuenta o elegí otro nombre."
        return redirect("/")
    session.clear()
    session["password_user"] = result.lastrowid
    session["notice"] = "Cuenta creada. Ya ingresaste la contraseña; ahora vinculá la Pico."
    return redirect("/")


@app.post("/password")
def password():
    with db() as conn:
        row = conn.execute("SELECT * FROM users WHERE name=?", (request.form.get("name", ""),)).fetchone()
    session.clear()
    if not row or not check_password_hash(row["password_hash"], request.form.get("password", "")):
        session["notice"] = "Nombre o contraseña incorrectos. Volvé a intentarlo."
        return redirect("/")
    session["password_user"] = row["id"]
    return redirect("/")


@app.post("/logout")
def logout():
    session.clear()
    return redirect("/")


@app.post("/register/begin")
@password_required
def register_begin():
    uid = session["password_user"]
    if credentials(uid):
        return jsonify(error="Ya hay una llave registrada para esta cuenta"), 409
    options = generate_registration_options(
        rp_id=RP_ID, rp_name="Pico FIDO local", user_id=str(uid).encode(), user_name=user(uid)["name"],
        authenticator_selection=AuthenticatorSelectionCriteria(resident_key=ResidentKeyRequirement.DISCOURAGED, user_verification=UserVerificationRequirement.REQUIRED),
    )
    session["challenge"] = bytes_to_base64url(options.challenge)
    session["ceremony"] = "register"
    session["challenge_time"] = time.time()
    return app.response_class(options_to_json(options), mimetype="application/json")


def consume(kind):
    if session.pop("ceremony", None) != kind:
        raise ValueError("Ceremonia no iniciada")
    issued = session.pop("challenge_time", 0)
    challenge = session.pop("challenge", "")
    if time.time() - issued > 120 or not challenge:
        raise ValueError("Desafío vencido")
    return base64url_to_bytes(challenge)


@app.post("/register/finish")
@password_required
def register_finish():
    try:
        challenge = consume("register")
        result = verify_registration_response(
            credential=request.get_json(), expected_challenge=challenge,
            expected_rp_id=RP_ID, expected_origin=ORIGIN, require_user_verification=True,
        )
        with db() as conn:
            conn.execute("INSERT INTO credentials VALUES(?,?,?,?)", (result.credential_id, session["password_user"], result.credential_public_key, result.sign_count))
        session["just_registered"] = True
        return jsonify(message="Registro verificado; UV/PIN confirmado por el servidor")
    except (ValueError, KeyError, TypeError, sqlite3.Error, WebAuthnException) as exc:
        return jsonify(error=str(exc)), 400


@app.post("/authenticate/begin")
@password_required
def authenticate_begin():
    rows = credentials(session["password_user"])
    if not rows:
        return jsonify(error="Primero registrá la Pico"), 409
    options = generate_authentication_options(
        rp_id=RP_ID, allow_credentials=[PublicKeyCredentialDescriptor(id=r["id"]) for r in rows],
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    session["challenge"] = bytes_to_base64url(options.challenge)
    session["ceremony"] = "authenticate"
    session["challenge_time"] = time.time()
    return app.response_class(options_to_json(options), mimetype="application/json")


@app.post("/authenticate/finish")
@password_required
def authenticate_finish():
    try:
        challenge = consume("authenticate")
        data = request.get_json()
        credential_id = base64url_to_bytes(data["rawId"])
        with db() as conn:
            row = conn.execute("SELECT * FROM credentials WHERE id=? AND user_id=?", (credential_id, session["password_user"])).fetchone()
        if row is None:
            return jsonify(error="Llave no registrada"), 403
        result = verify_authentication_response(
            credential=data, expected_challenge=challenge, expected_rp_id=RP_ID,
            expected_origin=ORIGIN, credential_public_key=row["public_key"],
            credential_current_sign_count=row["sign_count"], require_user_verification=True,
        )
        with db() as conn:
            conn.execute("UPDATE credentials SET sign_count=? WHERE id=?", (result.new_sign_count, credential_id))
        session["authenticated"] = True
        return jsonify(message="Acceso completo: contraseña + Pico, con UV verificado")
    except (ValueError, KeyError, TypeError, sqlite3.Error, WebAuthnException) as exc:
        return jsonify(error=str(exc)), 400


@app.get("/private")
def private():
    if not session.get("authenticated"):
        return "Segundo factor pendiente", 403
    return "Acceso autorizado"


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
