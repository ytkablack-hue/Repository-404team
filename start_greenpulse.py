"""Launcher (Windows, macOS, Linux): isolated dependencies, two local services, browser, cleanup."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser

ROOT=Path(__file__).resolve().parent


def run(command, cwd=ROOT):
    subprocess.run([str(x) for x in command],cwd=cwd,check=True)


def ready(url, process):
    for _ in range(300):
        if process.poll() is not None:
            raise RuntimeError(f"Service exited; inspect {ROOT / '.greenpulse-logs'}")
        try:
            with urllib.request.urlopen(url,timeout=10) as response:
                if response.status==200:return
        except OSError:
            time.sleep(.2)
    raise RuntimeError(f"Service did not become ready: {url}")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--without-nn',action='store_true',help='Skip optional PyTorch installation; existing installations are still used')
    args=parser.parse_args()
    os.chdir(ROOT)
    python=ROOT/('.venv/Scripts/python.exe' if os.name=='nt' else '.venv/bin/python')
    npm=shutil.which('npm.cmd') or shutil.which('npm')
    node=shutil.which('node')
    if not npm or not node:raise RuntimeError('Install Node.js LTS with npm, then run again')
    logs=ROOT/'.greenpulse-logs';logs.mkdir(exist_ok=True)
    if not python.exists():run([sys.executable,'-m','venv',ROOT/'.venv'])
    for lock,marker,command,cwd in [
        (ROOT/'requirements-lock.txt',logs/'python.lock',[python,'-m','pip','install','-r','requirements-lock.txt'],ROOT),
        (ROOT/'frontend/package-lock.json',logs/'npm.lock',[npm,'ci','--no-audit','--no-fund'],ROOT/'frontend')]:
        digest=hashlib.sha256(lock.read_bytes()).hexdigest()
        missing=not (ROOT/'frontend/node_modules').exists() if marker.name=='npm.lock' else False
        if missing or not marker.exists() or marker.read_text()!=digest:
            run(command,cwd);marker.write_text(digest)
    nn_lock=ROOT/'requirements-nn-lock.txt'
    if not args.without_nn and (ROOT/'backend/vendor/greentech/models/nn_planner_v2.pt').exists():
        digest=hashlib.sha256(nn_lock.read_bytes()).hexdigest();marker=logs/'neural.lock'
        if not marker.exists() or marker.read_text()!=digest:
            try:
                run([python,'-m','pip','install','-r',nn_lock]);marker.write_text(digest)
            except subprocess.CalledProcessError:
                print('Optional PyTorch unavailable; the core will use heuristic on large shifts.',flush=True)
    run([npm,'run','build:engine'],ROOT/'frontend')
    # Refuse occupied ports instead of opening another app or killing its process.
    import socket
    for port in (8000,5173):
        # A listening service accepts the connection; a socket in TIME_WAIT after a recent restart does not.
        with socket.socket() as probe:
            probe.settimeout(0.5)
            if probe.connect_ex(('127.0.0.1',port))==0:
                raise RuntimeError(f'Port {port} is occupied. Stop the previous GreenPulse instance first.')
    processes=[];handles=[]
    env=os.environ.copy();env['ECODISPATCH_DB']=str(ROOT/'greenpulse.sqlite3')
    try:
        for name,command,cwd,url in [
            ('backend',[python,'-m','uvicorn','backend.team_api:create_team_app','--factory','--host','127.0.0.1','--port','8000'],ROOT,'http://127.0.0.1:8000/api/health'),
            ('frontend',[node,ROOT/'frontend/node_modules/vite/bin/vite.js','--host','127.0.0.1','--port','5173','--strictPort'],ROOT/'frontend','http://127.0.0.1:5173/')]:
            output=open(logs/f'{name}.log','w',encoding='utf-8');handles.append(output)
            process=subprocess.Popen([str(x) for x in command],cwd=cwd,env=env,stdout=output,stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            processes.append(process);ready(url,process)
        url='http://127.0.0.1:5173/'
        print(f'GreenPulse ready: {url}\nKeep this window open. Ctrl+C stops both services.',flush=True)
        if not args.no_browser:webbrowser.open(url)
        while all(p.poll() is None for p in processes):time.sleep(.5)
    except KeyboardInterrupt:
        pass
    finally:
        for process in reversed(processes):
            if process.poll() is None:process.terminate()
        for process in processes:
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:process.kill()
        for output in handles:output.close()


if __name__=='__main__':
    try:main()
    except (OSError,RuntimeError,subprocess.CalledProcessError) as error:
        print(f'GreenPulse: {error}',file=sys.stderr);sys.exit(1)
