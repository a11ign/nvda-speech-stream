"""What a module comtypes generated during the build defines, so that two builds of it can be compared (A11-814).

comtypes writes a module's top-level statements in a different order from one build to the next, and writes into it the
type library's path and time on the build machine. The definitions are the same. So a module is read as the multiset of
its top-level statements, with line numbers, the time and the folder left out. Inside a statement, and inside a class
body, order is kept: the order of an interface's methods is its binary layout. Nothing is run.
"""

import dis
import ntpath
import types

LINE_NUMBER = "__firstlineno__"


def constant(value):
    """A constant in a form that compares across builds: a code object by what it does."""
    if isinstance(value, types.CodeType):
        signature = (value.co_argcount, value.co_posonlyargcount, value.co_kwonlyargcount, value.co_flags)
        parameters = value.co_varnames[: value.co_argcount + value.co_kwonlyargcount + 2]
        return (value.co_name, signature, parameters, tuple((name, argument) for name, argument, _, _ in instructions(value)))
    if isinstance(value, tuple):
        return tuple(constant(item) for item in value)
    return value


def instructions(code):
    """(operation, argument, stack effect, jump target or 0) for each instruction.

    A jump's argument is its distance, so that it does not depend on where the statement stands. A class body's line
    number is left out.
    """
    found = [i for i in dis.get_instructions(code) if i.opname != "EXTENDED_ARG"]
    for index, instruction in enumerate(found):
        following = found[index + 1] if index + 1 < len(found) else None
        argument, target = instruction.argval, 0
        if instruction.opcode in dis.hasjrel or instruction.opcode in dis.hasjabs:
            argument, target = instruction.argval - instruction.offset, instruction.argval
        elif following is not None and following.argval == LINE_NUMBER:
            argument = None
        effect = dis.stack_effect(instruction.opcode, instruction.arg if instruction.opcode in dis.hasarg else None, jump=False)
        yield instruction.opname, constant(argument), effect, (target, instruction.offset)


def statements(code):
    """The module's instructions, cut wherever the stack is empty again and no jump is still open: an `if` stays whole."""
    statement, depth, open_until = [], 0, 0
    for name, argument, effect, (target, offset) in instructions(code):
        if name == "RESUME":  # opens the module, not the statement that happens to come first
            continue
        if statement and depth == 0 and offset >= open_until and statement[-1][0].startswith(("STORE_", "POP_")):
            yield statement
            statement = []
        statement.append((name, argument))
        depth += effect
        open_until = max(open_until, target)
    yield statement


def imports_in_no_order(statement):
    """Each `from m import a, b as c` in the statement, with its names, and what each is stored as, in sorted order.

    The level, the module and the statement around the import keep their places.
    """
    parts, index = list(statement), 0
    while index < len(parts):
        name, argument = parts[index]
        index += 1
        if name != "IMPORT_NAME":
            continue
        listed, names = parts[index - 2]
        if isinstance(names, tuple):
            parts[index - 2] = (listed, tuple(sorted(names)))
        end = index
        while end + 1 < len(parts) and parts[end][0] == "IMPORT_FROM":
            end += 2
        pairs = sorted((parts[i : i + 2] for i in range(index, end, 2)), key=repr)
        parts[index:end] = [part for pair in pairs for part in pair]
        index = end
    return parts


def in_no_order(statement):
    """A statement with the names in it sorted where their order means nothing: import lists and `__all__`."""
    if statement[-1] == ("STORE_NAME", "__all__"):
        return sorted(repr((name, sorted(value) if isinstance(value, tuple) else value)) for name, value in statement)
    return [repr(part) for part in imports_in_no_order(statement)]


def without_build_machine(statement):
    """The two things comtypes writes from the build machine, and only those.

    `_check_version(version, time)` loses the type library's file time, and `typelib_path = path` keeps the file name.
    """
    checks_version = ("LOAD_NAME", "_check_version") in statement
    sets_path = statement[-1:] == [("STORE_NAME", "typelib_path")]
    for name, value in statement:
        if checks_version and isinstance(value, float):
            value = 0.0
        elif sets_path and name == "LOAD_CONST" and isinstance(value, str):
            value = ntpath.basename(value)
        yield name, value


def definitions(code):
    return sorted(tuple(in_no_order(list(without_build_machine(statement)))) for statement in statements(code))
