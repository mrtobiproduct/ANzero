#!/usr/bin/env python3
"""Experimental ANzero desktop wallet. Run locally with Python 3.10+."""
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import io
from pathlib import Path
import queue
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from core import Wallet, WalletError, coins, wallet_name
from engine import Engine


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('ANzero · Portefeuille expérimental')
        self.geometry('1030x780')
        self.minsize(860, 650)
        self.configure(bg='#edf2f5')
        self.engine = Engine()
        self.wallet = None
        self.opened = False
        self.backed_up = False
        self.busy = False
        self.closing = False
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.results = queue.Queue()
        self.actions = []
        self.online_fields = []
        self.address = ''
        self.protocol('WM_DELETE_WINDOW', self.close)
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('TFrame', background='#edf2f5')
        style.configure('TLabel', background='#edf2f5', foreground='#182d3b', font=('Segoe UI', 10))
        style.configure('TButton', padding=(12, 8), font=('Segoe UI', 10))
        style.configure('TNotebook.Tab', padding=(18, 10))
        header = tk.Frame(self, bg='#102c36', padx=26, pady=20)
        header.pack(fill='x')
        tk.Label(header, text='ANzero', bg='#102c36', fg='#6be4c1', font=('Segoe UI', 26, 'bold')).pack(anchor='w')
        tk.Label(header, text='Vos clés sur votre appareil · Réseau AN0', bg='#102c36', fg='#dae9ed', font=('Segoe UI', 11)).pack(anchor='w')
        ttk.Label(self, text='Version expérimentale — utilisez uniquement des fonds de test.', padding=(22, 9)).pack(fill='x')
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill='both', expand=True, padx=20, pady=5)
        self.setup_tab()
        self.wallet_tab()
        self.receive_tab()
        self.send_tab()
        self.history_tab()
        self.status = tk.StringVar(value='Choisissez le moteur ANzero et démarrez-le dans Connexion.')
        ttk.Label(self, textvariable=self.status, wraplength=970, padding=(22, 9)).pack(side='bottom', fill='x', before=self.tabs)
        self.poll_id = self.after(100, self.poll)
        self.update_actions()

    def destroy(self):
        self.closing = True
        if getattr(self, 'poll_id', None):
            try:
                self.after_cancel(self.poll_id)
            except tk.TclError:
                pass
        super().destroy()

    def page(self, label):
        frame = ttk.Frame(self.tabs, padding=16)
        self.tabs.add(frame, text=label)
        return frame

    def entry(self, parent, label, default='', secret=False):
        ttk.Label(parent, text=label).pack(anchor='w', pady=(9, 4))
        variable = tk.StringVar(value=default)
        entry = ttk.Entry(parent, textvariable=variable, show='•' if secret else '')
        entry.pack(fill='x')
        return variable, entry

    def action(self, parent, text, command, condition=lambda: True):
        button = ttk.Button(parent, text=text, command=command)
        button.pack(anchor='w', pady=9)
        self.actions.append((button, condition))
        return button

    def setup_tab(self):
        p = self.page('Connexion')
        ttk.Label(p, text='Moteur local', font=('Segoe UI', 16, 'bold')).pack(anchor='w')
        ttk.Label(p, text='Sélectionnez uniquement le wallet RPC compilé depuis le dépôt ANzero.', wraplength=850).pack(anchor='w', pady=5)
        default = Path(__file__).resolve().parent.parent / 'build/native/bin/monero-wallet-rpc'
        self.binary, field = self.entry(p, 'Programme wallet RPC (.exe sur Windows)', str(default) if default.exists() else '')
        self.online_fields.append(field)
        self.action(p, 'Choisir le programme…', self.pick_binary, lambda: self.wallet is None)
        self.directory, field = self.entry(p, 'Dossier des portefeuilles', str(Path.home() / '.local/share/anzero/wallets'))
        self.online_fields.append(field)
        self.daemon, self.daemon_field = self.entry(p, 'Nœud ANzero (hôte:port)', '127.0.0.1:19090')
        ttk.Label(p, text='19090 : tunnel Tor du kit · 19181 : nœud local du kit. Le wallet ne démarre pas Tor automatiquement.\nUn nœud distant est toujours traité comme non fiable.', wraplength=850).pack(anchor='w', pady=10)
        self.action(p, 'Démarrer le moteur local', self.start, lambda: self.wallet is None)
        self.action(p, 'Appliquer le nœud', self.set_node, lambda: self.opened)
        ttk.Label(p, text='Les clés ne sont jamais envoyées au nœud. Celui-ci peut observer vos requêtes.\nL’application ne télécharge ni ne met à jour automatiquement le moteur.', wraplength=850).pack(anchor='w', pady=10)

    def wallet_tab(self):
        p = self.page('Portefeuille')
        self.balance = tk.StringVar(value='— AN0')
        self.unlocked = tk.StringVar(value='Disponible : —')
        ttk.Label(p, textvariable=self.balance, font=('Segoe UI', 26, 'bold')).pack(anchor='w')
        ttk.Label(p, textvariable=self.unlocked).pack(anchor='w', pady=5)
        self.height = tk.StringVar(value='Hauteur du wallet : — · connexion non vérifiée')
        ttk.Label(p, textvariable=self.height).pack(anchor='w')
        self.action(p, 'Synchroniser et actualiser', self.refresh, lambda: self.opened)
        self.name, _ = self.entry(p, 'Nom du portefeuille (dans le dossier choisi)', 'mon-wallet')
        self.password, _ = self.entry(p, 'Mot de passe du portefeuille', secret=True)
        row = ttk.Frame(p)
        row.pack(fill='x')
        self.action(row, 'Ouvrir', self.open_wallet, lambda: self.wallet is not None and not self.opened)
        self.action(row, 'Créer un nouveau portefeuille', self.create, lambda: self.wallet is not None and not self.opened)
        self.action(row, 'Restaurer avec les 25 mots…', self.restore_dialog, lambda: self.wallet is not None and not self.opened)
        self.action(p, 'Sauvegarder et verrouiller', self.lock, lambda: self.opened)
        ttk.Label(p, text='Compte principal uniquement dans cette version. Aucun cours ni revenu estimé.\nLes récompenses minées restent bloquées pendant 60 blocs.', wraplength=850).pack(anchor='w', pady=8)

    def receive_tab(self):
        p = self.page('Recevoir')
        ttk.Label(p, text='Votre adresse ANzero', font=('Segoe UI', 16, 'bold')).pack(anchor='w')
        self.address_var = tk.StringVar(value='Ouvrez un portefeuille.')
        ttk.Entry(p, textvariable=self.address_var, state='readonly', font=('Consolas', 10)).pack(fill='x', pady=15)
        self.action(p, 'Copier l’adresse publique', self.copy_address, lambda: self.opened and bool(self.address))
        self.qr = ttk.Label(p, text='Le QR code apparaîtra après ouverture (module qrcode requis).')
        self.qr.pack(anchor='w', pady=12)
        ttk.Label(p, text='Partagez cette adresse pour recevoir des AN0. Ne partagez jamais vos 25 mots.', wraplength=850).pack(anchor='w')

    def send_tab(self):
        p = self.page('Envoyer')
        ttk.Label(p, text='Préparer un paiement', font=('Segoe UI', 16, 'bold')).pack(anchor='w')
        self.destination, _ = self.entry(p, 'Adresse ANzero du destinataire')
        self.amount, _ = self.entry(p, 'Montant en AN0 (8 décimales maximum)')
        ttk.Label(p, text='Les frais exacts seront affichés avant votre confirmation.\nAucun envoi automatique : la préparation ne diffuse pas la transaction.', wraplength=850).pack(anchor='w', pady=16)
        self.action(p, 'Vérifier le montant et les frais', self.prepare, lambda: self.opened and self.backed_up)
        ttk.Label(p, text='En cas de coupure après confirmation, vérifiez l’historique avant de recommencer.', wraplength=850).pack(anchor='w', pady=12)

    def history_tab(self):
        p = self.page('Historique')
        self.table = ttk.Treeview(p, columns=('date', 'type', 'amount', 'confirmations', 'txid'), show='headings', height=15)
        for name, label, width in [('date', 'Date locale', 140), ('type', 'État', 100), ('amount', 'AN0', 135), ('confirmations', 'Confirmations', 100), ('txid', 'Transaction', 330)]:
            self.table.heading(name, text=label)
            self.table.column(name, width=width, stretch=name == 'txid')
        self.table.pack(fill='both', expand=True)
        scroll = ttk.Scrollbar(p, orient='horizontal', command=self.table.xview)
        scroll.pack(fill='x')
        self.table.configure(xscrollcommand=scroll.set)
        self.action(p, 'Actualiser l’historique', self.refresh, lambda: self.opened)
        ttk.Label(p, text='Les 500 dernières entrées du compte principal sont affichées.').pack(anchor='w')

    def pick_binary(self):
        path = filedialog.askopenfilename(title='Choisir le wallet RPC ANzero')
        if path:
            self.binary.set(path)

    def update_actions(self):
        for button, condition in self.actions:
            button.configure(state='normal' if not self.busy and condition() else 'disabled')
        for field in self.online_fields:
            field.configure(state='disabled' if self.busy or self.wallet is not None else 'normal')
        self.daemon_field.configure(state='disabled' if self.busy else 'normal')

    def work(self, task, done, label):
        if self.busy:
            return
        self.busy = True
        self.status.set(label)
        self.update_actions()
        def run():
            try:
                self.results.put((done, task(), None))
            except Exception as exc:
                self.results.put((done, None, str(exc) if isinstance(exc, WalletError) else 'Erreur interne. Opération interrompue ; vérifiez l’historique avant tout nouvel envoi.'))
        self.executor.submit(run)

    def poll(self):
        try:
            done, result, error = self.results.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy = False
            if error:
                self.status.set(error)
                messagebox.showerror('ANzero', error)
            else:
                self.status.set('Opération terminée.')
                try:
                    done(result)
                except Exception:
                    self.status.set('Affichage interrompu. Vérifiez l’état du portefeuille avant de poursuivre.')
            if not self.closing:
                self.update_actions()
        if not self.closing:
            self.poll_id = self.after(100, self.poll)

    def start(self):
        binary, directory, daemon = self.binary.get(), self.directory.get(), self.daemon.get()
        self.work(lambda: self.engine.start(binary, directory, daemon), self.started, 'Démarrage du moteur local…')

    def started(self, rpc):
        self.wallet = Wallet(rpc)
        self.status.set('Moteur prêt. Ouvrez, créez ou restaurez un portefeuille.')
        self.tabs.select(1)

    def credentials(self):
        name = wallet_name(self.name.get())
        password = self.password.get()
        self.password.set('')
        if not password:
            raise WalletError('Un mot de passe non vide est requis dans cette interface.')
        return name, password

    def checked_credentials(self):
        try:
            return self.credentials()
        except WalletError as exc:
            messagebox.showerror('ANzero', str(exc))
            return None

    def open_wallet(self):
        credentials = self.checked_credentials()
        if not credentials:
            return
        name, password = credentials
        def task():
            self.wallet.rpc.call('open_wallet', {'filename': name, 'password': password})
        self.work(task, lambda _: self.opened_wallet(True), 'Ouverture locale…')

    def create(self):
        credentials = self.checked_credentials()
        if not credentials:
            return
        name, password = credentials
        if not messagebox.askyesno('Créer', 'Créer un nouveau portefeuille ? Notez ensuite les 25 mots hors ligne. Le nom ne doit pas déjà exister.'):
            return
        self.work(lambda: self.wallet.rpc.call('create_wallet', {'filename': name, 'password': password, 'language': 'English'}), lambda _: self.created(), 'Création du portefeuille…')

    def opened_wallet(self, backed_up):
        self.opened = True
        self.backed_up = backed_up
        self.status.set('Portefeuille ouvert. Configurez le nœud puis synchronisez.')
        self.set_node()

    def created(self):
        self.opened = True
        self.backed_up = False
        self.work(lambda: self.wallet.rpc.call('query_key', {'key_type': 'mnemonic'}), self.show_seed, 'Lecture locale de la sauvegarde…')

    def show_seed(self, result):
        dialog = tk.Toplevel(self)
        dialog.title('Sauvegarde privée · 25 mots')
        dialog.geometry('680x340')
        dialog.transient(self)
        dialog.grab_set()
        ttk.Label(dialog, text='Notez ces mots dans l’ordre, hors ligne. Ne les envoyez à personne.', wraplength=620, padding=18).pack()
        seed_label = ttk.Label(dialog, text=result['key'], wraplength=610, font=('Segoe UI', 13), padding=18)
        seed_label.pack(fill='x')
        result.clear()
        checked = tk.BooleanVar()
        ttk.Checkbutton(dialog, text='J’ai noté mes 25 mots et je les conserve en privé.', variable=checked).pack(pady=10)
        def finish():
            if not checked.get():
                return
            self.backed_up = True
            seed_label.configure(text='')
            dialog.destroy()
            self.update_actions()
            self.set_node()
        ttk.Button(dialog, text='Sauvegarde notée · continuer', command=finish).pack(pady=12)
        # Closing does not acknowledge backup; leave a way to display it again.
        def cancel():
            seed_label.configure(text='')
            dialog.destroy()
            self.status.set('Sauvegarde non confirmée. Verrouillez puis rouvrez et vérifiez vos mots dans le wallet CLI avant utilisation.')
        dialog.protocol('WM_DELETE_WINDOW', cancel)

    def restore_dialog(self):
        credentials = self.checked_credentials()
        if not credentials:
            return
        name, password = credentials
        dialog = tk.Toplevel(self)
        dialog.title('Restaurer une sauvegarde ANzero')
        dialog.geometry('680x350')
        dialog.transient(self)
        dialog.grab_set()
        ttk.Label(dialog, text='Saisissez les 25 mots uniquement sur votre appareil.', padding=15).pack()
        seed, seed_entry = self.entry(dialog, 'Les 25 mots (séparés par des espaces)', secret=True)
        height, _ = self.entry(dialog, 'Hauteur de restauration (0 = toute la chaîne)', '0')
        offset, _ = self.entry(dialog, 'Passphrase de seed éventuelle (laisser vide si aucune)', secret=True)
        def restore():
            words = ' '.join(seed.get().split())
            if len(words.split()) != 25 or not height.get().isdigit() or not 0 <= int(height.get()) <= 500_000_000:
                messagebox.showerror('ANzero', '25 mots et une hauteur valide sont requis.', parent=dialog)
                return
            params = {'filename': name, 'password': password, 'seed': words,
                      'seed_offset': offset.get(), 'restore_height': int(height.get()), 'language': 'English'}
            seed.set('')
            offset.set('')
            dialog.destroy()
            def task():
                try:
                    self.wallet.rpc.call('restore_deterministic_wallet', params)
                finally:
                    params.clear()
            self.work(task, lambda _: self.opened_wallet(True), 'Restauration locale…')
        ttk.Button(dialog, text='Restaurer', command=restore).pack(pady=18)

    def set_node(self):
        if not self.opened:
            return
        address = self.daemon.get()
        def task():
            self.wallet.set_node(address)
            return self.wallet.rpc.call('get_address', {'account_index': 0})
        def done(result):
            self.render_address(result['address'])
            self.refresh()
        self.work(task, done, 'Configuration du nœud…')

    def refresh(self):
        def task():
            self.wallet.rpc.call('refresh')
            balance = self.wallet.rpc.call('get_balance', {'account_index': 0})
            address = self.wallet.rpc.call('get_address', {'account_index': 0})
            height = self.wallet.rpc.call('get_height')
            history = self.wallet.rpc.call('get_transfers', {'in': True, 'out': True,
                'pending': True, 'failed': True, 'pool': True, 'account_index': 0})
            return balance, address, height, history
        self.work(task, self.render, 'Synchronisation avec le nœud… Cela peut prendre plusieurs minutes.')

    def render(self, result):
        balance, address, height, history = result
        self.balance.set(coins(balance['balance']) + ' AN0')
        self.unlocked.set('Disponible : ' + coins(balance['unlocked_balance']) + ' AN0')
        self.height.set(f"Hauteur du wallet : {height['height']} · dernière actualisation réussie {datetime.now():%H:%M:%S}")
        self.render_address(address['address'])
        self.table.delete(*self.table.get_children())
        rows = [(item, state) for state in ('in', 'out', 'pending', 'pool', 'failed') for item in history.get(state, [])]
        rows.sort(key=lambda pair: pair[0].get('timestamp', 0), reverse=True)
        labels = {'in': 'Reçu', 'out': 'Envoyé', 'pending': 'En attente', 'pool': 'Non confirmé', 'failed': 'Échec'}
        for item, state in rows[:500]:
            self.table.insert('', 'end', values=(datetime.fromtimestamp(item.get('timestamp', 0)).strftime('%d/%m/%Y %H:%M'), labels[state], coins(item['amount']), item.get('confirmations', 0), item['txid']))

    def render_address(self, address):
        self.address = address
        self.address_var.set(self.address)
        self.qr.configure(image='', text='QR indisponible : installez qrcode[pil], ou copiez l’adresse.')
        self.qr.image = None
        try:
            import qrcode
            buffer = io.BytesIO()
            qrcode.make(self.address, box_size=4, border=4).save(buffer, format='PNG')
            qr = tk.PhotoImage(data=base64.b64encode(buffer.getvalue()).decode())
            self.qr.configure(image=qr, text='')
            self.qr.image = qr
        except ImportError:
            pass

    def copy_address(self):
        self.clipboard_clear()
        self.clipboard_append(self.address)
        self.status.set('Adresse publique copiée.')

    def prepare(self):
        address, amount = self.destination.get(), self.amount.get()
        self.work(lambda: self.wallet.prepare(address, amount), self.confirm, 'Préparation sans diffusion…')

    def confirm(self, prepared):
        # Modal uses the immutable prepared values, not editable input fields.
        text = (f'Destinataire :\n{prepared.address}\n\nMontant : {coins(prepared.amount)} AN0\n'
                f'Frais : {coins(prepared.fee)} AN0\nTotal : {coins(prepared.amount + prepared.fee)} AN0\n\n'
                'Confirmer la diffusion ? Cette opération ne peut pas être annulée.')
        if not messagebox.askyesno('Confirmer le paiement', text, default='no'):
            self.wallet.pending = None
            self.status.set('Paiement annulé. Aucune transaction diffusée.')
            return
        self.work(self.wallet.relay, self.sent, 'Diffusion… Ne recommencez pas en cas de coupure avant de vérifier l’historique.')

    def sent(self, txid):
        messagebox.showinfo('Transaction diffusée', f'En attente de confirmation réseau.\n\n{txid}')
        self.amount.set('')
        self.refresh()

    def lock(self):
        def task():
            self.wallet.pending = None
            self.wallet.rpc.call('store')
            self.wallet.rpc.call('close_wallet')
        self.work(task, lambda _: self.clear_wallet(), 'Sauvegarde et verrouillage…')

    def clear_wallet(self):
        self.opened = self.backed_up = False
        self.address = ''
        self.address_var.set('Ouvrez un portefeuille.')
        self.balance.set('— AN0')
        self.unlocked.set('Disponible : —')
        self.height.set('Portefeuille verrouillé')
        self.qr.configure(image='', text='Portefeuille verrouillé')
        self.qr.image = None
        self.table.delete(*self.table.get_children())
        self.destination.set('')
        self.amount.set('')

    def close(self):
        if self.busy:
            messagebox.showinfo('ANzero', 'Attendez la fin de l’opération avant de fermer.')
            return
        def task():
            if self.opened:
                self.wallet.rpc.call('store')
            self.engine.stop(has_wallet=self.opened)
        def finish(_):
            self.closing = True
            self.executor.shutdown(wait=False)
            self.destroy()
        self.work(task, finish, 'Sauvegarde et arrêt du moteur…')


if __name__ == '__main__':
    App().mainloop()
