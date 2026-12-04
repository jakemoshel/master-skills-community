#!/usr/bin/env python3
"""Shared local Codex/Claude checklist and UI-cleanup guard."""
import fcntl
import hashlib
import json
from pathlib import Path
import re
import shlex
import sys

ROOT = Path(__file__).resolve().parents[1]
STATE = Path.home() / '.local/state/master-skills-community'
CHECKLIST = '- [ ] Complete the requested work\n- [ ] Verify the result\n- [ ] Close task-owned tabs and apps\n'


def texts(value):
    if isinstance(value, str):
        if value.lstrip().startswith(('{', '[')):
            try:
                decoded = json.loads(value)
            except json.JSONDecodeError:
                pass
            else:
                yield from texts(decoded)
                return
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            if key not in ('data', 'image', 'base64'):
                yield from texts(item)
    elif isinstance(value, list):
        for item in value:
            yield from texts(item)


def ui_call(event):
    name = event.get('tool_name', '').lower()
    args = event.get('tool_input') or {}
    if 'browseros' in name or 'browserclaw' in name:
        return 'browser', name.endswith('__tabs') and args.get('action', 'list') == 'list', []
    if 'hush' in name:
        return 'desktop', name.endswith('__apps'), [name.rsplit('__', 1)[-1], args.get('app', '')]
    command = args.get('command', args.get('cmd', ''))
    if not isinstance(command, str):
        return None, False, []
    try:
        words = shlex.split(command)
    except ValueError:
        return None, False, []
    for i, word in enumerate(words[:-1]):
        if Path(word).name == 'hush':
            rest = words[i + 1:]
            return 'desktop', rest[0] == 'apps' and len(rest) == 1, rest
    return None, False, []


def browser_inventory(output):
    # BrowserOS's ownership-labelled list is the evidence, not a model attestation.
    if not re.search(r"(?:Your tabs:|User's tabs:|Other agents' tabs:)", output):
        return None
    own = re.search(r'Your tabs:\s*\n(.*?)(?=\n\n|\Z)', output, re.S)
    return sorted(set(re.findall(r'^\[(\d+)\]', own.group(1), re.M))) if own else []


def app_inventory(output):
    apps = re.findall(r'^(.+?) · running(?: ·.*)?$', output, re.M)
    return sorted(set(apps)) if apps else None


def app_key(name):
    name = name.lower().removesuffix('.app')
    return 'system settings' if name == 'settings' else name


def feedback(event, message, deny=False):
    result = {'hookSpecificOutput': {'hookEventName': event, 'additionalContext': message}}
    if deny:
        result['hookSpecificOutput'].update(permissionDecision='deny', permissionDecisionReason=message)
    return result


