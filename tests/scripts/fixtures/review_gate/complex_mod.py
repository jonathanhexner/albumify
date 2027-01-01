"""Fixture: one function over complexity 10, one nested 4 deep, one elif chain, one with 5 parameters."""


def branchy(x):
    if x == 1:
        return 1
    if x == 2:
        return 2
    if x == 3:
        return 3
    if x == 4:
        return 4
    if x == 5:
        return 5
    if x == 6:
        return 6
    if x == 7:
        return 7
    if x == 8:
        return 8
    if x == 9:
        return 9
    if x == 10:
        return 10
    return 0


def deep(rows):
    for row in rows:
        if row:
            while row:
                if row > 3:
                    row -= 1
    return rows


def chain(x):
    if x == 1:
        return "a"
    elif x == 2:
        return "b"
    elif x == 3:
        return "c"
    elif x == 4:
        return "d"
    return "e"


def scoped(path):
    with open(path) as f:
        for line in f:
            if line:
                if line.strip():
                    return line
    return ""


def many(a, b, c, d, e):
    return a + b + c + d + e
