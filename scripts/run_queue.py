"""Runs scoring jobs on both cards. A failed job is reported but does not stop the others, so hours of work are kept.
Usage: python scripts/run_queue.py "scripts/score.py --model base --design Bmix" "..." """
import pathlib
import queue
import subprocess
import sys
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(jobs, devices=("cuda:0", "cuda:1")):
    """Each card takes the next job in the list when it is free. Returns the jobs that failed."""
    todo, failed = queue.Queue(), []
    for j in jobs:
        todo.put(j)

    def worker(device):
        while True:
            try:
                job = todo.get_nowait()
            except queue.Empty:
                return
            start = time.time()
            p = subprocess.run([sys.executable, *job.split(), "--device", device], cwd=ROOT, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            print(f"[{device}, {time.time() - start:.0f} s] {'ok' if p.returncode == 0 else 'FAILED'}: {job}\n"
                  f"{p.stdout[-400 if p.returncode == 0 else -6000:]}", flush=True)
            if p.returncode:
                failed.append(job)

    threads = [threading.Thread(target=worker, args=(d,)) for d in devices]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return failed


if __name__ == "__main__":
    bad = run(sys.argv[1:])
    print("FAILED JOBS:" if bad else "all jobs ok", *bad, sep="\n")
    sys.exit(bool(bad))
