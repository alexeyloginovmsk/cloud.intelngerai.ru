"""One launch path for local MLX, external API, and production."""
import os
import platform
import signal
import subprocess
import sys
import shutil
from urllib.parse import urlparse
from dotenv import load_dotenv
import httpx

def main():
    load_dotenv()
    mode = os.getenv("AI_MODE", "both")
    env = os.getenv("APP_ENV","development")
    host = os.getenv("HOST", "127.0.0.1")
    port = os.getenv("PORT", "8001" if env == "production" else "8002")
    ai = server = None

    def stop(signum, frame):
        raise SystemExit(128+signum)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    try:
        # Never start serving traffic until migrations have succeeded.
        subprocess.run([sys.executable,"-m","flask","--app","app","db","upgrade"],check=True)
        if mode in ("local","both") and os.getenv("AI_AUTOSTART","true").lower() in ("true","1","yes"):
            url = os.getenv("AI_BASE_URL","http://127.0.0.1:8080/v1").rstrip("/")
            try:
                response = httpx.get(url+"/models",timeout=3,trust_env=False)
                response.raise_for_status()
                ready = True
            except httpx.HTTPError:
                ready = False
            if not ready:
                address = urlparse(url)
                if (address.scheme=="http" and address.hostname in ("127.0.0.1","localhost")
                    and address.path=="/v1" and platform.system()=="Darwin"
                    and platform.machine()=="arm64" and shutil.which("mlx_lm.server")):
                    model = os.getenv("AI_MODEL","Qwen/Qwen3-4B-MLX-4bit")
                    print(f"Starting MLX: {model}",flush=True)
                    ai = subprocess.Popen(["mlx_lm.server","--model",model,"--host","127.0.0.1","--port",str(address.port or 80)])
                else:
                    print("Local AI unavailable. Start a compatible model server or configure remote mode.",flush=True)
        if env == "production" and mode in ("local","both"):
            print("Production local AI must be a separately managed service; set AI_AUTOSTART=false.",flush=True)
        server = subprocess.Popen([sys.executable,"-m","gunicorn","--bind",f"{host}:{port}",
            "--workers",os.getenv("WEB_WORKERS","1"),"--threads",os.getenv("WEB_THREADS","4"),
            "--timeout",os.getenv("WEB_TIMEOUT","180"),"--access-logfile","-","--error-logfile","-","app:app"])
        return server.wait()
    finally:
        for process in (server,ai):
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()

if __name__=="__main__":
    sys.exit(main())
