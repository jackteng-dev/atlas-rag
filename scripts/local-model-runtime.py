#!/usr/bin/env python3
"""Project-local free model/Qdrant processes. No download, Docker, global services or remote inference."""
import json
import os
import pathlib
import signal
import socket
import subprocess
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
os.chdir(ROOT)
WORK = ROOT / os.environ.get('AKA_MODEL_WORKDIR', 'work')
ports = {name: int(os.environ.get(variable, default)) for name,variable,default in [
    ('llm','AKA_LLM_PORT','18111'),('embedding','AKA_EMBEDDING_PORT','18112'),
    ('reranker','AKA_RERANKER_PORT','18113'),('qdrant','AKA_QDRANT_PORT','16333'),('grpc','AKA_QDRANT_GRPC_PORT','16334')]}
# Optional larger "quality" model: a llama.cpp router that loads it on the first request and unloads it after idling,
# so it costs no memory until someone picks it (owner decision 2026-11-11: Qwen3 8B, local only).
quality_path = os.environ.get('AKA_LLM_QUALITY_MODEL_PATH', '')
if quality_path:
    ports['quality'] = int(os.environ.get('AKA_LLM_QUALITY_PORT', '18114'))
if len(set(ports.values())) != len(ports) or any(port < 1024 or port > 65535 for port in ports.values()):
    raise SystemExit('Model ports must be distinct unprivileged ports')
for port in ports.values():
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(('127.0.0.1', port))
        except OSError:
            raise SystemExit(f'Local RAG port {port} is occupied; stop only a verified own runtime first')
(WORK / 'logs').mkdir(parents=True, exist_ok=True)
(WORK / 'tmp').mkdir(exist_ok=True)
(WORK / 'qdrant').mkdir(exist_ok=True)
config = WORK / 'qdrant/config.yaml'
config.write_text(f'''telemetry_disabled: true
storage:
  storage_path: {WORK / 'qdrant/storage'}
  snapshots_path: {WORK / 'qdrant/snapshots'}
service:
  host: 127.0.0.1
  http_port: {ports['qdrant']}
  grpc_port: {ports['grpc']}
''')
llama = ROOT / os.environ.get('AKA_LLAMA_SERVER', 'work/tools/llama/llama-b11401/llama-server')
available_cpu = os.cpu_count() or 1
try:
    quota, period = pathlib.Path('/sys/fs/cgroup/cpu.max').read_text().split()
    if quota != 'max': available_cpu = min(available_cpu, max(1, int(quota) // int(period)))
except (OSError, ValueError):
    pass
threads = str(int(os.environ.get('AKA_MODEL_THREADS', min(4, available_cpu))))
if not 1 <= int(threads) <= 64: raise SystemExit('Model threads must be 1–64')
common = [str(llama), '--host', '127.0.0.1', '--threads', threads, '--threads-batch', threads,
          '--parallel', '1', '--ctx-size', '4096', '--no-webui']
# Optional GPU offload (owner 2026-12-07, GTX 1050 2 GB): local-deploy.py sets AKA_GPU_LAYERS only after it verified the
# pinned CUDA llama-server and found a GPU device. Without it every command line is exactly the CPU one.
gpu_layers = json.loads(os.environ.get('AKA_GPU_LAYERS') or '{}')
if set(gpu_layers) - {'embedding', 'reranker', 'llm', 'quality'} or any(type(v) is not int or not 0 <= v <= 999 for v in gpu_layers.values()):
    raise SystemExit('AKA_GPU_LAYERS must map embedding/reranker/llm/quality to 0–999')
def ngl(role):
    return ['--n-gpu-layers', str(gpu_layers[role])] if role in gpu_layers else []
# The GPU only speeds up prompt processing with larger micro-batches; the sizes measured on the host (2026-12-07) are 512.
llm_batch = '512' if gpu_layers else '128'
commands = {
    'embedding': common + ['--port', str(ports['embedding']), '--model', str(ROOT / os.environ.get('AKA_EMBEDDING_MODEL_PATH', 'work/models/bge-m3-q8.gguf')),
                           '--alias', 'bge-m3', '--embedding', '--pooling', 'cls', *ngl('embedding')],
    'reranker': common + ['--port', str(ports['reranker']), '--model', str(ROOT / os.environ.get('AKA_RERANKER_MODEL_PATH', 'work/models/bge-reranker-v2-m3-q8.gguf')),
                          '--alias', 'bge-reranker-v2-m3', '--embedding', '--pooling', 'rank', '--rerank', *ngl('reranker')],
    'llm': common + ['--port', str(ports['llm']), '--model', str(ROOT / os.environ.get('AKA_LLM_MODEL_PATH', 'work/models/qwen3-4b-q4.gguf')),
                     '--alias', os.environ.get('AKA_LLM_MODEL', 'qwen3-4b-instruct-2507'), '--batch-size', llm_batch, '--ubatch-size', llm_batch, '--n-predict', '768', *ngl('llm')],
    'qdrant': [str(ROOT / os.environ.get('AKA_QDRANT_BIN', 'work/tools/qdrant/qdrant')), '--config-path', str(config)],
}
if quality_path:
    idle = int(os.environ.get('AKA_LLM_QUALITY_IDLE_SECONDS', '180'))
    if not 30 <= idle <= 3600: raise SystemExit('Quality model idle unload must be 30–3600 seconds')
    alias = os.environ.get('AKA_LLM_QUALITY_MODEL', 'qwen3-8b')
    if not alias.replace('-', '').replace('.', '').replace('_', '').isalnum(): raise SystemExit('Invalid quality model alias')
    preset = WORK / 'quality-preset.ini'
    preset.write_text(f"""[{alias}]
model = {ROOT / quality_path}
ctx-size = 4096
threads = {threads}
threads-batch = {threads}
parallel = 1
batch-size = {llm_batch}
ubatch-size = {llm_batch}
n-predict = 768
reasoning = off
sleep-idle-seconds = {idle}
""" + (f"n-gpu-layers = {gpu_layers['quality']}\n" if 'quality' in gpu_layers else ''))
    commands['quality'] = [str(llama), '--host', '127.0.0.1', '--port', str(ports['quality']), '--models-preset', str(preset),
                           '--models-max', '1', '--no-webui']
environment = os.environ.copy()
environment['TMPDIR'] = str(WORK / 'tmp')
children = {}
stopping = False

def stop(_signal, _frame):
    global stopping
    stopping = True

signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)
(WORK / 'model-runtime.pid').write_text(str(os.getpid()) + '\n')
print('Model runtime mode: ' + ('GPU ' + json.dumps(gpu_layers, sort_keys=True) if gpu_layers else 'CPU'), flush=True)
try:
    for name, command in commands.items():
        with open(WORK / f'logs/{name}.log', 'ab', buffering=0) as log:
            children[name] = subprocess.Popen(command, cwd=WORK / 'qdrant' if name == 'qdrant' else ROOT, env=environment,
                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        print(f'Started {name} PID {children[name].pid}', flush=True)
    while not stopping:
        snapshot = {name: {'pid': child.pid, 'exit': child.poll()} for name, child in children.items()}
        (WORK / 'model-runtime-status.json').write_text(json.dumps(snapshot) + '\n')
        failed = [name for name, value in snapshot.items() if value['exit'] is not None]
        if failed:
            raise SystemExit('Runtime component exited: ' + ', '.join(failed) + '; inspect project work/logs')
        time.sleep(2)
finally:
    for child in children.values():
        if child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
    for child in children.values():
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
