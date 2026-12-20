from pathlib import Path


def resolve_safe_path(workdir: Path, rel_path: str) -> Path:
    if not rel_path or rel_path.strip() == "":
        raise ValueError("path must be non-empty")
    root = workdir.resolve()
    candidate = (root / rel_path).resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError(f"path escapes workspace root: {rel_path}")
    return candidate


def read_file(
    workdir: Path,
    path: str,
    start_line: int = 1,
    end_line: int | None = None,
    max_lines: int = 250,
) -> tuple[bool, str]:
    try:
        target = resolve_safe_path(workdir, path)
    except ValueError as exc:
        return False, f"Error: {exc}"

    if not target.exists():
        return False, f"Error: file not found: {path}"
    if target.is_dir():
        return False, f"Error: path is a directory, not a file: {path}"

    try:
        raw = target.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return False, f"Error reading {path}: {exc}"

    lines = raw.splitlines()
    total = len(lines)
    if total == 0:
        return True, f"[{path}: empty file (0 lines)]"

    start = max(1, int(start_line))
    limit_end = start + max_lines - 1
    end = min(total, int(end_line) if end_line is not None else limit_end)
    if start > total:
        return False, f"Error: start_line {start} exceeds file length {total}"
    if end < start:
        return False, f"Error: end_line {end} < start_line {start}"

    out = [f"[{path} lines {start}-{end} of {total}]"]
    for idx in range(start, end + 1):
        out.append(f"{idx:>4}: {lines[idx - 1]}")
    if end < total:
        out.append(f"... ({total - end} more lines; pass start_line={end + 1} to continue)")
    return True, "\n".join(out)


def edit_file(
    workdir: Path,
    path: str,
    target: str,
    replacement: str,
    replace_all: bool = False,
) -> tuple[bool, str]:
    try:
        file_path = resolve_safe_path(workdir, path)
    except ValueError as exc:
        return False, f"Error: {exc}"

    if not file_path.exists():
        if target == "":
            try:
                file_path.parent.mkdir(parents=True, exist_ok=True)
                file_path.write_text(replacement, encoding="utf-8")
                return True, f"Created {path} ({len(replacement)} chars)"
            except OSError as exc:
                return False, f"Error creating {path}: {exc}"
        return False, f"Error: file not found: {path}"

    if file_path.is_dir():
        return False, f"Error: {path} is a directory"
    if target == "":
        return False, "Error: target cannot be empty when editing an existing file"

    try:
        content = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        return False, f"Error reading {path}: {exc}"

    count = content.count(target)
    if count == 0:
        return False, f"Error: target snippet not found in {path}"
    if count > 1 and not replace_all:
        return (
            False,
            f"Error: target snippet matched {count} times in {path}; provide more context or set replace_all=true",
        )

    updated = content.replace(target, replacement) if replace_all else content.replace(target, replacement, 1)
    try:
        file_path.write_text(updated, encoding="utf-8")
    except OSError as exc:
        return False, f"Error writing {path}: {exc}"

    replaced_n = count if replace_all else 1
    return True, f"Updated {path} ({replaced_n} replacement(s))"
