#!/usr/bin/env python3
"""Packaging and wrapper tests. Network commands are mocked; no secrets used."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parent.parent

class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.home=Path(self.tmp.name)
        self.bins=self.home/'bin';self.bins.mkdir()
        stub='#!/usr/bin/env python3\nimport json,os,sys\nwith open(os.environ["AN0_TEST_TRACE"],"a") as f: f.write(json.dumps({"command":os.path.basename(sys.argv[0]),"args":sys.argv[1:]})+"\\n")\n'
        for name in ['tor','socat','cmake','curl','fake-wallet','fake-daemon','fake-xmrig']:
            p=self.bins/name;p.write_text(stub);p.chmod(0o700)
        self.trace=self.home/'trace.jsonl'
        self.env=os.environ.copy()
        for name in list(self.env):
            if name.startswith('AN0_') or name=='XMRIG_BIN':self.env.pop(name)
        self.env.update(HOME=str(self.home),PATH=str(self.bins)+os.pathsep+os.environ['PATH'],AN0_STATE_HOME=str(self.home/'state'),AN0_TEST_TRACE=str(self.trace),AN0_WALLET_BIN=str(self.bins/'fake-wallet'),AN0_DAEMON_BIN=str(self.bins/'fake-daemon'),XMRIG_BIN=str(self.bins/'fake-xmrig'))
    def tearDown(self):self.tmp.cleanup()
    def run_script(self,name,*args,success=True,extra=None):
        env=self.env.copy();env.update(extra or {})
        p=subprocess.run(['bash',str(ROOT/'scripts'/name),*args],env=env,capture_output=True,text=True)
        if success:self.assertEqual(p.returncode,0,p.stderr)
        else:self.assertNotEqual(p.returncode,0,p.stdout)
        return p
    def calls(self):
        return [json.loads(x) for x in self.trace.read_text().splitlines()] if self.trace.exists() else []
    def test_shell_syntax(self):
        for path in (ROOT/'scripts').glob('*.sh'):
            p=subprocess.run(['bash','-n',str(path)],capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr)
    def test_consensus_unchanged(self):
        manifest=json.loads((ROOT/'PROVENANCE.json').read_text())
        for name,expected in manifest['critical_consensus_files_unchanged_from_latest_overlay'].items():
            self.assertEqual(hashlib.sha256((ROOT/'source'/name).read_bytes()).hexdigest(),expected)
    def test_tor_local_client(self):
        self.run_script('start-tor.sh')
        call=self.calls()[-1];self.assertEqual(call['command'],'tor')
        self.assertIn('127.0.0.1:19050',call['args']);self.assertIn('--ClientOnly',call['args'])
        self.assertNotIn('--HiddenServiceDir',call['args'])
    def test_tunnels_bind_loopback(self):
        for script,local,remote in [('start-rpc-tunnel.sh',19090,19089),('start-p2p-tunnel.sh',19280,19080)]:
            self.run_script(script)
            args=self.calls()[-1]['args']
            self.assertTrue(any(f'TCP4-LISTEN:{local},bind=127.0.0.1,' in x for x in args))
            self.assertTrue(any(f'.onion:{remote},socksport=19050' in x for x in args))
    def test_node_only_explicit_local_peer(self):
        self.run_script('start-node.sh');args=self.calls()[-1]['args']
        self.assertEqual(args[args.index('--add-exclusive-node')+1],'127.0.0.1:19280')
        self.assertEqual(args[args.index('--rpc-bind-ip')+1],'127.0.0.1')
        self.assertEqual(args[args.index('--p2p-bind-ip')+1],'127.0.0.1')
        for flag in ['--no-igd','--hide-my-port','--disable-dns-checkpoints','--no-zmq']:self.assertIn(flag,args)
        self.assertEqual(args[args.index('--check-updates')+1],'disabled')
    def test_wallet_offline_and_no_overwrite(self):
        self.run_script('create-wallet-offline.sh','test-wallet');args=self.calls()[-1]['args']
        self.assertIn('--offline',args);self.assertNotIn('--daemon-address',args)
        self.assertIn('--generate-new-wallet',args)
        (self.home/'state/wallets/test-wallet.keys').write_text('PUBLIC FAKE TEST MARKER')
        self.run_script('create-wallet-offline.sh','test-wallet',success=False)
        self.assertEqual(len(self.calls()),1)
    def test_restore_interactive(self):
        self.run_script('restore-wallet-offline.sh','restore-test');args=self.calls()[-1]['args']
        self.assertIn('--restore-deterministic-wallet',args);self.assertIn('--offline',args)
        self.assertNotIn('--electrum-seed',args);self.assertNotIn('--password',args)
    def test_wallet_name_path_rejected(self):
        self.run_script('create-wallet-offline.sh','../escape',success=False)
        self.assertEqual(self.calls(),[])
    def test_open_remote_untrusted(self):
        folder=self.home/'state/wallets';folder.mkdir(parents=True)
        (folder/'test-wallet.keys').write_text('PUBLIC FAKE TEST MARKER')
        self.run_script('open-wallet.sh','test-wallet','remote');args=self.calls()[-1]['args']
        self.assertIn('127.0.0.1:19090',args);self.assertIn('--untrusted-daemon',args)
        self.assertNotIn('--trusted-daemon',args)
    def test_miner_requires_own_public_address(self):
        self.run_script('mine.sh','invalid address',success=False)
        self.assertEqual(self.calls(),[])
        # Synthetic PUBLIC address-shaped data, not a real destination or key.
        self.run_script('mine.sh','1'*97,'2','remote');args=self.calls()[-1]['args']
        self.assertIn('127.0.0.1:19090',args);self.assertIn('--daemon',args)
        self.assertIn('--randomx-mode=light',args)
        self.assertEqual(args[args.index('-u')+1],'1'*97)
        self.run_script('mine.sh','1'*97,'2','node');self.assertIn('127.0.0.1:19181',self.calls()[-1]['args'])
    def test_config_invalid_onion_and_ports(self):
        self.run_script('start-tor.sh',success=False,extra={'AN0_ONION':'example.com'})
        self.run_script('start-tor.sh',success=False,extra={'AN0_SOCKS_PORT':'70000'})
        self.run_script('start-tor.sh',success=False,extra={'AN0_SOCKS_PORT':'19090'})
        self.assertEqual(self.calls(),[])
    def test_build_targets_and_no_consensus_toggles(self):
        self.run_script('build.sh','all')
        calls=self.calls();self.assertEqual(len(calls),2)
        self.assertIn('-DBUILD_TESTS=OFF',calls[0]['args']);self.assertIn('-DMANUAL_SUBMODULES=ON',calls[0]['args'])
        for target in ['daemon','simplewallet','wallet_rpc_server']:self.assertIn(target,calls[1]['args'])
        self.assertNotIn('-DFAKECHAIN=ON',calls[0]['args'])
    def test_std_trait_and_varint_compiles(self):
        compiler=shutil.which('c++') or shutil.which('g++')
        if not compiler:self.skipTest('No local C++ compiler; this check was not run')
        binary=self.home/'unsigned_varint'
        p=subprocess.run([compiler,'-std=c++14','-Wall','-Wextra','-Werror','-I'+str(ROOT/'source/src'),str(ROOT/'tests/unsigned_varint.cpp'),'-o',str(binary)],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)
        p=subprocess.run([str(binary)],capture_output=True,text=True);self.assertEqual(p.returncode,0,p.stderr)
        header=(ROOT/'source/src/serialization/binary_archive.h').read_text()
        self.assertEqual(header.count('std::make_unsigned<T>::type'),4)
        self.assertNotIn('boost::make_unsigned<T>::type',header)
if __name__=='__main__':unittest.main(verbosity=2)
