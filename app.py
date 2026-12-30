"""No Cheating desktop app. Created by Sabir MGALLES."""
import os, secrets, socket, subprocess, sys, threading, time, urllib.request, webbrowser

BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(os.getenv("LOCALAPPDATA") or os.path.expanduser("~"), "SentinelRF")
os.makedirs(DATA, exist_ok=True)
if sys.stdout is None or "--smoke" not in sys.argv:        # windowed exe has no console
    sys.stdout = sys.stderr = open(os.path.join(DATA, "sentinel.log"), "a", encoding="utf-8", buffering=1)


def secret(name, make):
    path = os.path.join(DATA, name)
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(make())
    with open(path) as f:
        return f.read().strip()


from cryptography.fernet import Fernet
DEMO = "--demo" in sys.argv          # test window: simulated data, separate database and port
PORT = 8001 if DEMO else 8000
URL = f"http://127.0.0.1:{PORT}"
os.environ.update(
    PASSWORD_SIMPLE="1",
    SEED_DEMO="0", SIMULATION="0", ENABLE_DOCS="0", SENSOR_PASSWORD_LOGIN="0",
    DATABASE_URL="sqlite:///" + os.path.join(DATA, "sentinel.db").replace("\\", "/"),
    JWT_SECRET=secret("jwt.key", lambda: secrets.token_urlsafe(48)),
    ENCRYPTION_KEY=secret("data.key", lambda: Fernet.generate_key().decode()),
    SERVE_FRONTEND_DIR=os.path.join(BASE, "frontend", "dist"),
    ML_MODEL_PATH=os.path.join(BASE, "data_science", "models", "random_forest.joblib"))
PINFILE = os.path.join(DATA, "pin.hash")
if DEMO:
    demo_db = os.path.join(DATA, "demo.db")
    if os.path.exists(demo_db):
        os.remove(demo_db)          # fresh test data each time; the real database is never touched
    os.environ.update(SEED_DEMO="1", SIMULATION="1", DEMO_PASSWORD=secrets.token_urlsafe(24), JWT_SECRET=secrets.token_urlsafe(48),
                      CORS_ORIGINS=URL, DATABASE_URL="sqlite:///" + demo_db.replace("\\", "/"))
if os.path.exists(PINFILE):
    with open(PINFILE) as f:
        os.environ["PIN_HASH"] = f.read().strip()

import uvicorn
from sqlalchemy import select
from backend.app.main import app
from backend.app.signup import router as signup_router
from backend.app.db import Base, SessionLocal, engine
from backend.app.models import Exam, User
from backend.app.cli import create_admin
from backend.app.apikeys import create_api_key
from rf_monitoring import netscan, serial_sensor
from backend.app.config import settings
from backend.app.mailer import send_mail
from backend.app.security import hash_password


count = len(app.router.routes)
app.include_router(signup_router)
new = app.router.routes[count:]
del app.router.routes[count:]
app.router.routes[0:0] = new


def open_app():
    """Own window without address bar (Edge app mode); falls back to the default browser."""
    for root in (os.getenv("ProgramFiles(x86)"), os.getenv("ProgramFiles")):
        edge = os.path.join(root or "", "Microsoft", "Edge", "Application", "msedge.exe")
        if root and os.path.exists(edge):
            subprocess.Popen([edge, "--app=" + URL, "--start-maximized"])
            return
    webbrowser.open(URL)


def live_exam():
    with SessionLocal() as db:
        return db.scalar(select(Exam.id).where(Exam.status == "live"))


def serve():
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_config=None))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(60):
        try:
            urllib.request.urlopen(URL + "/api/health", timeout=1)
            return
        except OSError:
            time.sleep(0.5)
    raise RuntimeError("Server error / خطأ: " + DATA)


MAILFILE = os.path.join(DATA, "mail.enc")
last_mail = 0.0


def use_gmail(user, pw):
    settings.SMTP_HOST, settings.SMTP_PORT, settings.SMTP_STARTTLS = "smtp.gmail.com", 587, True
    settings.SMTP_USER = settings.SMTP_FROM = user
    settings.SMTP_PASSWORD = pw


def load_gmail():
    if os.path.exists(MAILFILE):
        with open(MAILFILE, "rb") as f:
            use_gmail(*Fernet(os.environ["ENCRYPTION_KEY"].encode()).decrypt(f.read()).decode().split("\n"))


def connect_gmail(win):
    from tkinter import messagebox, simpledialog
    user = simpledialog.askstring("Gmail", "Gmail:", parent=win)
    pw = user and simpledialog.askstring("Gmail", "Mot de passe d'application / App password / كلمة مرور التطبيق:", show="*", parent=win)
    if not pw:
        return
    pw = pw.replace(" ", "")
    use_gmail(user.strip(), pw)
    if send_mail(user.strip(), "No Cheating", "Test OK. Created by Sabir MGALLES"):
        with open(MAILFILE, "wb") as f:
            f.write(Fernet(os.environ["ENCRYPTION_KEY"].encode()).encrypt(f"{user.strip()}\n{pw}".encode()))
        messagebox.showinfo("Gmail", "OK ✅")
    else:
        settings.SMTP_HOST = ""
        messagebox.showerror("Gmail", "Échec / Failed / فشل")


