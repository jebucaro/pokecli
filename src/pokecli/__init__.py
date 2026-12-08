from pokecli._stdio import make_output_safe
from pokecli.main import app


def main() -> None:
    make_output_safe()
    app()
