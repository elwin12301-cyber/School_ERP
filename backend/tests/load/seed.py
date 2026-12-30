"""Creates 100 customers with 10 staff each in the test database, for locustfile.py."""

import json
import sys

from tests.conftest import create_app  # sets the test environment before anything else loads
from tests.factories import Mailbox, World


def main(path: str) -> None:
    world = World(create_app(), Mailbox())
    people = []
    for _ in range(100):
        org = world.org()
        people += [(org.slug, org.person("teacher", 0).username) for _ in range(10)]
    world.close()
    with open(path, "w", encoding="utf-8") as file:
        json.dump(people, file)
    print(f"{len(people)} people in 100 organizations")


if __name__ == "__main__":
    main(sys.argv[1])
