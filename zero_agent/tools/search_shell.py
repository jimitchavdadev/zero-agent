import os
import re
import subprocess
from pathlib import Path

from zero_agent.tools.fs_tools import resolve_safe_path

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "target", ".agents"}


def search_workspace(
    workdir: Path,
    pattern: str,
    path: str = ".",
    max_matches: int = 60,
) -> tuple[bool, str]:
    try:
        base = resolve_safe_path(workdir, path)
    except ValueError as exc:
        return False, f"Error: {exc}"

    if not base.exists():
        return False, f"Error: search path does not exist: {path}"

    try:
        regex = re.compile(pattern)
    except re.error as exc:
        return False, f"Error: invalid regex '{pattern}': {exc}"

    root = workdir.resolve()
    files: list[Path] = []
    if base.is_file():
        files.append(base)
    else:
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for fn in sorted(filenames):
                files.append(Path(dirpath) / fn)

    matches: list[str] = []
    for fp in files:
        try:
            if fp.stat().st_size > 1_000_000:
                continue
            text = fp.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        rel = fp.resolve().relative_to(root)
        for line_no, line in enumerate(text.splitlines(), 1):
            if regex.search(line):
                snippet = line[:200] + ("..." if len(line) > 200 else "")
                matches.append(f"{rel}:{line_no}: {snippet}")
                if len(matches) >= max_matches:
                    matches.append(f"... (truncated at {max_matches} matches)")
                    return True, "\n".join(matches)

    if not matches:
        return True, f"No matches for /{pattern}/ in {path}"
    return True, "\n".join(matches)


def run_shell(
    workdir: Path,
    command: str,
    timeout_sec: int = 15,
    max_output_chars: int = 6000,
) -> tuple[bool, str]:
    if not command or not command.strip():
        return False, "Error: command cannot be empty"
    timeout_sec = max(1, min(int(timeout_sec), 120))
    try:
        proc = subprocess.run(
            command,
            shell=True,
            cwd=str(workdir.resolve()),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        err = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
        return False, f"Error: command timed out after {timeout_sec}s\nstdout:\n{out[:1000]}\nstderr:\n{err[:1000]}"
    except OSError as exc:
        return False, f"Error executing shell command: {exc}"

    combined = []
    if proc.stdout:
        combined.append(f"stdout:\n{proc.stdout.rstrip()}")
    if proc.stderr:
        combined.append(f"stderr:\n{proc.stderr.rstrip()}")
    body = "\n".join(combined) if combined else "(no output)"
    if len(body) > max_output_chars:
        half = max_output_chars // 2
        body = body[:half] + f"\n... [truncated {len(body) - max_output_chars} chars] ...\n" + body[-half:]

    ok = proc.returncode == 0
    return ok, f"exit_code={proc.returncode}\n{body}"
