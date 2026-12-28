"""Build and exercise both implementations in isolated temporary databases.
Requires Python 3, Go, .NET, Node/npm, and Google Chrome.
Run from any directory. DOTNET may point to an isolated SDK executable.
"""
import os, pathlib, signal, subprocess, sys, tempfile, time, urllib.request, socket, json

root = pathlib.Path(__file__).resolve().parents[1]
env = os.environ.copy()
dotnet = env.get("DOTNET", "dotnet")
def wait_ready(url, process):
    for _ in range(120):
        if process.poll() is not None:
            raise RuntimeError(f"Server exited: {url}")
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            pass
        time.sleep(.5)
    raise RuntimeError(f"Server not ready: {url}")

def run(args, cwd, **settings):
    subprocess.run(args, cwd=cwd, env={**env,**settings}, check=True)
def port_available(port):
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1",port))

with tempfile.TemporaryDirectory(prefix="example-profile-test-") as temp:
    scratch = pathlib.Path(temp)
    db = scratch / "profiles.db"
    processes = []
    def start(args, cwd, name, **settings):
        log = (scratch / (name+".log")).open("w")
        proc = subprocess.Popen(args,cwd=cwd,env={**env,**settings}, stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        log.close()
        processes.append(proc)
        return proc
    go_port, cs_port, go_ui_port, cs_ui_port = map(int, env.get("TEST_PORTS","8081,8082,14201,14202").split(","))
    for port in (go_port, cs_port, go_ui_port, cs_ui_port):
        port_available(port)
    def proxy_file(name, port):
        path = scratch / (name + "-proxy.json")
        path.write_text(json.dumps({"/api":{"target":f"http://127.0.0.1:{port}","secure":False}}))
        return str(path)
    try:
        run(["go","build","-o",str(scratch/"go-api"),"."],root/"backend-go")
        run([dotnet,"build"],root/"backend-csharp")
        run(["npm","run","build"],root/"frontend")
        run(["npm","test","--","--watch=false"],root/"frontend")
        go = start([str(scratch/"go-api")],root/"backend-go","go",PROFILE_DB=str(db),PROFILE_ADDR=f"127.0.0.1:{go_port}")
        cs = start([dotnet,str(root/"backend-csharp/bin/Debug/net11.0/Example.ProfileApi.dll")],root/"backend-csharp","csharp",PROFILE_DB=str(db),PROFILE_URL=f"http://127.0.0.1:{cs_port}")
        for label,port,uiport,proxy,process in [
            ("go",go_port,go_ui_port,proxy_file("go",go_port),go),
            ("csharp",cs_port,cs_ui_port,proxy_file("csharp",cs_port),cs)
        ]:
            print(f"Testing {label}",flush=True)
            wait_ready(f"http://127.0.0.1:{port}/api/health",process)
            run([sys.executable,str(root/"tests/api_contract.py"),f"http://127.0.0.1:{port}",str(db)],root)
            ui = start(["npm","exec","--","ng","serve","--host","127.0.0.1","--port",str(uiport),"--proxy-config",proxy],root/"frontend",label+"-ui")
            wait_ready(f"http://127.0.0.1:{uiport}",ui)
            run(["npm","run","test:e2e"],root/"frontend",APP_URL=f"http://127.0.0.1:{uiport}",SCREENSHOT_PATH=str(scratch/(label+".png")),DESKTOP_SCREENSHOT=str(pathlib.Path(env.get("SCREENSHOT_DIR",str(scratch))) /(label+"-desktop.png")))
        import sqlite3
        with sqlite3.connect(db) as conn:
            rows = conn.execute("select id,birth_date,profile_base64 from profiles order by id").fetchall()
            assert len(rows)==6 and len({row[0] for row in rows})==6 and all(row[1]=="2000-02-29" and row[2] for row in rows),rows
        print("PASS shared SQLite persisted all 6 submissions with unique IDs",flush=True)
    except BaseException:
        for p in scratch.glob("*.log"):
            print(p.name, p.read_text(errors="replace")[-4000:],file=sys.stderr)
        raise
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                os.killpg(process.pid,signal.SIGTERM)
        for process in processes:
            try: process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid,signal.SIGKILL)
                process.wait()
