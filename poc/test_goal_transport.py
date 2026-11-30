"""Isolated stdio fixtures: no real Codex process, chat, or API account."""
import json
import os
from pathlib import Path
import plistlib
import queue
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from goal_transport import GoalOwnerClient, GoalUnavailable, GoalRPCError, checked_goal, goal_revision, validate_goal_rpc

THREAD = '11111111-1111-4111-8111-111111111111'
OTHER = '22222222-2222-4222-8222-222222222222'
STORED = '33333333-3333-4333-8333-333333333333'
PROXY = Path(__file__).with_name('goal_transport.py')
FAKE = '''
import json,os,sys
goal=None
running=False
loaded={'11111111-1111-4111-8111-111111111111'}
stored='33333333-3333-4333-8333-333333333333'
def send(value): print(json.dumps(value),flush=True)
for line in sys.stdin:
    value=json.loads(line)
    method=value.get('method'); params=value.get('params',{})
    if method=='initialize':
        if params.get('reject'): send({'id':value['id'],'error':{'code':-32600,'message':'fixture rejected handshake'}})
        else: send({'id':value['id'],'result':{'echo':params}})
    elif method=='initialized': pass
    elif method=='thread/loaded/list': send({'id':value['id'],'result':{'data':sorted(loaded),'nextCursor':None}})
    elif method=='thread/read':
        tid=params['threadId']
        if tid not in loaded and tid!=stored: send({'id':value['id'],'error':{'message':'not found'}})
        else:
            status=('active' if running else 'idle') if tid in loaded else 'notLoaded'
            send({'id':value['id'],'result':{'thread':{'id':tid,'status':{'type':status},'model':'fixture'}}})
    elif method=='thread/resume':
        assert params=={'threadId':stored,'excludeTurns':True}
        loaded.add(stored)
        send({'method':'fixture-resume','params':params})
        send({'id':value['id'],'result':{'thread':{'id':stored}}})
    elif method=='thread/turns/list': send({'id':value['id'],'result':{'data':[{'id':'original-turn'}]}})
    elif method in ('turn/start','turn/steer'):
        running=True
        send({'method':'fixture-turn','params':{'method':method,**params}})
        send({'id':value['id'],'result':{'turn':{'id':'original-turn'}} if method=='turn/start' else {'turnId':'original-turn'}})
    elif method=='thread/goal/get': send({'id':value['id'],'result':{'goal':goal}})
    elif method=='thread/goal/set':
        goal=goal or {'threadId':params['threadId'],'objective':'','status':'paused','tokenBudget':None,'tokensUsed':0,'timeUsedSeconds':0,'createdAt':10,'updatedAt':10}
        goal.update({k:v for k,v in params.items() if k in {'objective','status','tokenBudget'}})
        send({'method':'thread/goal/updated','params':{'threadId':params['threadId'],'goal':goal}})
        send({'id':value['id'],'result':{'goal':goal}})
    elif method=='thread/goal/clear':
        goal=None
        send({'id':value['id'],'result':{'cleared':True}})
    elif method=='native-test':
        send({'method':'native-notification','params':{'text':'原样保留'}})
        send({'id':'native-approval','method':'item/commandExecution/requestApproval','params':{'command':'fixture-only'}})
        send({'id':value['id'],'result':params})
    elif method=='native-runtime':
        keys=('CODEX_CLI_PATH','CODEX_APP_RUNTIME_CLI_PATH','AIREMOTE_TEST_TOOL_ENV')
        send({'id':value['id'],'result':{'pid':os.getpid(),'parent':os.getppid(),
             'environment':{key:os.environ.get(key) for key in keys}}})
    elif method=='native-quit':
        sys.exit(0)
    elif value.get('id')=='native-approval': send({'method':'approval-observed','params':value})
'''


class GoalProxyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='arg-', dir='/tmp')
        self.root = Path(self.temp.name); self.root.chmod(0o700)
        self.native = self.root / 'fake'
        self.native.write_text('#!' + sys.executable + '\n' + FAKE)
        self.native.chmod(0o700)
        info = self.root / 'Info.plist'; info.write_bytes(plistlib.dumps({'CFBundleShortVersionString': '26.1111.21308'}))
        self.token = secrets.token_urlsafe(32)
        config = self.root / 'config.json'
        config.write_text(json.dumps({'token': self.token, 'executable': str(self.native), 'bundleInfo': str(info), 'codexVersion': '99.0.0'})); config.chmod(0o600)
        launcher = str(config.with_name('codex'))
        self.process = subprocess.Popen([sys.executable, str(PROXY), '--config', str(config), '--', 'app-server'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env={**os.environ, 'CODEX_CLI_PATH': launcher, 'CODEX_APP_RUNTIME_CLI_PATH': launcher,
                 'AIREMOTE_TEST_TOOL_ENV': 'fixture'})
        self.output = queue.Queue()
        self.reader = threading.Thread(target=lambda: [self.output.put(json.loads(line)) for line in self.process.stdout], daemon=True)
        self.reader.start()
        deadline = time.monotonic() + 3
        while not list(self.root.glob('s*.json')) and self.process.poll() is None and time.monotonic() < deadline:
            time.sleep(.01)
        self.client = GoalOwnerClient(self.root)

    def send(self, value):
        self.process.stdin.write(json.dumps(value, ensure_ascii=False).encode() + b'\n'); self.process.stdin.flush()

    def read(self):
        return self.output.get(timeout=3)

    def initialize(self, notification=True, request_id=93):
        params = {'clientInfo': {'name': 'native-fixture'}, 'capabilities': {'experimentalApi': True}}
        self.send({'id': request_id, 'method': 'initialize', 'params': params})
        self.assertEqual(self.read(), {'id': request_id, 'result': {'echo': params}})
        if notification:
            self.send({'method': 'initialized'})
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            records = self.client._records()
            if records and self.client._call(records[0], 'status', {})['ready']:
                return
            time.sleep(.01)
        self.fail('Proxy did not observe native initialization')

    def tearDown(self):
        try:
            self.process.stdin.close()
            self.process.wait(timeout=5)
            self.reader.join(timeout=2)
            self.assertEqual(self.process.returncode, 0, self.process.stderr.read().decode())
            self.assertEqual(list(self.root.glob('s*.sock')), [])
            self.assertEqual(list(self.root.glob('s*.json')), [])
        finally:
            if self.process.poll() is None:
                self.process.kill(); self.process.wait()
            self.process.stdout.close(); self.process.stderr.close()
            self.temp.cleanup()

    def test_native_handshake_is_required_and_preserved(self):
        with self.assertRaises(GoalUnavailable):
            self.client.owner(THREAD)
        self.initialize()
        self.assertEqual(self.client.request('thread/goal/get', {'threadId': THREAD}), {'goal': None})

    def test_native_server_keeps_the_desktop_child_pid_and_uses_bundled_tool_paths(self):
        self.initialize(notification=False)
        self.send({'id': 100, 'method': 'native-runtime'})
        observed = self.read()['result']
        self.assertEqual(observed['pid'], self.process.pid)
        self.assertEqual(observed['parent'], os.getpid())
        self.assertEqual(observed['environment'], {
            'CODEX_CLI_PATH': str(self.native),
            'CODEX_APP_RUNTIME_CLI_PATH': str(self.native),
            'AIREMOTE_TEST_TOOL_ENV': 'fixture',
        })
        registry, = self.root.glob('s*.json')
        self.assertNotEqual(json.loads(registry.read_text())['pid'], self.process.pid)

    def test_native_exit_closes_the_sidecar_with_desktop_input_still_open(self):
        self.initialize(notification=False)
        self.send({'method': 'native-quit'})
        self.assertEqual(self.process.wait(timeout=3), 0)
        self.reader.join(timeout=3)
        self.assertFalse(self.reader.is_alive())
        self.assertEqual(list(self.root.glob('s*.sock')), [])
        self.assertEqual(list(self.root.glob('s*.json')), [])

    def test_desktop_one_phase_handshake_does_not_wait_for_sdk_notification(self):
        self.initialize(notification=False, request_id='__codex_initialize__')
        owner = self.client.owner(THREAD)
        result = self.client.request('thread/goal/set', {'threadId': THREAD, 'objective': 'one phase fixture', 'status': 'paused', 'origin': 'user'}, owner)
        self.assertEqual(result['goal']['status'], 'paused')
        self.assertEqual(self.read()['method'], 'thread/goal/updated')

    def test_desktop_uses_loaded_owner_for_start_and_steer(self):
        self.initialize(notification=False)
        self.assertTrue(self.client.connected())
        owner, checked = self.client.find_owner(THREAD, conversation=True)
        self.assertTrue(checked)
        self.assertEqual(self.client.conversation(THREAD, owner)['status']['type'], 'idle')
        for method in ('turn/start', 'turn/steer'):
            result = self.client.send(THREAD, '继续原会话', OTHER, owner)
            self.assertEqual(result, {'turnId': 'original-turn'})
            observed = self.read()['params']
            self.assertEqual((observed['method'], observed['threadId'], observed['clientUserMessageId']), (method, THREAD, OTHER))
        self.assertEqual(self.client.find_owner(OTHER, conversation=True), (None, True))
        with self.assertRaises(GoalUnavailable):
            self.client.send(OTHER, 'wrong owner', THREAD, owner)

    def test_explicit_desktop_send_loads_the_same_stored_thread(self):
        self.initialize(notification=False)
        owner, available = self.client.resume_owner(STORED)
        self.assertTrue(available)
        self.assertEqual(self.client.resume_owner(OTHER), (None, True))
        self.assertEqual(self.client.conversation(STORED, owner)['status']['type'], 'notLoaded')
        self.assertEqual(self.client.find_owner(STORED, conversation=True), (None, True))
        self.assertTrue(self.output.empty())
        self.assertEqual(self.client.continue_chat(STORED, 'Continue saved chat', OTHER, owner), {'turnId': 'original-turn'})
        self.assertEqual(self.read(), {'method': 'fixture-resume', 'params': {'threadId': STORED, 'excludeTurns': True}})
        sent = self.read()['params']
        self.assertEqual((sent['method'], sent['threadId'], sent['clientUserMessageId']), ('turn/start', STORED, OTHER))

    def test_failed_native_initialize_never_enables_goal_writes(self):
        self.send({'id': '__codex_initialize__', 'method': 'initialize', 'params': {'reject': True}})
        self.assertIn('error', self.read())
        with self.assertRaises(GoalUnavailable):
            self.client.owner(THREAD)

    def test_goals_share_original_process_and_injected_responses_do_not_leak(self):
        self.initialize()
        owner = self.client.owner(THREAD)
        result = self.client.request('thread/goal/set', {'threadId': THREAD, 'objective': 'fixture paused goal', 'status': 'paused', 'origin': 'user'}, owner)
        self.assertEqual(result['goal']['status'], 'paused')
        self.assertEqual(self.read()['method'], 'thread/goal/updated')
        self.assertTrue(self.output.empty())
        for status in ['active', 'paused']:
            self.client.request('thread/goal/set', {'threadId': THREAD, 'status': status, 'origin': 'user'}, owner)
            self.assertEqual(self.read()['params']['goal']['status'], status)
            self.assertEqual(self.client.request('thread/goal/get', {'threadId': THREAD}, owner)['goal']['status'], status)
        self.client.request('thread/goal/clear', {'threadId': THREAD, 'origin': 'user'}, owner)
        self.assertIsNone(self.client.request('thread/goal/get', {'threadId': THREAD}, owner)['goal'])
        self.assertTrue(self.output.empty())

    def test_native_notifications_approval_requests_and_responses_pass_unchanged(self):
        self.initialize()
        self.send({'id': 'native-request', 'method': 'native-test', 'params': {'value': 'unchanged'}})
        self.assertEqual(self.read(), {'method': 'native-notification', 'params': {'text': '原样保留'}})
        approval = self.read()
        self.assertEqual(approval['method'], 'item/commandExecution/requestApproval')
        self.assertEqual(self.read(), {'id': 'native-request', 'result': {'value': 'unchanged'}})
        self.send({'id': 'native-approval', 'result': {'decision': 'decline'}})
        self.assertEqual(self.read()['params']['result'], {'decision': 'decline'})

    def test_unloaded_threads_cannot_be_resumed_or_mutated(self):
        self.initialize()
        with self.assertRaises(GoalUnavailable):
            self.client.request('thread/goal/set', {'threadId': OTHER, 'status': 'paused', 'origin': 'user'})
        with self.assertRaises(ValueError):
            self.client.request('thread/resume', {'threadId': OTHER})
        self.assertTrue(self.output.empty())

    def test_local_socket_requires_token_and_user_provenance(self):
        self.initialize()
        owner = self.client.owner(THREAD)
        with self.assertRaises(GoalRPCError):
            self.client._call((owner[0], 'wrong-token'), 'thread/goal/get', {'threadId': THREAD})
        with self.assertRaises(PermissionError):
            self.client.request('thread/goal/set', {'threadId': THREAD, 'status': 'paused'})
        with self.assertRaises(GoalRPCError):
            self.client._call(owner, 'thread/goal/set', {'threadId': THREAD, 'status': 'paused', 'origin': 'automatic'})
        with self.assertRaises(GoalRPCError):
            self.client._call(owner, 'turn/start', {'threadId': THREAD})

    def test_registry_permissions_are_enforced(self):
        self.root.chmod(0o755)
        with self.assertRaises(PermissionError):
            self.client.owner(THREAD)
        self.root.chmod(0o700)


class GoalValidationTests(unittest.TestCase):
    def test_other_chat_goals_and_private_metadata_are_not_exposed(self):
        value = {'threadId': THREAD, 'objective': 'Goal', 'status': 'paused', 'tokensUsed': 0,
                 'timeUsedSeconds': 0, 'createdAt': 10, 'updatedAt': 10, 'privateInstructions': 'not display metadata'}
        self.assertNotIn('privateInstructions', checked_goal(value, THREAD))
        with self.assertRaises(ValueError): checked_goal(value, OTHER)

    def test_revision_excludes_running_counters_but_detects_edits_and_state(self):
        goal = {'threadId': THREAD, 'objective': 'one', 'status': 'active', 'createdAt': 3, 'tokenBudget': None, 'tokensUsed': 1}
        self.assertEqual(goal_revision(goal), goal_revision(dict(goal, tokensUsed=99, timeUsedSeconds=100, updatedAt=20)))
        self.assertNotEqual(goal_revision(goal), goal_revision(dict(goal, objective='two')))
        self.assertNotEqual(goal_revision(goal), goal_revision(dict(goal, status='paused')))
        self.assertNotEqual(goal_revision(goal), goal_revision(None))

    def test_invalid_budget_objective_and_extra_rpc_fields_are_rejected(self):
        for changes in ({'tokenBudget': True}, {'tokenBudget': -1}, {'objective': ''}, {'command': 'bad'}, {'status': 'invented'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_goal_rpc('thread/goal/set', dict(changes, threadId=THREAD, origin='user'))


if __name__ == '__main__': unittest.main()
