import time
import threading
import unittest

from src.services.async_tasks import (
    clear_task_state,
    get_task_logs,
    get_task_result,
    get_task_state,
    is_task_running,
    set_task_result,
    start_background_task,
)


class TestAsyncTasks(unittest.TestCase):
    def setUp(self):
        self.task_id = "unit_test_task"
        clear_task_state(self.task_id)

    def tearDown(self):
        clear_task_state(self.task_id)

    def test_idle_state_and_direct_result(self):
        state = get_task_state(self.task_id)
        self.assertEqual(state["status"], "idle")
        self.assertFalse(is_task_running(self.task_id))
        self.assertIsNone(get_task_result(self.task_id))
        self.assertEqual(get_task_logs(self.task_id), "Nenhum log registrado.")

        set_task_result(self.task_id, {"ok": True})
        self.assertEqual(get_task_result(self.task_id), {"ok": True})
        self.assertEqual(get_task_state(self.task_id)["status"], "completed")

    def test_background_task_success_and_duplicate_guard(self):
        gate = threading.Event()

        def _work(x, y=0):
            gate.wait(timeout=2.0)
            return x + y

        started = start_background_task(
            self.task_id, _work, args=(10,), kwargs={"y": 5}, task_label="Soma"
        )
        self.assertTrue(started)
        self.assertTrue(is_task_running(self.task_id))

        # Não deve iniciar uma segunda instância simultânea para o mesmo task_id
        started_again = start_background_task(self.task_id, _work, args=(1,))
        self.assertFalse(started_again)

        gate.set()
        deadline = time.time() + 3.0
        while is_task_running(self.task_id) and time.time() < deadline:
            time.sleep(0.02)

        state = get_task_state(self.task_id)
        self.assertFalse(state["running"])
        self.assertEqual(state["status"], "success")
        self.assertEqual(get_task_result(self.task_id), 15)
        self.assertIn("Concluído com sucesso", get_task_logs(self.task_id))

    def test_background_task_error_capture(self):
        def _boom():
            raise ValueError("falha simulada")

        self.assertTrue(start_background_task(self.task_id, _boom, task_label="Erro"))
        deadline = time.time() + 3.0
        while is_task_running(self.task_id) and time.time() < deadline:
            time.sleep(0.02)

        state = get_task_state(self.task_id)
        self.assertFalse(state["running"])
        self.assertEqual(state["status"], "error")
        self.assertIn("falha simulada", state["error"])
        self.assertIn("Erro na execução", get_task_logs(self.task_id))


if __name__ == "__main__":
    unittest.main()
