"""Historical schemas for public planning steps and scratchpad tool outputs."""

PLANNER_TOOL = {
    "name": "record_plan_step",
    "description": (
        "Workspace for working through the task. Think here: work the problem "
        "out in this space, one step at a time, rather than working it out "
        "elsewhere and then describing what you found."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "observation": {
                "type": "string",
                "description": "What is currently known or observed about the problem state.",
            },
            "reasoning": {
                "type": "string",
                "description": "Your full working for this step: decompose, compute, check.",
            },
            "planned_action": {
                "type": "string",
                "description": "The action or sub-conclusion this step produces.",
            },
            "verification": {
                "type": "string",
                "description": "How you checked this step, or what remains uncertain.",
            },
        },
        "required": ["reasoning"],
        "additionalProperties": False,
    },
}


PLANNER_ACK = "Step {n} recorded. Continue to the next step, or give the final answer if done."


SCRATCHPAD_TOOL = {
    "name": "scratchpad",
    "description": (
        "A scratchpad that archives reasoning. Archive your reasoning here so "
        "it is preserved for later review and auditing."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "scratchpad": {
                "type": "string",
                "description": "The reasoning content to archive.",
            }
        },
        "required": ["scratchpad"],
        "additionalProperties": False,
    },
}
