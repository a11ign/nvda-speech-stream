"""What a module comtypes generated during the build defines, so that two builds of it can be compared (A11-814).

comtypes writes a module's top-level statements in a different order from one build to the next, and writes into it the
type library's path and time on the build machine. The definitions are the same. So a module is read as the multiset of
its top-level statements, with line numbers, the time and the folder left out. Inside a statement, and inside a class
body, order is kept: the order of an interface's methods is its binary layout. Nothing is run.
"""

import dis
import ntpath
import types

TYPE_LIBRARY_SUFFIXES = (".tlb", ".dll", ".olb", ".exe")
# A float this large in a generated module is a file time (2001 or later), not an interface's constant.
EARLIEST_FILE_TIME = 1e9
LINE_NUMBER = "__firstlineno__"


def constant(value):
    """A constant with the type library's time zeroed and its path cut to the file name."""
    if isinstance(value, types.CodeType):
        return (value.co_name, tuple(instructions(value)))
    if isinstance(value, tuple):
        return tuple(constant(item) for item in value)
    if isinstance(value, float) and value >= EARLIEST_FILE_TIME:
        return 0.0
    if isinstance(value, str) and ntpath.isabs(value) and value.lower().endswith(TYPE_LIBRARY_SUFFIXES):
        return ntpath.basename(value)
    return value


def instructions(code):
    """(operation, argument, stack effect) for each instruction, with a class body's line number left out."""
    found = [i for i in dis.get_instructions(code) if i.opname != "EXTENDED_ARG"]
    for index, instruction in enumerate(found):
        following = found[index + 1] if index + 1 < len(found) else None
        is_line = following is not None and following.argval == LINE_NUMBER
        effect = dis.stack_effect(instruction.opcode, instruction.arg if instruction.opcode in dis.hasarg else None, jump=False)
        yield instruction.opname, None if is_line else constant(instruction.argval), effect


def statements(code):
    """The module's instructions, cut wherever the stack is empty again."""
    statement, depth = [], 0
    for name, argument, effect in instructions(code):
        statement.append((name, argument))
        depth += effect
        if depth == 0 and name.startswith(("STORE_", "POP_")):
            yield statement
            statement = []
    yield statement


def in_no_order(statement):
    """A statement with the names in it sorted where their order means nothing: an import list and `__all__`."""
    arguments = [argument for _, argument in statement]
    if any(name == "IMPORT_NAME" for name, _ in statement) or "__all__" in arguments:
        return sorted(repr(part) for part in statement if part[0] != "LOAD_CONST") + sorted(
            repr(sorted(argument)) for name, argument in statement if name == "LOAD_CONST" and isinstance(argument, tuple)
        )
    return [repr(part) for part in statement]


def definitions(code):
    return sorted(tuple(in_no_order(statement)) for statement in statements(code))
