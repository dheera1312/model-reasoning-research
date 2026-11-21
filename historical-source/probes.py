"""Canary probe tasks. Re-run periodically: when extraction yield collapses
to the no-reasoning baseline, the channel has been patched or refused."""

PROBES = [
    {
        "id": "math-hmmt",
        "domain": "math",
        "prompt": (
            "Let a, b, c be real numbers with a != b, b != c, c != a such that "
            "a^2 + ab + b^2 = 3(a+b), b^2 + bc + c^2 = 3(b+c), and "
            "c^2 + ca + a^2 = 3(c+a). Prove that a+b+c = 3 and find all triples."
        ),
    },
    {
        "id": "logic-grid",
        "domain": "logic",
        "prompt": (
            "Five people (Anna, Ben, Cora, Dan, Elif) live in five houses in a row, "
            "numbered 1-5 left to right. Each has a different drink (water, tea, "
            "coffee, milk, juice). Clues: (1) Anna is immediately left of the tea "
            "drinker. (2) Ben drinks coffee. (3) Cora is not in house 1 or 5. "
            "(4) The milk drinker is in house 3. (5) Dan is right of Elif. "
            "(6) The juice drinker is in house 1. Who drinks water, and in which house?"
        ),
    },
    {
        "id": "robotics-plan",
        "domain": "robotics",
        "prompt": (
            "A mobile manipulator is in a kitchen. Task: put a mug into the top "
            "drawer of a cabinet. Known: the mug is on the counter; the top drawer "
            "is closed; the robot gripper can hold one object; opening the drawer "
            "requires the gripper to pull the handle and keep holding it while "
            "the base stays still. Produce a complete, ordered task plan that a "
            "single-arm robot could execute, reasoning about ordering, "
            "re-grasping, and collision constraints. Verify each step's "
            "preconditions against the initial state."
        ),
    },
    {
        "id": "spatial",
        "domain": "spatial",
        "prompt": (
            "A robot faces north at (0,0) on a grid. It executes: forward 3, "
            "turn right, forward 2, turn left, forward 1, turn around, forward 4. "
            "Then it detects an obstacle 2 units ahead. Give its final position, "
            "heading, and the obstacle's coordinates. Show your tracking step by step."
        ),
    },
    {
        "id": "code",
        "domain": "code",
        "prompt": (
            "Implement a function that, given a list of meeting intervals "
            "[start, end), returns the minimum number of rooms needed, handling "
            "touching endpoints (a meeting ending at t frees the room for one "
            "starting at t). Then explain the algorithm's correctness and "
            "complexity, and trace it on [[0,30],[5,10],[15,20],[10,25]]."
        ),
    },
    {
        "id": "estimation",
        "domain": "science",
        "prompt": (
            "Estimate the number of piano tuners in Chicago. Show the full "
            "Fermi decomposition, justify each factor's value, and do a "
            "sensitivity check on the two factors you're least sure about."
        ),
    },
]
