# -*- coding: utf-8 -*-
"""تشخیص ناپایداری شدید شبکه از نمونه‌های متوالی ICMP loss."""


def analyze_network_instability(samples, window_size=5, min_transitions=3):
    """
    نمونه‌ها باید به ترتیب زمانی صعودی باشند.
    تغییر بین هر سه وضعیت معتبر شمرده می‌شود.
    نمونه نامعتبر زنجیره تغییر وضعیت را قطع می‌کند.
    """
    window = list(samples or [])[-int(window_size):]
    states = []

    for sample in window:
        value = sample.get("value") if isinstance(sample, dict) else sample[1]
        try:
            loss = float(value)
        except (TypeError, ValueError):
            states.append(None)
            continue

        if not 0 <= loss <= 100:
            states.append(None)
        elif loss <= 2:
            states.append("connected")
        elif loss > 98:
            states.append("disconnected")
        else:
            states.append("unstable")

    transitions = 0
    for previous, current in zip(states, states[1:]):
        if (
            previous is not None
            and current is not None
            and previous != current
        ):
            transitions += 1

    severe = (
        len(window) == int(window_size)
        and transitions >= int(min_transitions)
    )

    clocks = []
    for sample in window:
        if isinstance(sample, dict):
            clock = sample.get("clock")
        else:
            clock = sample[0]
        try:
            clocks.append(int(clock))
        except (TypeError, ValueError, IndexError):
            pass

    return {
        "severe": severe,
        "transitions": transitions,
        "sample_count": len(window),
        "window_size": int(window_size),
        "start_clock": clocks[0] if clocks else None,
        "end_clock": clocks[-1] if clocks else None,
    }
