#!/usr/bin/env python3
"""The Home pill's card (its sections' rows by domain, a toggle and a press): scripts/homeserver/homeserver.py against a
fake Home Assistant and keyring, then the HomeAssistant service and popup in isolated, offscreen Quickshell
(tests/shell_harness.py).
Run with: python3 tests/run.py home_assistant
"""
import base64
from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.parse
import zlib

from bar_fakes import JsonServer, install_secret_tool
from fake_camera import FPS, FakeCamera, generated
from shell_harness import OFFLINE_CONFIG, ShellHarnessTest, SOURCE, merged

SCRIPT = SOURCE / 'scripts/homeserver/homeserver.py'
TOKEN = 'ha-token'
MEALS = [{'time': '2026-12-01T14:00:00+01:00', 'grams': 20, 'dispensed': False, 'status': 'pending'}]


def png(width, height, colour):
    """A plain picture of one colour, as a camera's or a map's still stands in for in the tests."""
    def chunk(kind, data):
        return len(data).to_bytes(4, 'big') + kind + data + zlib.crc32(kind + data).to_bytes(4, 'big')
    rows = b''.join(b'\0' + bytes(colour) * width for _ in range(height))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', width.to_bytes(4, 'big') + height.to_bytes(4, 'big') + bytes([8, 2, 0, 0, 0]))
            + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


