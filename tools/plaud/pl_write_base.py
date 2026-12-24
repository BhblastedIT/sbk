#!/usr/bin/env python3
""


















from __future__ import annotations

import time
from abc import ABC, abstractmethod
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from tools.plaud.pl_types import WRITE_LIMITS, Provenance, WriteLimits






class CircuitBreakerOpen(RuntimeError):
    ""


class LiveWriteDisabled(RuntimeError):
    ""










@dataclass(frozen=True)
class RenameOp:
    ""











    speaker_id: str
    new_name: str
    entity_id: str | None = None
    etichetta_prima: str | None = None
    righe_escluse: tuple = ()


def slot_di(seg: dict) -> str | None:
    ""
    return seg.get("original_speaker") or seg.get("speaker")


def _tempo(x: Any) -> float | None:
    return float(x) if isinstance(x, int | float) and not isinstance(x, bool) else None


def chiave_tempi(start: Any, end: Any) -> tuple[float | None, float | None]:
    ""
    return (_tempo(start), _tempo(end))


def _esclusa(seg: dict, escluse: frozenset, sovrapposizione: bool = False) -> bool:
    ""


    if not escluse:
        return False
    a, b = chiave_tempi(seg.get("start_time"), seg.get("end_time"))
    if (a, b) in escluse:
        return True
    if not sovrapposizione or a is None or b is None:
        return False
    return any(s is not None and e is not None and a < e and b > s for s, e in escluse)


def _escluse(op: RenameOp) -> frozenset:
    return frozenset(chiave_tempi(s, e) for s, e in op.righe_escluse)


def tutta_per_riga(segments: list, op: RenameOp) -> bool:
    ""


    escluse = _escluse(op)
    if not escluse:
        return False
    righe = [s for s in segments if isinstance(s, dict) and slot_di(s) == op.speaker_id]
    return bool(righe) and all(_esclusa(s, escluse) for s in righe)


def etichette_piu_frequenti(
    segments: list, escluse: dict[str, frozenset] | None = None, sovrapposizione: bool = False
) -> dict[str, str]:
    ""



    escluse = escluse or {}
    conti: dict[str, Counter] = {}
    for seg in segments:
        if not isinstance(seg, dict):
            continue
        slot, sp = slot_di(seg), seg.get("speaker")
        if (
            slot is None
            or sp is None
            or _esclusa(seg, escluse.get(slot, frozenset()), sovrapposizione)
        ):
            continue
        conti.setdefault(slot, Counter())[sp] += 1
    out: dict[str, str] = {}
    for slot, c in conti.items():
        cima = max(c.values())
        pari = [sp for sp, n in c.items() if n == cima]
        out[slot] = slot if slot in pari else pari[0]
    return out


def bersagli_rinomina(
    segments: list, rename_ops: list[RenameOp], sovrapposizione: bool = False
) -> dict[str, tuple[RenameOp, str | None, frozenset]]:
    ""

    escluse = {op.speaker_id: _escluse(op) for op in rename_ops}
    freq = etichette_piu_frequenti(segments, escluse, sovrapposizione)
    return {
        op.speaker_id: (op, op.etichetta_prima or freq.get(op.speaker_id), escluse[op.speaker_id])
        for op in rename_ops
    }


def nuovo_nome(
    seg: dict,
    bersagli: dict[str, tuple[RenameOp, str | None, frozenset]],
    sovrapposizione: bool = False,
) -> str | None:
    ""


    b = bersagli.get(slot_di(seg))
    if b is None:
        return None
    op, etichetta, escluse = b
    if _esclusa(seg, escluse, sovrapposizione):
        return None
    sp = seg.get("speaker")
    if etichetta is None or sp != etichetta or sp == op.new_name:
        return None
    return op.new_name


@dataclass(frozen=True)
class SegmentChange:
    ""

    index: int
    old_speaker: str
    new_speaker: str
    entity_id: str | None = None


@dataclass
class RenameDiff:
    ""

    file_id: str
    ops: list[RenameOp]
    changes: list[SegmentChange]
    total_segments: int

    @property
    def matched_count(self) -> int:
        return len(self.changes)

    def render(self) -> str:
        ""
        header = (
            f"[DRY-RUN] file={self.file_id} "
            f"segmenti_totali={self.total_segments} match={self.matched_count}"
        )
        lines = [header]
        for ch in self.changes:
            lines.append(f"  seg[{ch.index}] '{ch.old_speaker}' -> '{ch.new_speaker}'")
        if not self.changes:
            lines.append("  (no segment matches the rename ops)")
        return "\n".join(lines)


@dataclass
class WriteResult:
    ""

    file_id: str
    status: str
    reason: str
    diff: RenameDiff
    dry_run: bool
    provenance: Provenance = Provenance.UNKNOWN
    transport_response: Any = None







