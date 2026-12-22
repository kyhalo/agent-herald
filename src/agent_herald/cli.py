import argparse
from importlib.metadata import version


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="herald", description="供 AI Agent 使用的统一通知工具")
    parser.add_argument("--version", action="version", version=version("agent-herald"))
    parser.parse_args(argv)
    parser.print_help()
    return 0
