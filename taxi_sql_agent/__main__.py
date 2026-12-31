"""Ask one question:  python -m taxi_sql_agent "Which borough had the most pickups?" """
import json
import sys

from .agent import ask
from .warehouse import from_env


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    out = ask(" ".join(sys.argv[1:]), from_env())
    print(out["answer"] or f"(no answer: {out['stop']})")
    if out["sql"]:
        print("\nSQL:\n" + out["sql"])
    if "--json" in sys.argv:
        print(json.dumps(out, indent=2, default=str))
    return 0 if out["stop"] == "submitted" else 1


if __name__ == "__main__":
    raise SystemExit(main())