@dataclass
class CircuitBreaker:
    ""






    limits: WriteLimits = WRITE_LIMITS
    clock: Callable[[], float] = time.time
    _writes_today: int = 0
    _day: int | None = None
    _consecutive_errors: int = 0
    _last_write_ts: float | None = None
    _blocked_until: float | None = None

    def _roll_day(self, now: float) -> None:
        day = int(now // 86400)
        if self._day != day:
            self._day = day
            self._writes_today = 0

    def check(self, now: float | None = None) -> None:
        ""



        now = self.clock() if now is None else now
        if self._blocked_until is not None and now < self._blocked_until:
            raise CircuitBreakerOpen(
                f"rate-limit stop active until {self._blocked_until:.0f} (now {now:.0f})"
            )
        self._roll_day(now)
        if self._writes_today >= self.limits.max_writes_per_day:
            raise CircuitBreakerOpen(
                f"daily cap reached: {self._writes_today}/{self.limits.max_writes_per_day}"
            )
        if self._consecutive_errors >= self.limits.stop_after_consecutive_errors:
            raise CircuitBreakerOpen(f"stopped after {self._consecutive_errors} errors in a row")
        if (
            self._last_write_ts is not None
            and (now - self._last_write_ts) < self.limits.min_seconds_between_writes
        ):
            wait = self.limits.min_seconds_between_writes - (now - self._last_write_ts)
            raise CircuitBreakerOpen(f"human pace: wait {wait:.1f}s more")

    def record_success(self, now: float | None = None) -> None:
        now = self.clock() if now is None else now
        self._roll_day(now)
        self._writes_today += 1
        self._consecutive_errors = 0
        self._last_write_ts = now

    def record_error(self, now: float | None = None, rate_limited: bool = False) -> None:
        now = self.clock() if now is None else now
        self._consecutive_errors += 1
        self._last_write_ts = now
        if rate_limited:

            self._blocked_until = now + self.limits.stop_hours_on_rate_limit * 3600



GLOBAL_BREAKER = CircuitBreaker()







BackupHook = Callable[[str, RenameDiff], Any]


class WriteExecutor(ABC):
    ""






    def __init__(
        self,
        breaker: CircuitBreaker | None = None,
        backup_hook: BackupHook | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:

        self.breaker = breaker if breaker is not None else GLOBAL_BREAKER
        self._backup_hook = backup_hook
        self._clock = clock



    @abstractmethod
    def read_detail(self, file_id: str) -> dict[str, Any]:
        ""




    @abstractmethod
    def _transport_rename(self, file_id: str, diff: RenameDiff) -> Any:
        ""


    @abstractmethod
    def health(self) -> bool:
        ""



    def compute_diff(self, file_id: str, rename_ops: list[RenameOp]) -> RenameDiff:
        ""
        detail = self.read_detail(file_id)
        segments = detail.get("segments")
        if segments is None:
            segments = detail if isinstance(detail, list) else []






        bersagli = bersagli_rinomina(segments, rename_ops)
        changes: list[SegmentChange] = []
        for idx, seg in enumerate(segments):
            if not isinstance(seg, dict):
                continue
            nuovo = nuovo_nome(seg, bersagli)
            if nuovo is not None:
                op = bersagli[slot_di(seg)][0]
                changes.append(
                    SegmentChange(
                        index=idx,
                        old_speaker=seg.get("speaker"),
                        new_speaker=nuovo,
                        entity_id=op.entity_id,
                    )
                )
        return RenameDiff(
            file_id=file_id,
            ops=list(rename_ops),
            changes=changes,
            total_segments=len(segments),
        )

    def apply_rename(
        self,
        file_id: str,
        rename_ops: list[RenameOp],
        dry_run: bool = True,
    ) -> WriteResult:
        ""



        diff = self.compute_diff(file_id, rename_ops)


        if diff.matched_count == 0:
            return WriteResult(
                file_id=file_id,
                status="aborted",
                reason="abort-zero-match: no segment matches the ops",
                diff=diff,
                dry_run=dry_run,
                provenance=Provenance.UNKNOWN,
            )

        if dry_run:
            print(diff.render())
            return WriteResult(
                file_id=file_id,
                status="dry_run",
                reason="dry run: nothing written",
                diff=diff,
                dry_run=True,
                provenance=Provenance.UNKNOWN,
            )



        self.breaker.check(self._clock())


        if self._backup_hook is not None:
            self._backup_hook(file_id, diff)


        try:
            resp = self._transport_rename(file_id, diff)
        except LiveWriteDisabled:

            raise
        except Exception:
            self.breaker.record_error(self._clock())
            raise


        self.breaker.record_success(self._clock())
        return WriteResult(
            file_id=file_id,
            status="applied",
            reason="write applicata",
            diff=diff,
            dry_run=False,
            provenance=Provenance.MACHINE_WRITTEN,
            transport_response=resp,
        )
