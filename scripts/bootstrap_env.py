#!/usr/bin/env python3
"""Create .env from .env.example and replace the placeholder API key.

The generated file is only a local convenience: it is ignored by Git and is
never included in source archives.  Running the command again is safe and
leaves an existing, customized .env untouched.
"""

from __future__ import annotations

import argparse
import secrets
from pathlib import Path

PLACEHOLDER_LINE = "RELAY_API_KEYS=your-master-key"


def _replace_placeholder(text: str) -> str | None:
    """Return text with a fresh key, or None when no placeholder is present."""
    lines = text.splitlines(keepends=True)
    for index, line in enumerate(lines):
        body = line.rstrip("\r\n")
        ending = line[len(body):]
        if body.strip() == PLACEHOLDER_LINE:
            lines[index] = (
                f"RELAY_API_KEYS={secrets.token_hex(32)}{ending or chr(10)}"
            )
            return "".join(lines)
    return None


def bootstrap(root: Path) -> tuple[Path, bool]:
    """Ensure ``root/.env`` exists and has a non-placeholder API key.

    Returns ``(path, changed)``.  An existing non-placeholder file is never
    modified, so locally stored tokens and settings remain intact.
    """
    example = root / ".env.example"
    target = root / ".env"
    if not example.is_file():
        raise FileNotFoundError(f"没有找到环境变量模板: {example}")

    if target.exists():
        original = target.read_text(encoding="utf-8")
        updated = _replace_placeholder(original)
        if updated is None:
            return target, False
        target.write_text(updated, encoding="utf-8")
    else:
        template = example.read_text(encoding="utf-8")
        updated = _replace_placeholder(template)
        if updated is None:
            raise ValueError(
                "模板中没有找到 RELAY_API_KEYS=your-master-key，"
                "请手动复制 .env.example 为 .env 并设置 API Key"
            )
        target.write_text(updated, encoding="utf-8")

    try:
        target.chmod(0o600)
    except OSError:
        # chmod is best-effort on platforms without POSIX permissions.
        pass
    return target, True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="包含 .env.example 的项目根目录（默认: 本脚本的上一级目录）",
    )
    args = parser.parse_args()
    try:
        path, changed = bootstrap(args.root.resolve())
    except (OSError, ValueError) as exc:
        raise SystemExit(f"初始化 .env 失败: {exc}") from exc

    if changed:
        print(f"已生成 {path}，并写入随机 RELAY_API_KEYS（文件权限 600）。")
    else:
        print(f"{path} 已存在且已配置 API Key，未做修改。")
    print("请检查 .env 中的 TRAE_AUTH_URL、TRAE_PUBLIC_BASE_URL 等配置，然后启动服务。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
