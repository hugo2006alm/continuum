# SPDX-License-Identifier: GPL-3.0-only
"""Pure shadow arbitration experiment. No OS, audio, Bluetooth, IPC or I/O.

Inputs are *hypothetical validated observations*, not Windows-capability claims.
Outputs are proposals for replay only; neither approval nor a response moves audio.
See exp-008-audio-intent-shadow.md for unsupported observations and test gates.
"""

from dataclasses import dataclass
from enum import Enum, auto


class Owner(Enum):
    UNKNOWN = auto()
    PC = auto()
    PHONE = auto()
    OTHER = auto()


class Call(Enum):
    UNKNOWN = auto()
    CLEAR = auto()
    POSSIBLE = auto()
    ACTIVE = auto()


class Render(Enum):
    UNKNOWN = auto()
    IDLE = auto()
    SYSTEM_OR_ALERT = auto()
    ACTIVE_SILENT = auto()
    UNATTRIBUTED_SIGNAL = auto()
    VERIFIED_MEDIA = auto()


class Mode(Enum):
    AUTO = auto()
    LAST_CONNECTED = auto()
    MANUAL = auto()


class Kind(Enum):
    # CALIBRATED_MEDIA is a placeholder for a *proven* fresh user-intent source;
    # Windows session/meter evidence alone cannot produce it today.
    CALIBRATED_MEDIA = auto()
    EXPLICIT_MEDIA = auto()
    SELECT = auto()
    WINDOWS_UNDO = auto()
    RESTORE_MEDIA = auto()


class Transition(Enum):
    NONE = auto()
    USER_OR_NATIVE_RETURN = auto()
    COMPETING_HOST = auto()
    PHONE_CALL_TRANSFER = auto()
    PHONE_CALL_END = auto()
    CORRELATED_ROUTE_CONFIRMATION = auto()


@dataclass(frozen=True)
class Intent:
    epoch: int
    token: int
    at: int
    kind: Kind
    target: Owner = Owner.PC
    correlation: int = 0


@dataclass(frozen=True)
class Frame:
    epoch: int
    seq: int
    at: int
    oldest: int
    owner: Owner
    gates: bool
    mode: Mode
    local_call: Call
    phone_call: Call
    render: Render
    media: int = 0
    intent: Intent | None = None
    transition: Transition = Transition.NONE
    correlation: int = 0


@dataclass(frozen=True)
class Candidate:
    epoch: int
    seq: int
    at: int
    source: Owner
    intent: Intent
    media: int


# Illustrative synthetic parameters in milliseconds; not measured defaults.
FRESH = 250
GAP = 250
DWELL = 600
INTENT_TTL = 2_000
ADMISSION_TTL = 100
RESPONSE_TTL = 2_000
UNDO_TTL = 8_000
LIMIT = 2**63 - 1


def integer(value, *, positive=False):
    return type(value) is int and (1 if positive else 0) <= value <= LIMIT


def valid_frame(frame):
    if type(frame) is not Frame:
        return False
    if not all(integer(x, positive=True) for x in (frame.epoch, frame.seq)):
        return False
    if not all(integer(x) for x in (frame.at, frame.oldest, frame.media,
                                    frame.correlation)):
        return False
    if frame.oldest > frame.at or type(frame.gates) is not bool:
        return False
    if not all(type(v) is t for v, t in (
            (frame.owner, Owner), (frame.mode, Mode),
            (frame.local_call, Call), (frame.phone_call, Call),
            (frame.render, Render), (frame.transition, Transition))):
        return False
    if frame.render is Render.VERIFIED_MEDIA and not frame.media:
        return False
    if frame.transition in (Transition.PHONE_CALL_TRANSFER,
                            Transition.PHONE_CALL_END,
                            Transition.CORRELATED_ROUTE_CONFIRMATION):
        if not frame.correlation:
            return False
    elif frame.correlation:
        return False
    request = frame.intent
    if request is None:
        return True
    if (type(request) is not Intent or not integer(request.epoch, positive=True)
            or request.epoch != frame.epoch or not integer(request.token, positive=True)):
        return False
    if not integer(request.at) or request.at > frame.at:
        return False
    if type(request.kind) is not Kind or type(request.target) is not Owner:
        return False
    if request.target not in (Owner.PC, Owner.PHONE) or not integer(request.correlation):
        return False
    if request.kind in (Kind.WINDOWS_UNDO, Kind.RESTORE_MEDIA):
        return bool(request.correlation)
    return request.correlation == 0


