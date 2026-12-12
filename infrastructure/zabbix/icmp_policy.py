# -*- coding: utf-8 -*-
"""سیاست متمرکز اجرای ICMP در ناوگان."""


class IcmpPolicy:
    def __init__(self, monitoring):
        if not isinstance(monitoring, dict):
            raise ValueError("Monitoring configuration is required.")

        packets = monitoring.get("icmp_packets")
        if (
            isinstance(packets, bool)
            or not isinstance(packets, int)
            or packets != 10
        ):
            raise ValueError(
                "monitoring.icmp_packets must be exactly 10."
            )

        interval = monitoring.get("icmp_interval")
        if interval != "1m":
            raise ValueError(
                "monitoring.icmp_interval must remain 1m."
            )

        self.packets = packets
        self.interval = interval

    def key(self, target=None, check="icmpping"):
        if check not in ("icmpping", "icmppingloss", "icmppingsec"):
            raise ValueError("Unsupported ICMP check.")

        if target is None or not str(target).strip():
            return "%s[,%d]" % (check, self.packets)

        target = str(target).strip()
        if any(char in target for char in "[],"):
            raise ValueError("Invalid ICMP target.")

        return "%s[%s,%d]" % (check, target, self.packets)
