"""Real Tk widget smoke tests, run with xvfb-run on Linux CI."""
from pathlib import Path
import os
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@unittest.skipUnless(os.name == 'nt' or os.environ.get('DISPLAY'), 'No graphical display')
class GuiTests(unittest.TestCase):
    def setUp(self):
        from app import App
        self.app = App()
        self.app.update()

    def tearDown(self):
        self.app.executor.shutdown(wait=True)
        if not self.app.closing:
            self.app.destroy()

    def test_initial_tabs_and_send_disabled(self):
        self.assertEqual(len(self.app.tabs.tabs()), 5)
        send = next(button for button, _ in self.app.actions if button.cget('text') == 'Vérifier le montant et les frais')
        self.assertEqual(str(send.cget('state')), 'disabled')
        self.assertFalse(self.app.opened)
        self.capture('connexion.png')

    def test_render_and_lock_clear_private_display(self):
        self.app.opened = True
        self.app.backed_up = True
        self.app.update_actions()
        self.app.render(({'balance': 123456789, 'unlocked_balance': 100000000},
            {'address': 'X8' + 'a' * 95}, {'height': 100},
            {'in': [{'timestamp': 1700000000, 'amount': 123456789, 'txid': 'a' * 64, 'confirmations': 5}]}))
        self.app.update()
        self.assertIn('1.23456789', self.app.balance.get())
        self.assertEqual(len(self.app.table.get_children()), 1)
        self.app.status.set('APERÇU DE TEST — adresse et solde fictifs')
        self.app.tabs.select(2)
        self.app.update()
        self.capture('recevoir-test.png')
        self.app.clear_wallet()
        self.assertFalse(self.app.address)
        self.assertEqual(len(self.app.table.get_children()), 0)

    def test_worker_completion_runs_on_gui_loop(self):
        values = []
        self.app.work(lambda: 42, values.append, 'Testing')
        deadline = time.monotonic() + 3
        while not values and time.monotonic() < deadline:
            self.app.update()
            time.sleep(0.01)
        self.assertEqual(values, [42])
        self.assertFalse(self.app.busy)

    def capture(self, name):
        folder = os.environ.get('ANZERO_SCREENSHOT_DIR')
        if folder:
            from PIL import ImageGrab
            Path(folder).mkdir(parents=True, exist_ok=True)
            self.app.update()
            x, y = self.app.winfo_rootx(), self.app.winfo_rooty()
            ImageGrab.grab(bbox=(x, y, x + self.app.winfo_width(), y + self.app.winfo_height())).save(Path(folder) / name)

    def test_clean_close_without_wallet(self):
        self.app.close()
        deadline = time.monotonic() + 3
        while not self.app.closing and time.monotonic() < deadline:
            self.app.update()
            time.sleep(0.01)
        self.assertTrue(self.app.closing)


if __name__ == '__main__':
    unittest.main()
