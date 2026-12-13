"""tools/check_input_triggers.py: input to the game reachable from a timer, a Client.txt handler or a file watcher
fails the check; the same input from a key press passes."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_input_triggers as CI  # noqa: E402

PLANTED = {
    "timer": '''
class A:
    def start(self):
        self.root.after(500, self.planted_tick)
    def planted_tick(self):
        self.planted_step()
    def planted_step(self):
        from .overlay import type_chat
        type_chat("/hideout")
''',
    "client_txt": '''
class A:
    def planted_log(self):
        for kind, ts, data in self.planted_reader.poll():
            if kind == "area":
                send_copy()
''',
    "client_txt_parse": '''
from .gamelog import parse
def planted_replay(lines):
    for line in lines:
        if parse(line):
            paste_text()
''',
    "file_watcher": '''
import os
def planted_watch(p, seen):
    if os.path.getmtime(p) > seen:
        release_alt()
''',
    "lambda_timer": '''
def planted_arm(root):
    root.after(10, lambda: OV.paste_text())
''',
    "nested_timer": '''
def planted_outer(root):
    def go():
        send_copy()
    root.after(10, go)
''',
    "thread_from_timer": '''
import threading
class A:
    def arm(self):
        self.root.after(10, self.planted_spawn)
    def planted_spawn(self):
        threading.Thread(target=self.planted_send, daemon=True).start()
    def planted_send(self):
        _send_keys([])
''',
    "queued_from_log": '''
class A:
    def planted_log2(self):
        for kind, ts, data in self.planted_reader.poll():
            self.ui_q.put(("planted_ev", 1))
    def ev_planted_ev(self, i):
        paste_text()
''',
    "threading_timer": '''
import threading
def planted_later():
    threading.Timer(2.0, planted_fire).start()
def planted_fire():
    type_chat("/kick")
''',
    "watchdog": '''
from watchdog.events import FileSystemEventHandler
class H(FileSystemEventHandler):
    def on_modified(self, event):
        send_copy()
''',
    "raw_input": '''
import ctypes
def planted_raw():
    ctypes.windll.user32.keybd_event(0x0D, 0, 0, 0)
def planted_arm2(root):
    root.after(10, planted_raw)
''',
}


class InputTriggers(unittest.TestCase):
    def test_the_repo_is_clean(self):
        self.assertEqual(CI.paths(CI.build()), [])

    def test_each_planted_violation_fails(self):
        for name, src in PLANTED.items():
            bad = CI.paths(CI.build(extra={f"soe2/planted_{name}.py": src}))
            self.assertTrue(bad, name + " should fail the check")

    def test_a_key_press_with_a_nested_go_passes(self):
        src = '''
class A:
    def planted_key(self, vk):
        def go():
            send_copy()
        threading.Thread(target=go, daemon=True).start()
    def planted_timer_side(self):
        def go():
            self.redraw()
        self.root.after(10, go)
'''
        self.assertEqual(CI.paths(CI.build(extra={"soe2/planted_key.py": src})), [])


if __name__ == "__main__":
    unittest.main()
