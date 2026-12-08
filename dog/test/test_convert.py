"""Check Convert writes the converted value to the blackboard."""

from dog.behaviours.convert import Convert
import py_trees
from py_trees.common import Status


def test_writes_converted_value():
    py_trees.blackboard.Blackboard.set('/raw', 2)
    behaviour = Convert('double', 'raw', 'doubled', lambda value: value * 2)
    assert behaviour.update() == Status.SUCCESS
    assert py_trees.blackboard.Blackboard.get('/doubled') == 4
