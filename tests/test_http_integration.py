import http.client
import json
import threading
import unittest
from unittest.mock import patch
from chromaframe.server import AppServer


class HTTPIntegrationTests(unittest.TestCase):
    def setUp(self):
        with patch('chromaframe.server.capabilities', return_value={}):
            self.server = AppServer()
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()

    def tearDown(self):
        self.server.shutdown()
        self.worker.join(timeout=2)
        self.server.server_close()

    def request(self, path, method='GET', body=None, headers=None, authenticated=True):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        values = {'Cookie': f'chromaframe={self.server.token}'} if authenticated else {}
        values.update(headers or {})
        connection.request(method, path, body=body, headers=values)
        response = connection.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        connection.close()
        return result

    def test_authentication_and_static_assets(self):
        self.assertEqual(self.request('/api/capabilities', authenticated=False)[0], 403)
        self.assertEqual(self.request('/api/capabilities', headers={'Origin': 'https://evil.example'})[0], 403)
        status, headers, _ = self.request('/?launch=' + self.server.bootstrap, authenticated=False)
        self.assertEqual(status, 303)
        self.assertIn('HttpOnly', headers['Set-Cookie'])
        for path in ('/', '/app.js', '/sync.js', '/plot.js', '/styles.css', '/plotly.js'):
            self.assertEqual(self.request(path)[0], 200)
        self.assertEqual(self.request('/../README.md')[0], 404)

    def test_mutation_and_ranges(self):
        self.assertEqual(self.request('/api/session', 'POST', '{}')[0], 403)
        headers = {'X-ChromaFrame-Token': self.server.token}
        status, _, body = self.request('/api/session', 'POST', '{}', headers)
        self.assertEqual(status, 200)
        session = self.server.jobs.get(json.loads(body)['id'])
        session.playback = session.directory / 'playback.mp4'
        session.playback.write_bytes(b'0123456789')
        status, values, body = self.request('/media/' + session.id, headers={'Range': 'bytes=3-6'})
        self.assertEqual(status, 206)
        self.assertEqual(body, b'3456')
        self.assertEqual(values['Content-Range'], 'bytes 3-6/10')
        self.assertEqual(self.request('/media/' + session.id, headers={'Range': 'bytes=99-'})[0], 416)

    def test_upload_order_and_cancellation(self):
        session = self.server.jobs.new()
        headers = {'X-ChromaFrame-Token': self.server.token, 'X-Upload-Offset': '0', 'X-Upload-Total': '6'}
        path = f'/api/session/{session.id}/upload'
        self.assertEqual(self.request(path, 'POST', b'abc', headers)[0], 200)
        self.assertEqual(self.request(path, 'POST', b'abc', headers)[0], 400)
        headers['X-Upload-Offset'] = '3'
        self.assertEqual(self.request(path, 'POST', b'def', headers)[0], 200)
        self.assertEqual((session.directory / 'upload.video').read_bytes(), b'abcdef')