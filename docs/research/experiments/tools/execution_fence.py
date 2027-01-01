# SPDX-License-Identifier: GPL-3.0-only
"""Pure write-ahead execution-fence replay. No storage, transport or OS calls.

Durability and independent native-consumer settlement are hypothetical
oracle inputs. A dispatch marker is not a callable capability or operation.
See EXP-011: native exclusion of late delivery remains unverified.
"""

from dataclasses import dataclass
from enum import Enum, auto


LIMIT = 2**63 - 1


class Route(Enum):
    PC = auto()
    PHONE = auto()


class Action(Enum):
    AUTO = auto()
    SELECT = auto()
    UNDO = auto()
    RESTORE = auto()


class WriteKind(Enum):
    RESERVE = auto()
    CLEAR = auto()


class SettlementKind(Enum):
    TERMINAL = auto()
    VERIFIED_TEARDOWN = auto()
    PROVEN_NOT_DISPATCHED = auto()


class Status(Enum):
    HOLD = auto()
    STORAGE_UNKNOWN = auto()
    MAY_CONSIDER_FRESH_PROPOSAL = auto()
    PERSISTING_RESERVATION = auto()
    PERSISTING_CLEAR = auto()
    RESERVED_NOT_DISPATCHED = auto()
    AWAITING_SETTLEMENT = auto()
    QUARANTINED = auto()


@dataclass(frozen=True)
class Context:
    epoch: int
    seq: int
    transport: int  # opaque synthetic incarnation, not an address or handle


@dataclass(frozen=True)
class Proposal:
    context: Context
    token: int
    action: Action
    source: Route
    target: Route


@dataclass(frozen=True)
class Operation:
    serial: int  # independent of observer epoch; never reused by a valid journal
    proposal: Proposal


@dataclass(frozen=True)
class Journal:
    revision: int
    serial: int
    last: Operation | None
    pending: Operation | None


@dataclass(frozen=True)
class Write:
    kind: WriteKind
    before: Journal
    after: Journal


@dataclass(frozen=True)
class Baseline:
    context: Context
    independent: bool
    no_earlier_delivery: bool
    transport_ready: bool


@dataclass(frozen=True)
class Settlement:
    operation: Operation
    kind: SettlementKind
    independent: bool
    definitive: bool
    excludes_late_delivery: bool


@dataclass(frozen=True)
class DispatchMarker:
    operation: Operation


def integer(value, *, positive=False):
    return type(value) is int and (1 if positive else 0) <= value <= LIMIT


def valid_context(context):
    return type(context) is Context and all(
        integer(value, positive=True) for value in (context.epoch, context.seq, context.transport)
    )


def context_key(context):
    return context.epoch, context.seq


def valid_proposal(proposal):
    return (type(proposal) is Proposal and valid_context(proposal.context)
            and integer(proposal.token, positive=True) and type(proposal.action) is Action
            and type(proposal.source) is Route and type(proposal.target) is Route
            and proposal.source is not proposal.target)


def valid_operation(operation):
    return (type(operation) is Operation and integer(operation.serial, positive=True)
            and valid_proposal(operation.proposal))


def valid_journal(journal):
    if (type(journal) is not Journal or not integer(journal.revision)
            or not integer(journal.serial) or journal.serial > LIMIT // 2):
        return False
    if not journal.serial:
        # A caller cannot silently treat a missing/invalid journal as this
        # known-empty fixture; recover also requires independent integrity.
        return journal.revision == 0 and journal.last is None and journal.pending is None
    if not valid_operation(journal.last) or journal.last.serial != journal.serial:
        return False
    if journal.pending is None:
        return journal.revision == 2 * journal.serial
    return (valid_operation(journal.pending) and journal.pending == journal.last
            and journal.revision == 2 * journal.serial - 1)


class Fence:
    """Single-consumer synthetic state machine, after the independent policy.

    A real adapter would need exclusive ownership, crash-durable verified
    compare-and-swap and a native-consumer boundary. Nothing here provides
    those mechanisms or calls the platform.
    """

    def __init__(self, journal=None, *, minimum_revision=None, integrity_verified=False):
        self._trusted = (integrity_verified is True and integer(minimum_revision)
                         and valid_journal(journal) and journal.revision >= minimum_revision)
        self._journal = journal if self._trusted else None
        self._write = None
        self._context = None
        self._barrier = (journal.last.proposal.context if self._trusted and journal.last else None)
        self._armed = False
        self._permit = False
        # True: this process emitted a marker; False: known locally unissued
        # after a committed reserve; None: recovered/no local observation.
        self._issued = None

    @property
    def journal(self):
        return self._journal

    @property
    def pending_write(self):
        return self._write

    @property
    def context(self):
        return self._context

    @property
    def may_consider_proposal(self):
        # This is not a route, UI action authorization, or evidence that
        # the policy/native path actually accepts a proposal.
        return (self._trusted and self._write is None and self._journal.pending is None
                and self._context is not None and self._armed)

    @property
    def status(self):
        if not self._trusted:
            return Status.STORAGE_UNKNOWN
        if self._write is not None:
            return (Status.PERSISTING_RESERVATION if self._write.kind is WriteKind.RESERVE
                    else Status.PERSISTING_CLEAR)
        if self._journal.pending is not None:
            if self._permit:
                return Status.RESERVED_NOT_DISPATCHED
            if self._issued is True and self._armed:
                return Status.AWAITING_SETTLEMENT
            return Status.QUARANTINED
        return Status.MAY_CONSIDER_FRESH_PROPOSAL if self.may_consider_proposal else Status.HOLD

    def invalidate(self):
        """Timeout, cancel, gap, manual action, lifecycle or unknown state.

        Do not release a durable or not-yet-confirmed write/operation.
        Native manual choice is outside this model, and is never blocked here.
        """
        self._armed = self._permit = False
        if self._context is not None and (self._barrier is None or
                context_key(self._context) > context_key(self._barrier)):
            self._barrier = self._context

    def observe(self, context):
        if not valid_context(context):
            self.invalidate()
            return False
        prior = self._context or self._barrier
        if self._context is None and prior is not None and context.epoch <= prior.epoch:
            # A recovered process cannot reuse the last admitted observation
            # generation. The real observer must allocate a fresh epoch.
            self.invalidate()
            return False
        if prior is not None and context.epoch == prior.epoch and context.transport != prior.transport:
            # One epoch cannot describe two transport incarnations. Retire
            # that entire epoch, not just the preceding frame; a queued old-
            # transport frame with a larger sequence cannot restore permission.
            self.invalidate()
            self._context = None
            return False
        if prior is not None and context_key(context) <= context_key(prior):
            self.invalidate()
            return False
        discontinuity = prior is not None and (context.epoch != prior.epoch or
                            context.seq != prior.seq + 1)
        self._context = context
        if discontinuity or self._write is not None or (
                self._journal is not None and self._journal.pending is not None):
            # A new frame cannot recreate or retarget an outstanding permit.
            self.invalidate()
        return True

    def arm(self, baseline):
        if (not self._trusted or self._journal.pending is not None or self._write is not None
                or type(baseline) is not Baseline or not valid_context(baseline.context)
                or baseline.context != self._context or baseline.independent is not True
                or baseline.no_earlier_delivery is not True or baseline.transport_ready is not True
                or (self._barrier is not None and
                    context_key(baseline.context) <= context_key(self._barrier))):
            self.invalidate()
            return False
        self._armed = True
        return True

    def reserve(self, proposal, *, policy_validated):
        """Request a durable reservation, never a dispatch marker."""
        if not self.may_consider_proposal:
            return None
        if (policy_validated is not True or not valid_proposal(proposal)
                or proposal.context != self._context or self._journal.revision > LIMIT - 2):
            self.invalidate()
            return None
        previous = self._journal.last
        if previous is not None and (proposal.context.epoch == previous.proposal.context.epoch
                and proposal.token <= previous.proposal.token):
            self.invalidate()
            return None
        operation = Operation(self._journal.serial + 1, proposal)
        after = Journal(self._journal.revision + 1, operation.serial, operation, operation)
        self._write = Write(WriteKind.RESERVE, self._journal, after)
        return self._write

    def confirm_durable(self, write, observed, *, durable, compare_and_swap_verified):
        """Only exact verified storage compare-and-swap satisfies the model.

        An uncertain response could mean a committed or uncommitted write.
        Neither permits dispatch. Stop until a separately verified recovery.
        """
        if (not self._trusted or write is None or write is not self._write
                or durable is not True or compare_and_swap_verified is not True
                or not valid_journal(observed) or observed != write.after):
            self._trusted = False
            self.invalidate()
            return False
        self._journal = observed
        self._write = None
        if write.kind is WriteKind.RESERVE:
            self._issued = False
            self._permit = (self._armed and self._context == observed.pending.proposal.context)
        else:
            self._issued = None
            self.invalidate()
        return True

    def take_marker(self, proposal, *, policy_revalidated):
        """At most one marker at the same context after the durable reserve.

        The future actual serialized compare-and-admit boundary and native
        request delivery are explicitly not implemented by this method.
        """
        if (not self._trusted or self._write is not None or self._journal.pending is None
                or not self._permit or not self._armed or self._issued is not False
                or policy_revalidated is not True or not valid_proposal(proposal)
                or proposal != self._journal.pending.proposal or proposal.context != self._context):
            self.invalidate()
            return None
        self._permit = False
        self._issued = True
        return DispatchMarker(self._journal.pending)

    def settle(self, receipt):
        """A qualifying independent receipt requests, but doesn't commit, clear."""
        if (not self._trusted or self._write is not None or self._journal.pending is None
                or type(receipt) is not Settlement or not valid_operation(receipt.operation)
                or receipt.operation != self._journal.pending or type(receipt.kind) is not SettlementKind
                or receipt.independent is not True or receipt.definitive is not True
                or receipt.excludes_late_delivery is not True
                or (receipt.kind is SettlementKind.PROVEN_NOT_DISPATCHED and self._issued is True)
                or (receipt.kind is SettlementKind.TERMINAL and self._issued is False)):
            self.invalidate()
            return None
        self.invalidate()
        after = Journal(self._journal.revision + 1, self._journal.serial, self._journal.last, None)
        self._write = Write(WriteKind.CLEAR, self._journal, after)
        return self._write