def alert(signal):
    global last_mail
    if settings.SMTP_HOST and time.time() - last_mail > 300:
        last_mail = time.time()
        send_mail(settings.SMTP_USER, "No Cheating: alert",
                  f"New access point / Nouveau point d'accès / نقطة وصول جديدة ({signal}). Human check required.")


def set_pin(win):
    """Ask twice for a 6-digit code; only its salted hash is stored."""
    from tkinter import messagebox, simpledialog
    ask = lambda text: simpledialog.askstring("No Cheating", text, show="*", parent=win)
    while True:
        pin = ask("Code à 6 chiffres / 6-digit code / رمز من 6 أرقام:")
        if pin is None:
            return False
        if len(pin) == 6 and pin.isdigit() and ask("Confirmer / Confirm / أعد الرمز:") == pin:
            break
        messagebox.showerror("No Cheating", "6 chiffres identiques deux fois / 6 digits, twice the same")
    os.environ["PIN_HASH"] = hash_password(pin)
    with open(PINFILE, "w") as f:
        f.write(os.environ["PIN_HASH"])
    return True


def first_admin(win):
    with SessionLocal() as db:
        if not db.scalar(select(User.id)):
            create_admin(db, "admin@local.app", "A1" + secrets.token_urlsafe(30))      # never typed: the code opens this account
    return bool(os.environ.get("PIN_HASH")) or set_pin(win)


def start_demo():
    cmd = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(__file__)]
    subprocess.Popen(cmd + ["--demo"], env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})


def main():
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", PORT)) == 0:
            raise RuntimeError(f"Port {PORT} déjà utilisé / already in use")
    Base.metadata.create_all(engine)
    if "--smoke" in sys.argv:
        serve()
        urllib.request.urlopen(URL + "/")
        print("SMOKE OK")
        return
    import tkinter as tk
    win = tk.Tk()
    win.withdraw()
    if DEMO:
        serve()
        win.deiconify()
        win.title("No Cheating - TEST")
        tk.Label(win, text="MODE TEST : données simulées\nSIMULATED DATA", font=("Segoe UI", 12, "bold")).pack(pady=14)
        tk.Button(win, text="Ouvrir / Open", command=open_app).pack(pady=4)
        tk.Button(win, text="Arrêter / Stop", command=win.destroy).pack(pady=4)
        win.geometry("340x200")
        open_app()
        win.mainloop()
        return
    if not first_admin(win):
        return
    with SessionLocal() as db:        # restarting the desktop app clears temporary lockouts
        db.query(User).update({User.failed_attempts: 0, User.locked_until: None})
        db.commit()
    serve()
    with SessionLocal() as db:
        _, key = create_api_key(db, "wifi-local", "rf", "desktop-app", days=7)
    threading.Thread(target=netscan.main, args=(key, live_exam, alert), daemon=True).start()
    win.deiconify()
    win.title("No Cheating")
    load_gmail()
    T = {"Français": ("En marche ✅", "Ouvrir le tableau de bord", "Connecter Gmail", "Arrêter"),
         "English": ("Running ✅", "Open dashboard", "Connect Gmail", "Stop"),
         "العربية": ("يعمل ✅", "فتح لوحة المراقبة", "ربط Gmail", "إيقاف")}
    lang = tk.StringVar(value="Français")
    title = tk.Label(win, font=("Segoe UI", 13, "bold"), wraplength=340)
    title.pack(pady=(14, 2))
    tk.Label(win, text="Created by Sabir MGALLES").pack()
    buttons = [tk.Button(win, command=c) for c in (open_app, lambda: connect_gmail(win), win.destroy)]
    for b in buttons:
        b.pack(pady=4)

    def show(value):
        title.config(text="No Cheating\n" + T[value][0])
        for b, label in zip(buttons, T[value][1:]):
            b.config(text=label)

    tk.Button(win, text="Mode test (données démo)", command=start_demo).pack(pady=4)
    tk.Button(win, text="Changer le code / Change code", command=lambda: set_pin(win)).pack(pady=4)
    tk.OptionMenu(win, lang, *T, command=show).pack()
    show(lang.get())
    win.geometry("380x380")
    threading.Thread(target=serial_sensor.main, args=(key, live_exam, alert), daemon=True).start()
    open_app()
    win.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        import traceback; traceback.print_exc()
        if "--smoke" in sys.argv:
            sys.exit(1)
        from tkinter import messagebox
        messagebox.showerror("No Cheating", str(e))
