"""Offline smoke test for an installed pokecli.

Runs the real ``pokecli`` executable, not the source tree, the way a user would.
Every check runs against a throwaway home directory with a seeded cache, and
with HTTP(S)_PROXY pointing at a dead port, so a passing run proves none of
these checks touched the network.

Usage:
    python scripts/smoke_test.py                       # pokecli from PATH
    python scripts/smoke_test.py --pokecli .venv/Scripts/pokecli.exe

Exits 0 when every check passes and 1 otherwise. Standard library only, so it
runs on any Python without the project installed.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path


def _named(name: str, resource: str, ident: int) -> dict:
    return {"name": name, "url": f"https://pokeapi.co/api/v2/{resource}/{ident}/"}


def _move(name: str, ident: int, method: str, level: int) -> dict:
    return {
        "move": _named(name, "move", ident),
        "version_group_details": [
            {
                "level_learned_at": level,
                "move_learn_method": _named(method, "move-learn-method", 1),
                "version_group": _named("red-blue", "version-group", 1),
            }
        ],
    }


def _pokemon(ident: int, name: str, ability: str) -> dict:
    return {
        "id": ident,
        "name": name,
        "height": 4,
        "weight": 60,
        "base_experience": 112,
        "types": [{"slot": 1, "type": _named("electric", "type", 13)}],
        "abilities": [
            {"slot": 1, "is_hidden": False, "ability": _named(ability, "ability", 9)}
        ],
        "stats": [
            {"base_stat": 35, "effort": 0, "stat": _named("hp", "stat", 1)},
            {"base_stat": 90, "effort": 0, "stat": _named("speed", "stat", 6)},
        ],
        "sprites": {"front_default": f"https://example.invalid/{ident}.png"},
        "moves": [
            _move("thunderbolt", 85, "machine", 0),
            _move("thunder-shock", 84, "level-up", 1),
        ],
    }


#: TinyDB layout of ~/.pokecli/cache.json: table -> doc id -> {key, data}.
#: ``glyphmon`` carries characters cp1252 cannot encode, to exercise the
#: output safety net end to end.
SEEDED_CACHE = {
    "pokemon": {
        "1": {"key": "pikachu", "data": _pokemon(25, "pikachu", "static")},
        "2": {"key": "glyphmon", "data": _pokemon(9999, "glyphmon", "\u2605-\u30d4")},
    }
}


class Smoke:
    def __init__(self, pokecli: str) -> None:
        self.pokecli = pokecli
        self.failures: list[str] = []
        self.passed = 0

    def run(
        self, args: list[str], env: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory(prefix="pokecli-smoke-") as tmp:
            home = Path(tmp) / "home"
            (home / ".pokecli").mkdir(parents=True)
            (home / ".pokecli" / "cache.json").write_text(
                json.dumps(SEEDED_CACHE), encoding="utf-8"
            )
            workspace = Path(tmp) / "project"
            workspace.mkdir()
            full_env = {
                **os.environ,
                # Path.home() reads HOME on POSIX and USERPROFILE on Windows
                "HOME": str(home),
                "USERPROFILE": str(home),
                "HTTP_PROXY": "http://127.0.0.1:9",
                "HTTPS_PROXY": "http://127.0.0.1:9",
                "NO_PROXY": "",
                "COLUMNS": "120",
            }
            # never inherit these: they would redirect installs or change output
            for name in ("KIRO_HOME", "PYTHONIOENCODING", "PYTHONUTF8"):
                full_env.pop(name, None)
            full_env.update(env or {})
            proc = subprocess.run(
                [self.pokecli, *args],
                check=False,  # the exit code is what we are checking
                cwd=workspace,
                env=full_env,
                capture_output=True,
                timeout=60,
            )
            # Files the command wrote, captured before the temp dir goes away
            proc.files = sorted(  # type: ignore[attr-defined]
                p.relative_to(workspace).as_posix()
                for p in workspace.rglob("*")
                if p.is_file()
            )
            return proc

    def check(
        self,
        label: str,
        args: list[str],
        exit_code: int,
        expect: Callable[[subprocess.CompletedProcess], str | None] | None = None,
        env: dict[str, str] | None = None,
    ) -> None:
        proc = self.run(args, env)
        problem = None
        if proc.returncode != exit_code:
            problem = f"exit {proc.returncode}, expected {exit_code}"
        elif expect is not None:
            problem = expect(proc)
        if problem is None:
            self.passed += 1
            print(f"PASS  {label}")
            return
        self.failures.append(label)
        print(f"FAIL  {label}: {problem}")
        for name, stream in (("stdout", proc.stdout), ("stderr", proc.stderr)):
            text = stream.decode("utf-8", errors="replace").strip()
            if text:
                tail = "\n".join(text.splitlines()[-15:])
                print(f"      --- {name} (last 15 lines) ---\n{tail}")


def _stdout(proc: subprocess.CompletedProcess) -> str:
    return proc.stdout.decode("utf-8", errors="replace")


def contains(*needles: str):
    def expect(proc):
        out = _stdout(proc)
        missing = [n for n in needles if n not in out]
        return f"stdout is missing {missing}" if missing else None

    return expect


def valid_json(proc):
    try:
        data = json.loads(proc.stdout)
    except ValueError as e:
        return f"stdout is not valid JSON: {e}"
    return None if data.get("name") == "pikachu" else "JSON has no name: pikachu"


def wrote(*paths: str):
    def expect(proc):
        missing = [p for p in paths if p not in proc.files]
        return f"files not written: {missing}" if missing else None

    return expect


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--pokecli", default="pokecli", help="executable or path to test"
    )
    args = parser.parse_args()

    pokecli = shutil.which(args.pokecli)
    if pokecli is None:
        print(f"FAIL  could not find pokecli executable: {args.pokecli}")
        return 1
    print(f"Testing {pokecli}\n")

    s = Smoke(pokecli)
    cp1252 = {"PYTHONIOENCODING": "cp1252"}
    skill = ("SKILL.md", "references/api-fields.md", "references/workflows.md")

    # help and orientation
    s.check("--help", ["--help"], 0, contains("get", "list", "search"))
    s.check("get --help lists resources", ["get", "--help"], 0, contains("pokemon"))
    s.check("no arguments shows the home view", [], 0, contains("quick_start"))
    s.check(
        "cache stats counts seeded entries", ["cache", "stats"], 0, contains("total: 2")
    )

    # one record in every format, from the seeded cache
    get = ["get", "pokemon", "pikachu"]
    s.check("get pokemon (toon)", get, 0, contains("pokemon:", "name: pikachu"))
    s.check(
        "get pokemon --format table",
        [*get, "--format", "table"],
        0,
        contains("Pikachu", "Next steps"),
    )
    s.check("get pokemon --format json", [*get, "--format", "json"], 0, valid_json)

    # non-UTF-8 output, as on a redirected Windows stdout
    s.check(
        "table on cp1252 uses the ASCII arrow",
        [*get, "--format", "table"],
        0,
        contains("-> pokecli moves pikachu"),
        env=cp1252,
    )
    s.check(
        "table on cp1252 survives unencodable data",
        ["get", "pokemon", "glyphmon", "--format", "table"],
        0,
        env=cp1252,
    )
    s.check(
        "toon on cp1252 survives unencodable data",
        ["get", "pokemon", "glyphmon"],
        0,
        env=cp1252,
    )

    # task commands that read only the cached Pokemon
    s.check("moves", ["moves", "pikachu"], 0, contains("thunderbolt"))
    s.check(
        "can-learn answers yes with exit 0", ["can-learn", "pikachu", "thunderbolt"], 0
    )
    s.check("can-learn answers no with exit 1", ["can-learn", "pikachu", "fly"], 1)

    # invalid invocations exit 2, before any request
    s.check("unknown command", ["bogus"], 2)
    s.check("unknown resource", ["get", "pokemn", "pikachu"], 2)
    s.check("bad --format", [*get, "--format", "xml"], 2)
    s.check("bad --method", ["can-learn", "pikachu", "thunderbolt", "--method", "x"], 2)
    s.check("bad --game", ["moves", "pikachu", "--game", "notagame"], 2)

    # failures that exit 1
    s.check(
        "bad sprite --variant",
        ["sprite", "pikachu", "-o", "x.png", "--variant", "nope"],
        1,
    )
    s.check(
        "network failure is reported, not raised",
        ["get", "pokemon", "pikachu", "--no-cache"],
        1,
    )

    # skills install into the workspace
    s.check(
        "install --skills --local (claude)",
        ["install", "--skills", "--local"],
        0,
        wrote(*(f".claude/skills/pokecli/{p}" for p in skill)),
    )
    s.check(
        "install --skills --local --agent kiro",
        ["install", "--skills", "--local", "--agent", "kiro"],
        0,
        wrote(*(f".kiro/skills/pokecli/{p}" for p in skill)),
    )

    s.check("cache clear", ["cache", "clear"], 0)

    total = s.passed + len(s.failures)
    print(f"\n{s.passed}/{total} checks passed")
    if s.failures:
        print("Failed: " + ", ".join(s.failures))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