def protected(frame):
    return (not frame.gates or frame.owner not in (Owner.PC, Owner.PHONE)
            or frame.local_call is not Call.CLEAR
            or frame.phone_call is not Call.CLEAR)


class Shadow:
    """Single-consumer reducer over hypothetical complete observation frames.

    Default hold is conservative for an unknown or crash-recovered preference.
    Pass hold=False only in a fixture with known clean prior state. The hold is
    never cleared by lifecycle, passive playback, timers or transport reports.
    """

    def __init__(self, *, hold=True):
        if type(hold) is not bool:
            raise ValueError("hold must be bool")
        self.hold = hold
        self.frame = None
        self.epoch = 0
        self.seq = 0
        self.baseline_at = 0
        self.intent_after = 0       # actions must postdate the latest hold/recovery barrier
        self.clock = 0
        self.highwater = 0
        self.active = None          # (intent, first qualifying timestamp, media)
        self.offer = None
        self.flight = None         # admitted simulated proposal
        self.flight_at = None      # actual replay admission monotonic time
        self.response_seen = False
        self.undo = None           # (confirmed proposal, confirmation timestamp)
        self.restore = None        # (phone-call token, prior media, end time or None)
        self.need_baseline = True

    @property
    def owner(self):
        return (Owner.UNKNOWN if self.frame is None
                or self.clock - self.frame.oldest > FRESH else self.frame.owner)

    def _invalidate(self):
        self.hold = True
        self.intent_after = self.clock
        self.frame = None
        self.active = self.offer = self.flight = self.undo = self.restore = None
        self.flight_at = None
        self.response_seen = False
        self.need_baseline = True

    def _advance(self, now):
        if not integer(now) or now < self.clock:
            self._invalidate()
            return False
        self.clock = now
        if self.flight is not None and now - self.flight_at > RESPONSE_TTL:
            self._invalidate()
        return True

    def _baseline(self, frame):
        if self.flight is not None or (
                self.epoch and frame.epoch > self.epoch):
            # A route may have changed while observation was discontinuous.
            self._hold()
        previous_highwater = self.highwater if frame.epoch == self.epoch else 0
        self.frame = frame
        self.epoch, self.seq = frame.epoch, frame.seq
        self.baseline_at = frame.at
        self.highwater = max(previous_highwater, frame.intent.token if frame.intent else 0)
        self.active = self.offer = self.flight = self.undo = self.restore = None
        self.flight_at = None
        self.response_seen = False
        self.need_baseline = False
        if frame.transition in (Transition.USER_OR_NATIVE_RETURN,
                                Transition.COMPETING_HOST):
            self._hold()

    def _allowed(self, frame, request, now):
        if (protected(frame) or frame.owner is request.target
                or frame.oldest < self.baseline_at
                or now - frame.oldest > FRESH
                or request.at <= max(self.baseline_at, self.intent_after)
                or now - request.at > INTENT_TTL):
            return False
        if request.kind is Kind.SELECT:
            return True
        if request.kind is Kind.WINDOWS_UNDO:
            return (self.undo is not None
                    and self.undo[0].intent.token == request.correlation
                    and self.undo[0].intent.target is frame.owner
                    and self.undo[0].source is request.target
                    and self.undo[1] < request.at
                    and now - self.undo[1] <= UNDO_TTL)
        if (frame.mode is not Mode.AUTO or request.target is not Owner.PC
                or frame.render is not Render.VERIFIED_MEDIA):
            return False
        if request.kind is Kind.EXPLICIT_MEDIA:
            return True
        if self.hold:
            return False
        if request.kind is Kind.CALIBRATED_MEDIA:
            return True
        return (request.kind is Kind.RESTORE_MEDIA
                and self.restore is not None
                and self.restore[0] == request.correlation
                and self.restore[1] == frame.media
                and self.restore[2] is not None
                and self.restore[2] < request.at
                and now - self.restore[2] <= INTENT_TTL)

    def observe(self, frame, now):
        """Return at most one replay proposal per fresh, qualifying intent."""
        if not self._advance(now):
            return None
        if not valid_frame(frame):
            self._invalidate()
            return None
        if frame.epoch < self.epoch or (
                frame.epoch == self.epoch and frame.seq < self.seq):
            return None  # old generation or queued old observation
        if frame.epoch == self.epoch and frame.seq == self.seq:
            if self.frame != frame:
                self._invalidate()  # inconsistent duplicate
            return None
        if not frame.oldest <= frame.at <= now or now - frame.oldest > FRESH:
            self._invalidate()
            return None
        previous = self.frame
        if frame.epoch > self.epoch or self.need_baseline:
            self._baseline(frame)
            return None  # baseline cannot carry intent across a restart/reconnect
        if (frame.seq != self.seq + 1 or previous is None
                or frame.at <= previous.at or frame.at - previous.at > GAP):
            self._invalidate()
            self._baseline(frame)
            return None

        # A proposal is bound to the exact most recent complete frame.
        self.offer = None
        self.frame, self.seq = frame, frame.seq
        owner_changed = frame.owner is not previous.owner
        event = frame.transition
        if event is Transition.CORRELATED_ROUTE_CONFIRMATION:
            flight = self.flight
            if (flight is not None and frame.gates and owner_changed
                    and previous.owner is flight.source
                    and frame.owner is flight.intent.target
                    and frame.correlation == flight.intent.token
                    and self.flight_at is not None and frame.oldest > self.flight_at
                    and (frame.intent is None or frame.intent == flight.intent)
                    and (flight.intent.kind in (Kind.SELECT, Kind.WINDOWS_UNDO)
                         or (frame.render is Render.VERIFIED_MEDIA
                             and frame.media == flight.media))
                    and frame.local_call is Call.CLEAR
                    and frame.phone_call is Call.CLEAR):
                self.flight = self.active = self.restore = None
                self.flight_at = None
                self.response_seen = False
                self.undo = None
                if flight.intent.kind is Kind.WINDOWS_UNDO:
                    self._hold()
                elif flight.intent.kind is Kind.SELECT and frame.owner is Owner.PHONE:
                    self._hold()
                else:
                    self.undo = (flight, frame.at)
                    if flight.intent.kind in (Kind.SELECT, Kind.EXPLICIT_MEDIA):
                        self.hold = False
            else:
                self._hold()
        elif event is Transition.PHONE_CALL_TRANSFER:
            # Experimental media restoration only. Never infer transfer reason
            # from an owner change; require independent correlated call evidence.
            if (owner_changed and previous.owner is Owner.PC
                    and frame.owner is Owner.PHONE and frame.gates and previous.gates
                    and frame.phone_call is Call.ACTIVE
                    and previous.phone_call is Call.CLEAR
                    and previous.local_call is Call.CLEAR
                    and previous.render is Render.VERIFIED_MEDIA
                    and previous.media == frame.media and not self.hold
                    and self.flight is None and previous.mode is Mode.AUTO
                    and frame.mode is Mode.AUTO):
                self.restore = (frame.correlation, frame.media, None)
                self.active = self.undo = None
            else:
                self._hold()
        elif event is Transition.PHONE_CALL_END:
            if (not owner_changed and self.restore is not None
                    and self.restore[0] == frame.correlation
                    and self.restore[1] == frame.media
                    and self.restore[2] is None
                    and previous.phone_call is Call.ACTIVE
                    and frame.phone_call is Call.CLEAR
                    and frame.owner is Owner.PHONE and frame.gates):
                self.restore = (frame.correlation, frame.media, frame.at)
            else:
                self._hold()
        elif owner_changed or event in (Transition.USER_OR_NATIVE_RETURN,
                                        Transition.COMPETING_HOST):
            self._hold()

        unsafe = protected(frame)
        if not unsafe and protected(previous):
            # An unseen queued request can predate the first proof of recovery.
            # Do not let a protected interval turn old demand into a delayed claim.
            # This barrier alone does not set manual hold or erase verified
            # call-end restoration context, which requires a separate fresh intent.
            self.intent_after = self.clock
        if frame.mode is not previous.mode:
            self._hold()
        if self.restore is not None and (
                frame.media != self.restore[1]
                # A retained identity alone is not proof the old media session
                # is still relevant; silence can retain context but not claim.
                or frame.render not in (Render.VERIFIED_MEDIA, Render.ACTIVE_SILENT)
                or not frame.gates
                or frame.owner is not Owner.PHONE or frame.local_call is not Call.CLEAR
                or (self.restore[2] is None and frame.phone_call is not Call.ACTIVE)
                or (self.restore[2] is not None and frame.phone_call is not Call.CLEAR)
                or frame.mode is not Mode.AUTO):
            self.restore = None
        if self.undo is not None and (
                unsafe or now - self.undo[1] > UNDO_TTL):
            self.undo = None
        if self.flight is not None:
            flight = self.flight
            newer = frame.intent is not None and frame.intent.token > flight.intent.token
            lost_demand = (flight.intent.kind in (Kind.CALIBRATED_MEDIA,
                                                   Kind.EXPLICIT_MEDIA,
                                                   Kind.RESTORE_MEDIA)
                           and (frame.intent != flight.intent
                                or frame.render is not Render.VERIFIED_MEDIA
                                or frame.media != flight.media))
            if unsafe or frame.owner is not flight.source or newer or lost_demand:
                if frame.intent is not None:
                    self.highwater = max(self.highwater, frame.intent.token)
                self._hold()
                return None
            return None

        request = frame.intent
        if request is None:
            self.active = None
            return None
        if request.token < self.highwater:
            self.active = None
            return None
        if request.token > self.highwater:
            self.highwater = request.token
            self.active = None
            if request.kind is not Kind.RESTORE_MEDIA:
                self.restore = None
            # Route changes/Undo/call-end frames cannot themselves introduce a
            # new automatic claim. Wait for separately observed fresh intent.
            if unsafe or event is not Transition.NONE or owner_changed:
                return None
            if self._allowed(frame, request, now):
                self.active = (request, frame.at, frame.media)
        elif self.active is None or self.active[0] != request:
            self.active = None
            return None
        if self.active is None:
            return None
        if not self._allowed(frame, request, now) or (
                request.kind not in (Kind.SELECT, Kind.WINDOWS_UNDO)
                and frame.media != self.active[2]):
            self.active = None  # retire; no restart with identical token
            return None
        dwell = 0 if request.kind in (Kind.SELECT, Kind.WINDOWS_UNDO) else DWELL
        if frame.at - self.active[1] < dwell:
            return None
        self.active = None
        self.offer = Candidate(frame.epoch, frame.seq, now, frame.owner, request, frame.media)
        return self.offer

    def _hold(self):
        self.hold = True
        self.intent_after = self.clock
        self.active = self.offer = self.flight = self.undo = self.restore = None
        self.flight_at = None
        self.response_seen = False

    def admit_replay(self, candidate, now):
        """Consume a proposal once, in-memory only. Never dispatch a command."""
        if not self._advance(now):
            return False
        if (type(candidate) is not Candidate or self.offer is not candidate
                or self.frame is None or self.flight is not None
                or candidate.epoch != self.epoch or candidate.seq != self.seq
                or now - candidate.at > ADMISSION_TTL
                or not self._allowed(self.frame, candidate.intent, now)):
            self.offer = None
            return False
        self.offer = None
        self.flight = candidate
        self.flight_at = now
        self.response_seen = False
        if candidate.intent.kind is Kind.WINDOWS_UNDO:
            self.undo = None
        return True

    def reply_replay(self, candidate, success, now):
        """A simulated response is not an owner observation; never set owner."""
        if not self._advance(now):
            return False
        if (type(candidate) is not Candidate or self.flight is not candidate
                or type(success) is not bool
                or self.response_seen):
            return False
        self.response_seen = True
        if not success:
            self._hold()
        # Positive response leaves outcome unconfirmed; only fresh independent
        # route observation matching the transaction can complete it.
        return True
