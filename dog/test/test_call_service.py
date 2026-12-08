"""Check CallService status transitions against a fake client."""

from types import SimpleNamespace

from dog.behaviours.call_service import CallService
from py_trees.common import Status
from rclpy.task import Future


class FakeClient:

    def __init__(self):
        self.ready = False
        self.future = Future()

    def service_is_ready(self):
        return self.ready

    def call_async(self, request):
        return self.future


def make_behaviour():
    behaviour = CallService('call', None, '/srv', None, is_ok=lambda response: response.ok)
    behaviour.client = FakeClient()
    behaviour.initialise()
    return behaviour


def test_succeeds_when_response_is_ok():
    behaviour = make_behaviour()
    assert behaviour.update() == Status.RUNNING  # service not available yet
    behaviour.client.ready = True
    assert behaviour.update() == Status.RUNNING  # call pending
    behaviour.client.future.set_result(SimpleNamespace(ok=True))
    assert behaviour.update() == Status.SUCCESS


def test_fails_when_response_is_not_ok():
    behaviour = make_behaviour()
    behaviour.client.ready = True
    behaviour.client.future.set_result(SimpleNamespace(ok=False))
    assert behaviour.update() == Status.FAILURE
