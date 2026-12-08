"""Behaviour that converts one blackboard value into another."""

import py_trees


class Convert(py_trees.behaviour.Behaviour):
    """Write `fn(source_key value)` to `target_key`, then succeed."""

    def __init__(self, name, source_key, target_key, fn):
        super().__init__(name)
        self.source_key = source_key
        self.target_key = target_key
        self.fn = fn
        self.blackboard = self.attach_blackboard_client(name)
        self.blackboard.register_key(source_key, access=py_trees.common.Access.READ)
        self.blackboard.register_key(target_key, access=py_trees.common.Access.WRITE)

    def update(self):
        value = self.fn(self.blackboard.get(self.source_key))
        self.blackboard.set(self.target_key, value)
        return py_trees.common.Status.SUCCESS
