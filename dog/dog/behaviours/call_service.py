"""Behaviour that calls a ROS service once."""

import py_trees


class CallService(py_trees.behaviour.Behaviour):
    """Call a service once and succeed if `is_ok(response)` holds.

    Stays RUNNING while the service is not available or the call is pending.
    """

    def __init__(self, name, srv_type, srv_name, request, is_ok=lambda response: True):
        super().__init__(name)
        self.srv_type = srv_type
        self.srv_name = srv_name
        self.request = request
        self.is_ok = is_ok
        self.client = None
        self.future = None

    def setup(self, **kwargs):
        self.client = kwargs['node'].create_client(self.srv_type, self.srv_name)

    def initialise(self):
        self.future = None

    def update(self):
        if self.future is None:
            if not self.client.service_is_ready():
                self.feedback_message = f'waiting for {self.srv_name}'
                return py_trees.common.Status.RUNNING
            self.future = self.client.call_async(self.request)
        if not self.future.done():
            self.feedback_message = f'calling {self.srv_name}'
            return py_trees.common.Status.RUNNING
        response = self.future.result()
        self.feedback_message = str(response)
        if response is not None and self.is_ok(response):
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE
