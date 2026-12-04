"""Expected outcome of each synthetic file and whether it shows a real fall."""
EXPECTED = {
    "walk.csv": ("none", False),
    "sit_down.csv": ("none", False),
    "lie_in_bed.csv": ("none", False),
    "jump.csv": ("none", False),
    "stumble.csv": ("none", False),
    "run_stairs.csv": ("none", False),
    "fall_forward.csv": ("alarm", True),
    "fall_backward.csv": ("alarm", True),
    "fall_lateral.csv": ("alarm", True),
    "fall_no_freefall.csv": ("alarm", True),
    "fall_cancelled.csv": ("cancelled", True),
    "drop_device.csv": ("alarm", False),     # planted false alert
    "fall_then_move.csv": ("none", True),    # planted miss: motion after the fall
    "slow_slide.csv": ("none", True),        # planted miss: no impact
}
