"""SC-004: sign-in stays under 2 seconds for 95% while 1,000 people in 100 customers are signed in.

Everyone signs in once, keeps working, and signs in again every few minutes. See README.md.
"""

import json
import os
from itertools import cycle

from locust import HttpUser, between, events, task

from tests.factories import PASSWORD

with open(os.environ["LOAD_PEOPLE"], encoding="utf-8") as file:
    PEOPLE = cycle(json.load(file))


class Staff(HttpUser):
    wait_time = between(5, 15)

    def on_start(self) -> None:
        self.slug, self.username = next(PEOPLE)
        host = f"{self.slug}.erp.test"
        self.client.headers.update({"Host": host, "Origin": f"http://{host}"})
        self.sign_in()

    def sign_in(self) -> None:
        body = {"identifier": self.username, "password": PASSWORD}
        self.client.post("/api/v1/auth/sign-in", json=body, name="sign in")

    @task(20)
    def work(self) -> None:
        self.client.get("/api/v1/me", name="me")
        self.client.get("/api/v1/schools", name="schools")

    @task(1)
    def sign_in_again(self) -> None:
        self.client.post("/api/v1/auth/sign-out", name="sign out")
        self.sign_in()


@events.quitting.add_listener
def check(environment, **_kwargs) -> None:
    sign_in = environment.stats.get("sign in", "POST")
    slowest = sign_in.get_response_time_percentile(0.95)
    failures = environment.stats.total.num_failures
    print(f"sign-ins: {sign_in.num_requests}, 95% within {slowest} ms, failures: {failures}")
    environment.process_exit_code = 0 if failures == 0 and slowest < 2000 else 1
