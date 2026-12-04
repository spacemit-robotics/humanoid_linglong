import os
import re
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_linglong.sh"


def _allowed_list(cpus):
    values = sorted(cpus)
    groups = []
    start = previous = values[0]
    for value in values[1:]:
        if value != previous + 1:
            groups.append(str(start) if start == previous else f"{start}-{previous}")
            start = value
        previous = value
    groups.append(str(start) if start == previous else f"{start}-{previous}")
    return ",".join(groups)


def _write_executable(path, body):
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755)


def _make_stub_sdk(root):
    binary_dir = root / "output" / "staging" / "bin"
    config_dir = root / "application" / "native" / "humanoid_linglong" / "config"
    binary_dir.mkdir(parents=True)
    config_dir.mkdir(parents=True)
    (root / "build").mkdir()
    (root / "build" / "envsetup.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    (config_dir / "linglong.yaml").write_text(
        "logging:\n  directory: log/humanoid\n", encoding="utf-8")
    role_dir = root / "role-logs"
    role_dir.mkdir()
    for name in ("driver", "control", "hmi"):
        _write_executable(
            binary_dir / f"run_{name}_linglong.sh",
            f"#!/bin/sh\n"
            f"echo role={name} pid=$$ > \"$LINGLONG_TEST_DIR/{name}\"\n"
            f"grep Cpus_allowed_list /proc/$$/status >> \"$LINGLONG_TEST_DIR/{name}\"\n"
            "while :; do sleep 1; done\n",
        )
        _write_executable(binary_dir / f"{name}_runtime", "#!/bin/sh\nexit 0\n")
    _write_executable(
        binary_dir / "hmi_tui",
        "#!/bin/sh\n"
        "if [ \"$1\" = --status ]; then echo online=1; exit 0; fi\n"
        "while :; do sleep 1; done\n",
    )
    return binary_dir, config_dir / "linglong.yaml", role_dir


def _run_launcher(env, timeout=2.0, prefix=()):
    return subprocess.run(
        [*prefix, "timeout", "--signal=TERM", f"{timeout}s", str(SCRIPT), "--sim", "--no-tui"],
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


@pytest.fixture
def launcher(tmp_path):
    _, config, role_dir = _make_stub_sdk(tmp_path)
    env = os.environ.copy()
    for key in ("LINGLONG_DRIVER_CPUS", "LINGLONG_CONTROL_CPUS", "LINGLONG_HMI_CPUS"):
        env.pop(key, None)
    env.update(
        SDK_ROOT=str(tmp_path),
        LINGLONG_CONFIG=str(config),
        LINGLONG_AFFINITY="auto",
        LINGLONG_TEST_DIR=str(role_dir),
        XDG_STATE_HOME=str(tmp_path / "state"),
    )
    return env, role_dir


def masks(role_dir):
    result = {}
    for name in ("driver", "control", "hmi"):
        content = (role_dir / name).read_text(encoding="utf-8")
        result[name] = re.search(r"Cpus_allowed_list:\s*(\S+)", content).group(1)
    return result


def test_launcher_binds_each_role(launcher):
    available = sorted(os.sched_getaffinity(0))
    if len(available) < 3:
        pytest.skip("three distinct role masks require three allowed CPUs")
    env, role_dir = launcher
    for i, role in enumerate(("DRIVER", "CONTROL", "HMI")):
        env[f"LINGLONG_{role}_CPUS"] = str(available[i])
    assert _run_launcher(env).returncode == 124
    assert masks(role_dir) == {
        role: str(available[i]) for i, role in enumerate(("driver", "control", "hmi"))
    }


def test_launcher_rejects_invalid_cpu_before_children(launcher):
    available = sorted(os.sched_getaffinity(0))
    env, role_dir = launcher
    env["LINGLONG_DRIVER_CPUS"] = f"{available[0]},{max(available) + 1000}"
    result = _run_launcher(env)
    assert result.returncode not in (0, 124), result.stdout
    assert not list(role_dir.iterdir())


def test_auto_defaults_respect_parent_affinity(launcher):
    env, role_dir = launcher
    available = sorted(os.sched_getaffinity(0))
    last = available[-1]
    run = _run_launcher(env, prefix=["taskset", "--cpu-list", str(last)])
    assert run.returncode == 124, run.stdout
    assert masks(role_dir) == dict.fromkeys(("driver", "control", "hmi"), str(last))


def test_launcher_affinity_off_keeps_parent_mask(launcher):
    env, role_dir = launcher
    env["LINGLONG_AFFINITY"] = "off"
    assert _run_launcher(env).returncode == 124
    parent_mask = _allowed_list(os.sched_getaffinity(0))
    assert masks(role_dir) == dict.fromkeys(("driver", "control", "hmi"), parent_mask)
