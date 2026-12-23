import json
import os
import shutil
import signal
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_linglong_voice.sh"


def _write_executable(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    path.chmod(0o755)


def _voice_environment(root):
    staging = root / "output" / "staging"
    config = root / "config"
    state = root / "state"
    fake_bin = root / "fake-bin"
    (root / "build").mkdir(parents=True)
    (root / "build" / "envsetup.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    (staging / "bin").mkdir(parents=True)
    _write_executable(staging / "bin" / "ptt_chat", "#!/bin/sh\nexit 0\n")
    _write_executable(staging / "bin" / "humanoid_operator_mcp", "#!/bin/sh\nexit 0\n")
    _write_executable(fake_bin / "ss", "#!/bin/sh\nexit 0\n")
    _write_executable(fake_bin / "espeak-ng", "#!/bin/sh\nexit 0\n")
    _write_executable(
        fake_bin / "amixer",
        "#!/bin/sh\n"
        "printf '%s\\n' \"$*\" >> \"$LINGLONG_TEST_AMIXER_CALLS\"\n"
        "case \" $* \" in *' sget '*) echo 'Playback [-20.0dB]' ;; esac\n",
    )
    _write_executable(
        fake_bin / "awk",
        "#!/bin/sh\n"
        "for arg do last=$arg; done\n"
        "[ \"$last\" = /proc/asound/cards ] && { echo 2; exit 0; }\n"
        "exec /usr/bin/awk \"$@\"\n",
    )

    _write_executable(
        fake_bin / "grep",
        "#!/bin/sh\n"
        "for arg do last=$arg; done\n"
        "[ \"$last\" = /proc/asound/cards ] && exit 1\n"
        "exec \"$LINGLONG_TEST_REAL_GREP\" \"$@\"\n",
    )

    voice_web = staging / "share" / "humanoid_common" / "operator_web" / "voice" / "ptt_server.py"
    _write_executable(
        voice_web,
        "#!/usr/bin/env python3\n"
        "import json, os, sys, time\n"
        "command = sys.argv[sys.argv.index('--') + 1:]\n"
        "with open(os.environ['LINGLONG_TEST_ARGS'], 'w', encoding='utf-8') as output:\n"
        "    json.dump(command, output)\n"
        "print('ptt_chat 就绪', flush=True)\n"
        "if os.getenv('LINGLONG_TEST_PTT_EXIT'):\n"
        "    sys.exit(0)\n"
        "while True:\n"
        "    time.sleep(1)\n",
    )
    (staging / "share" / "humanoid_linglong").mkdir(parents=True)
    (staging / "share" / "humanoid_linglong" / "linglong_voice.json.in").write_text(
        '{"servers": []}\n', encoding="utf-8")
    (staging / "share" / "omni_agent").mkdir(parents=True)
    (staging / "share" / "omni_agent" / "info_mcp.py").write_text("", encoding="utf-8")

    (config / "omni_agent").mkdir(parents=True)
    (config / "omni_agent" / "llm.json").write_text(
        json.dumps({"api_base": "http://127.0.0.1:1", "api_key": "test-only", "model_name": "test"}),
        encoding="utf-8",
    )
    (config / "linglong_voice" / "tls").mkdir(parents=True)
    (config / "linglong_voice" / "tls" / "fullchain.pem").write_text("test", encoding="utf-8")
    (config / "linglong_voice" / "tls" / "key.pem").write_text("test", encoding="utf-8")
    connection = state / "humanoid-operator" / "linglong" / "connection.json"
    connection.parent.mkdir(parents=True)
    connection.write_text(json.dumps({"endpoint": "ws://127.0.0.1:8765", "token": "test"}),
                          encoding="utf-8")

    env = os.environ.copy()
    env.update({
        "SDK_ROOT": str(root),
        "STAGING_PREFIX": str(staging),
        "XDG_CONFIG_HOME": str(config),
        "XDG_STATE_HOME": str(state),
        "LINGLONG_TEST_ARGS": str(root / "ptt-args.json"),
        "LINGLONG_TEST_AMIXER_CALLS": str(root / "amixer-calls.txt"),
        "LINGLONG_TEST_REAL_GREP": shutil.which("grep"),
        "PATH": str(fake_bin) + os.pathsep + env.get("PATH", ""),
    })
    return env


def _start_and_read_command(tmp_path, *arguments):
    env = _voice_environment(tmp_path)
    try:
        result = subprocess.run(
            [str(SCRIPT), "start", *arguments], env=env, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=8, check=False,
        )
        assert result.returncode == 0, result.stdout
        return json.loads((tmp_path / "ptt-args.json").read_text(encoding="utf-8"))
    finally:
        subprocess.run([str(SCRIPT), "stop"], env=env, text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=12, check=False)


def test_voice_chat_uses_system_default_output(tmp_path):
    command = _start_and_read_command(tmp_path)

    assert not any(argument in ("-o", "--output-device") for argument in command)


def test_voice_start_does_not_open_or_reset_a_fixed_alsa_card(tmp_path):
    _start_and_read_command(tmp_path)

    assert not (tmp_path / "amixer-calls.txt").exists()


def test_silent_voice_chat_keeps_output_disabled(tmp_path):
    command = _start_and_read_command(tmp_path, "--silent")

    output_option = command.index("-o")
    assert command[output_option + 1] == "none"


def test_systemd_foreground_mode_does_not_wait_for_fixed_output(tmp_path):
    env = _voice_environment(tmp_path)
    env["LINGLONG_TEST_PTT_EXIT"] = "1"
    process = subprocess.Popen(
        [str(SCRIPT), "run"], env=env, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, start_new_session=True,
    )
    try:
        output, _ = process.communicate(timeout=2)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGTERM)
        process.communicate(timeout=2)
        raise AssertionError("foreground voice startup waited for a fixed ALSA card")

    assert process.returncode == 0, output
    command = json.loads((tmp_path / "ptt-args.json").read_text(encoding="utf-8"))
    assert not any(argument in ("-o", "--output-device") for argument in command)
    assert not (tmp_path / "amixer-calls.txt").exists()