def handle(state, event, todo, host='codex'):
    kind = event.get('hook_event_name')
    if kind == 'SessionStart':
        return {
            'systemMessage': 'Mandatory session checklist:\n' + (todo.read_text() if todo.exists() else CHECKLIST),
            'hookSpecificOutput': {
                'hookEventName': kind,
                'additionalContext': (
                    (ROOT / 'master-skills/SKILL.md').read_text() + '\n\n'
                    f'Keep the visible checklist current. The session checklist is {todo}. '
                    'Before BrowserOS work call its tabs tool with action=list. Before Hush work run hush apps. '
                    'Record existing user resources. Before finishing, close task-owned tabs/apps, restore '
                    'parked windows, and verify with tabs action=list and/or hush apps. The Stop hook blocks '
                    'unverified cleanup. Never close user-owned work or stop shared hosts. If a tool failure '
                    'prevents cleanup, report the specific remaining resources using "Cleanup blocked:".'
                ),
            },
        }

    category, inventory, words = ui_call(event)
    if category and kind == 'PreToolUse':
        if not inventory and category + '_baseline' not in state:
            instruction = 'BrowserOS tabs action=list' if category == 'browser' else 'hush apps'
            return feedback(kind, f'Run {instruction} first to record existing user resources.', deny=True)
        return {}

    if category and kind in ('PostToolUse', 'PostToolUseFailure'):
        output = '\n'.join(texts(event.get('tool_response', event.get('error', ''))))
        response = event.get('tool_response')
        failed = kind == 'PostToolUseFailure' or (isinstance(response, dict) and response.get('isError', False))
        if failed or re.search(r'requires approval|permission denied|not connected|not permitted|not responding', output, re.I):
            state[category + '_failure'] = True
            state[category + '_dirty'] = True
            return {}
        state[category + '_dirty'] = True
        if inventory:
            observed = browser_inventory(output) if category == 'browser' else app_inventory(output)
            if observed is not None:
                state.setdefault(category + '_baseline', observed)
                if category == 'browser':
                    remaining = sorted(set(observed) - set(state['browser_baseline']))
                else:
                    baseline = {app_key(a) for a in state['desktop_baseline']}
                    owned = set(state.get('desktop_targets', [])) - baseline
                    remaining = [a for a in observed if app_key(a) in owned]
                    remaining += state.get('parked', [])
                state[category + '_remaining'] = remaining
                state[category + '_dirty'] = bool(remaining)
                state[category + '_failure'] = False
            else:
                state[category + '_failure'] = True
                return feedback(kind, 'The cleanup inventory format was unreadable. Retry the inventory; '
                                'if it remains unreadable, explicitly report "Cleanup blocked:" and what is unverified.')
        elif category == 'desktop' and words:
            target = words[1] if len(words) > 1 else ''
            if target and not target.startswith('-'):
                targets = set(state.get('desktop_targets', []))
                targets.add(app_key(target))
                state['desktop_targets'] = sorted(targets)
                parked = set(state.get('parked', []))
                if 'unlane' in words:
                    parked.discard(target)
                elif any(w in ('lane', 'lane window', 'lane tab', 'lane.tab') for w in words):
                    parked.add(target)
                state['parked'] = sorted(parked)
        return {}

    if kind == 'Stop':
        dirty = [c for c in ('browser', 'desktop') if state.get(c + '_dirty')]
        if not dirty:
            return {}
        blocked_report = 'cleanup blocked:' in (event.get('last_assistant_message') or '').lower()
        if blocked_report and all(state.get(c + '_failure') for c in dirty):
            return {'systemMessage': 'Cleanup remains blocked by a recorded tool failure. User-owned resources were preserved.'}
        reason = 'Finish mandatory cleanup before stopping: '
        instructions = []
        for category in dirty:
            remaining = state.get(category + '_remaining', [])
            instructions.append(
                ('close only task-owned BrowserOS tabs and verify with tabs action=list' if category == 'browser'
                 else 'restore parked windows, close task-owned apps/windows, and verify with hush apps')
                + (f' (remaining: {remaining})' if remaining else '')
            )
        return {'decision': 'block', 'reason': reason + '; '.join(instructions)
                + '. Preserve pre-existing/user-opened work. If tools fail, explicitly report "Cleanup blocked:" and what remains.'}
    return {}


def main():
    event = json.load(sys.stdin)
    session = event.get('session_id')
    if not isinstance(session, str) or not session:
        raise ValueError('Hook input must include session_id')
    host = sys.argv[1]
    if host not in ('codex', 'claude'):
        raise ValueError('Expected codex or claude')
    key = hashlib.sha256(session.encode()).hexdigest()[:24]
    directory = STATE / host / key
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    todo = directory / 'TODO.md'
    with (directory / 'state.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = directory / 'state.json'
        state = json.loads(path.read_text()) if path.exists() else {}
        if not todo.exists():
            todo.write_text('# Session to-do\n\n' + CHECKLIST)
        result = handle(state, event, todo, host)
        temporary = directory / 'state.tmp'
        temporary.write_text(json.dumps(state, indent=2) + '\n')
        temporary.replace(path)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
