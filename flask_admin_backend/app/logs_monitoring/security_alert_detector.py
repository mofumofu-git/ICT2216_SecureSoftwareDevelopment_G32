from collections import defaultdict, deque
import threading
import time


class SecurityEventCorrelator:
    """Detect high-signal patterns in a service's security event stream."""

    def __init__(self, clock=None):
        self._clock = clock or time.monotonic
        self._events = defaultdict(deque)
        self._last_alert = {}
        self._lock = threading.Lock()

    def evaluate(self, event):
        event_name = str(event.get("event_name", ""))
        if event_name == "security_alert_triggered":
            return []

        now = self._clock()
        source_ip = str(event.get("source_ip", "unknown"))
        service = str(event.get("service", "unknown"))
        alerts = []

        with self._lock:
            if event_name == "authn_login_failure":
                bucket = self._record(
                    ("login_failure", source_ip),
                    now,
                    event,
                    retention_seconds=15 * 60,
                )
                alerts.extend(
                    self._threshold_alert(
                        "repeated_login_failures",
                        source_ip,
                        bucket,
                        now,
                        threshold=5,
                        window_seconds=15 * 60,
                        cooldown_seconds=15 * 60,
                        severity="high",
                        source_ip=source_ip,
                    )
                )
                recent = self._recent(bucket, now, 10 * 60)
                distinct_subjects = {
                    item["subject"] for item in recent if item["subject"] not in {"", "anonymous"}
                }
                if len(distinct_subjects) >= 3:
                    alerts.extend(
                        self._cooldown_alert(
                            "possible_password_spraying",
                            source_ip,
                            recent,
                            now,
                            cooldown_seconds=15 * 60,
                            severity="high",
                            window_seconds=10 * 60,
                            source_ip=source_ip,
                            distinct_subject_count=len(distinct_subjects),
                        )
                    )

            if event_name in {"csrf_validation_failed", "authorization_failure"}:
                bucket = self._record(
                    ("request_integrity_failure", source_ip),
                    now,
                    event,
                    retention_seconds=5 * 60,
                )
                alerts.extend(
                    self._threshold_alert(
                        "repeated_request_integrity_failures",
                        source_ip,
                        bucket,
                        now,
                        threshold=3,
                        window_seconds=5 * 60,
                        cooldown_seconds=10 * 60,
                        severity="high",
                        source_ip=source_ip,
                    )
                )

            if event_name == "session_validation_failed":
                bucket = self._record(
                    ("session_failure", source_ip),
                    now,
                    event,
                    retention_seconds=10 * 60,
                )
                alerts.extend(
                    self._threshold_alert(
                        "repeated_session_validation_failures",
                        source_ip,
                        bucket,
                        now,
                        threshold=3,
                        window_seconds=10 * 60,
                        cooldown_seconds=15 * 60,
                        severity="medium",
                        source_ip=source_ip,
                    )
                )

            if event_name in {
                "password_reset_request_rate_limited",
                "password_reset_rate_limited",
            }:
                alerts.extend(
                    self._cooldown_alert(
                        "password_reset_abuse",
                        source_ip,
                        [self._evidence(event, now)],
                        now,
                        cooldown_seconds=30 * 60,
                        severity="medium",
                        window_seconds=60 * 60,
                        source_ip=source_ip,
                    )
                )

            if event_name == "service_authentication_failure":
                alerts.extend(
                    self._cooldown_alert(
                        "invalid_internal_service_authentication",
                        source_ip,
                        [self._evidence(event, now)],
                        now,
                        cooldown_seconds=5 * 60,
                        severity="critical",
                        window_seconds=5 * 60,
                        source_ip=source_ip,
                    )
                )

            if event_name == "application_error":
                bucket = self._record(
                    ("application_error", service),
                    now,
                    event,
                    retention_seconds=5 * 60,
                )
                alerts.extend(
                    self._threshold_alert(
                        "application_error_burst",
                        service,
                        bucket,
                        now,
                        threshold=5,
                        window_seconds=5 * 60,
                        cooldown_seconds=10 * 60,
                        severity="medium",
                    )
                )

        return alerts

    def _record(self, key, now, event, *, retention_seconds):
        bucket = self._events[key]
        bucket.append(self._evidence(event, now))
        cutoff = now - retention_seconds
        while bucket and bucket[0]["recorded_at"] <= cutoff:
            bucket.popleft()
        return list(bucket)

    @staticmethod
    def _evidence(event, now):
        return {
            "recorded_at": now,
            "log_id": event.get("log_id"),
            "subject": str(event.get("subject", "")),
        }

    @staticmethod
    def _recent(entries, now, window_seconds):
        cutoff = now - window_seconds
        return [item for item in entries if item["recorded_at"] > cutoff]

    def _threshold_alert(
        self,
        rule_name,
        correlation_key,
        entries,
        now,
        *,
        threshold,
        window_seconds,
        cooldown_seconds,
        severity,
        **details,
    ):
        recent = self._recent(entries, now, window_seconds)
        if len(recent) < threshold:
            return []
        return self._cooldown_alert(
            rule_name,
            correlation_key,
            recent,
            now,
            cooldown_seconds=cooldown_seconds,
            severity=severity,
            window_seconds=window_seconds,
            **details,
        )

    def _cooldown_alert(
        self,
        rule_name,
        correlation_key,
        entries,
        now,
        *,
        cooldown_seconds,
        severity,
        window_seconds,
        **details,
    ):
        alert_key = (rule_name, correlation_key)
        last_alert = self._last_alert.get(alert_key)
        if last_alert is not None and now - last_alert < cooldown_seconds:
            return []

        self._last_alert[alert_key] = now
        evidence_log_ids = [
            item["log_id"] for item in entries if isinstance(item.get("log_id"), int)
        ][-20:]
        alert = {
            "action": rule_name,
            "severity": severity,
            "event_count": len(entries),
            "window_seconds": window_seconds,
            "evidence_log_ids": evidence_log_ids,
        }
        alert.update(details)
        return [alert]

