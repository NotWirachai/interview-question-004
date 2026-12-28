"""Start one local backend and Angular; Ctrl+C stops only these processes."""
import os, pathlib, signal, socket, subprocess, sys, tempfile, time, urllib.request
root = pathlib.Path(__file__).resolve().parents[1]
backend = sys.argv[1]
port = 8081 if backend == "go" else 8082
env = {**os.environ, "PROFILE_DB": str(root / "profiles.db")}
env["PROFILE_ADDR"] = "127.0.0.1:8081"
env["PROFILE_URL"] = "http://127.0.0.1:8082"
processes = []
def check_port(p):
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1",p))
def start(args,cwd):
    p = subprocess.Popen(args,cwd=cwd,env=env,start_new_session=True)
    processes.append(p)
    return p
try:
    check_port(port)
    check_port(4200)
    with tempfile.TemporaryDirectory(prefix="example-profile-run-") as tmp:
        if backend == "go":
            executable = str(pathlib.Path(tmp)/"profile-api")
            subprocess.run(["go","build","-o",executable,"."],cwd=root/"backend-go",env=env,check=True)
            api = start([executable],root/"backend-go")
        else:
            subprocess.run(["dotnet","build"],cwd=root/"backend-csharp",env=env,check=True)
            api = start(["dotnet",str(root/"backend-csharp/bin/Debug/net11.0/Example.ProfileApi.dll")],root/"backend-csharp")
        for _ in range(60):
            if api.poll() is not None: raise RuntimeError("API exited")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health",timeout=1) as resp:
                    if resp.status==200: break
            except OSError: pass
            time.sleep(.5)
        else: raise RuntimeError("API not ready")
        if not (root/"frontend/node_modules").exists():
            subprocess.run(["npm","ci"],cwd=root/"frontend",env=env,check=True)
        ui = start(["npm","run","start" if backend=="go" else "start:csharp"],root/"frontend")
        print("Open http://localhost:4200 (Ctrl+C to stop)",flush=True)
        while ui.poll() is None and api.poll() is None: time.sleep(.5)
        if ui.poll() is not None or api.poll() is not None: raise RuntimeError("Server exited")
except KeyboardInterrupt:
    print("\nStopping local servers",flush=True)
finally:
    for p in reversed(processes):
        if p.poll() is None: os.killpg(p.pid,signal.SIGTERM)
    for p in processes:
        try: p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid,signal.SIGKILL)
            p.wait()
