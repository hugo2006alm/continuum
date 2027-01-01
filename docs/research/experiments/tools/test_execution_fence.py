# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic crash/interleaving fixtures, not a native transport or store."""

from dataclasses import replace
from itertools import permutations
import unittest

import execution_fence as ef


def empty():
    return ef.Journal(0, 0, None, None)


def recover(journal, *, minimum_revision=None):
    return ef.Fence(journal, minimum_revision=(journal.revision if minimum_revision is None else minimum_revision),
                    integrity_verified=True)


def baseline(context):
    return ef.Baseline(context, True, True, True)


def ready():
    fence = recover(empty())
    context = ef.Context(1, 1, 11)
    assert fence.observe(context) and fence.arm(baseline(context))
    return fence


def proposal(fence, token=1, action=ef.Action.AUTO):
    return ef.Proposal(fence.context, token, action, ef.Route.PHONE, ef.Route.PC)


def commit(fence, write):
    return fence.confirm_durable(write, write.after, durable=True, compare_and_swap_verified=True)


def receipt(operation, kind=ef.SettlementKind.TERMINAL):
    return ef.Settlement(operation, kind, True, True, True)


def reserved(*, take=False):
    fence = ready()
    p = proposal(fence)
    reservation = fence.reserve(p, policy_validated=True)
    assert reservation is not None and commit(fence, reservation)
    if take:
        assert fence.take_marker(p, policy_revalidated=True) == ef.DispatchMarker(reservation.after.pending)
    return fence, p, reservation.after.pending


