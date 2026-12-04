"""Installed paired-PR smoke. Never launches control or driver; uses loopback UDP and temporary state."""

from contextlib import ExitStack
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


def ports(n, kind=socket.SOCK_STREAM):
    with ExitStack() as stack:
        sockets = [stack.enter_context(socket.socket(type=kind)) for _ in range(n)]
        for sock in sockets:
            sock.bind(("127.0.0.1", 0))
        return [sock.getsockname()[1] for sock in sockets]


@unittest.skipUnless(os.environ.get("LINGLONG_PAIR_TEST_PREFIX"), "set LINGLONG_PAIR_TEST_PREFIX to the shared install")
class ConsoleSwitch(unittest.TestCase):
    def test_same_printed_code_across_modes(self):
        import websocket

        stage = Path(os.environ["LINGLONG_PAIR_TEST_PREFIX"])
        with tempfile.TemporaryDirectory() as d, ExitStack() as stack:
            tmp = Path(d)
            env = dict(os.environ, XDG_STATE_HOME=str(tmp / "state"))
            env["NO_PROXY"] = "localhost,127.0.0.1"
            cfg = tmp / "config"
            shutil.copytree(ROOT / "config", cfg)
            (tmp / "resources").symlink_to(ROOT / "resources")
            cert, key, image = (tmp / n for n in ("cert.pem", "key.pem", "qr.png"))
            subprocess.run(
                [
                    "openssl",
                    "req",
                    "-x509",
                    "-newkey",
                    "rsa:2048",
                    "-nodes",
                    "-days",
                    "1",
                    "-subj",
                    "/CN=localhost",
                    "-addext",
                    "subjectAltName=DNS:localhost",
                    "-keyout",
                    key,
                    "-out",
                    cert,
                ],
                check=True,
                capture_output=True,
            )
            tls = ssl.create_default_context(cafile=str(cert))
            hmi, gateway, redirect = ports(3)
            public = f"https://localhost:{gateway}"
            pair = tmp / "pairing"
            subprocess.run(
                [sys.executable, stage / "bin/linglong_pairing_qr.py", pair, public + "/", image], check=True, env=env
            )
            self.assertTrue(image.read_bytes().startswith(b"\x89PNG"))
            alias = (pair / "qr.key").read_bytes()
            self.assertEqual((pair / "qr.sha256").read_text(), hashlib.sha256(alias).hexdigest())
            connection = tmp / "state/humanoid-operator/linglong/connection.json"
            program = ROOT / "resources/forum/program.json"
            expected_actions = [s["action"] for s in json.loads(program.read_text())["steps"]]

            def launch(*args):
                stream = stack.enter_context(open(tmp / "runtime.log", "ab"))
                proc = subprocess.Popen(args, env=env, cwd=tmp, stdout=stream, stderr=stream)
                stack.callback(stop, proc)
                return proc

            def stop(proc):
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=10)

            def req(path, body=None, headers=None):
                client = http.client.HTTPSConnection("localhost", gateway, context=tls, timeout=2)
                try:
                    client.request("GET" if body is None else "POST", path, body=body, headers=headers or {})
                    response = client.getresponse()
                    return response.status, response.read()
                finally:
                    client.close()

            def poll(check):
                until = time.monotonic() + 7
                while time.monotonic() < until:
                    try:
                        if check():
                            return
                    except OSError:
                        pass
                    time.sleep(0.05)
                self.fail("timed out waiting for relay/HMI transition")

            def exchange(body):
                return req("/voice/api/pair", body, {"Origin": public})

            relay = launch(
                sys.executable,
                stage / "share/humanoid_common/operator_web/voice/ptt_server.py",
                "--console-only",
                "--console",
                f"127.0.0.1:{hmi}",
                "--operator-connection",
                connection,
                "--pairing-digest",
                pair / "qr.sha256",
                "--listen",
                f"127.0.0.1:{gateway}",
                "--tls-cert",
                cert,
                "--tls-key",
                key,
                "--redirect-listen",
                f"127.0.0.1:{redirect}",
                "--redirect-to",
                public + "/",
                "--forum-program",
                program,
            )
            poll(lambda: req("/")[0] == 502)
            client = http.client.HTTPConnection("127.0.0.1", redirect, timeout=2)
            client.request("GET", "/?from=qr")
            redir = client.getresponse()
            self.assertEqual((redir.status, redir.getheader("Location")), (302, public + "/?from=qr"))
            client.close()
            self.assertEqual(exchange(alias)[0], 503)
            self.assertEqual(exchange(b"z" * 32)[0], 401)

            def hello(token):
                ws = websocket.create_connection(
                    f"wss://localhost:{gateway}/api/v1/ws", origin=public, sslopt={"ca_certs": str(cert)}, timeout=3
                )
                ws.send(json.dumps({"v": 1, "op": "hello", "id": 1, "args": {"token": token, "name": "web"}}))
                while True:
                    msg = json.loads(ws.recv())
                    if msg.get("id") == 1:
                        return ws, msg

            old, first = "", ""
            for mode in ("static", "full", "static"):
                filename = "linglong_static.yaml" if mode == "static" else "linglong.yaml"
                y = yaml.safe_load((ROOT / "config" / filename).read_text())
                y["operator_service"].update(port=hmi, public_url=f"http://127.0.0.1:{hmi}")
                udp = dict(
                    zip(
                        ("state_port", "control_port", "hmi_port", "status_port", "feedback_port"),
                        ports(5, socket.SOCK_DGRAM),
                    )
                )
                udp.update(dict.fromkeys(("hmi_ip", "driver_ip", "control_ip"), "127.0.0.1"))
                y["transport"] = {"type": "udp", "udp": udp}
                y["logging"]["directory"] = str(tmp / "log")
                config = cfg / filename
                config.write_text(yaml.safe_dump(y, allow_unicode=True))
                proc = launch(stage / "bin/hmi_runtime", config, "--sim", "--listen", "127.0.0.1")
                poll(lambda: req("/")[0] == 200 and exchange(alias)[0] == 200)
                exchanged = json.loads(exchange(alias)[1])
                self.assertEqual(set(exchanged), {"public_token"})
                token = exchanged["public_token"]
                self.assertNotEqual(token, json.loads(connection.read_text())["token"])
                if old:
                    self.assertNotEqual(token, old)
                    wrong, denied = hello(old)
                    wrong.close()
                    self.assertFalse(denied["ok"])
                ws, result = hello(token)
                self.assertTrue(result["ok"])
                cat = result["data"]["catalog"]
                self.assertFalse(result["data"]["status"]["admin"])
                if mode == "static":
                    if first:
                        self.assertEqual(token, first)
                    first = token
                    expected = yaml.safe_load((cfg / y["operator_service"]["booth_profile"]).read_text())
                    for actual, step in zip(cat["booth"]["steps"], expected["steps"], strict=True):
                        self.assertEqual(actual, {k: step[k] for k in ("id", "action", "label", "aliases")})
                else:
                    actions = next(p["actions"] for p in cat["policies"] if p["name"] == "supermimic")
                    self.assertTrue(set(expected_actions) <= {a["key"] for a in actions})
                    poll(
                        lambda: json.loads(req("/voice/api/forum", headers={"X-Operator-Token": token})[1])["playback"][
                            "connected"
                        ]
                    )
                self.assertEqual(req("/api/v1/audio-ticket/tts", b"x")[0], 404)
                stop(proc)
                poll(lambda: exchange(alias)[0] == 503)
                try:
                    while ws.recv():
                        pass
                except websocket.WebSocketConnectionClosedException:
                    pass
                finally:
                    ws.close()
                old = token
            stop(relay)
            self.assertEqual(relay.returncode, 0)


if __name__ == "__main__":
    unittest.main()
