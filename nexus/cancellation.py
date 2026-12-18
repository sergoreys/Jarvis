"""Cooperative cancellation; abandoned network calls cannot mutate training data."""
import queue
import threading
import time

class Cancelled(Exception):
    pass

def check(stop):
    if stop is not None and stop.is_set():
        raise Cancelled()

# Bound abandoned DNS / TLS calls; workers perform only read-only network I/O.
_network_slots = threading.BoundedSemaphore(4)

def network_call(fn, stop=None, timeout=12):
    check(stop)
    if not _network_slots.acquire(blocking=False):
        raise TimeoutError('Сетевые запросы ещё завершаются; повторим позже')
    result = queue.Queue(maxsize=1)
    def run():
        try:
            result.put((True, fn()))
        except Exception as exc:
            result.put((False, exc))
        finally:
            _network_slots.release()
    try:
        threading.Thread(target=run, daemon=True, name='nexus-network').start()
    except Exception:
        _network_slots.release()
        raise
    deadline=time.monotonic()+timeout
    while True:
        check(stop)
        remaining=deadline-time.monotonic()
        if remaining<=0:
            raise TimeoutError('Превышено время ожидания источника')
        try:
            ok, value=result.get(timeout=min(.1,remaining))
        except queue.Empty:
            continue
        check(stop)
        if ok: return value
        raise value
