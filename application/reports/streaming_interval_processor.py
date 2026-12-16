# -*- coding: utf-8 -*-
"""پردازش افزایشی تاریخچه یک Item به بازه‌های وضعیت."""

from application.reports.interval_builder import (
    REPORT_TIMEOUT,
    duration_text,
    format_time,
    resolve_item_status,
)


class StreamingIntervalProcessor:
    """پردازش ترتیبی قطعه‌های History با حفظ State بین قطعه‌ها."""

    VALID_STATUSES = (
        "healthy",
        "problem",
        "unstable",
        "disconnected",
        "monitoring_error",
    )

    STATUS_LABELS = {
        "healthy": "سالم",
        "problem": "دارای مشکل",
        "unknown": "نامشخص",
        "unstable": "ناپایدار",
        "disconnected": "قطع ارتباط",
        "monitoring_error": "خطای پایش",
    }

    EQUIPMENT_LABELS = {
        "router": "روتر",
        "nvr": "NVR",
        "camera": "دوربین",
        "wifi": "Wi-Fi",
        "overall": "سلامت کلی",
    }

    FAILURE_LABELS = {
        "recovered": "رفع‌شده",
        "ongoing": "ادامه‌دار",
        "data_lost": "قطع داده",
        "": "-",
    }

    def __init__(
        self,
        item,
        equipment,
        label,
        start,
        end,
        baseline=None,
        confirm_samples=1,
        status_resolver=None,
    ):
        self.item = dict(item)
        self.item_id = str(item["itemid"])
        self.equipment = equipment
        self.label = label
        self.start = int(start)
        self.end = int(end)

        if self.end < self.start:
            raise ValueError("Interval end cannot be before start.")

        self.confirm_samples = max(1, int(confirm_samples))
        self.status_resolver = status_resolver

        self.previous_clock = None
        self.current_status = None
        self.segment_start = self.start
        self.carried_active = False

        self.candidate_status = None
        self.candidate_start = None
        self.candidate_count = 0

        self.last_received_key = None
        self.finished = False

        self._pending_segments = []
        self._ready_rows = []
        self._segment_count = 0

        previous = (baseline or {}).get(self.item_id)
        if previous:
            baseline_clock = int(previous[0])
            if 0 <= self.start - baseline_clock <= REPORT_TIMEOUT:
                status = self._resolve(previous[1])
                if status in self.VALID_STATUSES:
                    self.current_status = status
                    self.previous_clock = baseline_clock
                    self.carried_active = status == "problem"

    def _resolve(self, value):
        return resolve_item_status(
            value,
            self.equipment,
            self.status_resolver,
        )

    def _append_segment(self, segment_end, status, carried=False):
        if segment_end <= self.segment_start:
            return

        self._pending_segments.append({
            "start": self.segment_start,
            "end": int(segment_end),
            "status": status,
            "carried_from_before": bool(carried),
            "index": self._segment_count,
        })
        self._segment_count += 1

    def _make_row(self, segment, next_status):
        status = segment["status"]

        if status != "problem":
            failure_state = ""
        elif next_status == "healthy":
            failure_state = "recovered"
        elif next_status in (None, "problem"):
            failure_state = "ongoing"
        elif (
            segment["end"] == self.end
            and self.previous_clock is not None
            and self.end - self.previous_clock <= REPORT_TIMEOUT
        ):
            failure_state = "ongoing"
        else:
            failure_state = "data_lost"

        duration = segment["end"] - segment["start"]
        initial_failure = (
            segment["index"] == 0
            and status == "problem"
            and not segment["carried_from_before"]
        )

        return {
            "itemid": self.item_id,
            "vehicle_id": str(self.item.get("_vehicle_id", "")),
            "vehicle_name": self.item.get("_vehicle_name", ""),
            "equipment": self.equipment,
            "equipment_label": self.EQUIPMENT_LABELS.get(
                self.equipment, self.equipment
            ),
            "check": self.label,
            "status": status,
            "status_label": self.STATUS_LABELS[status],
            "start": segment["start"],
            "end": segment["end"],
            "start_text": format_time(segment["start"]),
            "end_text": format_time(segment["end"]),
            "duration_seconds": duration,
            "duration_text": duration_text(duration),
            "start_estimated": (
                initial_failure or segment["carried_from_before"]
            ),
            "failure_state": failure_state,
            "failure_state_label": self.FAILURE_LABELS.get(
                failure_state, "-"
            ),
            "initial_failure": initial_failure,
            "initial_failure_time": (
                segment["start"] if initial_failure else None
            ),
            "carried_from_before": segment["carried_from_before"],
        }

    def _flush_pending(self, next_status):
        for segment in self._pending_segments:
            self._ready_rows.append(
                self._make_row(segment, next_status)
            )
        self._pending_segments = []

    def _reset_candidate(self):
        self.candidate_status = None
        self.candidate_start = None
        self.candidate_count = 0

    def _confirm_without_current(self, status, clock):
        if self.candidate_status == status:
            self.candidate_count += 1
        else:
            self.candidate_status = status
            self.candidate_start = clock
            self.candidate_count = 1

        if self.candidate_count < self.confirm_samples:
            return

        if self._segment_count == 0:
            # پیش از اولین نمونه معتبر، بازه unknown مصنوعی نساز.
            self.segment_start = self.candidate_start
        else:
            self._append_segment(self.candidate_start, "unknown")
            # وضعیت جدید، وضعیت بعدی بازه‌های معلق را مشخص می‌کند.
            self._flush_pending(status)

        self.current_status = status
        self.segment_start = self.candidate_start
        self.carried_active = False
        self._reset_candidate()

    def _process_sample(self, clock, value):
        if self.previous_clock is not None:
            if clock - self.previous_clock > REPORT_TIMEOUT:
                valid_end = min(
                    self.end,
                    self.previous_clock + REPORT_TIMEOUT + 1,
                )

                self._append_segment(
                    valid_end,
                    self.current_status or self._resolve(None),
                    self.carried_active and self.current_status == "problem",
                )

                if valid_end < clock:
                    gap_end = min(clock, self.end)
                    if gap_end > valid_end:
                        self.segment_start = valid_end
                        self._append_segment(
                            gap_end,
                            self._resolve(None),
                        )

                self.current_status = None
                self.segment_start = clock
                self.carried_active = False
                self._reset_candidate()

        new_status = self._resolve(value)

        if new_status == "unknown":
            self._reset_candidate()
            self.previous_clock = clock
            return

        if self.current_status is None:
            self._confirm_without_current(new_status, clock)

        elif new_status == self.current_status:
            self._reset_candidate()

        else:
            if self.candidate_status == new_status:
                self.candidate_count += 1
            else:
                self.candidate_status = new_status
                self.candidate_start = clock
                self.candidate_count = 1

            if self.candidate_count >= self.confirm_samples:
                self._append_segment(
                    self.candidate_start,
                    self.current_status,
                    self.carried_active and self.current_status == "problem",
                )
                # وضعیت تأییدشده جدید، وضعیت بعدی Segment قبلی است.
                self._flush_pending(new_status)

                self.current_status = new_status
                self.segment_start = self.candidate_start
                self.carried_active = False
                self._reset_candidate()

        self.previous_clock = clock

    @staticmethod
    def _record_pair(record):
        if isinstance(record, dict):
            return int(record["clock"]), str(record["value"])
        clock, value = record
        return int(clock), str(value)

    def feed(self, records):
        """پردازش قطعه مرتب‌شده؛ خروجی شامل ردیف‌های نهایی‌شده است."""
        if self.finished:
            raise RuntimeError("Cannot feed a finished interval processor.")

        for record in records:
            clock, value = self._record_pair(record)

            if not self.start <= clock < self.end:
                continue

            key = (clock, value)

            if self.last_received_key is not None:
                if key == self.last_received_key:
                    continue
                if key < self.last_received_key:
                    raise ValueError(
                        "History chunks must be globally time ordered."
                    )

            self.last_received_key = key
            self._process_sample(clock, value)

        return self.drain()

    def drain(self):
        """تحویل ردیف‌های نهایی‌شده بدون نگهداری خروجی تحویل‌شده."""
        rows = self._ready_rows
        self._ready_rows = []
        return rows

    def finish(self, end=None):
        """بستن آخرین بازه‌ها و نهایی‌سازی وضعیت خرابی‌های معلق."""
        if self.finished:
            return self.drain()

        if end is not None and int(end) != self.end:
            raise ValueError("Finish boundary must match configured end.")

        if self.current_status is not None:
            # بازه‌های قبلی، وضعیت جاری را به‌عنوان وضعیت بعدی می‌بینند.
            self._flush_pending(self.current_status)

        if self.previous_clock is None:
            valid_end = self.end
        else:
            valid_end = min(
                self.end,
                self.previous_clock + REPORT_TIMEOUT + 1,
            )

        self._append_segment(
            valid_end,
            self.current_status or self._resolve(None),
            self.carried_active and self.current_status == "problem",
        )

        if valid_end < self.end:
            self.segment_start = valid_end
            self._append_segment(self.end, self._resolve(None))

        # مشابه _next_confirmed_status: unknown بعدی وضعیت تأییدشده نیست.
        self._flush_pending(None)
        self.finished = True
        return self.drain()