class ExecutionFenceTests(unittest.TestCase):
    def test_unknown_missing_corrupt_or_rollback_journal_is_hold(self):
        good = empty()
        corrupt = [None, ef.Journal(1, 0, None, None), ef.Journal(True, 0, None, None),
                   ef.Journal(2, 1, None, None)]
        for value in corrupt:
            with self.subTest(value=value):
                f = ef.Fence(value, minimum_revision=0, integrity_verified=True)
                self.assertEqual(f.status, ef.Status.STORAGE_UNKNOWN)
                self.assertFalse(f.may_consider_proposal)
        for f in (ef.Fence(good), ef.Fence(good, minimum_revision=1, integrity_verified=True),
                  ef.Fence(good, minimum_revision=0, integrity_verified=False)):
            self.assertTrue(f.observe(ef.Context(2, 1, 22)))
            self.assertFalse(f.arm(baseline(f.context)))
            self.assertIsNone(f.reserve(proposal(f), policy_validated=True))

    def test_clean_journal_requires_exact_independent_fresh_baseline(self):
        for field in ("independent", "no_earlier_delivery", "transport_ready"):
            f = recover(empty())
            self.assertTrue(f.observe(ef.Context(1, 1, 11)))
            self.assertFalse(f.arm(replace(baseline(f.context), **{field: False})))
            self.assertFalse(f.arm(baseline(f.context)))  # same invalidated frame
            self.assertTrue(f.observe(ef.Context(1, 2, 11)))
            self.assertTrue(f.arm(baseline(f.context)))

    def test_write_ahead_before_any_marker_and_no_second_reservation(self):
        f = ready()
        p = proposal(f)
        write = f.reserve(p, policy_validated=True)
        self.assertEqual(f.status, ef.Status.PERSISTING_RESERVATION)
        self.assertEqual(f.journal, empty())
        self.assertFalse(f.may_consider_proposal)
        self.assertIsNone(f.reserve(proposal(f, 2, ef.Action.SELECT), policy_validated=True))
        self.assertTrue(commit(f, write))
        self.assertEqual(f.journal.pending, write.after.pending)
        self.assertEqual(f.status, ef.Status.RESERVED_NOT_DISPATCHED)
        marker = f.take_marker(p, policy_revalidated=True)
        self.assertEqual(marker, ef.DispatchMarker(write.after.pending))
        self.assertEqual(f.status, ef.Status.AWAITING_SETTLEMENT)
        self.assertIsNone(f.take_marker(p, policy_revalidated=True))
        self.assertEqual(f.status, ef.Status.QUARANTINED)
        self.assertIsNone(f.reserve(proposal(f, 2, ef.Action.UNDO), policy_validated=True))

    def test_marker_before_commit_invalidates_permission_but_retains_write(self):
        f = ready()
        p = proposal(f)
        write = f.reserve(p, policy_validated=True)
        self.assertIsNone(f.take_marker(p, policy_revalidated=True))
        self.assertIs(f.pending_write, write)
        self.assertTrue(commit(f, write))
        self.assertEqual(f.status, ef.Status.QUARANTINED)
        self.assertIsNone(f.take_marker(p, policy_revalidated=True))

    def test_invalid_policy_or_changed_proposal_cannot_take_marker(self):
        for mutate, revalidated in ((lambda p: p, False),
                                     (lambda p: replace(p, token=p.token + 1), True),
                                     (lambda p: replace(p, action=ef.Action.SELECT), True),
                                     (lambda p: replace(p, target=p.source), True)):
            f, p, operation = reserved()
            self.assertIsNone(f.take_marker(mutate(p), policy_revalidated=revalidated))
            self.assertEqual(f.journal.pending, operation)
            self.assertIsNone(f.take_marker(p, policy_revalidated=True))

    def test_new_frame_during_reservation_retires_permit_not_journal(self):
        f = ready()
        p = proposal(f)
        write = f.reserve(p, policy_validated=True)
        self.assertTrue(f.observe(ef.Context(1, 2, 11)))
        self.assertTrue(commit(f, write))
        self.assertEqual(f.journal.pending, write.after.pending)
        self.assertEqual(f.status, ef.Status.QUARANTINED)
        self.assertIsNone(f.take_marker(p, policy_revalidated=True))
        self.assertIsNone(f.reserve(proposal(f, 2, ef.Action.SELECT), policy_validated=True))

    def test_invalidation_preserves_pending_across_generation_change(self):
        f, _, operation = reserved(take=True)
        f.invalidate()  # timeout, manual route, lost gate or lifecycle
        self.assertEqual(f.journal.pending, operation)
        self.assertTrue(f.observe(ef.Context(2, 1, 22)))
        self.assertFalse(f.arm(baseline(f.context)))
        self.assertIsNone(f.reserve(proposal(f, 1, ef.Action.UNDO), policy_validated=True))
        clear = f.settle(receipt(operation, ef.SettlementKind.VERIFIED_TEARDOWN))
        self.assertIsNotNone(clear)
        self.assertEqual(f.status, ef.Status.PERSISTING_CLEAR)
        self.assertEqual(f.journal.pending, operation)
        self.assertTrue(commit(f, clear))
        self.assertFalse(f.may_consider_proposal)
        self.assertFalse(f.arm(baseline(f.context)))
        self.assertTrue(f.observe(ef.Context(2, 2, 22)))
        self.assertTrue(f.arm(baseline(f.context)))
        new = f.reserve(proposal(f, 1, ef.Action.SELECT), policy_validated=True)
        self.assertEqual(new.after.pending.serial, operation.serial + 1)

    def test_unqualified_or_wrong_receipt_cannot_clear_pending(self):
        f, _, op = reserved(take=True)
        original = receipt(op)
        for change in ({"independent": False}, {"definitive": False}, {"excludes_late_delivery": False},
                       {"operation": replace(op, serial=op.serial+1)},
                       {"operation": replace(op, proposal=replace(op.proposal, token=2))},
                       {"operation": replace(op, proposal=replace(op.proposal,
                            context=replace(op.proposal.context, transport=99)))},
                       {"kind": None}, {"kind": ef.SettlementKind.PROVEN_NOT_DISPATCHED}):
            with self.subTest(change=change):
                self.assertIsNone(f.settle(replace(original, **change)))
                self.assertEqual(f.journal.pending, op)
                self.assertIsNone(f.pending_write)
        self.assertIsNotNone(f.settle(original))

    def test_unissued_reservation_requires_positive_no_delivery_proof(self):
        f, _, op = reserved()
        self.assertIsNone(f.settle(receipt(op, ef.SettlementKind.TERMINAL)))
        self.assertEqual(f.journal.pending, op)
        clear = f.settle(receipt(op, ef.SettlementKind.PROVEN_NOT_DISPATCHED))
        self.assertIsNotNone(clear)
        self.assertTrue(commit(f, clear))
        self.assertIsNone(f.journal.pending)
        self.assertFalse(f.may_consider_proposal)

    def test_crash_before_commit_lost_ack_and_after_marker(self):
        # A known uncommitted reservation never produces a marker. A lost
        # response might have committed; recover exact durable pending and
        # never reconstruct a dispatch permit, even if it had not been used.
        f = ready()
        p = proposal(f)
        write = f.reserve(p, policy_validated=True)
        old = recover(write.before)
        self.assertEqual(old.status, ef.Status.HOLD)
        self.assertIsNone(old.take_marker(p, policy_revalidated=True))
        for marker_was_taken in (False, True):
            source = ready()
            p = proposal(source)
            pending = source.reserve(p, policy_validated=True)
            if marker_was_taken:
                self.assertTrue(commit(source, pending))
                self.assertIsNotNone(source.take_marker(p, policy_revalidated=True))
            # Fixture store knows the reserve committed before crash, even
            # if the reducer never received the response.
            restarted = recover(pending.after)
            self.assertEqual(restarted.status, ef.Status.QUARANTINED)
            self.assertFalse(restarted.observe(ef.Context(1, 2, 11)))
            self.assertTrue(restarted.observe(ef.Context(2, 1, 22)))
            self.assertFalse(restarted.arm(baseline(restarted.context)))
            self.assertIsNone(restarted.take_marker(p, policy_revalidated=True))
            self.assertIsNone(restarted.reserve(proposal(restarted, 1), policy_validated=True))
            clearing = restarted.settle(receipt(pending.after.pending, ef.SettlementKind.VERIFIED_TEARDOWN))
            self.assertIsNotNone(clearing)
            self.assertTrue(commit(restarted, clearing))
            self.assertFalse(restarted.may_consider_proposal)

    def test_crash_before_and_after_clearing_durable_record(self):
        f, _, operation = reserved(take=True)
        clearing = f.settle(receipt(operation))
        for snapshot in (clearing.before, clearing.after):
            restarted = recover(snapshot)
            self.assertFalse(restarted.may_consider_proposal)
            self.assertFalse(restarted.observe(ef.Context(1, 100, 11)))
            self.assertTrue(restarted.observe(ef.Context(2, 1, 22)))
            if snapshot.pending is not None:
                self.assertEqual(restarted.status, ef.Status.QUARANTINED)
                clear_again = restarted.settle(receipt(operation, ef.SettlementKind.VERIFIED_TEARDOWN))
                self.assertTrue(commit(restarted, clear_again))
            self.assertFalse(restarted.arm(baseline(restarted.context)))
            self.assertTrue(restarted.observe(ef.Context(2, 2, 22)))
            self.assertTrue(restarted.arm(baseline(restarted.context)))

    def test_ambiguous_reservation_persistence_fails_closed(self):
        for durable, cas in ((False, True), (True, False), (None, None), (1, True)):
            f = ready()
            p = proposal(f)
            write = f.reserve(p, policy_validated=True)
            self.assertFalse(f.confirm_durable(write, write.after, durable=durable,
                                               compare_and_swap_verified=cas))
            self.assertEqual(f.status, ef.Status.STORAGE_UNKNOWN)
            self.assertIs(f.pending_write, write)
            self.assertIsNone(f.take_marker(p, policy_revalidated=True))
            # Late positive acknowledgement cannot unpoison this reducer.
            self.assertFalse(commit(f, write))
            # Independent trusted recovery, not an automatic retry.
            restarted = recover(write.after)
            self.assertEqual(restarted.status, ef.Status.QUARANTINED)
            self.assertIsNone(restarted.take_marker(p, policy_revalidated=True))

    def test_ambiguous_clear_and_rollback_anchor_cannot_reopen(self):
        f, _, op = reserved(take=True)
        clearing = f.settle(receipt(op))
        self.assertFalse(f.confirm_durable(clearing, clearing.after, durable=False,
                                           compare_and_swap_verified=True))
        self.assertEqual(f.status, ef.Status.STORAGE_UNKNOWN)
        self.assertEqual(f.journal.pending, op)
        restored_old = recover(clearing.before, minimum_revision=clearing.after.revision)
        self.assertEqual(restored_old.status, ef.Status.STORAGE_UNKNOWN)
        recovered_exact = recover(clearing.after)
        self.assertEqual(recovered_exact.status, ef.Status.HOLD)
        self.assertFalse(recovered_exact.may_consider_proposal)

    def test_wrong_commit_and_duplicate_ack_are_not_durability(self):
        for different in (True, False):
            f = ready()
            p = proposal(f)
            write = f.reserve(p, policy_validated=True)
            if different:
                # Identically valued stale/counterfeit request lacks the
                # single-consumer request identity in this model.
                self.assertFalse(commit(f, replace(write)))
            else:
                self.assertTrue(commit(f, write))
                self.assertFalse(commit(f, write))
            self.assertEqual(f.status, ef.Status.STORAGE_UNKNOWN)
            self.assertIsNone(f.take_marker(p, policy_revalidated=True))

    def test_false_readback_even_with_positive_ack_stops_dispatch(self):
        f = ready()
        p = proposal(f)
        write = f.reserve(p, policy_validated=True)
        self.assertFalse(f.confirm_durable(write, write.before, durable=True,
                                           compare_and_swap_verified=True))
        self.assertEqual(f.status, ef.Status.STORAGE_UNKNOWN)
        self.assertIsNone(f.take_marker(p, policy_revalidated=True))

    def test_equal_record_from_competing_writer_is_not_its_own_cas(self):
        # Two reducers can request equal data in a synthetic race. The
        # independent durable compare-and-swap oracle grants only one.
        winner, loser = ready(), ready()
        first, second = proposal(winner), proposal(loser)
        w1 = winner.reserve(first, policy_validated=True)
        w2 = loser.reserve(second, policy_validated=True)
        self.assertEqual(w1.after, w2.after)
        self.assertTrue(commit(winner, w1))
        self.assertFalse(loser.confirm_durable(w2, w1.after, durable=True,
                                               compare_and_swap_verified=False))
        self.assertEqual(loser.status, ef.Status.STORAGE_UNKNOWN)
        self.assertIsNone(loser.take_marker(second, policy_revalidated=True))
        self.assertIsNotNone(winner.take_marker(first, policy_revalidated=True))

    def test_receipt_before_reservation_commit_cannot_clear_or_issue(self):
        f = ready()
        p = proposal(f)
        write = f.reserve(p, policy_validated=True)
        self.assertIsNone(f.settle(receipt(write.after.pending, ef.SettlementKind.VERIFIED_TEARDOWN)))
        self.assertIs(f.pending_write, write)
        self.assertTrue(commit(f, write))
        self.assertIsNone(f.take_marker(p, policy_revalidated=True))
        self.assertEqual(f.journal.pending, write.after.pending)

    def test_stale_baseline_or_proposal_does_not_authorize_new_context(self):
        f = ready()
        old_context = f.context
        old_proposal = proposal(f)
        self.assertTrue(f.observe(ef.Context(1, 2, 11)))
        self.assertTrue(f.may_consider_proposal)  # continuous, but exact proposal must be fresh
        self.assertIsNone(f.reserve(old_proposal, policy_validated=True))
        self.assertFalse(f.may_consider_proposal)
        self.assertTrue(f.observe(ef.Context(1, 3, 11)))
        self.assertFalse(f.arm(baseline(old_context)))
        self.assertFalse(f.arm(baseline(f.context)))
        self.assertTrue(f.observe(ef.Context(1, 4, 11)))
        self.assertTrue(f.arm(baseline(f.context)))
        self.assertIsNotNone(f.reserve(proposal(f), policy_validated=True))

    def test_old_receipt_and_reused_intent_cannot_apply_to_new_operation(self):
        f, _, old = reserved(take=True)
        self.assertTrue(commit(f, f.settle(receipt(old))))
        self.assertTrue(f.observe(ef.Context(1, 2, 11)))
        self.assertTrue(f.arm(baseline(f.context)))
        self.assertIsNone(f.reserve(proposal(f, 1, ef.Action.SELECT), policy_validated=True))
        self.assertTrue(f.observe(ef.Context(1, 3, 11)))
        self.assertTrue(f.arm(baseline(f.context)))
        next_proposal = proposal(f, 2, ef.Action.SELECT)
        new = f.reserve(next_proposal, policy_validated=True)
        self.assertTrue(commit(f, new))
        self.assertIsNotNone(f.take_marker(next_proposal, policy_revalidated=True))
        self.assertIsNone(f.settle(receipt(old)))
        self.assertEqual(f.journal.pending, new.after.pending)
        self.assertFalse(f.may_consider_proposal)

    def test_context_discontinuity_adapter_change_and_stale_frame_require_fresh_baseline(self):
        f = ready()
        self.assertFalse(f.observe(ef.Context(1, 2, 99)))  # adapter changed without generation
        self.assertFalse(f.arm(baseline(f.context)))
        self.assertTrue(f.observe(ef.Context(2, 1, 99)))
        self.assertFalse(f.arm(baseline(f.context)))  # generation change invalidates
        self.assertTrue(f.observe(ef.Context(2, 2, 99)))
        self.assertTrue(f.arm(baseline(f.context)))
        self.assertFalse(f.observe(ef.Context(1, 999, 11)))
        self.assertFalse(f.may_consider_proposal)
        self.assertTrue(f.observe(ef.Context(2, 5, 99)))  # sequence gap
        self.assertFalse(f.arm(baseline(f.context)))
        self.assertTrue(f.observe(ef.Context(2, 6, 99)))
        self.assertTrue(f.arm(baseline(f.context)))

    def test_conflicting_transport_incarnation_retires_entire_observer_epoch(self):
        for sequence in (1, 2, 20):
            with self.subTest(sequence=sequence):
                f = ready()
                self.assertFalse(f.observe(ef.Context(1, sequence, 99)))
                self.assertFalse(f.arm(baseline(f.context)))
                for stale_seq in (2, 3, 21, 22):
                    self.assertFalse(f.observe(ef.Context(1, stale_seq, 11)))
                    self.assertFalse(f.arm(baseline(f.context)))
                    self.assertIsNone(f.reserve(proposal(f), policy_validated=True))
                self.assertTrue(f.observe(ef.Context(2, 1, 99)))
                self.assertFalse(f.arm(baseline(f.context)))
                self.assertTrue(f.observe(ef.Context(2, 2, 99)))
                self.assertTrue(f.arm(baseline(f.context)))
                self.assertIsNotNone(f.reserve(proposal(f), policy_validated=True))

    def test_transport_conflict_keeps_outstanding_operation_quarantined(self):
        for state in ("write_pending", "unissued", "issued"):
            with self.subTest(state=state):
                f = ready()
                p = proposal(f)
                reserve = f.reserve(p, policy_validated=True)
                if state != "write_pending":
                    self.assertTrue(commit(f, reserve))
                if state == "issued":
                    self.assertIsNotNone(f.take_marker(p, policy_revalidated=True))
                self.assertFalse(f.observe(ef.Context(1, 2, 99)))
                if state == "write_pending":
                    self.assertIs(f.pending_write, reserve)
                    self.assertTrue(commit(f, reserve))
                self.assertEqual(f.status, ef.Status.QUARANTINED)
                self.assertEqual(f.journal.pending, reserve.after.pending)
                self.assertIsNone(f.take_marker(p, policy_revalidated=True))
                self.assertFalse(f.observe(ef.Context(1, 3, 11)))
                kind = (ef.SettlementKind.TERMINAL if state == "issued"
                        else ef.SettlementKind.PROVEN_NOT_DISPATCHED)
                clear = f.settle(receipt(reserve.after.pending, kind))
                self.assertIsNotNone(clear)
                self.assertTrue(commit(f, clear))
                self.assertFalse(f.observe(ef.Context(1, 4, 11)))
                self.assertFalse(f.may_consider_proposal)
                self.assertTrue(f.observe(ef.Context(2, 1, 99)))
                self.assertFalse(f.arm(baseline(f.context)))
                self.assertTrue(f.observe(ef.Context(2, 2, 99)))
                self.assertTrue(f.arm(baseline(f.context)))
                self.assertIsNotNone(f.reserve(proposal(f), policy_validated=True))

    def test_serial_exhaustion_and_malformed_operation_rejected(self):
        serial = ef.LIMIT // 2
        operation = ef.Operation(serial, ef.Proposal(ef.Context(1, 1, 11), 1,
                              ef.Action.AUTO, ef.Route.PHONE, ef.Route.PC))
        exhausted = ef.Journal(2*serial, serial, operation, None)
        f = recover(exhausted)
        self.assertTrue(f.observe(ef.Context(2, 1, 22)))
        self.assertTrue(f.observe(ef.Context(2, 2, 22)))
        self.assertTrue(f.arm(baseline(f.context)))
        self.assertIsNone(f.reserve(proposal(f), policy_validated=True))
        self.assertFalse(ef.valid_journal(replace(exhausted, serial=serial+1)))
        self.assertFalse(ef.valid_proposal(replace(proposal(f), token=False)))
        self.assertFalse(ef.valid_context(ef.Context(1, ef.LIMIT+1, 1)))

    def test_all_short_commit_marker_invalidation_observation_interleavings(self):
        for ordering in permutations(("commit", "marker", "invalidate", "new_frame")):
            with self.subTest(ordering=ordering):
                f = ready()
                p = proposal(f)
                write = f.reserve(p, policy_validated=True)
                emitted = []
                for event in ordering:
                    if event == "commit":
                        self.assertTrue(commit(f, write))
                    elif event == "marker":
                        marker = f.take_marker(p, policy_revalidated=True)
                        if marker is not None:
                            emitted.append(marker)
                            self.assertEqual(f.journal.pending, marker.operation)
                    elif event == "invalidate":
                        f.invalidate()
                    else:
                        self.assertTrue(f.observe(ef.Context(2, 1, 22)))
                expected = list(ordering[:2]) == ["commit", "marker"]
                self.assertEqual(len(emitted), int(expected))
                self.assertEqual(f.journal.pending, write.after.pending)
                self.assertIsNone(f.take_marker(p, policy_revalidated=True))
                self.assertIsNone(f.reserve(proposal(f, 2, ef.Action.UNDO), policy_validated=True))


if __name__ == "__main__":
    unittest.main()
