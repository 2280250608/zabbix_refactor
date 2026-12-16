# -*- coding: utf-8 -*-
"""هماهنگ‌سازی پردازش افزایشی تاریخچه چند Item."""

from application.health.network_instability import analyze_network_instability
from application.reports.streaming_interval_processor import (
    StreamingIntervalProcessor,
)


class StreamingReportProcessor:
    """توزیع قطعه‌های History بین پردازشگرهای مستقل Itemها."""

    SUPPORTED_HISTORY_TYPES = (0, 3)

    def __init__(
        self,
        report_repository,
        items,
        start,
        end,
        baselines=None,
        confirm_samples=1,
        status_resolver_for_item=None,
        window_seconds=None,
        limit=None,
    ):
        self.report_repository = report_repository
        self.start = int(start)
        self.end = int(end)

        if self.end < self.start:
            raise ValueError("Report end cannot be before start.")

        self.baselines = baselines or {}
        self.confirm_samples = confirm_samples
        self.status_resolver_for_item = status_resolver_for_item
        self.window_seconds = window_seconds
        self.limit = limit

        self.items_by_id = {}
        self.items_by_type = {}
        self.last_data_clocks = {}
        self.has_valid_lastclock = {}
        self.history_record_count = 0
        self.severe_samples_by_item = {}
        self.active_severe_events = {}
        self.severe_network_events = {}

        for item in items:
            item_id = str(item.get("itemid", "")).strip()
            if not item_id or not item_id.isdigit():
                raise ValueError("Item contains an invalid itemid.")

            history_type = int(item.get("value_type", 3))
            if history_type not in self.SUPPORTED_HISTORY_TYPES:
                continue

            self.items_by_id[item_id] = item
            self.items_by_type.setdefault(history_type, []).append(item_id)

            try:
                lastclock = int(item.get("lastclock") or 0)
            except (TypeError, ValueError):
                lastclock = 0

            baseline = self.baselines.get(item_id)
            baseline_clock = int(baseline[0]) if baseline else 0

            # lastclock معتبر زبیکس دقیقاً مانند مسیر قبلی اولویت دارد.
            self.has_valid_lastclock[item_id] = lastclock > 0
            self.last_data_clocks[item_id] = (
                lastclock if lastclock > 0 else baseline_clock
            )

    def _create_processors(self):
        processors = {}

        for item_id, item in self.items_by_id.items():
            resolver = None
            if self.status_resolver_for_item is not None:
                resolver = self.status_resolver_for_item(item)

            processors[item_id] = StreamingIntervalProcessor(
                item=item,
                equipment=item["_equipment"],
                label=item["_check_label"],
                start=self.start,
                end=self.end,
                baseline=(
                    {item_id: self.baselines[item_id]}
                    if item_id in self.baselines else {}
                ),
                confirm_samples=self.confirm_samples,
                status_resolver=resolver,
            )

        return processors

    def _close_severe_event(self, item_id):
        event = self.active_severe_events.pop(item_id, None)
        if event is not None:
            self.severe_network_events.setdefault(item_id, []).append(event)

    @staticmethod
    def _severe_network_state(value):
        try:
            loss = float(value)
        except (TypeError, ValueError):
            return None

        if not 0 <= loss <= 100:
            return None
        if loss <= 2:
            return "connected"
        if loss > 98:
            return "disconnected"
        return "unstable"

    def _feed_severe_sample(self, item_id, record):
        samples = self.severe_samples_by_item.setdefault(item_id, [])
        clock = int(record["clock"])

        if samples and clock - int(samples[-1]["clock"]) > 180:
            self._close_severe_event(item_id)
            samples.clear()

        samples.append({"clock": clock, "value": record["value"]})
        if len(samples) > 5:
            del samples[:-5]

        event = self.active_severe_events.get(item_id)
        state = self._severe_network_state(record["value"])

        if event is not None:
            if state not in ("connected", "disconnected"):
                event["recovery_state"] = None
                event["recovery_count"] = 0
                event["recovery_start"] = None
            elif state == event.get("recovery_state"):
                event["recovery_count"] += 1
            else:
                event["recovery_state"] = state
                event["recovery_count"] = 1
                event["recovery_start"] = clock

            if event["recovery_count"] >= 4:
                event["end"] = event["recovery_start"]
                self._close_severe_event(item_id)
                return

        if len(samples) < 5:
            return

        result = analyze_network_instability(samples)
        if not result.get("severe"):
            return

        event = self.active_severe_events.get(item_id)
        if event is None:
            self.active_severe_events[item_id] = {
                "start": result["start_clock"],
                "end": result["end_clock"],
                "transitions": result["transitions"],
                "sample_count": result["sample_count"],
                "window_size": result["window_size"],
                "recovery_state": None,
                "recovery_count": 0,
                "recovery_start": None,
            }
        else:
            event["end"] = result["end_clock"]
            event["transitions"] = max(
                event["transitions"], result["transitions"]
            )

    def run(self):
        """اجرای کامل جریان و بازگرداندن بازه‌ها و وضعیت truncation."""
        processors = self._create_processors()
        intervals_by_item = {
            item_id: [] for item_id in processors
        }
        truncated = False

        for history_type, item_ids in self.items_by_type.items():
            options = {}
            if self.window_seconds is not None:
                options["window_seconds"] = self.window_seconds
            if self.limit is not None:
                options["limit"] = self.limit

            history_start = self.start
            if history_type == 0 and any(
                self.items_by_id[item_id].get("_equipment") == "router"
                and self.items_by_id[item_id].get("_check_label") == "Ping روتر"
                for item_id in item_ids
            ):
                history_start = max(0, self.start - 240)

            chunks = self.report_repository.iter_history_chunks(
                item_ids=item_ids,
                history_type=history_type,
                start=history_start,
                end=self.end,
                **options
            )

            for chunk in chunks:
                truncated = truncated or bool(chunk.get("truncated"))
                records_by_item = {}

                for record in chunk.get("records", []):
                    item_id = str(record.get("itemid", ""))
                    if item_id not in processors:
                        continue

                    self.history_record_count += 1

                    # فقط وقتی lastclock معتبر نداریم، زمان رکوردها
                    # برای تعیین آخرین داده استفاده می‌شود.
                    if not self.has_valid_lastclock[item_id]:
                        clock = int(record["clock"])
                        self.last_data_clocks[item_id] = max(
                            self.last_data_clocks.get(item_id, 0),
                            clock,
                        )

                    records_by_item.setdefault(item_id, []).append(record)
                    item = self.items_by_id[item_id]
                    if (
                        item.get("_equipment") == "router"
                        and item.get("_check_label") == "Ping روتر"
                        and history_type == 0
                    ):
                        self._feed_severe_sample(item_id, record)

                for item_id, records in records_by_item.items():
                    intervals_by_item[item_id].extend(
                        processors[item_id].feed(records)
                    )

        for item_id, processor in processors.items():
            intervals_by_item[item_id].extend(processor.finish())

        for item_id in list(self.active_severe_events):
            self._close_severe_event(item_id)

        return intervals_by_item, truncated