class FakeHomeAssistant(JsonServer):
    def __init__(self):
        self.states = {'sensor.visits': {'state': '7', 'attributes': {}},
                       'sensor.dispensed': {'state': '30', 'attributes': {'unit_of_measurement': 'g'}},
                       'light.strip': {'state': 'off', 'attributes': {'friendly_name': 'Light strip'}},
                       'switch.radiator': {'state': 'off', 'attributes': {'friendly_name': 'Heater plug'}},
                       'sensor.air_temperature': {'state': '22.5', 'attributes': {'unit_of_measurement': '°C',
                                                                                  'state_class': 'measurement'}},
                       'sensor.air_humidity': {'state': '46', 'attributes': {'unit_of_measurement': '%'}},
                       'sensor.air_carbon_dioxide': {'state': '978', 'attributes': {'unit_of_measurement': 'ppm',
                                                                                    'state_class': 'measurement'}},
                       'sensor.feeder_next_meal': {'state': '2026-12-01T13:00:00+00:00', 'attributes': {'meals': MEALS}},
                       'sensor.planned': {'state': '56', 'attributes': {'unit_of_measurement': 'g'}},
                       'sensor.done_at': {'state': '2026-12-01T13:05:00+00:00', 'attributes': {'friendly_name': 'Done at'}},
                       'binary_sensor.leak': {'state': 'on', 'attributes': {'friendly_name': 'Water leak'}},
                       'binary_sensor.window': {'state': 'off', 'attributes': {'friendly_name': 'Window'}},
                       'input_boolean.guests': {'state': 'on', 'attributes': {'friendly_name': 'Guests'}},
                       'script.goodnight': {'state': 'off', 'attributes': {'friendly_name': 'Good night'}},
                       'input_button.reset': {'state': 'unknown', 'attributes': {'friendly_name': 'Reset filter'}},
                       'button.gone': {'state': 'unavailable', 'attributes': {'friendly_name': 'Gone'}},
                       'climate.heater': {'state': 'heat', 'attributes': {'friendly_name': 'Heater',
                                                                          'current_temperature': 20.5, 'temperature': 22}},
                       'vacuum.robot': {'state': 'docked', 'attributes': {'friendly_name': 'Robot', 'battery_level': 80}},
                       'input_select.mode': {'state': 'Away', 'attributes': {'friendly_name': 'Mode'}},
                       'input_datetime.wake': {'state': '07:30:00', 'attributes': {'friendly_name': 'Wake up'}},
                       'vacuum.mop': {'state': 'cleaning', 'attributes': {'friendly_name': 'Mop'}},
                       'select.route': {'state': 'Deep', 'attributes': {'friendly_name': 'Route'}},
                       'datetime.next_run': {'state': '2026-12-24T13:30:00+00:00', 'attributes': {'friendly_name': 'Next run'}},
                       'camera.hall': {'state': 'idle', 'attributes': {'friendly_name': 'Hall camera'}},
                       'sensor.mop_battery': {'state': '64', 'attributes': {'unit_of_measurement': '%'}},
                       'sensor.due': {'state': '2026-12-24', 'attributes': {'friendly_name': 'Due'}},
                       # States Home Assistant names by device class (binary_sensor's and sensor's docs)
                       'binary_sensor.door': {'state': 'on', 'attributes': {'friendly_name': 'Door', 'device_class': 'door'}},
                       'binary_sensor.base': {'state': 'off', 'attributes': {'friendly_name': 'Base', 'device_class': 'problem'}},
                       'binary_sensor.floor': {'state': 'on', 'attributes': {'friendly_name': 'Floor', 'device_class': 'moisture'}},
                       'sensor.desiccant': {'state': '2', 'attributes': {'friendly_name': 'Desiccant', 'unit_of_measurement': 'd'}},
                       'sensor.meter_battery': {'state': '64', 'attributes': {'friendly_name': 'Meter battery', 'device_class': 'battery',
                                                                              'unit_of_measurement': '%'}},
                       'sensor.brush_left': {'state': '297.8', 'attributes': {'friendly_name': 'Brush', 'device_class': 'duration',
                                                                              'unit_of_measurement': 'h'}},
                       'sensor.desk_time': {'state': '0.75', 'attributes': {'friendly_name': 'Desk time', 'device_class': 'duration',
                                                                            'unit_of_measurement': 'h'}},
                       'sensor.power_source': {'state': 'online_ac', 'attributes': {'friendly_name': 'Feeder', 'device_class': 'enum',
                                                                                    'options': ['offline', 'online_ac', 'online_battery']}},
                       'sensor.robot_status': {'state': 'segment_cleaning', 'attributes': {'device_class': 'enum'}},
                       'climate.office': {'state': 'heat', 'attributes': {'friendly_name': 'Office heating', 'hvac_action': 'heating',
                                                                          'current_temperature': 19.6, 'temperature': 20,
                                                                          'min_temp': 15, 'max_temp': 25, 'target_temp_step': 0.5}},
                       'input_select.plan_monday': {'state': 'Vacuum', 'attributes': {'friendly_name': 'Monday',
                                                                                      'options': ['Off', 'Vacuum', 'Vacuum and mop']}},
                       'select.plan_tuesday': {'state': 'vacuum_and_mop', 'attributes': {'friendly_name': 'Tuesday',
                                                                                         'options': ['off', 'vacuum', 'vacuum_and_mop']}},
                       # A dead device's sensors: Home Assistant still lists them, without a reading.
                       'sensor.last_visit': {'state': 'unavailable', 'attributes': {}},
                       'sensor.cleaned': {'state': 'unknown', 'attributes': {}}}
        # The recorder's changes: entity id -> (hours after the period's start, state)
        self.history = {'sensor.air_temperature': [(0, '20'), (12, '22'), (18, 'unavailable'), (21, '21')],
                        'sensor.air_humidity': [(6, '46')],  # First recorded 6 h in
                        'sensor.air_carbon_dioxide': [(0, '600'), (0.4, '700'), (0.5, '800')],
                        'sensor.visits': [(0, '7')],
                        'sensor.last_visit': [(0, 'unavailable')]}
        self.pressed = []
        self.called = []  # Each service call: (domain.service, its data)
        self.failing = set()  # The services that answer 500, as Home Assistant does when one raises
        # Each camera's and image's picture, served by camera_proxy and image_proxy; one not here answers 500, as a camera that's off does
        self.asked = []  # Each picture asked for: (ms since the epoch, its path)
        self.stills = {'camera.hall': png(16, 9, (40, 120, 200)), 'image.robot_map': png(8, 8, (200, 200, 200))}
        self.cameras = {}  # Each camera with a video (fake_camera.FakeCamera)
        self.sockets = []  # The WebSockets open now
        self.refuse = 0  # How many of the next WebSockets to refuse
        self.upgrades = []  # Each WebSocket asked for: 'refused', 'rejected' (a wrong token) or 'subscribed'
        self.received = []  # Every message a WebSocket client sent
        self.lock = threading.Lock()
        super().__init__(self.handle, self.websocket)

    def websocket(self, handler):
        """Home Assistant's WebSocket API, as far as subscribe_entities and camera/stream. It sends every state, not only those asked for."""
        if self.refuse:
            self.refuse -= 1
            self.upgrades.append('refused')
            self.on_refused()
            handler.send_response(503)
            handler.send_header('Content-Length', '0')
            handler.end_headers()
            return
        key = handler.headers['Sec-WebSocket-Key']
        handler.send_response(101)
        handler.send_header('Upgrade', 'websocket')
        handler.send_header('Connection', 'Upgrade')
        handler.send_header('Sec-WebSocket-Accept', base64.b64encode(
            hashlib.sha1((key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode())
        handler.end_headers()
        handler.wfile.flush()
        sock, read = handler.connection, handler.rfile.read

        def receive():
            while True:
                head = read(2)
                if len(head) < 2:
                    return None
                size = head[1] & 0x7F
                if size == 126:
                    size = int.from_bytes(read(2), 'big')
                elif size == 127:
                    size = int.from_bytes(read(8), 'big')
                mask = read(4) if head[1] & 0x80 else b'\0\0\0\0'
                payload = bytes(byte ^ mask[index % 4] for index, byte in enumerate(read(size)))
                if head[0] & 0x0F == 0x9:
                    self.send(sock, payload, 0xA)
                elif head[0] & 0x0F == 0x8:
                    return None
                elif head[0] & 0x0F == 0x1:
                    message = json.loads(payload)
                    self.received.append(message)
                    return message

        self.send(sock, {'type': 'auth_required'})
        if (receive() or {}).get('access_token') != TOKEN:
            self.upgrades.append('rejected')
            self.send(sock, {'type': 'auth_invalid', 'message': 'Invalid access token or password'})
            return
        self.send(sock, {'type': 'auth_ok'})
        subscribe = receive() or {}
        if subscribe.get('type') == 'camera/stream':
            camera = self.cameras.get(subscribe['entity_id'])
            self.send(sock, {'id': subscribe['id'], 'type': 'result', 'success': True, 'result': {'url': camera.open()}} if camera else
                      {'id': subscribe['id'], 'type': 'result', 'success': False, 'error': {'code': 'start_stream_failed', 'message': 'No stream'}})
            return
        self.upgrades.append('subscribed')
        self.send(sock, {'id': subscribe.get('id'), 'type': 'result', 'success': True, 'result': None})
        with self.lock:
            self.send(sock, {'id': subscribe.get('id'), 'type': 'event', 'event': {'a': {
                entity: {'s': found['state'], 'a': found['attributes'], 'c': 'context', 'lc': 0} for entity, found in self.states.items()}}})
            self.sockets.append(sock)
        while receive() is not None:
            pass

    def on_refused(self):
        pass

    def on_press(self, entity):
        pass

    def send(self, sock, value, opcode=0x1):
        payload = value if isinstance(value, bytes) else json.dumps(value).encode()
        size = len(payload)
        head = bytes([0x80 | opcode]) + (bytes([size]) if size < 126 else bytes([126]) + size.to_bytes(2, 'big')
                                         if size < 65536 else bytes([127]) + size.to_bytes(8, 'big'))
        sock.sendall(head + payload)

    def change(self, entity, diff):
        """A state_changed event for those subscribed, as Home Assistant's compressed diff."""
        with self.lock:
            for sock in self.sockets:
                self.send(sock, {'id': 1, 'type': 'event', 'event': {'c': {entity: diff}}})

    def drop(self):
        with self.lock:
            for sock in self.sockets:
                sock.shutdown(2)
            self.sockets = []

    def handle(self, method, path, headers, body):
        if path.startswith('/api/hls/'):  # Its address is all it takes
            return next(iter(self.cameras.values())).answer(path) if self.cameras else (404, {})
        if headers.get('Authorization') != f'Bearer {TOKEN}':
            return 401, {}
        if method == 'GET' and path.split('/')[2:3] in (['camera_proxy'], ['image_proxy']):
            self.asked.append((time.time() * 1000, path))
            still = self.stills.get(path.split('/')[3])
            still = still() if callable(still) else still
            return (200, still, 'image/png') if still else (500, {'message': 'Error getting image'})
        if method == 'GET' and path == '/api/states':
            return 200, [dict(found, entity_id=entity) for entity, found in self.states.items()]
        if method == 'GET' and path.startswith('/api/history/period/'):
            where, _, query = path.partition('?')
            start = datetime.fromisoformat(urllib.parse.unquote(where.rsplit('/', 1)[1]))
            wanted = urllib.parse.parse_qs(query)['filter_entity_id'][0].split(',')
            # minimal_response: only each entity's first state names it
            return 200, [[dict({'entity_id': entity} if index == 0 else {}, state=state,
                               last_changed=(start + timedelta(hours=hours)).isoformat())
                          for index, (hours, state) in enumerate(self.history[entity])]
                         for entity in wanted if entity in self.history]
        if method == 'POST' and path.startswith('/api/services/'):
            service = '.'.join(path.split('/')[3:])
            self.called.append((service, json.loads(body)))
            if service in self.failing:
                return 500, {'message': 'Service call failed'}
        if method == 'POST' and path == '/api/services/climate/set_temperature':
            entity, temperature = json.loads(body)['entity_id'], json.loads(body)['temperature']
            self.states[entity]['attributes']['temperature'] = temperature
            self.change(entity, {'+': {'a': {'temperature': temperature}, 'lu': 1}})
            return 200, []
        if method == 'POST' and path in ('/api/services/light/toggle', '/api/services/switch/toggle'):
            entity = json.loads(body)['entity_id']
            self.states[entity]['state'] = 'on' if self.states[entity]['state'] == 'off' else 'off'
            self.change(entity, {'+': {'s': self.states[entity]['state'], 'lc': 1}})
            return 200, []
        if method == 'POST' and path in ('/api/services/button/press', '/api/services/script/turn_on'):
            self.pressed.append((path, json.loads(body)['entity_id']))
            self.on_press(json.loads(body)['entity_id'])
            return 200, []
        if method == 'POST' and path.startswith('/api/services/'):
            return 200, []
        return 404, {}


class Fixture:
    def make(self, token):
        self.fake = FakeHomeAssistant()
        self.addCleanup(self.fake.close)
        self.temp = Path(tempfile.mkdtemp(prefix='ha-bar-'))
        install_secret_tool(self.temp / 'bin', self.temp / 'secrets')
        if token:
            (self.temp / 'secrets' / 'home-assistant').write_text(token)
        return f'{self.temp / "bin"}:{os.environ["PATH"]}'


# The Home sections the script tests' fork.json lists, which ha-call may act on
CONFIGURED = {'homeAssistant': {
    'sections': [{'title': 'Home', 'entities': ['light.strip', {'entity': 'climate.office', 'primary': True}, 'vacuum.robot',
                                                {'entity': 'input_select.plan_monday', 'plan': True}, 'select.route',
                                                'input_datetime.wake', {'entity': 'camera.hall', 'live': 'camera.hall_clear'}, 'image.listed',
                                                {'entity': 'vacuum.mop', 'map': 'image.robot_map'}]}],
    'card': [{'title': 'Card', 'entities': ['button.feed', 'script.feed', 'switch.radiator', 'input_boolean.guests']}]}}


class HomeAssistantScriptTest(Fixture, unittest.TestCase):
    def setUp(self):
        self.path = self.make(None)

    def run_script(self, token, *args, config=CONFIGURED):
        env = dict(os.environ, PATH=self.path, XDG_CONFIG_HOME=str(self.temp / 'config'))
        secret, fork = self.temp / 'secrets/home-assistant', self.temp / 'config/illogical-impulse/fork.json'
        secret.write_text(token) if token else secret.unlink(missing_ok=True)
        fork.parent.mkdir(parents=True, exist_ok=True)
        fork.write_text(json.dumps(config)) if config is not None else fork.unlink(missing_ok=True)
        found = subprocess.run(['python3', str(SCRIPT), *args[:1], self.fake.url, *args[1:]], capture_output=True,
                               text=True, env=env)
        return json.loads(found.stdout)

    def test_reads_the_entities_asked_for_in_one_request(self):
        answer = self.run_script(TOKEN, 'ha', 'sensor.visits', 'sensor.gone', 'sensor.dispensed', 'light.strip',
                                 'sensor.last_visit')
        # Only those asked for; one Home Assistant doesn't have is left out, without hiding the others.
        self.assertEqual(answer, {'state': 'ok', 'entities': {
            'sensor.visits': {'state': '7', 'unit': '', 'name': ''},
            'sensor.dispensed': {'state': '30', 'unit': 'g', 'name': ''},
            'light.strip': {'state': 'off', 'unit': '', 'name': 'Light strip'},
            'sensor.last_visit': {'state': 'unavailable', 'unit': '', 'name': ''}}})
        self.assertEqual([(method, path) for method, path, *_ in self.fake.requests], [('GET', '/api/states')])

    def test_passes_the_feeders_meals_through(self):
        answer = self.run_script(TOKEN, 'ha', 'sensor.feeder_next_meal')
        self.assertEqual(answer['entities']['sensor.feeder_next_meal'],
                         {'state': '2026-12-01T13:00:00+00:00', 'unit': '', 'name': '', 'meals': MEALS})

    def test_passes_a_climates_and_a_vacuums_figures_through(self):
        entities = self.run_script(TOKEN, 'ha', 'climate.heater', 'vacuum.robot')['entities']
        self.assertEqual(entities['climate.heater'], {'state': 'heat', 'unit': '', 'name': 'Heater', 'current': 20.5, 'target': 22})
        self.assertEqual(entities['vacuum.robot'], {'state': 'docked', 'unit': '', 'name': 'Robot', 'battery': 80})

    def test_passes_how_a_state_reads_and_a_selects_options_through(self):
        entities = self.run_script(TOKEN, 'ha', 'binary_sensor.door', 'climate.office', 'input_select.plan_monday')['entities']
        self.assertEqual(entities['binary_sensor.door']['deviceClass'], 'door')
        self.assertEqual((entities['climate.office']['action'], entities['climate.office']['step']), ('heating', 0.5))
        self.assertEqual(entities['input_select.plan_monday']['options'], ['Off', 'Vacuum', 'Vacuum and mop'])

    def test_history_is_one_read_of_the_last_day_as_48_half_hours(self):
        answer = self.run_script(TOKEN, 'ha-history', 'sensor.air_temperature', 'sensor.air_humidity',
                                 'sensor.air_carbon_dioxide', 'sensor.last_visit', 'sensor.gone')
        self.assertEqual(answer['state'], 'ok', answer)
        history = answer['history']
        # Each half hour holds what was in effect then; unavailable is a gap, not a zero
        self.assertEqual(history['sensor.air_temperature'], [20] * 24 + [22] * 12 + [None] * 6 + [21] * 6)
        # Nothing before its first reading
        self.assertEqual(history['sensor.air_humidity'], [None] * 12 + [46] * 36)
        # A half hour with several readings is their mean by how long each held: 24 min of 600, 6 of 700
        self.assertEqual(history['sensor.air_carbon_dioxide'][:3], [620, 800, 800])
        # Never a reading in the day, or unknown to Home Assistant: left out
        self.assertEqual(set(history), {'sensor.air_temperature', 'sensor.air_humidity', 'sensor.air_carbon_dioxide'})
        [(method, path, *_)] = self.fake.requests
        where, _, query = path.partition('?')
        fields = urllib.parse.parse_qs(query, keep_blank_values=True)
        self.assertEqual(method, 'GET')
        self.assertEqual(fields['filter_entity_id'], ['sensor.air_temperature,sensor.air_humidity,sensor.air_carbon_dioxide,'
                                                      'sensor.last_visit,sensor.gone'])
        self.assertTrue({'minimal_response', 'no_attributes', 'significant_changes_only'} <= fields.keys(), fields)
        start = datetime.fromisoformat(urllib.parse.unquote(where.rsplit('/', 1)[1]))
        self.assertEqual(datetime.fromisoformat(fields['end_time'][0]) - start, timedelta(hours=24))

    def test_history_without_a_token_is_not_configured_and_asks_nothing(self):
        self.assertEqual(self.run_script('', 'ha-history', 'sensor.air_temperature')['state'], 'not_configured')
        self.assertEqual(self.fake.requests, [])

    def test_passes_whether_home_assistant_measures_a_sensor(self):
        entities = self.run_script(TOKEN, 'ha', 'sensor.air_temperature', 'sensor.visits')['entities']
        self.assertEqual(entities['sensor.air_temperature']['stateClass'], 'measurement')
        self.assertNotIn('stateClass', entities['sensor.visits'])

    def test_toggles_the_light_through_its_domains_service(self):
        self.assertEqual(self.run_script(TOKEN, 'ha-call', 'light.toggle', 'light.strip'), {'state': 'ok'})
        self.assertEqual(self.fake.states['light.strip']['state'], 'on')

    def test_feed_now_presses_a_button_or_runs_a_script(self):
        self.assertEqual(self.run_script(TOKEN, 'ha-call', 'button.press', 'button.feed'), {'state': 'ok'})
        self.assertEqual(self.fake.pressed, [('/api/services/button/press', 'button.feed')])
        self.assertEqual(self.run_script(TOKEN, 'ha-call', 'script.turn_on', 'script.feed'), {'state': 'ok'})
        self.assertEqual(self.fake.pressed[1:], [('/api/services/script/turn_on', 'script.feed')])

    def test_each_action_posts_its_service_with_the_entity_and_its_data(self):
        # Home Assistant's REST API: POST /api/services/<domain>/<service>, the entity_id beside the service's own fields
        for action, entity, data in [
                ('climate.set_temperature', 'climate.office', {'temperature': 20.5}),
                ('climate.set_hvac_mode', 'climate.office', {'hvac_mode': 'heat'}),
                ('climate.set_hvac_mode', 'climate.office', {'hvac_mode': 'off'}),
                ('vacuum.start', 'vacuum.robot', {}), ('vacuum.pause', 'vacuum.robot', {}),
                ('vacuum.return_to_base', 'vacuum.robot', {}),
                ('input_select.select_option', 'input_select.plan_monday', {'option': 'Vacuum and mop'}),
                ('select.select_option', 'select.route', {'option': 'Deep'}),
                ('input_datetime.set_datetime', 'input_datetime.wake', {'time': '07:45:00'}),
                ('switch.toggle', 'switch.radiator', {}), ('input_boolean.toggle', 'input_boolean.guests', {})]:
            with self.subTest(action=action, data=data):
                self.fake.called.clear()
                self.fake.requests.clear()
                self.assertEqual(self.run_script(TOKEN, 'ha-call', action, entity, json.dumps(data)), {'state': 'ok'})
                self.assertEqual(self.fake.called, [(action, dict(data, entity_id=entity))])
                self.assertEqual([request[2]['Authorization'] for request in self.fake.requests], [f'Bearer {TOKEN}'])

    def test_refuses_what_the_home_sections_dont_allow_before_asking_anything(self):
        for reason, args in [
                ('an entity no section lists', ('light.toggle', 'light.desk')),
                ("a service of another domain than the entity's", ('climate.set_temperature', 'vacuum.robot', '{"temperature": 20}')),
                ('a service outside the list', ('vacuum.clean_spot', 'vacuum.robot')),
                ('a service of no domain', ('toggle', 'light.strip')),
                ('a mode other than heat or off', ('climate.set_hvac_mode', 'climate.office', '{"hvac_mode": "cool"}')),
                ('a set point that is no number', ('climate.set_temperature', 'climate.office', '{"temperature": "hot"}')),
                ('a field the service takes beside one it does not', ('climate.set_temperature', 'climate.office',
                                                                       '{"temperature": 20, "hvac_mode": "heat"}')),
                ('data a service with none is given', ('vacuum.start', 'vacuum.robot', '{"fan_speed": "max"}')),
                ('a time that is no time', ('input_datetime.set_datetime', 'input_datetime.wake', '{"time": "7 am"}')),
                ('data that is no JSON object', ('select.select_option', 'select.route', '["Deep"]'))]:
            with self.subTest(reason):
                self.fake.requests.clear()
                answer = self.run_script(TOKEN, 'ha-call', *args)
                self.assertEqual(answer['state'], 'refused', answer)
                self.assertEqual(self.fake.requests, [])

    def test_refuses_every_call_without_a_readable_fork_json(self):
        answer = self.run_script(TOKEN, 'ha-call', 'light.toggle', 'light.strip', config=None)
        self.assertEqual(answer, {'state': 'refused', 'error': "fork.json can't be read"})
        self.assertEqual(self.fake.requests, [])

    def test_a_service_home_assistant_fails_and_a_refused_token_say_so(self):
        self.fake.failing.add('vacuum.start')
        self.assertEqual(self.run_script(TOKEN, 'ha-call', 'vacuum.start', 'vacuum.robot'),
                         {'state': 'unreachable', 'error': 'the server answered 500'})
        # A token Home Assistant refuses, such as a user's without the right to the service
        self.assertEqual(self.run_script('another-token', 'ha-call', 'vacuum.pause', 'vacuum.robot'),
                         {'state': 'rejected', 'error': 'the server refused the token (401)'})
        self.assertEqual(self.fake.called, [('vacuum.start', {'entity_id': 'vacuum.robot'})])

    def still(self, *args, **kwargs):
        runtime = self.temp / 'runtime'
        runtime.mkdir(exist_ok=True)
        os.environ['XDG_RUNTIME_DIR'], saved = str(runtime), os.environ.get('XDG_RUNTIME_DIR')
        try:
            return self.run_script(TOKEN, 'ha-still', *args, **kwargs), runtime
        finally:
            os.environ.pop('XDG_RUNTIME_DIR') if saved is None else os.environ.update(XDG_RUNTIME_DIR=saved)

    def test_saves_a_cameras_still_and_a_robots_map_into_the_runtime_folder_alone(self):
        for entity, proxy in (('camera.hall', 'camera_proxy'), ('image.robot_map', 'image_proxy')):
            with self.subTest(entity):
                self.fake.requests.clear()
                answer, runtime = self.still(entity)
                self.assertEqual(answer, {'state': 'ok', 'path': str(runtime / f'ii-home-stills/{entity}.png')})
                self.assertEqual(Path(answer['path']).read_bytes(), self.fake.stills[entity])
                self.assertEqual(Path(answer['path']).stat().st_mode & 0o777, 0o600)
                self.assertEqual((runtime / 'ii-home-stills').stat().st_mode & 0o777, 0o700)
                self.assertEqual([(method, path) for method, path, *_ in self.fake.requests], [('GET', f'/api/{proxy}/{entity}')])
        self.assertEqual(sorted(path.name for path in (self.temp / 'runtime/ii-home-stills').iterdir()),
                         ['camera.hall.png', 'image.robot_map.png'])

    def test_refuses_a_still_the_home_sections_dont_list_before_asking_anything(self):
        for reason, entity in [('a camera no section lists', 'camera.garden'),
                               ('an entity that is no camera or image', 'light.strip'),
                               ('a map named only as an entity of no section', 'image.elsewhere'),
                               ('a path in place of an entity', 'camera.hall/../../api/states')]:
            with self.subTest(reason):
                self.fake.requests.clear()
                answer, runtime = self.still(entity)
                self.assertEqual(answer['state'], 'refused', answer)
                self.assertEqual(self.fake.requests, [])
                self.assertFalse((runtime / 'ii-home-stills').exists())

    def test_a_still_home_assistant_cant_give_says_so_and_writes_nothing(self):
        answer, runtime = self.still('image.listed')
        self.assertEqual(answer, {'state': 'unreachable', 'error': 'the server answered 500'})
        self.assertFalse((runtime / 'ii-home-stills').exists())

    def live(self, entity, width='160', first='0', path='', token=TOKEN, setup='pass'):
        """homeserver.py ha-live, and its lines as they come. SETUP changes its constants first."""
        os.environ['XDG_RUNTIME_DIR'], saved = str(self.temp / 'runtime'), os.environ.get('XDG_RUNTIME_DIR')
        (self.temp / 'runtime').mkdir(exist_ok=True)
        (self.temp / 'secrets/home-assistant').write_text(token)
        config = self.temp / 'config/illogical-impulse'
        config.mkdir(parents=True, exist_ok=True)
        (config / 'fork.json').write_text(json.dumps(CONFIGURED))
        env = dict(os.environ, PATH=path + self.path, XDG_CONFIG_HOME=str(self.temp / 'config'))
        os.environ.pop('XDG_RUNTIME_DIR') if saved is None else os.environ.update(XDG_RUNTIME_DIR=saved)
        code = f'import sys; sys.path.insert(0, {str(SCRIPT.parent)!r}); import homeserver; {setup}; homeserver.main(sys.argv[1:])'
        process = subprocess.Popen(['python3', '-c', code, 'ha-live', self.fake.url, entity, width, first], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        lines = queue.Queue()
        threading.Thread(target=lambda: [lines.put(line) for line in process.stdout], daemon=True).start()
        return process, lambda: json.loads(lines.get(timeout=20))

    @staticmethod
    def children(pid):
        return [int(child) for child in Path(f'/proc/{pid}/task/{pid}/children').read_text().split()]

    def test_live_gives_the_cameras_pictures_through_a_pipe_with_no_sound(self):
        self.fake.cameras['camera.hall_clear'] = camera = FakeCamera()
        process, line = self.live('camera.hall_clear', '160')
        answer = line()
        self.assertEqual(answer['state'], 'ok', answer)
        self.assertIn(answer['decoder'], ('vaapi', 'cuda', 'software'))
        shown = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-read_intervals', '%+2', '-show_entries',
                                'stream=codec_name,width,height,nb_read_frames', '-of', 'json', f'file:{answer["path"]}'],
                               capture_output=True, text=True, timeout=30)
        self.assertEqual(shown.stderr, '')
        (stream,) = json.loads(shown.stdout)['streams']
        self.assertEqual((stream['codec_name'], stream['width'], stream['height']), ('rawvideo', 160, 90))
        self.assertGreaterEqual(int(stream['nb_read_frames']), 30)  # Two seconds of 20 a second, the last on its way

        # The tokens and the address stay in the process: not in what it says, nor in a command line, which anyone can read
        ffmpeg, = self.children(process.pid)
        for text in (json.dumps(answer), *(Path(f'/proc/{pid}/{file}').read_text() for pid in (process.pid, ffmpeg) for file in ('cmdline', 'environ'))):
            self.assertNotIn(TOKEN, text)
            self.assertNotIn(camera.TOKEN, text)
        for pid in (process.pid, ffmpeg):  # Nor in a core dump
            self.assertRegex(Path(f'/proc/{pid}/limits').read_text(), r'Max core file size +0 +0 ')
        self.assertEqual(list((self.temp / 'runtime').iterdir()), [])

        process.stdin.close()  # As the shell goes
        process.wait(timeout=10)
        self.assertGone(ffmpeg)

    @staticmethod
    def gone(pid):
        try:
            return ') Z ' in Path(f'/proc/{pid}/stat').read_text()
        except OSError:
            return True

    def assertGone(self, pid):
        until = time.monotonic() + 5
        while time.monotonic() < until and not self.gone(pid):
            time.sleep(0.05)
        self.assertTrue(self.gone(pid), 'the decoder is still running')

    def test_live_starts_at_the_newest_part_though_a_decoder_starts_at_the_one_before(self):
        self.fake.cameras['camera.hall_clear'] = FakeCamera(delay=-1.2)
        process, line = self.live('camera.hall_clear', '160')
        answer = line()
        self.assertEqual(answer['state'], 'ok', answer)

        def pictures(source, count, **video):
            raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', source, '-frames:v', str(count), '-vf', 'scale=160:90,format=gray',
                                  '-f', 'rawvideo', 'pipe:1'], stdout=subprocess.PIPE, timeout=30, check=True, **video).stdout
            return [raw[at:at + 160 * 90] for at in range(0, len(raw), 160 * 90)]
        first, = pictures(f'file:{answer["path"]}', 1)
        header, parts = generated()
        sent = pictures('pipe:0', 3 * FPS, input=header + b''.join(parts[:3]))
        nearest = min(range(len(sent)), key=lambda index: sum(abs(a - b) for a, b in zip(first, sent[index])))
        self.assertAlmostEqual(nearest, FPS, delta=1)  # The second part's first picture

    def stubborn(self, gives):
        """A decoder that goes on whatever is closed or asked of it, once it has GIVEN a picture or not."""
        folder = self.temp / 'stubborn'
        folder.mkdir(exist_ok=True)
        (folder / 'ffmpeg').write_text(f"#!/bin/sh\ntrap '' TERM HUP PIPE\necho $$ > {folder}/pid.part\nmv {folder}/pid.part {folder}/pid\necho $$ >> {folder}/started\n"
                                       f"{'printf picture' if gives else ':'}\ncat > /dev/null\nexec sleep 60\n")
        (folder / 'ffmpeg').chmod(0o755)
        for name in ('pid', 'started'):
            (folder / name).unlink(missing_ok=True)
        return folder

    def stubborn_pid(self, folder):
        until = time.monotonic() + 10
        while not (folder / 'pid').exists() and time.monotonic() < until:
            time.sleep(0.02)
        pid = int((folder / 'pid').read_text())
        self.addCleanup(lambda: self.gone(pid) or os.kill(pid, 9))
        return pid

    def test_live_ends_its_decoder_with_it_however_it_ends(self):
        for gives in (True, False):  # One that's still being tried too
            for reason, end in [('its stdin closes', lambda process: process.stdin.close()), ('told to end', lambda process: process.terminate()),
                                ('killed outright', lambda process: process.kill())]:
                with self.subTest(reason, gives=gives):
                    self.fake.cameras['camera.hall_clear'] = FakeCamera()
                    folder = self.stubborn(gives)
                    process, line = self.live('camera.hall_clear', path=f'{folder}:')
                    decoder = self.stubborn_pid(folder)
                    if gives:
                        self.assertEqual(line()['state'], 'ok')
                    end(process)
                    process.wait(timeout=2)
                    self.assertGone(decoder)

    def test_live_tries_no_other_decoder_once_it_ends(self):
        self.fake.cameras['camera.hall_clear'] = FakeCamera()
        folder = self.stubborn(False)
        process, line = self.live('camera.hall_clear', path=f'{folder}:', setup='homeserver.video_decoders = lambda width: 2 * [("software", [], "null")]; '
                                  'stop = homeserver.stop_decoding; homeserver.stop_decoding = lambda: (stop(), homeserver.time.sleep(0.5))')
        self.stubborn_pid(folder)
        process.stdin.close()
        process.wait(timeout=5)
        self.assertEqual(len((folder / 'started').read_text().split()), 1)

    def test_live_ends_its_decoder_as_the_network_goes(self):
        self.fake.cameras['camera.hall_clear'] = FakeCamera(plan=(1,))
        folder = self.stubborn(True)
        process, line = self.live('camera.hall_clear', path=f'{folder}:', setup='homeserver.LIVE_TIMEOUT = 1')
        decoder = self.stubborn_pid(folder)
        self.assertEqual([line()['state'], line()['state']], ['ok', 'unreachable'])
        process.wait(timeout=5)
        self.assertGone(decoder)

    def test_live_gives_up_on_a_start_too_long_or_too_large(self):
        silent = self.stubborn(False)
        for reason, camera, setup in [('a decoder that says nothing', FakeCamera(), 'homeserver.LIVE_START_TIMEOUT, homeserver.LIVE_TIMEOUT = 2, 15'),
                                      ('a playlist that grows as it opens', FakeCamera(padding=8 * 1024 * 1024), 'pass'),
                                      ('parts too large together', FakeCamera(delay=-1.2), f'homeserver.LIVE_BYTES = {len(generated()[1][0]) * 3 // 2}')]:
            with self.subTest(reason):
                self.fake.cameras['camera.hall_clear'] = camera
                started = time.monotonic()
                process, line = self.live('camera.hall_clear', path=f'{silent}:' if 'decoder' in reason else '', setup=setup)
                self.assertEqual(line()['state'], 'unreachable')
                self.assertLess(time.monotonic() - started, 10)
                self.assertEqual(process.wait(timeout=5), 0)

    def test_live_says_one_thing_when_its_deadline_comes_as_it_answers(self):
        self.fake.cameras['camera.hall_clear'] = FakeCamera()
        process, line = self.live('camera.hall_clear', setup='homeserver.LIVE_START_TIMEOUT = 3; homeserver.threading.Timer.cancel = lambda self: None')
        answer = line()
        player = subprocess.Popen(['cat', answer['path']], stdout=subprocess.DEVNULL)  # Its pictures are read, or it waits
        self.addCleanup(player.wait)
        self.addCleanup(process.kill)
        said = [answer['state'], *(line()['state'] for _ in range(4))]  # Past the deadline, which nothing calls off
        self.assertEqual(said, ['ok'] + 4 * ['part'])

    def test_live_asks_nothing_of_an_address_that_names_another_server(self):
        for elsewhere in ('http://elsewhere.invalid/', '//elsewhere.invalid/'):
            with self.subTest(elsewhere):
                self.fake.cameras['camera.hall_clear'] = camera = FakeCamera(at=elsewhere)
                process, line = self.live('camera.hall_clear')
                self.assertEqual(line()['state'], 'refused')
                self.assertEqual([path.rsplit('/', 1)[1].partition('?')[0] for _, path in camera.asked], ['playlist.m3u8'])

    def test_live_starts_from_the_decoder_asked_for_or_the_last(self):
        for first, decoder, place in (('0', 'vaapi', 0), ('1', 'software', 1), ('9', 'software', 1)):
            with self.subTest(first):
                self.fake.cameras['camera.hall_clear'] = FakeCamera()
                process, line = self.live('camera.hall_clear', first=first, setup='homeserver.video_decoders = lambda width: '
                                          '[("vaapi", [], "scale=160:-2"), ("software", [], "scale=160:-2")]')
                answer = line()
                self.assertEqual((answer['state'], answer.get('decoder'), answer.get('place')), ('ok', decoder, place))

    def test_live_goes_on_to_the_next_decoder_when_one_gives_no_picture(self):
        self.fake.cameras['camera.hall_clear'] = FakeCamera()
        (self.temp / 'broken').mkdir()
        (self.temp / 'broken/ffmpeg').write_text(f'#!/bin/sh\ncase "$*" in *hwaccel*) exit 1;; esac\nexec {shutil.which("ffmpeg")} "$@"\n')
        (self.temp / 'broken/ffmpeg').chmod(0o755)
        process, line = self.live('camera.hall_clear', '160', path=f'{self.temp / "broken"}:')
        answer = line()
        self.assertEqual((answer['state'], answer['decoder']), ('ok', 'software'))

    def test_refuses_a_live_video_no_section_names_before_asking_anything(self):
        for reason, *args in [('a camera no section lists', 'camera.garden', '160'), ('a camera listed for its still alone', 'camera.hall', '160'),
                              ('an entity that is no camera', 'light.strip', '160'), ('a path in place of an entity', 'camera.hall_clear/../x', '160'),
                              ('a width that is no number', 'camera.hall_clear', '160,crop=1')]:
            with self.subTest(reason):
                process, line = self.live(*args)
                self.assertEqual(line()['state'], 'refused')
                self.assertEqual(self.fake.requests, [])

    def test_a_live_video_home_assistant_cant_give_says_so(self):
        for reason, camera, token, state in [('no video', None, TOKEN, 'unreachable'), ('low latency off', FakeCamera(low_latency=False), TOKEN, 'unreachable'),
                                             ('a refused token', FakeCamera(), 'another-token', 'rejected')]:
            with self.subTest(reason):
                self.fake.cameras = {'camera.hall_clear': camera} if camera else {}
                process, line = self.live('camera.hall_clear', '160', token=token)
                answer = line()
                self.assertEqual(answer['state'], state, answer)
                self.assertNotIn(FakeCamera.TOKEN, json.dumps(answer))
                self.assertEqual(process.wait(timeout=10), 0)

    def stream(self, token, *entities):
        env = dict(os.environ, PATH=self.make(token))
        process = subprocess.Popen(['python3', str(SCRIPT), 'ha-stream', self.fake.url, *entities], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, text=True, env=env)
        self.addCleanup(process.kill)
        lines = queue.Queue()
        threading.Thread(target=lambda: [lines.put(json.loads(line)) for line in process.stdout], daemon=True).start()
        return process, lambda: lines.get(timeout=10)

    def test_stream_sends_a_snapshot_then_each_change_and_exits_when_it_drops(self):
        process, line = self.stream(TOKEN, 'light.strip', 'climate.heater', 'sensor.gone')
        # Only the entities asked for, as the ha read gives them; Home Assistant sending more keeps none of the rest.
        self.assertEqual(line(), {'state': 'ok', 'entities': {
            'light.strip': {'state': 'off', 'unit': '', 'name': 'Light strip'},
            'climate.heater': {'state': 'heat', 'unit': '', 'name': 'Heater', 'current': 20.5, 'target': 22}}})
        self.fake.change('climate.heater', {'+': {'s': 'off', 'a': {'current_temperature': 19}}, '-': {'a': ['temperature']}})
        self.assertEqual(line()['entities']['climate.heater'], {'state': 'off', 'unit': '', 'name': 'Heater', 'current': 19})
        self.fake.change('sensor.visits', {'+': {'s': '8'}})  # One it didn't ask for changes nothing it shows
        self.fake.change('light.strip', {'+': {'s': 'on'}})
        self.assertEqual(line()['entities']['light.strip']['state'], 'on')
        self.fake.drop()
        self.assertEqual(line(), {'state': 'unreachable', 'error': 'no answer from ' + self.fake.url.split('//')[1]})
        self.assertEqual(process.wait(timeout=10), 0)
        # It subscribed to its entities alone, and only ever read.
        self.assertEqual(self.fake.received[1], {'id': 1, 'type': 'subscribe_entities',
                                                 'entity_ids': ['climate.heater', 'light.strip', 'sensor.gone']})
        self.assertEqual([message['type'] for message in self.fake.received], ['auth', 'subscribe_entities'])

    def test_stream_exits_when_the_shell_closes_its_stdin(self):
        process, line = self.stream(TOKEN, 'light.strip')
        self.assertEqual(line()['state'], 'ok')
        process.stdin.close()
        self.assertIsNotNone(process.wait(timeout=10))

    def test_stream_says_a_refused_token_is_rejected(self):
        process, line = self.stream('wrong-token', 'light.strip')
        answer = line()
        self.assertEqual(answer['state'], 'rejected')
        self.assertNotIn('wrong-token', json.dumps(answer))
        self.assertEqual(process.wait(timeout=10), 0)
        self.assertEqual(self.fake.upgrades, ['rejected'])

    def test_stream_without_a_token_is_not_configured_and_connects_to_nothing(self):
        process, line = self.stream('', 'light.strip')
        self.assertEqual(line()['state'], 'not_configured')
        self.assertEqual(self.fake.requests, [])

    def test_no_token_is_not_configured_and_asks_nothing(self):
        self.assertEqual(self.run_script('', 'ha', 'sensor.visits')['state'], 'not_configured')
        self.assertEqual(self.fake.requests, [])


HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    HomePopup { id: card; hoverTarget: Item {} }
    function find(item, name) {
        for (const child of item.children) {
            if (child.objectName === name)
                return child;
            const found = harnessRoot.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function shown(names) {
        return names.filter(name => harnessRoot.find(card.contentItem, name)?.visible);
    }
    // Every section shown, as its title and its rows shown: [title, [name, icon, label, value, tag]...]
    function rows(item) {
        let found = [];
        for (const child of item.children) {
            if (!child.visible)
                continue;
            if (child.section !== undefined)
                found.push([child.label, ...harnessRoot.rows(child).map(row => row.slice(1))]);
            else if (child.popupSegment === true && child.objectName.startsWith("home:"))
                found.push([null, child.objectName, child.icon, child.label, child.value, child.tag]);
            else if (child.toggleModel !== undefined && child.objectName.startsWith("home:")) // A tile: its icon over its name and state
                found.push([null, child.objectName, child.buttonIcon, child.name, child.statusText, ""]);
            else
                found = found.concat(harnessRoot.rows(child));
        }
        return found;
    }
    readonly property bool started: HomeAssistant.enabled || true
    property int step: 0
    property int waited: 0

    StepTimer {
        interval: 100
        running: true
        onFired: {
            harnessRoot.waited += interval;
            if (harnessRoot.step === 0 && (["ready", "error"].includes(HomeAssistant.load.status) || harnessRoot.waited > 10000)) {
                console.log("TEST state: " + HomeAssistant.load.status);
                console.log("TEST visits: " + HomeAssistant.value("sensor.visits") + " light " + HomeAssistant.isOn("light.strip"));
                console.log("TEST lights: " + JSON.stringify(HomeAssistant.lights));
                console.log("TEST rows: " + JSON.stringify(harnessRoot.rows(card.contentItem)));
                if (!HomeAssistant.load.has) {
                    console.log("TEST load ok: true");
                    Qt.quit();
                }
                // Feed now asks once more in place, and Cancel puts the button back without feeding.
                const feed = harnessRoot.find(card.contentItem, "home:button.feed");
                const buttons = () => [feed.label, ...harnessRoot.shown(["home:button.feed:yes", "home:button.feed:cancel"])];
                const asked = [buttons()];
                feed.tapped();
                asked.push(buttons());
                harnessRoot.find(card.contentItem, "home:button.feed:cancel").clicked();
                asked.push(buttons());
                console.log("TEST asked: " + JSON.stringify(asked));
                // A plan day's menu opens in the card, beside its cell, the card held while it's open
                const cell = harnessRoot.find(card.contentItem, "homeCell:input_select.plan_monday");
                cell.children.find(child => child.cursorShape !== undefined).clicked(null); // Its own click, as the pointer's
                const menu = harnessRoot.find(card.contentItem, "homeMenu");
                console.log("TEST plan menu: " + JSON.stringify([menu.shown, menu.anchorItem === cell, menu.title,
                    menu.entries.map(entry => entry.text), card.pinned]));
                menu.choose(menu.entries[2]); // Vacuum and mop, as a click on it does
                console.log("TEST plan menu closed: " + JSON.stringify([menu.shown, card.pinned]));
                HomeAssistant.toggle("light.strip");
                HomeAssistant.toggle("light.strip"); // A double tap
                harnessRoot.step = 1;
            } else if (harnessRoot.step === 1 && (HomeAssistant.isOn("light.strip") || harnessRoot.waited > 10000)) {
                console.log("TEST toggled: " + HomeAssistant.isOn("light.strip"));
                const feed = harnessRoot.find(card.contentItem, "home:button.feed");
                feed.tapped();
                harnessRoot.find(card.contentItem, "home:button.feed:yes").clicked();
                console.log("TEST pressing: " + JSON.stringify([HomeAssistant.pressing, feed.label]));
                harnessRoot.step = 2;
            } else if (harnessRoot.step === 2 && HomeAssistant.pressing === "") {
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class HomeAssistantServiceTest(Fixture, ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('HomeAssistant.qml',)
    TOKEN = TOKEN

    def run_once(self):
        path = os.environ['PATH']
        os.environ['PATH'] = self.make(self.TOKEN)
        # The keys the card was built from before sections, which no longer give it a row
        config = {'bar': {'homeAssistant': {'enable': True, 'url': self.fake.url, 'catVisits': 'sensor.visits',
                                            'light': 'light.strip', 'switches': ['switch.radiator'], 'feedNow': 'button.feed'}},
                  # The card's own list, which it shows in place of the sections (the tab's)
                  'homeAssistant': {'sections': [{'title': 'Everything', 'entities': ['sensor.air_temperature', 'light.strip']}],
                                    'card': [{'title': 'Things', 'entities': [
                                        'light.strip', 'light.desk', {'entity': 'button.feed', 'label': 'Feed now', 'busy': 'Feeding…'}]},
                                        {'title': 'Cleaning', 'entities': [
                                            {'entity': 'input_select.plan_monday', 'plan': True, 'label': 'Mon', 'day': 1}]}]}}
        try:
            for name in ('config.json', 'fork.json'):  # The fake's address is known only now, past make_home
                (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(merged(OFFLINE_CONFIG, config)))
            self.stub_bar_popups()
            self.values = self.run_harness()
        finally:
            os.environ['PATH'] = path

    def test_the_card_is_its_sections_alone(self):
        values = self.values
        self.assertEqual(values['state'], 'ready')
        self.assertEqual(values['visits'], 'light false')  # The old keys' sensor isn't even asked for
        self.assertEqual(json.loads(values['lights']), ['light.strip', 'light.desk'])  # The sections' lights, for the pill's bulb
        # Only the card list's rows: none from the sections, none from the old keys (the plug, the visits). light.desk is missing from Home
        # Assistant, so its row hides; the button, which it doesn't list either, stays.
        self.assertEqual(json.loads(values['rows']), [
            ['Things', ['home:light.strip', 'lightbulb', 'Light strip', 'Off', ''],
             ['home:button.feed', 'touch_app', 'Feed now', '', '']],
            ['Cleaning', ['home:input_select.plan_monday', None, None, None, None]]])

    def test_feed_now_asks_once_more_then_presses(self):
        values = self.values
        # Cancel puts the row back without pressing; Yes presses it, the row saying so until Home Assistant answers.
        self.assertEqual(json.loads(values['asked']), [['Feed now'], ['Feed now?', 'home:button.feed:yes',
                                                                      'home:button.feed:cancel'], ['Feed now']])
        self.assertEqual(json.loads(values['pressing']), ['button.feed', 'Feeding…'])
        self.assertEqual(values['toggled'], 'true')
        self.assertEqual(self.fake.pressed, [('/api/services/button/press', 'button.feed')])

    def test_a_double_tap_on_a_toggle_switches_it_once(self):
        self.assertEqual([service for service, _ in self.fake.called if service != 'input_select.select_option'],
                         ['light.toggle', 'button.press'])

    def test_a_plan_days_menu_opens_in_the_card_and_sets_the_option(self):
        self.assertEqual(json.loads(self.values['plan menu']), [True, True, 'Mon', ['Off', 'Vacuum', 'Vacuum and mop'], True])
        self.assertEqual(json.loads(self.values['plan menu closed']), [False, False])
        self.assertIn(('input_select.select_option', {'option': 'Vacuum and mop', 'entity_id': 'input_select.plan_monday'}),
                      self.fake.called)


STREAM_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property int step: 0
    property int waited: 0

    StepTimer {
        interval: 100
        running: true
        onFired: {
            harnessRoot.waited += interval;
            const seen = () => JSON.stringify([HomeAssistant.live, HomeAssistant.value("light.strip"), HomeAssistant.value("sensor.visits")]);
            if (harnessRoot.waited > 20000) {
                console.log("TEST stuck: " + harnessRoot.step + " " + seen());
                console.log("TEST load ok: true");
                Qt.quit();
            } else if (harnessRoot.step === 0 && HomeAssistant.live) {
                console.log("TEST snapshot: " + seen());
                HomeAssistant.toggle("light.strip");
                harnessRoot.step = 1;
            } else if (harnessRoot.step === 1 && HomeAssistant.isOn("light.strip")) {
                console.log("TEST changed: " + seen());
                HomeAssistant.press("script.drop");
                harnessRoot.step = 2;
            } else if (harnessRoot.step === 2 && !HomeAssistant.live && HomeAssistant.value("sensor.visits") === "8") {
                console.log("TEST polled: " + seen());
                harnessRoot.step = 3;
            } else if (harnessRoot.step === 3 && HomeAssistant.live) {
                console.log("TEST resumed: " + seen());
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class HomeStreamTest(Fixture, ShellHarnessTest):
    """The service live over the stream: its snapshot, a change applied with no poll, the poll taking over when the
    stream drops, and the stream back after Home Assistant refuses it once."""
    SHELL = STREAM_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('HomeAssistant.qml',)

    def run_once(self):
        path = os.environ['PATH']
        os.environ['PATH'] = self.make(TOKEN)
        reads = lambda: sum(1 for method, request, *_ in self.fake.requests if (method, request) == ('GET', '/api/states'))

        def drop(entity):
            # Home Assistant restarting: the stream drops, the next WebSocket is refused, and the states move on meanwhile.
            self.reads_while_live = reads()
            self.fake.states['sensor.visits']['state'] = '8'
            self.fake.refuse = 1
            self.fake.drop()

        def refused():
            # Refused until the poll has read once since the drop, however long the poll takes to start
            if reads() == self.reads_while_live:
                self.fake.refuse += 1
            else:
                self.fake.states['sensor.visits']['state'] = '9'

        self.fake.on_press = drop
        self.fake.on_refused = refused
        try:
            config = {'bar': {'homeAssistant': {'enable': True, 'url': self.fake.url}},
                      'homeAssistant': {'sections': [{'title': 'Home', 'entities': ['light.strip', 'sensor.visits', 'script.drop']}]}}
            for name in ('config.json', 'fork.json'):
                (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(merged(OFFLINE_CONFIG, config)))
            self.values = self.run_harness()
            self.reads = reads()
        finally:
            os.environ['PATH'] = path

    def test_the_stream_keeps_the_entities_live(self):
        self.assertNotIn('stuck', self.values)
        self.assertEqual(json.loads(self.values['snapshot']), [True, 'off', '7'])
        # The toggle's answer asks for no read while the stream is up: the light's change came over the stream.
        self.assertEqual(json.loads(self.values['changed']), [True, 'on', '7'])
        self.assertLessEqual(self.reads_while_live, 1)

    def test_the_poll_reads_while_the_stream_is_down_and_it_comes_back(self):
        self.assertEqual(json.loads(self.values['polled']), [False, 'on', '8'])
        self.assertEqual(json.loads(self.values['resumed']), [True, 'on', '9'])
        self.assertEqual(self.fake.upgrades[0], 'subscribed')
        self.assertEqual(set(self.fake.upgrades[1:-1]), {'refused'})
        self.assertEqual(self.fake.upgrades[-1], 'subscribed')
        self.assertEqual({message['type'] for message in self.fake.received}, {'auth', 'subscribe_entities'})


AIR_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 40
        HomeBar { id: pill }
    }
    HomePopup { id: card; hoverTarget: Item {} }
    function find(item, name) {
        for (const child of item.children) {
            if (child.objectName === name)
                return child;
            const found = harnessRoot.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function glance() {
        const dot = harnessRoot.find(pill, "home:dot");
        const rows = ["temperature", "humidity", "carbon_dioxide"].map(name => harnessRoot.find(card.contentItem, "home:sensor.air_" + name));
        return { dot: dot.visible, amber: Qt.colorEqual(dot.color, Tokens.color.warning),
            rows: rows.map(row => row.visible ? row.value : null), tag: rows[2].tag };
    }
    property int step: 0
    property int waited: 0

    StepTimer {
        interval: 100
        running: true
        onFired: {
            harnessRoot.waited += interval;
            // Live, so the stream's snapshot can't land later and undo the reading set below
            if (harnessRoot.step === 0 && ((["ready", "error"].includes(HomeAssistant.load.status) && HomeAssistant.live) || harnessRoot.waited > 10000)) {
                console.log("TEST state: " + HomeAssistant.load.status);
                console.log("TEST fine: " + JSON.stringify(harnessRoot.glance()));
                const plug = harnessRoot.find(card.contentItem, "home:switch.radiator");
                console.log("TEST plug: " + JSON.stringify([plug?.visible, plug?.name, plug?.toggled]));
                HomeAssistant.load.succeed(Object.assign({}, HomeAssistant.entities,
                    { "sensor.air_carbon_dioxide": { state: "1250", unit: "ppm", name: "" } }));
                harnessRoot.step = 1;
            } else if (harnessRoot.step === 1) {
                console.log("TEST high: " + JSON.stringify(harnessRoot.glance()));
                harnessRoot.find(card.contentItem, "home:switch.radiator").clicked();
                harnessRoot.step = 2;
            } else if (harnessRoot.step === 2 && (HomeAssistant.isOn("switch.radiator") || harnessRoot.waited > 10000)) {
                const plug = harnessRoot.find(card.contentItem, "home:switch.radiator");
                console.log("TEST switched: " + JSON.stringify([HomeAssistant.isOn("switch.radiator"), plug.toggled, plug.statusText]));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class HomeAirTest(Fixture, ShellHarnessTest):
    """The room's air (a SwitchBot meter's sensors) on the card, a dot on the pill only while its CO₂ is high, and a plug's
    switch, read through the script from the fake Home Assistant, in mixed formats (English, Spanish numbers)."""
    SHELL = AIR_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('HomeAssistant.qml',)

    def run_once(self):
        path = os.environ['PATH']
        locale = {key: os.environ.pop(key) for key in ('LC_ALL', 'LC_NUMERIC', 'LANG') if key in os.environ}
        os.environ.update(PATH=self.make(TOKEN), LANG='en_US.UTF-8', LC_NUMERIC='es_ES.UTF-8')
        try:
            config = {'bar': {'homeAssistant': {'enable': True, 'url': self.fake.url, 'co2': 'sensor.air_carbon_dioxide'}},
                      'homeAssistant': {'sections': [{'title': 'Air', 'entities': [
                          {'entity': 'sensor.air_temperature', 'decimals': 1}, 'sensor.air_humidity',
                          {'entity': 'sensor.air_carbon_dioxide', 'high': 1200}, 'switch.radiator']}]}}
            for name in ('config.json', 'fork.json'):  # The fake's address is known only now, past make_home
                (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(merged(OFFLINE_CONFIG, config)))
            self.stub_bar_popups()
            self.values = self.run_harness()
        finally:
            for key in ('LANG', 'LC_NUMERIC'):
                os.environ.pop(key, None)
            os.environ.update(locale, PATH=path)

    def test_card_shows_the_air_in_spanish_formats(self):
        self.assertEqual(self.values['state'], 'ready')
        fine = json.loads(self.values['fine'])
        self.assertEqual(fine['rows'], ['22,5 °C', '46 %', '978 ppm'])  # A decimal comma, Home Assistant's units
        self.assertEqual(fine['tag'], '')

    def test_the_pill_shows_an_amber_dot_only_past_the_co2_warning(self):
        self.assertFalse(json.loads(self.values['fine'])['dot'])
        high = json.loads(self.values['high'])
        self.assertTrue(high['dot'])
        self.assertTrue(high['amber'])
        self.assertEqual(high['tag'], 'High')
        self.assertEqual(high['rows'][2], '1250 ppm')  # No thousands mark

    def test_a_plug_switches_from_its_tile(self):
        # A tile, off; a click flips it through Home Assistant, and it shows on once Home Assistant says so
        self.assertEqual(json.loads(self.values['plug']), [True, 'Heater plug', False])
        self.assertEqual(json.loads(self.values['switched']), [True, True, 'On'])


SECTIONS_HARNESS = HARNESS.split('    readonly property bool started')[0] + '''    property int waited: 0
    StepTimer {
        interval: 100
        running: true
        onFired: {
            harnessRoot.waited += interval;
            if (["ready", "error"].includes(HomeAssistant.load.status) || harnessRoot.waited > 10000) {
                console.log("TEST state: " + HomeAssistant.load.status);
                console.log("TEST rows: " + JSON.stringify(harnessRoot.rows(card.contentItem)));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

# What a view of the Home readings says while Home Assistant can't be reached: with nothing read yet, over an answer from
# an hour before, and through the next try. The service's own script asks an address nobody answers at.
UNREACHABLE = """    function texts(item, found) {
        if (!item.visible)
            return found;
        if (typeof item.text === "string" && item.text.length > 0)
            found.push(item.text);
        for (const child of item.children)
            harnessRoot.texts(child, found);
        return found;
    }
    function say(key) {
        console.log("TEST " + key + ": " + JSON.stringify({ texts: harnessRoot.texts(harnessRoot.view(), []), rows: harnessRoot.rows(harnessRoot.view()),
            attention: HomeAssistant.attention.length }));
    }
    property int step: 0
    readonly property var steps: [
        [() => HomeAssistant.load.error.length > 0 && harnessRoot.view() !== null, () => { // As at the start, its views made
            HomeAssistant.load.clear();
            HomeAssistant.refresh();
        }],
        [() => true, () => harnessRoot.say("loading")],
        [() => HomeAssistant.load.error.length > 0, () => {}],
        [() => true, () => {
            harnessRoot.say("nothing read");
            HomeAssistant.load.succeed({ "sensor.visits": { state: "7", unit: "", name: "Visits" },
                "binary_sensor.leak": { state: "on", unit: "", name: "Water leak" } }, Date.now() - 3600000);
        }],
        [() => true, () => { harnessRoot.say("read"); HomeAssistant.refresh(); }],
        [() => HomeAssistant.load.error.length > 0, () => {}],
        [() => true, () => { harnessRoot.say("lost"); HomeAssistant.refresh(); harnessRoot.say("trying again"); }],
        [() => !HomeAssistant.load.refreshing, () => HomeAssistant.load.fail("not_configured", "no token in the keyring")],
        [() => true, () => { harnessRoot.say("token gone"); console.log("TEST load ok: true"); Qt.quit(); }],
    ]
    StepTimer {
        interval: 20 // The first try lasts a tenth of a second or so
        running: harnessRoot.step < harnessRoot.steps.length
        onFired: {
            const [until, then] = harnessRoot.steps[harnessRoot.step];
            if (until()) {
                harnessRoot.step++;
                then();
            }
        }
    }
}
"""


class Unreachable(Fixture):
    """The checks for a view of the Home readings (UNREACHABLE)."""
    TIMEOUT = 30
    LOST_CONFIG = {'bar': {'homeAssistant': {'enable': True}}, 'homeAssistant': {'sections': [
        {'title': 'Alerts', 'kind': 'attention', 'entities': ['binary_sensor.leak']}, {'title': 'Readings', 'entities': ['sensor.visits']}]}}

    def says_why(self, key):
        return any(text.startswith('no answer from ') for text in self.said[key]['texts'])

    def run_lost(self, config=None):
        path = os.environ['PATH']
        os.environ['PATH'] = self.make(TOKEN)
        config = merged(config or {}, merged(self.LOST_CONFIG, {'bar': {'homeAssistant': {'url': self.fake.url}}}))
        self.fake.close()
        try:
            for name in ('config.json', 'fork.json'):
                (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(merged(OFFLINE_CONFIG, config)))
            self.said = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        finally:
            os.environ['PATH'] = path

    def test_the_first_load_says_so(self):
        self.assertIn('Loading…', self.said['loading']['texts'])

    def test_with_nothing_read_it_says_why(self):
        self.assertEqual(self.said['nothing read']['rows'], [])
        self.assertTrue(self.says_why('nothing read'), self.said)

    def test_a_failed_read_keeps_the_last_readings_and_says_they_are_old(self):
        for row in ('home:binary_sensor.leak', 'home:sensor.visits'):
            self.assertIn(row, str(self.said['read']['rows']))
        self.assertFalse(self.says_why('read'))
        for key in ('lost', 'trying again'):
            self.assertEqual(self.said[key]['rows'], self.said['read']['rows'], key)
            self.assertTrue(self.says_why(key), self.said[key])
            self.assertTrue(any(self.is_old(text) for text in self.said[key]['texts']), self.said[key])

    def test_a_token_gone_missing_says_how_to_store_it_over_the_last_readings(self):
        self.assertEqual(self.said['token gone']['rows'], self.said['read']['rows'])
        self.assertTrue(any('secret-tool store' in text for text in self.said['token gone']['texts']), self.said['token gone'])

    def test_old_readings_ask_for_no_attention(self):
        self.assertEqual([self.said['read']['attention'], self.said['lost']['attention']], [1, 0])


class HomeCardUnreachableTest(Unreachable, ShellHarnessTest):
    """The Home card while Home Assistant can't be reached; its header says how old what it shows is."""
    SHELL = SECTIONS_HARNESS[:SECTIONS_HARNESS.index('    property int waited')] + '    function view() { return card.contentItem; }\n' + UNREACHABLE
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('HomeAssistant.qml',)

    def is_old(self, text):
        return text == 'Home Assistant · 60 min ago'

    def run_once(self):
        self.stub_bar_popups()
        self.run_lost()


class HomeSectionsTest(Fixture, ShellHarnessTest):
    """homeAssistant.sections: each section's rows by domain, in mixed formats (English, Spanish numbers and
    24-hour times)."""
    SHELL = SECTIONS_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('HomeAssistant.qml',)
    SECTIONS = [
        None, {'title': 'Not a list', 'entities': 'sensor.visits'},  # fork.json is hand-written
        {'title': 'Alerts', 'kind': 'attention', 'entities': ['binary_sensor.leak', 'binary_sensor.window']},
        {'title': 'Readings', 'entities': [
            'sensor.air_temperature', 'sensor.done_at', 'sensor.due', 'binary_sensor.window',
            {'entity': 'sensor.air_carbon_dioxide', 'label': 'CO₂', 'icon': 'co2', 'high': 900},
            {'entity': 'sensor.dispensed', 'total': 'sensor.planned', 'label': 'Given'},
            {'entity': 'sensor.visits', 'format': '%1 visits', 'formatOne': '%1 visit', 'label': 'Visits'},
            'sensor.last_visit']},
        {'title': 'Switches', 'entities': ['light.strip', 'switch.radiator', 'input_boolean.guests', 'light.strip']},
        {'title': 'Actions', 'entities': ['script.goodnight', 'input_button.reset', 'button.gone']},
        {'title': 'State', 'entities': ['climate.heater', 'vacuum.robot', {'entity': 'vacuum.mop', 'battery': 'sensor.mop_battery'},
                                        'input_select.mode', 'input_datetime.wake', 'select.route', 'datetime.next_run',
                                        'camera.hall', 'weather.unknown_domain']},
        {'title': 'Nothing here', 'entities': ['sensor.cleaned', 'light.desk']},
    ]

    def run_once(self):
        path = os.environ['PATH']
        locale = {key: os.environ.pop(key) for key in ('LC_ALL', 'LC_NUMERIC', 'LANG', 'TZ') if key in os.environ}
        os.environ.update(PATH=self.make(TOKEN), LANG='en_US.UTF-8', LC_NUMERIC='es_ES.UTF-8', TZ='Europe/Paris')
        try:
            config = {'bar': {'homeAssistant': {'enable': True, 'url': self.fake.url}},
                      'homeAssistant': {'sections': self.SECTIONS}}
            for name in ('config.json', 'fork.json'):
                (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(merged(OFFLINE_CONFIG, config)))
            self.stub_bar_popups()
            self.values = self.run_harness()
        finally:
            for key in ('LANG', 'LC_NUMERIC', 'TZ'):
                os.environ.pop(key, None)
            os.environ.update(locale, PATH=path)

    def section(self, title):
        return next(rows for found, *rows in json.loads(self.values['rows']) if found == title)

    def test_sections_hide_with_nothing_to_show(self):
        self.assertEqual(self.values['state'], 'ready')
        self.assertEqual([title for title, *_ in json.loads(self.values['rows'])],
                         ['Alerts', 'Readings', 'Switches', 'Actions', 'State'])

    def test_an_attention_section_shows_only_whats_on(self):
        # A plain binary sensor's "On" says no more than the row showing does
        self.assertEqual(self.section('Alerts'), [['home:binary_sensor.leak', 'notification_important', 'Water leak', '', '']])

    def test_sensors_and_binary_sensors_read_as_values(self):
        self.assertEqual(self.section('Readings'), [
            ['home:sensor.air_temperature', 'sensors', 'sensor.air_temperature', '22,5 °C', ''],
            ['home:sensor.done_at', 'sensors', 'Done at', 'Tue, 01/12 14:05', ''],  # In the system's time zone, on its day
            ['home:sensor.due', 'sensors', 'Due', 'Thu, 24/12', ''],
            ['home:binary_sensor.window', 'notification_important', 'Window', 'Off', ''],
            ['home:sensor.air_carbon_dioxide', 'co2', 'CO₂', '978 ppm', 'High'],
            ['home:sensor.dispensed', 'sensors', 'Given', '30 / 56 g', ''],
            ['home:sensor.visits', 'sensors', 'Visits', '7 visits', '']])

    def test_lights_switches_and_input_booleans_are_tiles_saying_on_or_off(self):
        self.assertEqual(self.section('Switches'), [
            ['home:light.strip', 'lightbulb', 'Light strip', 'Off', ''],
            ['home:switch.radiator', 'power', 'Heater plug', 'Off', ''],
            ['home:input_boolean.guests', 'toggle_on', 'Guests', 'On', '']])

    def test_scripts_and_buttons_press_and_a_dead_one_hides(self):
        self.assertEqual(self.section('Actions'), [
            ['home:script.goodnight', 'play_arrow', 'Good night', '', ''],
            ['home:input_button.reset', 'touch_app', 'Reset filter', '', '']])

    def test_climate_vacuum_and_inputs_read_their_state(self):
        # A climate, a vacuum and a time are cards (HomeThermostat, HomeVacuum, HomeTimeRow): their head row
        self.assertEqual(self.section('State'), [
            ['home:climate.heater:row', 'heat', 'Heater', '', ''],
            ['home:vacuum.robot:row', 'vacuum', 'Docked', '80 %', ''],
            ['home:vacuum.mop:row', 'vacuum', 'Cleaning', '64 %', ''],  # Its battery a sensor of its own
            ['home:input_select.mode', 'list', 'Mode', 'Away', ''],
            ['home:input_datetime.wake:row', 'schedule', 'Wake up', '07:30', ''],
            ['home:select.route', 'list', 'Route', 'Deep', ''],
            ['home:datetime.next_run', 'schedule', 'Next run', 'Thu, 24/12 14:30', ''],  # In the system's time zone
            ['home:camera.hall', None, None, None, None]])  # The slot its still fills (HomeCameraStill), no row



PILL_HARNESS = """//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 40
        HomeBar { id: pill }
    }
    readonly property Item card: pill.children.find(child => child.hoverTarget !== undefined)
    function find(item, name) {
        for (const child of item.children) {
            if (child.objectName === name)
                return child;
            const found = harnessRoot.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    // The card's parts shown, in order: a chip row as its chips, a section as its title and its rows
    function parts(item) {
        let found = [];
        for (const child of item.children) {
            if (!child.visible)
                continue;
            if (child.objectName === "homeGlance")
                found.push(["chips", ...harnessRoot.named(child, "homeChip:")]);
            else if (child.section !== undefined)
                found.push([child.label, ...harnessRoot.named(child, "home:")]);
            else if (child.objectName === "homeNoSections" || child.label === "Open in Home Assistant")
                found.push([child.objectName || child.label]);
            else
                found = found.concat(harnessRoot.parts(child));
        }
        return found;
    }
    function named(item, prefix) {
        let found = [];
        for (const child of item.children)
            if (child.visible)
                found = found.concat((child.popupSegment === true || child.kind !== undefined || child.toggleModel !== undefined)
                    && child.objectName.startsWith(prefix)
                    ? [child.objectName] : harnessRoot.named(child, prefix));
        return found;
    }
    // What needs attention: the rows the service lists, and whether the pill's dot shows
    function count() {
        return [HomeAssistant.attention.map(row => row.entity), harnessRoot.find(pill, "home:dot").visible];
    }
    function sidebar() {
        return [GlobalStates.sidebarLeftOpen, LeftSidebar.tab];
    }
    // The card's width, and every shown item that reaches past the content's edges: [name, left, right]
    function fit() {
        const content = harnessRoot.card.contentItem;
        const out = [];
        const walk = item => {
            for (const child of item.children) {
                if (!child.visible || child.width === 0)
                    continue;
                const at = child.mapToItem(content, 0, 0);
                if (at.x < -0.5 || at.x + child.width > content.width + 0.5)
                    out.push([child.objectName || String(child).split("(")[0], Math.round(at.x), Math.round(at.x + child.width)]);
                walk(child);
            }
        };
        walk(content);
        return { card: harnessRoot.card.implicitWidth, content: content.width, out: out.slice(0, 8) };
    }
    property int step: 0
    property int waited: 0
    StepTimer {
        interval: 100
        running: true
        onFired: {
            harnessRoot.waited += interval;
            if (harnessRoot.step === 0 && (HomeAssistant.live || harnessRoot.waited > 10000)) {
                // The dot only starts its fade as the entities come: on a loaded machine (CI's two cores) this tick came
                // before its first frame, and read it hidden with two rows needing attention
                harnessRoot.step = 1;
                harnessRoot.waited = 0;
            } else if (harnessRoot.step === 1 && harnessRoot.waited >= 400) { // The dot has faded in
                console.log("TEST state: " + HomeAssistant.load.status);
                console.log("TEST count: " + JSON.stringify(harnessRoot.count()));
                console.log("TEST parts: " + JSON.stringify(harnessRoot.parts(harnessRoot.card.contentItem)));
                console.log("TEST fit: " + JSON.stringify(harnessRoot.fit()));
                pill.clicked();
                const opened = harnessRoot.sidebar();
                pill.clicked();
                console.log("TEST clicks: " + JSON.stringify([opened, harnessRoot.sidebar(), harnessRoot.card.pinned]));
                harnessRoot.find(harnessRoot.card.contentItem, "homeChip:sensor.visits").clicked();
                console.log("TEST chip: " + JSON.stringify(harnessRoot.sidebar()));
                GlobalStates.sidebarLeftOpen = false;
                HomeAssistant.load.succeed(Object.assign({}, HomeAssistant.entities, {
                    "binary_sensor.leak": { state: "off", unit: "", name: "Water leak" },
                    "sensor.desiccant": { state: "21", unit: "d", name: "Desiccant" } }));
                harnessRoot.step = 2;
                harnessRoot.waited = 0;
            } else if (harnessRoot.step === 2 && harnessRoot.waited >= 400) { // The dot has faded out
                console.log("TEST calm count: " + JSON.stringify(harnessRoot.count()));
                console.log("TEST calm parts: " + JSON.stringify(harnessRoot.parts(harnessRoot.card.contentItem)));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
"""


class HomePillTest(Fixture, ShellHarnessTest):
    """The Home pill as the Reading and Watching pills are: a click opens the left sidebar on Home and a second one
    closes it, its card the Home tab's glance from a card fixture (chips, the attention strip while something in it
    applies, the card's sections as the tab's cards), and a dot on the pill while an attention row applies."""
    SHELL = PILL_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('HomeAssistant.qml', 'LeftSidebar.qml')
    SECTIONS = [  # The tab's, with a longer strip than the card's
        {'title': 'Everything needing attention', 'kind': 'attention', 'entities': ['binary_sensor.door', 'binary_sensor.floor']},
        {'title': 'Everything', 'entities': ['sensor.visits', 'switch.radiator']},
    ]
    CARD = [
        {'title': 'Needs attention', 'kind': 'attention', 'entities': [
            'binary_sensor.leak', 'binary_sensor.window', {'entity': 'sensor.desiccant', 'below': 8}]},
        {'title': 'Air', 'entities': [{'entity': 'sensor.air_temperature', 'figure': True}, {'entity': 'sensor.air_humidity', 'figure': True}]},
        {'title': 'Heating', 'entities': ['climate.office']},
        {'title': 'Cleaning', 'primary': ['vacuum.robot'], 'entities': ['vacuum.robot', 'input_button.reset']},
        {'title': 'Light', 'entities': ['light.strip', {'entity': 'button.feed', 'label': 'Feed now'}]},
    ]

    def run_once(self):
        path = os.environ['PATH']
        os.environ['PATH'] = self.make(TOKEN)
        config = {'bar': {'homeAssistant': {'enable': True, 'url': self.fake.url, 'dashboardPath': '/home'}},
                  'homeAssistant': {'sections': self.SECTIONS, 'card': self.CARD,
                                    'glance': [{'entity': 'sensor.visits', 'label': 'Visits'}]}}
        try:
            for name in ('config.json', 'fork.json'):  # The fake's address is known only now, past make_home
                (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(merged(OFFLINE_CONFIG, config)))
            self.stub_bar_popups()
            self.values = self.run_harness()
        finally:
            os.environ['PATH'] = path

    def value(self, key):
        return json.loads(self.values[key])

    def test_a_click_opens_the_sidebar_on_home_and_a_second_closes_it(self):
        self.assertEqual(self.values['state'], 'ready', self.values)
        opened, closed, pinned = self.value('clicks')
        self.assertEqual(opened, [True, 'home'])
        self.assertEqual(closed, [False, 'home'])
        self.assertFalse(pinned)  # The sidebar, not a pinned card

    def test_a_chip_opens_the_home_tab(self):
        self.assertEqual(self.value('chip'), [True, 'home'])

    def test_the_card_is_the_tabs_glance_of_its_own_list(self):
        # The card's strip: the leak and the desiccant past its threshold, the closed window not; then its other sections
        # as cards (figures, the thermostat and the robot), the robot's section folded to its primary row; none of the
        # tab's sections, its own strip included.
        self.assertEqual(self.value('parts'), [
            ['chips', 'homeChip:sensor.visits'],
            ['Needs attention', 'home:binary_sensor.leak', 'home:sensor.desiccant'],
            ['Air', 'home:sensor.air_temperature'],
            ['Heating', 'home:climate.office:row'],
            ['Cleaning', 'home:vacuum.robot:row'],
            ['Light', 'home:light.strip', 'home:button.feed'],
            ['Open in Home Assistant']])

    def test_the_card_is_as_wide_as_the_other_cards_and_its_content_fits_it(self):
        # The frame sizes the card from the content's implicit width; laid out wider, the rows ran past both edges
        fit = self.value('fit')
        self.assertEqual(fit['card'], 524, fit)  # Appearance.sizes.mediaCardColumnWidth, Reading's and Watching's
        self.assertEqual(fit['content'], fit['card'], fit)
        self.assertEqual(fit['out'], [], fit)

    def test_the_pill_shows_its_dot_only_while_something_needs_attention(self):
        # The card's strip, not the tab's longer one: the leak and the desiccant past its threshold, the closed window not
        self.assertEqual(self.value('count'), [['binary_sensor.leak', 'sensor.desiccant'], True])
        self.assertEqual(self.value('calm count'), [[], False])
        self.assertNotIn('Needs attention', [title for title, *_ in self.value('calm parts')])


if __name__ == '__main__':
    unittest.main()
