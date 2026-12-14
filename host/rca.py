"""RCA client. Share the existing USB wire protocol and converters."""

import runpy
import sys
import argparse
from protocol import Link


def main():
    commands = ("terminal", "image", "video", "benchmark", "status")
    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        raise SystemExit(
            "usage: rca.py {terminal,image,video,benchmark,status} [options]"
        )
    command = sys.argv.pop(1)
    if command == "status":
        parser = argparse.ArgumentParser()
        parser.add_argument("--port", required=True)
        args = parser.parse_args()
        link = Link(args.port)
        try:
            print(link.call(1).decode())
            print(link.call(3).decode())
            print(link.call(24).decode())
        finally:
            link.close()
        return
    if command == "benchmark":
        if "--output" not in sys.argv:
            sys.argv.extend(["--output", "benchmarks/rca-repeat"])
        if "--target" not in sys.argv:
            sys.argv.append("--target")
    runpy.run_module("vga_" + command, run_name="__main__")


if __name__ == "__main__":
    main()
