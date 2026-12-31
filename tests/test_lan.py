"""LAN bind, Host checks, and the login that guards card data."""
import http.client, json, os, sys, tempfile, threading, unittest
from unittest import mock
from http.server import ThreadingHTTPServer
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "carddocket"))
import auth, lan, server


class LanHelpers(unittest.TestCase):
    def test_private_clients_and_binds(self):
        for addr in ("127.0.0.1", "192.168.1.20", "10.0.0.8", "172.16.4.1", "::1", "::ffff:192.168.0.9"):
            self.assertTrue(lan.is_local_client(addr), addr)
        for addr in ("8.8.8.8", "1.1.1.1", "2001:4860:4860::8888"):
            self.assertFalse(lan.is_local_client(addr), addr)
        self.assertTrue(lan.is_lan_bind("192.168.1.10"))
        self.assertFalse(lan.is_lan_bind("127.0.0.1"))
        self.assertFalse(lan.is_lan_bind("8.8.8.8"))
        self.assertFalse(lan.is_lan_bind("0.0.0.0"))

    def test_bind_refuses_public_and_any(self):
        with mock.patch.dict(os.environ, {"CARDDOCKET_HOST": "0.0.0.0"}):
            with self.assertRaises(SystemExit):
                lan.pick_bind()
        with mock.patch.dict(os.environ, {"CARDDOCKET_HOST": "8.8.8.8"}):
            with self.assertRaises(SystemExit):
                lan.pick_bind()
        with mock.patch.dict(os.environ, {"CARDDOCKET_HOST": "192.168.1.10"}):
            self.assertEqual(lan.pick_bind(), "192.168.1.10")

    def test_password_hash(self):
        rec = auth.hash_password("correct horse")
        self.assertTrue(auth.verify("correct horse", rec))
        self.assertFalse(auth.verify("wrong", rec))
        self.assertNotIn("correct horse", json.dumps(rec))


class DefaultHost(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        with mock.patch("settings.DATA", self.d.name):
            self.app = server.App()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.handler(self.app))
        threading.Thread(target=self.srv.serve_forever, kwargs=dict(poll_interval=.01), daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.app.store.db.close()
        self.d.cleanup()

    def call(self, method, path, body=None, **h):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=5)
        headers = {k.replace("_", "-"): v for k, v in h.items()}
        c.request(method, path, json.dumps(body) if body is not None else None, headers)
        r = c.getresponse()
        out = r.status, r.read(), r.getheader("Set-Cookie")
        c.close()
        return out

    def test_localhost_stays_open_and_lan_host_is_rejected(self):
        self.assertEqual(self.call("GET", "/")[0], 200)
        self.assertIn(b"CardDocket", self.call("GET", "/")[1])
        self.assertEqual(self.call("GET", "/api/state")[0], 200)
        self.assertEqual(self.call("GET", "/", Host="192.168.1.10")[0], 421)
        self.assertEqual(self.call("GET", "/api/state", Host="192.168.1.10")[0], 421)
        self.assertEqual(self.call("POST", "/api/login", {"password": "x"}, X_CardDocket="1")[0], 404)


class LanLogin(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"CARDDOCKET_PASSWORD": "home-secret"})
        self.env.start()
        with mock.patch("settings.DATA", self.d.name):
            self.app = server.App()
        self.app.lan = self.app.login_required = True
        self.app.hosts.update({"192.168.1.10", "minipc", "minipc.local"})
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.handler(self.app))
        threading.Thread(target=self.srv.serve_forever, kwargs=dict(poll_interval=.01), daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.app.store.db.close()
        self.env.stop()
        self.d.cleanup()

    def call(self, method, path, body=None, cookie=None, **h):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=5)
        headers = {k.replace("_", "-"): v for k, v in h.items()}
        if cookie:
            headers["Cookie"] = cookie
        c.request(method, path, json.dumps(body) if body is not None else None, headers)
        r = c.getresponse()
        out = r.status, r.read(), r.getheader("Set-Cookie")
        c.close()
        return out

    def login(self, password="home-secret"):
        code, body, cookie = self.call("POST", "/api/login", {"password": password}, X_CardDocket="1")
        return code, body, cookie

    def test_login_required_before_card_data(self):
        code, body, _ = self.call("GET", "/")
        self.assertEqual(code, 200)
        self.assertIn(b"Log in", body)
        self.assertNotIn(b"/api/state", body)
        self.assertEqual(self.call("GET", "/api/state")[0], 401)
        self.assertEqual(self.call("GET", "/api/activity")[0], 401)
        self.assertEqual(self.call("POST", "/api/cards", {"issuer": "axis"}, X_CardDocket="1")[0], 401)
        self.assertEqual(self.call("POST", "/api/setup/gmail", {}, X_CardDocket="1")[0], 401)
        self.assertEqual(self.call("GET", "/oauth")[0], 401)
        self.assertEqual(self.call("GET", "/logo.svg")[0], 200)

    def test_wrong_and_right_password(self):
        self.assertEqual(self.login("nope")[0], 401)
        code, body, cookie = self.login()
        self.assertEqual(code, 200)
        self.assertIn("carddocket=", cookie)
        self.assertIn("HttpOnly", cookie)
        token = cookie.split(";", 1)[0]
        page = self.call("GET", "/", cookie=token)
        self.assertEqual(page[0], 200)
        self.assertIn(b"/api/state", page[1])
        state = self.call("GET", "/api/state", cookie=token)
        self.assertEqual(state[0], 200)
        self.assertIn(b"cards", state[1])
        self.assertEqual(self.call("POST", "/api/logout", {}, cookie=token, X_CardDocket="1")[0], 200)
        self.assertEqual(self.call("GET", "/api/state", cookie=token)[0], 401)

    def test_lan_host_allowed_unknown_host_rejected(self):
        self.assertEqual(self.call("GET", "/", Host="192.168.1.10")[0], 200)
        self.assertEqual(self.call("GET", "/api/state", Host="192.168.1.10")[0], 401)
        self.assertEqual(self.call("GET", "/", Host="minipc.local")[0], 200)
        self.assertEqual(self.call("GET", "/", Host="evil.com")[0], 421)
        self.assertEqual(self.call("GET", "/api/state", Host="evil.com")[0], 421)
        cookie = self.login()[2].split(";", 1)[0]
        self.assertEqual(self.call("GET", "/api/state", cookie=cookie, Host="192.168.1.10")[0], 200)
        self.assertEqual(self.call("GET", "/api/state", cookie=cookie, Host="evil.com")[0], 421)
