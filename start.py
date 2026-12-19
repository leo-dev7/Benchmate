#!/usr/bin/env python3
"""
BenchMate Local Launcher (100% Isolated).

Starts:
- FastAPI backend strictly via backend/.venv Python (uvicorn)
- React/Vite frontend strictly via frontend/node_modules (npm run dev --prefix frontend)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
VENV_DIR = BACKEND_DIR / ".venv"


def get_venv_python() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def load_dotenv_file(env_path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not env_path.exists():
        return values
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            values[key] = val
    return values


def terminate_process_tree(proc: subprocess.Popen[bytes] | subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        try:
            proc.terminate()
            proc.wait(timeout=4)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass


def main() -> None:
    venv_python = get_venv_python()
    if not venv_python.exists():
        print("[BenchMate] ERRO: Ambiente virtual local não encontrado em backend/.venv.")
        print("Execute primeiro: python setup_local.py")
        sys.exit(1)

    if not (FRONTEND_DIR / "node_modules").exists():
        print(
            "[BenchMate] ERRO: Dependências locais do frontend não encontradas em frontend/node_modules."
        )
        print("Execute primeiro: python setup_local.py")
        sys.exit(1)

    npm_cmd = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm_cmd:
        print("[BenchMate] ERRO: npm não encontrado no PATH.")
        sys.exit(1)

    dotenv = load_dotenv_file(ROOT_DIR / ".env")
    backend_host = os.getenv("BENCHMATE_BACKEND_HOST") or dotenv.get("BENCHMATE_BACKEND_HOST") or "127.0.0.1"
    backend_port = os.getenv("BENCHMATE_BACKEND_PORT") or dotenv.get("BENCHMATE_BACKEND_PORT") or "8000"
    frontend_port = os.getenv("BENCHMATE_FRONTEND_PORT") or dotenv.get("BENCHMATE_FRONTEND_PORT") or "5173"

    print("=== Iniciando BenchMate (100% Local & Isolado) ===")
    print(f"  Backend Python: {venv_python}")
    print(f"  API & Docs:     http://{backend_host}:{backend_port}/docs")
    print(f"  Workbench UI:   http://127.0.0.1:{frontend_port}")
    print("  Pressione Ctrl+C para encerrar ambos os servidores.\n")

    backend_proc = subprocess.Popen(
        [
            str(venv_python),
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            backend_host,
            "--port",
            str(backend_port),
            "--reload",
        ],
        cwd=str(BACKEND_DIR),
    )

    frontend_proc = subprocess.Popen(
        [
            npm_cmd,
            "run",
            "dev",
            "--prefix",
            str(FRONTEND_DIR),
            "--",
            "--host",
            "127.0.0.1",
            "--port",
            str(frontend_port),
        ],
        cwd=str(ROOT_DIR),
    )

    procs = [backend_proc, frontend_proc]

    try:
        while True:
            for p in procs:
                ret = p.poll()
                if ret is not None:
                    print(
                        f"\n[BenchMate] Um processo encerrou (código {ret}). Encerrando demais serviços..."
                    )
                    for other in procs:
                        terminate_process_tree(other)
                    sys.exit(ret)
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n[BenchMate] Encerrando servidores locais com segurança...")
        for p in procs:
            terminate_process_tree(p)


if __name__ == "__main__":
    main()
