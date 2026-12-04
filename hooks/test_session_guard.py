import tempfile
import json
from pathlib import Path
import unittest

from session_guard import handle


class SessionGuardTests(unittest.TestCase):
    def setUp(self):
        self.state = {}
        self.temp = tempfile.TemporaryDirectory()
        self.todo = Path(self.temp.name) / 'TODO.md'
        self.addCleanup(self.temp.cleanup)

    def event(self, event, tool='', args=None, response=None, **extra):
        return handle(self.state, dict(hook_event_name=event, tool_name=tool,
                                      tool_input=args or {}, tool_response=response, **extra), self.todo)

    def browser(self, event, action, output=None):
        return self.event(event, 'mcp__browseros_neo__tabs', {'action': action},
                          {'content': [{'type': 'text', 'text': output or ''}]})

    def hush(self, event, command, output=''):
        return self.event(event, 'Bash', {'command': command}, {'stdout': output})

    def test_start_displays_checklist_and_restores_existing_list(self):
        self.assertIn('- [ ]', self.event('SessionStart')['systemMessage'])
        self.todo.write_text('- [x] Existing work\n- [ ] Remaining work\n')
        self.assertIn('- [x] Existing work', self.event('SessionStart')['systemMessage'])

    def test_master_skill_is_sent_to_both_clients(self):
        for host in ('codex', 'claude'):
            with self.subTest(host=host):
                output = handle({}, {'hook_event_name': 'SessionStart'}, self.todo, host)
                guidance = output['hookSpecificOutput']['additionalContext']
                self.assertIn('# Master skills for coding', guidance)
                self.assertIn(str(self.todo), guidance)

    def test_unrelated_work_is_unrestricted(self):
        self.assertEqual({}, self.event('PreToolUse', 'Bash', {'command': 'git status'}))
        self.assertEqual({}, self.event('Stop'))

    def test_browser_baseline_and_cleanup_gate(self):
        self.assertEqual('deny', self.browser('PreToolUse', 'new')['hookSpecificOutput']['permissionDecision'])
        self.browser('PostToolUse', 'list', "User's tabs:\n[94] personal")
        self.assertEqual({}, self.browser('PreToolUse', 'new'))
        self.browser('PostToolUse', 'new', 'opened 200')
        self.assertEqual('block', self.event('Stop')['decision'])
        self.assertEqual('block', self.event('Stop', stop_hook_active=True)['decision'])
        self.browser('PostToolUse', 'list', "Your tabs:\n[200] task\n\nUser's tabs:\n[94] personal")
        self.assertEqual(['200'], self.state['browser_remaining'])
        self.browser('PostToolUse', 'close', 'closed')
        self.browser('PostToolUse', 'list', "User's tabs:\n[94] personal\n\nOther agents' tabs:\n[300] unrelated")
        self.assertEqual({}, self.event('Stop'))

    def test_unknown_browser_output_does_not_clear_cleanup(self):
        self.browser('PostToolUse', 'list', "User's tabs:\n[94] personal")
        self.browser('PostToolUse', 'new', 'opened')
        self.browser('PostToolUse', 'list', 'an unexpected response')
        self.assertEqual('block', self.event('Stop')['decision'])

    def test_encoded_tool_result_does_not_hide_open_tabs(self):
        self.browser('PostToolUse', 'list', "User's tabs:\n[94] personal")
        response = json.dumps({'content': [{'type': 'text', 'text': "Your tabs:\n[200] task\n\nUser's tabs:\n[94] personal"}]})
        self.event('PostToolUse', 'mcp__browseros_neo__tabs', {'action': 'list'}, response)
        self.assertEqual(['200'], self.state['browser_remaining'])
        self.assertEqual('block', self.event('Stop')['decision'])

    def test_desktop_preserves_existing_apps_and_requires_new_app_closed(self):
        self.assertEqual('deny', self.hush('PreToolUse', 'hush observe Settings')['hookSpecificOutput']['permissionDecision'])
        baseline = 'Google Chrome · running\nFinder · running\n'
        self.hush('PostToolUse', 'hush apps', baseline)
        self.hush('PostToolUse', "hush observe 'Google Chrome'", 'window')
        self.hush('PostToolUse', 'hush apps', baseline)
        self.assertEqual({}, self.event('Stop'))
        self.hush('PostToolUse', 'hush observe Settings', 'settings window')
        self.hush('PostToolUse', 'hush apps', baseline + 'System Settings · running\n')
        self.assertEqual('block', self.event('Stop')['decision'])
        self.hush('PostToolUse', 'hush apps', baseline)
        self.assertEqual({}, self.event('Stop'))

    def test_parked_windows_must_be_restored(self):
        baseline = 'Google Chrome · running\n'
        self.hush('PostToolUse', 'hush apps', baseline)
        self.hush('PostToolUse', "hush act 'Google Chrome' 'lane tab'", 'parked')
        self.hush('PostToolUse', 'hush apps', baseline)
        self.assertEqual('block', self.event('Stop')['decision'])
        self.hush('PostToolUse', "hush act 'Google Chrome' unlane", 'restored')
        self.hush('PostToolUse', 'hush apps', baseline)
        self.assertEqual({}, self.event('Stop'))

    def test_cleanup_exception_requires_actual_failure_and_explicit_report(self):
        self.browser('PostToolUse', 'new', 'opened')
        self.assertEqual('block', self.event('Stop', last_assistant_message='Cleanup blocked: no access')['decision'])
        self.event('PostToolUseFailure', 'mcp__browseros_neo__tabs', {'action': 'list'}, 'permission denied')
        self.assertEqual('block', self.event('Stop', last_assistant_message='Done')['decision'])
        result = self.event('Stop', last_assistant_message='Cleanup blocked: tab 200 remains; permission denied')
        self.assertNotIn('decision', result)
        self.assertIn('blocked', result['systemMessage'])


if __name__ == '__main__':
    unittest.main()
