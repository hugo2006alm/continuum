# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic regression and bounded fault-injection tests; no device access."""

from dataclasses import replace
from itertools import permutations, product
import unittest

from audio_intent_shadow import (
    ADMISSION_TTL, DWELL, FRESH, GAP, INTENT_TTL, RESPONSE_TTL, UNDO_TTL,
    Call, Frame, Intent, Kind, Mode, Owner, Render, Shadow, Transition,
)


class Harness:
    def __init__(self, *, hold=False, owner=Owner.PHONE, mode=Mode.AUTO, gates=True):
        self.model = Shadow(hold=hold)
        self.frame = Frame(
            epoch=1, seq=1, at=1_000, oldest=1_000, owner=owner, gates=gates,
            mode=mode, local_call=Call.CLEAR, phone_call=Call.CLEAR,
            render=Render.VERIFIED_MEDIA, media=1,
        )
        self.assert_no_offer(self.model.observe(self.frame, self.frame.at))

    @staticmethod
    def assert_no_offer(offer):
        if offer is not None:
            raise AssertionError(f"unexpected offer {offer}")

    def step(self, *, dt=100, **changes):
        now = self.frame.at + dt
        defaults = dict(seq=self.frame.seq + 1, at=now, oldest=now,
                        transition=Transition.NONE, correlation=0)
        defaults.update(changes)
        self.frame = replace(self.frame, **defaults)
        return self.model.observe(self.frame, now)

    def start(self, token=1, kind=Kind.CALIBRATED_MEDIA, target=Owner.PC,
              correlation=0, **changes):
        req = Intent(self.frame.epoch, token, self.frame.at + 100, kind, target, correlation)
        return self.step(intent=req, **changes)

    def complete_dwell(self):
        for _ in range(DWELL // 100 - 1):
            self.assert_no_offer(self.step())
        return self.step()

    def offer(self, token=1, kind=Kind.CALIBRATED_MEDIA):
        self.assert_no_offer(self.start(token, kind))
        return self.complete_dwell()

    def admit(self, offer):
        if offer is None or not self.model.admit_replay(offer, self.frame.at):
            raise AssertionError("offer was not admitted")

    def confirm(self, offer):
        return self.step(owner=offer.intent.target, intent=None,
                         transition=Transition.CORRELATED_ROUTE_CONFIRMATION,
                         correlation=offer.intent.token)


class AudioPolicyTests(unittest.TestCase):
    def test_baseline_existing_stream_never_claims(self):
        h = Harness()
        for _ in range(30):
            self.assertIsNone(h.step())

    def test_baseline_preexisting_intent_is_retired(self):
        h = Harness()
        # A new generation is itself a baseline, even if a request is present.
        req = Intent(2, 99, h.frame.at, Kind.EXPLICIT_MEDIA)
        self.assertIsNone(h.step(epoch=2, seq=1, intent=req))
        for _ in range(15):
            self.assertIsNone(h.step())

    def test_debounced_once_and_reply_does_not_change_owner(self):
        h = Harness()
        offer = h.offer()
        self.assertIsNotNone(offer)
        h.admit(offer)
        self.assertFalse(h.model.admit_replay(offer, h.frame.at))
        self.assertTrue(h.model.reply_replay(offer, True, h.frame.at))
        self.assertFalse(h.model.reply_replay(offer, True, h.frame.at))
        self.assertEqual(h.model.owner, Owner.PHONE)
        self.assertIsNone(h.step())
        self.assertIsNone(h.confirm(offer))
        self.assertEqual(h.model.owner, Owner.PC)
        self.assertIsNone(h.model.flight)
        for _ in range(10):
            self.assertIsNone(h.step())

    def test_unmatched_and_notification_and_silence_never_claim(self):
        for render in set(Render) - {Render.VERIFIED_MEDIA}:
            with self.subTest(render=render):
                h = Harness()
                self.assertIsNone(h.start(render=render))
                for _ in range(15):
                    self.assertIsNone(h.step())

    def test_render_dropout_retires_token_no_reacquisition(self):
        h = Harness()
        self.assertIsNone(h.start())
        self.assertIsNone(h.step())
        self.assertIsNone(h.step(render=Render.ACTIVE_SILENT))
        self.assertIsNone(h.step(render=Render.VERIFIED_MEDIA))
        for _ in range(14):
            self.assertIsNone(h.step())
        self.assertIsNotNone(h.offer(2))

    def test_media_replacement_a_b_a_retires_token(self):
        h = Harness()
        self.assertIsNone(h.start())
        self.assertIsNone(h.step(media=2))
        self.assertIsNone(h.step(media=1))
        for _ in range(10):
            self.assertIsNone(h.step())

    def test_gate_failure_does_not_arm_old_playback(self):
        h = Harness(gates=False)
        self.assertIsNone(h.start())
        for _ in range(10):
            self.assertIsNone(h.step(gates=True))
        self.assertIsNotNone(h.offer(2))

    def test_call_uncertainty_or_activity_protects_both_hosts(self):
        for local, phone in product(Call, repeat=2):
            if local is Call.CLEAR and phone is Call.CLEAR:
                continue
            with self.subTest(local=local, phone=phone):
                h = Harness()
                self.assertIsNone(h.start(local_call=local, phone_call=phone))
                for _ in range(10):
                    self.assertIsNone(h.step())
                self.assertIsNone(h.step(local_call=Call.CLEAR, phone_call=Call.CLEAR))
                for _ in range(10):
                    self.assertIsNone(h.step())

    def test_ring_unknown_not_a_switch_or_release(self):
        h = Harness(owner=Owner.PC)
        for call in (Call.POSSIBLE, Call.UNKNOWN, Call.CLEAR):
            self.assertIsNone(h.step(phone_call=call, render=Render.SYSTEM_OR_ALERT))
            self.assertEqual(h.model.owner, Owner.PC)

    def test_active_call_cancels_admission_new_frame(self):
        h = Harness()
        offer = h.offer()
        self.assertIsNone(h.step(phone_call=Call.ACTIVE))
        self.assertFalse(h.model.admit_replay(offer, h.frame.at))

    def test_admission_ttl_boundary_and_forged_copy(self):
        h = Harness()
        offer = h.offer()
        self.assertFalse(h.model.admit_replay(replace(offer), h.frame.at))
        h2 = Harness()
        offer2 = h2.offer()
        self.assertFalse(h2.model.admit_replay(offer2, h2.frame.at + ADMISSION_TTL + 1))
        h3 = Harness()
        offer3 = h3.offer()
        self.assertTrue(h3.model.admit_replay(offer3, h3.frame.at + ADMISSION_TTL))

    def test_benign_fresher_frame_also_invalidates_offer(self):
        h = Harness()
        offer = h.offer()
        self.assertIsNone(h.step())
        self.assertFalse(h.model.admit_replay(offer, h.frame.at))

    def test_native_return_wins_over_late_confirm_and_reply(self):
        h = Harness()
        offer = h.offer()
        h.admit(offer)
        self.assertIsNone(h.step(transition=Transition.USER_OR_NATIVE_RETURN))
        self.assertTrue(h.model.hold)
        self.assertFalse(h.model.reply_replay(offer, True, h.frame.at))
        self.assertIsNone(h.step())
        # Even a late purported confirmation cannot revive an undo token.
        self.assertIsNone(h.step(owner=Owner.PC,
                                 transition=Transition.CORRELATED_ROUTE_CONFIRMATION,
                                 correlation=offer.intent.token))
        self.assertTrue(h.model.hold)
        self.assertIsNone(h.model.undo)

    def test_manual_hold_survives_reconnect_and_background_media(self):
        h = Harness()
        self.assertIsNone(h.step(transition=Transition.USER_OR_NATIVE_RETURN))
        self.assertTrue(h.model.hold)
        self.assertIsNone(h.step(epoch=2, seq=1, intent=None))
        self.assertIsNone(h.start())
        for _ in range(15):
            self.assertIsNone(h.step())
        offer = h.offer(2, Kind.EXPLICIT_MEDIA)
        self.assertIsNotNone(offer)
        h.admit(offer)
        self.assertTrue(h.model.hold)
        self.assertIsNone(h.confirm(offer))
        self.assertFalse(h.model.hold)

    def test_cold_restart_conservative_default(self):
        h = Harness(hold=True)
        self.assertIsNone(h.start())
        for _ in range(10):
            self.assertIsNone(h.step())

    def test_mode_preference_and_explicit_pick(self):
        for mode in (Mode.LAST_CONNECTED, Mode.MANUAL):
            h = Harness(mode=mode)
            self.assertIsNone(h.start())
            for _ in range(10):
                self.assertIsNone(h.step())
            self.assertIsNone(h.start(2, Kind.EXPLICIT_MEDIA))
            self.assertIsNone(h.step())
            picked = h.start(3, Kind.SELECT, render=Render.IDLE, media=0)
            self.assertIsNotNone(picked)
            self.assertEqual(picked.intent.kind, Kind.SELECT)

    def test_manual_pick_does_not_automatically_interrupt_call(self):
        h = Harness()
        self.assertIsNone(h.start(kind=Kind.SELECT, phone_call=Call.ACTIVE))

    def test_third_host_no_automatic_claim_and_new_baseline(self):
        h = Harness()
        self.assertIsNone(h.step(owner=Owner.OTHER, transition=Transition.COMPETING_HOST))
        self.assertIsNone(h.start())
        self.assertIsNone(h.step(owner=Owner.PHONE))
        self.assertIsNone(h.start(2))
        for _ in range(15):
            self.assertIsNone(h.step())
        self.assertTrue(h.model.hold)

    def test_unexplained_ownership_change_cancels_and_holds(self):
        h = Harness()
        self.assertIsNone(h.start())
        self.assertIsNone(h.step(owner=Owner.PC))
        self.assertIsNone(h.step(owner=Owner.PHONE))
        self.assertTrue(h.model.hold)
        for _ in range(10):
            self.assertIsNone(h.step())

    def test_stale_generation_cannot_undo_new_state(self):
        h = Harness()
        stale = replace(h.frame, seq=2, transition=Transition.USER_OR_NATIVE_RETURN)
        self.assertIsNone(h.step(epoch=2, seq=1))
        old = h.model.frame
        self.assertIsNone(h.model.observe(stale, h.frame.at))
        self.assertIs(h.model.frame, old)
        self.assertTrue(h.model.hold)

    def test_identical_duplicate_is_ignored_conflicting_duplicate_invalidates(self):
        h = Harness()
        self.assertIsNone(h.model.observe(h.frame, h.frame.at))
        self.assertFalse(h.model.hold)
        self.assertIsNone(h.model.observe(replace(h.frame, owner=Owner.PC), h.frame.at))
        self.assertTrue(h.model.hold)
        self.assertEqual(h.model.owner, Owner.UNKNOWN)

    def test_gap_requires_fresh_explicit_intent(self):
        h = Harness()
        self.assertIsNone(h.start())
        self.assertIsNone(h.step(dt=GAP + 1))
        self.assertTrue(h.model.hold)
        for _ in range(10):
            self.assertIsNone(h.step())

    def test_sequence_gap_and_reused_old_request_rejected(self):
        h = Harness()
        self.assertIsNone(h.start(5))
        self.assertIsNone(h.step(seq=h.frame.seq + 2, intent=None))
        self.assertTrue(h.model.hold)
        self.assertIsNone(h.start(4, Kind.SELECT))
        self.assertIsNotNone(h.start(6, Kind.SELECT))

    def test_stale_oldest_component_not_fresh_frame_timestamp(self):
        h = Harness()
        self.assertIsNone(h.start(oldest=h.frame.at + 100 - FRESH - 1))
        self.assertEqual(h.model.owner, Owner.UNKNOWN)
        self.assertTrue(h.model.hold)

    def test_equal_but_mistyped_duplicate_revokes_unadmitted_offer(self):
        # Python considers True == 1 and 0 == 0.0. Validate before
        # deduplicating, or a malformed observation can leave an offer live.
        for nested, names in (
            (False, ("epoch", "seq", "at", "oldest", "gates", "media", "correlation")),
            (True, ("epoch", "token", "at", "correlation")),
        ):
            for name, delay in product(names, (0, ADMISSION_TTL)):
                with self.subTest(nested=nested, field=name, delay=delay):
                    h = Harness()
                    offer = h.offer()
                    self.assertIsNotNone(offer)
                    frame = h.frame
                    obj = frame.intent if nested else frame
                    value = getattr(obj, name)
                    wrong = int(value) if type(value) is bool else float(value)
                    altered = replace(obj, **{name: wrong})
                    bad = replace(frame, intent=altered) if nested else altered
                    self.assertEqual(frame, bad)
                    now = frame.at + delay
                    self.assertIsNone(h.model.observe(bad, now))
                    self.assertFalse(h.model.admit_replay(offer, now))

    def test_reversed_clock_and_malformed_input_fail_closed(self):
        h = Harness()
        self.assertIsNone(h.model.observe(h.frame, h.frame.at - 1))
        self.assertEqual(h.model.owner, Owner.UNKNOWN)
        h = Harness()
        self.assertIsNone(h.step(gates=1))
        self.assertTrue(h.model.hold)
        self.assertEqual(h.model.owner, Owner.UNKNOWN)

    def test_truthy_unknown_enum_and_invalid_media_id_rejected(self):
        for changes in (dict(owner='PC'), dict(render=Render.VERIFIED_MEDIA, media=0),
                        dict(local_call='clear'), dict(epoch=True), dict(oldest=-1)):
            with self.subTest(changes=changes):
                h = Harness()
                self.assertIsNone(h.step(**changes))
                self.assertTrue(h.model.hold)

    def test_inflight_lost_demand_cancels_and_holds(self):
        h = Harness()
        offer = h.offer()
        h.admit(offer)
        self.assertIsNone(h.step(render=Render.ACTIVE_SILENT))
        self.assertIsNone(h.model.flight)
        self.assertTrue(h.model.hold)
        self.assertFalse(h.model.reply_replay(offer, True, h.frame.at))

    def test_newer_intent_cancels_inflight_without_replacing(self):
        h = Harness()
        offer = h.offer()
        h.admit(offer)
        self.assertIsNone(h.start(2, Kind.SELECT, Owner.PHONE))
        self.assertIsNone(h.model.flight)
        self.assertTrue(h.model.hold)
        self.assertFalse(h.model.reply_replay(offer, True, h.frame.at))

    def test_response_failure_holds_no_retry(self):
        h = Harness()
        offer = h.offer()
        h.admit(offer)
        self.assertTrue(h.model.reply_replay(offer, False, h.frame.at))
        self.assertTrue(h.model.hold)
        for _ in range(10):
            self.assertIsNone(h.step())

    def test_response_deadline_starts_at_admission_not_offer(self):
        for delay in (1, ADMISSION_TTL):
            for elapsed in (RESPONSE_TTL, RESPONSE_TTL + 1):
                with self.subTest(delay=delay, elapsed=elapsed):
                    h = Harness()
                    offer = h.offer()
                    admission = offer.at + delay
                    self.assertTrue(h.model.admit_replay(offer, admission))
                    self.assertEqual(elapsed == RESPONSE_TTL,
                                     h.model.reply_replay(offer, True, admission + elapsed))
                    self.assertEqual(elapsed > RESPONSE_TTL, h.model.hold)

    def test_unknown_response_timeout_discards_flight_and_old_request(self):
        h = Harness()
        offer = h.offer()
        h.admit(offer)
        self.assertFalse(h.model.reply_replay(offer, True, h.frame.at + RESPONSE_TTL + 1))
        self.assertTrue(h.model.hold)
        self.assertEqual(h.model.owner, Owner.UNKNOWN)
        self.assertIsNone(h.model.flight)

    def test_confirm_without_correlation_is_not_success(self):
        h = Harness()
        offer = h.offer()
        h.admit(offer)
        self.assertIsNone(h.step(owner=Owner.PC,
                                 transition=Transition.CORRELATED_ROUTE_CONFIRMATION,
                                 correlation=99))
        self.assertTrue(h.model.hold)
        self.assertIsNone(h.model.undo)

    def test_windows_undo_correlated_after_verified_route_holds(self):
        h = Harness()
        offer = h.offer()
        h.admit(offer)
        self.assertIsNone(h.confirm(offer))
        wrong = h.start(2, Kind.WINDOWS_UNDO, Owner.PHONE, correlation=99)
        self.assertIsNone(wrong)
        undo = h.start(3, Kind.WINDOWS_UNDO, Owner.PHONE, correlation=1)
        self.assertIsNotNone(undo)
        h.admit(undo)
        self.assertIsNone(h.confirm(undo))
        self.assertEqual(h.model.owner, Owner.PHONE)
        self.assertTrue(h.model.hold)
        self.assertIsNone(h.model.undo)
        self.assertIsNone(h.start(4))
        for _ in range(10):
            self.assertIsNone(h.step())

    def test_undo_expiry_and_generation_reset(self):
        h = Harness()
        offer = h.offer()
        h.admit(offer)
        self.assertIsNone(h.confirm(offer))
        for _ in range(UNDO_TTL // 100 + 1):
            self.assertIsNone(h.step())
        self.assertIsNone(h.start(2, Kind.WINDOWS_UNDO, Owner.PHONE, correlation=1))
        h = Harness()
        offer = h.offer()
        h.admit(offer)
        self.assertIsNone(h.confirm(offer))
        self.assertIsNone(h.step(epoch=2, seq=1))
        self.assertIsNone(h.start(2, Kind.WINDOWS_UNDO, Owner.PHONE, correlation=1))

    def call_end(self, h):
        self.assertIsNone(h.step(owner=Owner.PHONE, phone_call=Call.ACTIVE,
                                transition=Transition.PHONE_CALL_TRANSFER,
                                correlation=42))
        self.assertIsNone(h.step())
        self.assertIsNone(h.step(phone_call=Call.CLEAR, transition=Transition.PHONE_CALL_END,
                                correlation=42))

    def test_hypothetical_post_call_media_restore_one_shot(self):
        h = Harness(owner=Owner.PC)
        self.call_end(h)
        self.assertIsNone(h.start(1, Kind.RESTORE_MEDIA, correlation=42))
        offer = h.complete_dwell()
        self.assertIsNotNone(offer)
        h.admit(offer)
        self.assertIsNone(h.confirm(offer))
        self.assertEqual(h.model.owner, Owner.PC)

    def test_no_post_call_restore_after_prior_media_stops_or_becomes_unknown(self):
        for interruption in (Render.IDLE, Render.UNKNOWN, Render.SYSTEM_OR_ALERT,
                             Render.UNATTRIBUTED_SIGNAL):
            for stage in ("transfer", "during", "end", "after"):
                with self.subTest(interruption=interruption, stage=stage):
                    h = Harness(owner=Owner.PC)
                    self.assertIsNone(h.step(owner=Owner.PHONE, phone_call=Call.ACTIVE,
                                             transition=Transition.PHONE_CALL_TRANSFER,
                                             correlation=42, render=(interruption if stage == "transfer"
                                                                     else Render.VERIFIED_MEDIA)))
                    if stage == "during":
                        self.assertIsNone(h.step(render=interruption))
                    self.assertIsNone(h.step(phone_call=Call.CLEAR, transition=Transition.PHONE_CALL_END,
                                             correlation=42, render=(interruption if stage == "end"
                                                                     else Render.VERIFIED_MEDIA)))
                    if stage == "after":
                        self.assertIsNone(h.step(render=interruption))
                    self.assertIsNone(h.step(render=Render.VERIFIED_MEDIA))
                    self.assertIsNone(h.start(kind=Kind.RESTORE_MEDIA, correlation=42))
                    for _ in range(DWELL // 100):
                        self.assertIsNone(h.step())

    def test_retained_silent_media_requires_fresh_verified_demand_for_restore(self):
        h = Harness(owner=Owner.PC)
        self.assertIsNone(h.step(owner=Owner.PHONE, phone_call=Call.ACTIVE,
                                 transition=Transition.PHONE_CALL_TRANSFER,
                                 correlation=42, render=Render.ACTIVE_SILENT))
        self.assertIsNone(h.step(render=Render.ACTIVE_SILENT))
        self.assertIsNone(h.step(phone_call=Call.CLEAR, transition=Transition.PHONE_CALL_END,
                                 correlation=42, render=Render.ACTIVE_SILENT))
        self.assertIsNone(h.start(kind=Kind.RESTORE_MEDIA, correlation=42,
                                  render=Render.VERIFIED_MEDIA))
        self.assertIsNotNone(h.complete_dwell())

    def test_no_post_call_restore_if_call_end_unproven(self):
        h = Harness(owner=Owner.PC)
        self.assertIsNone(h.step(owner=Owner.PHONE, phone_call=Call.ACTIVE,
                                transition=Transition.PHONE_CALL_TRANSFER,
                                correlation=42))
        self.assertIsNone(h.step(phone_call=Call.CLEAR))
        self.assertIsNone(h.start(1, Kind.RESTORE_MEDIA, correlation=42))
        for _ in range(10):
            self.assertIsNone(h.step())

    def test_no_post_call_restore_after_manual_or_new_media(self):
        for disruption in (
                dict(transition=Transition.USER_OR_NATIVE_RETURN),
                dict(media=2), dict(phone_call=Call.UNKNOWN),
                dict(local_call=Call.ACTIVE), dict(gates=False)):
            h = Harness(owner=Owner.PC)
            self.call_end(h)
            self.assertIsNone(h.step(**disruption))
            self.assertIsNone(h.step(media=1, phone_call=Call.CLEAR,
                                     local_call=Call.CLEAR, gates=True))
            self.assertIsNone(h.start(1, Kind.RESTORE_MEDIA, correlation=42))
            for _ in range(10):
                self.assertIsNone(h.step())

    def test_call_end_and_new_intent_same_frame_not_eligible(self):
        h = Harness(owner=Owner.PC)
        self.assertIsNone(h.step(owner=Owner.PHONE, phone_call=Call.ACTIVE,
                                transition=Transition.PHONE_CALL_TRANSFER,
                                correlation=42))
        r = Intent(h.frame.epoch, 1, h.frame.at + 100, Kind.RESTORE_MEDIA, correlation=42)
        self.assertIsNone(h.step(phone_call=Call.CLEAR, transition=Transition.PHONE_CALL_END,
                                correlation=42, intent=r))
        for _ in range(10):
            self.assertIsNone(h.step())

    def test_observer_generation_change_invalidates_pending(self):
        h = Harness()
        offer = h.offer()
        h.admit(offer)
        self.assertIsNone(h.step(epoch=2, seq=1, intent=None))
        self.assertTrue(h.model.hold)
        self.assertIsNone(h.model.flight)
        self.assertFalse(h.model.reply_replay(offer, True, h.frame.at))

    def test_old_epoch_intent_cannot_be_relabelled_in_current_frame(self):
        h = Harness()
        self.assertIsNone(h.step(epoch=2, seq=1))
        request = Intent(1, 10, h.frame.at + 100, Kind.SELECT)
        self.assertIsNone(h.step(intent=request))
        self.assertTrue(h.model.hold)
        self.assertEqual(h.model.owner, Owner.UNKNOWN)

    def test_invalid_intent_timestamp_token_and_kind(self):
        h = Harness()
        good = Intent(1, 1, h.frame.at + 100, Kind.SELECT)
        for change in (dict(at=h.frame.at + 101), dict(token=True), dict(kind="SELECT"),
                       dict(target=Owner.OTHER), dict(correlation=1)):
            with self.subTest(change=change):
                x = Harness()
                self.assertIsNone(x.step(intent=replace(good, **change)))
                self.assertTrue(x.model.hold)
                self.assertEqual(x.model.owner, Owner.UNKNOWN)

    def test_no_reply_without_admitted_candidate(self):
        h = Harness()
        self.assertFalse(h.model.reply_replay(None, True, h.frame.at))
        self.assertFalse(h.model.response_seen)

    def test_route_confirmation_must_postdate_actual_admission(self):
        h = Harness()
        offer = h.offer()
        self.assertTrue(h.model.admit_replay(offer, h.frame.at + ADMISSION_TTL))
        # Frame's event/sample predates or equals admission even though
        # delivery occurred now. A correlated token is insufficient.
        self.assertIsNone(h.step(owner=Owner.PC, intent=None,
                                 transition=Transition.CORRELATED_ROUTE_CONFIRMATION,
                                 correlation=offer.intent.token))
        self.assertTrue(h.model.hold)
        self.assertIsNone(h.model.undo)

    def test_lost_render_in_confirmation_retains_unknown_outcome_hold(self):
        h = Harness()
        offer = h.offer()
        h.admit(offer)
        self.assertIsNone(h.step(owner=Owner.PC, intent=None, media=2,
                                 transition=Transition.CORRELATED_ROUTE_CONFIRMATION,
                                 correlation=offer.intent.token))
        self.assertTrue(h.model.hold)
        self.assertIsNone(h.model.undo)

    def test_new_phone_call_invalidates_preceding_restore_token(self):
        h = Harness(owner=Owner.PC)
        self.call_end(h)
        self.assertIsNone(h.step(phone_call=Call.ACTIVE))
        self.assertIsNone(h.step(phone_call=Call.CLEAR))
        self.assertIsNone(h.start(kind=Kind.RESTORE_MEDIA, correlation=42))
        for _ in range(10):
            self.assertIsNone(h.step())

    def test_missing_original_call_end_invalidates_restore_context(self):
        h = Harness(owner=Owner.PC)
        self.assertIsNone(h.step(owner=Owner.PHONE, phone_call=Call.ACTIVE,
                                transition=Transition.PHONE_CALL_TRANSFER,
                                correlation=42))
        self.assertIsNone(h.step(phone_call=Call.CLEAR))  # unexplained gap
        self.assertIsNone(h.step(phone_call=Call.ACTIVE))
        self.assertIsNone(h.step(phone_call=Call.CLEAR, transition=Transition.PHONE_CALL_END,
                                correlation=42))
        self.assertIsNone(h.start(kind=Kind.RESTORE_MEDIA, correlation=42))
        for _ in range(10):
            self.assertIsNone(h.step())

    def test_lifecycle_rebaseline_blocks_passive_reclaim(self):
        h = Harness()
        self.assertIsNone(h.step(epoch=2, seq=1))
        self.assertTrue(h.model.hold)
        self.assertIsNone(h.start())
        for _ in range(10):
            self.assertIsNone(h.step())

    def test_queued_explicit_intent_before_native_return_cannot_reclaim(self):
        for kind in (Kind.SELECT, Kind.EXPLICIT_MEDIA):
            with self.subTest(kind=kind):
                h = Harness(owner=Owner.PC)
                h.step()
                stale = Intent(h.frame.epoch, 1, h.frame.at, kind)
                self.assertIsNone(h.step(owner=Owner.PHONE,
                                         transition=Transition.USER_OR_NATIVE_RETURN))
                self.assertTrue(h.model.hold)
                # Previously unseen token, but the action predates the native return.
                self.assertIsNone(h.step(intent=stale))
                for _ in range(DWELL // 100):
                    self.assertIsNone(h.step())
                self.assertTrue(h.model.hold)
                fresh = h.start(token=2, kind=kind)
                if kind is Kind.EXPLICIT_MEDIA:
                    self.assertIsNone(fresh)
                    fresh = h.complete_dwell()
                self.assertIsNotNone(fresh)
                h.admit(fresh)
                h.confirm(fresh)
                self.assertFalse(h.model.hold)

    def test_queued_selection_before_failed_response_is_retired(self):
        h = Harness()
        offer = h.offer()
        h.admit(offer)
        self.assertIsNone(h.step())
        queued = Intent(h.frame.epoch, 2, h.frame.at, Kind.SELECT)
        self.assertTrue(h.model.reply_replay(offer, False, h.frame.at + 1))
        self.assertTrue(h.model.hold)
        self.assertIsNone(h.step(intent=queued))
        self.assertTrue(h.model.hold)
        fresh = h.start(token=3, kind=Kind.SELECT)
        self.assertIsNotNone(fresh)

    def test_unseen_requests_created_during_protected_period_are_not_deferred(self):
        for unsafe in (dict(phone_call=Call.ACTIVE), dict(phone_call=Call.POSSIBLE),
                       dict(local_call=Call.UNKNOWN), dict(local_call=Call.ACTIVE),
                       dict(gates=False)):
            for kind in (Kind.SELECT, Kind.EXPLICIT_MEDIA, Kind.CALIBRATED_MEDIA):
                for arrival in ("recovery", "later"):
                    with self.subTest(unsafe=unsafe, kind=kind, arrival=arrival):
                        h = Harness()
                        self.assertIsNone(h.step(**unsafe))
                        # No intent was observed during the protected period.
                        request = Intent(h.frame.epoch, 1, h.frame.at, kind)
                        recovery = dict(local_call=Call.CLEAR, phone_call=Call.CLEAR, gates=True)
                        if arrival == "recovery":
                            recovery["intent"] = request
                        self.assertIsNone(h.step(**recovery))
                        if arrival == "later":
                            self.assertIsNone(h.step(intent=request))
                        for _ in range(DWELL // 100):
                            self.assertIsNone(h.step())
                        # Fresh action after verified recovery is still allowed.
                        fresh = h.start(token=2, kind=kind)
                        if kind is not Kind.SELECT:
                            self.assertIsNone(fresh)
                            fresh = h.complete_dwell()
                        self.assertIsNotNone(fresh)
                        h.admit(fresh)
                        h.confirm(fresh)
                        self.assertEqual(h.model.owner, Owner.PC)

    def test_first_safe_frame_timestamp_is_not_new_intent(self):
        h = Harness()
        self.assertIsNone(h.step(phone_call=Call.ACTIVE))
        request = Intent(h.frame.epoch, 1, h.frame.at + 100, Kind.SELECT)
        self.assertIsNone(h.step(phone_call=Call.CLEAR, intent=request))
        self.assertIsNone(h.step())
        self.assertIsNotNone(h.start(token=2, kind=Kind.SELECT))

    def test_return_call_and_confirmation_order_permutations(self):
        # Every order of a native return, phone-call signal, transaction
        # confirmation and response. No new proposal; native return always
        # leaves hold set, even if a stale confirmation arrives afterwards.
        count = 0
        for order in permutations(("return", "call", "confirm", "reply")):
            h = Harness()
            offer = h.offer()
            h.admit(offer)
            for event in order:
                if event == "return":
                    self.assertIsNone(h.step(owner=Owner.PHONE, intent=None,
                                            transition=Transition.USER_OR_NATIVE_RETURN))
                elif event == "call":
                    self.assertIsNone(h.step(phone_call=Call.POSSIBLE))
                elif event == "confirm":
                    self.assertIsNone(h.confirm(offer))
                else:
                    h.model.reply_replay(offer, True, h.frame.at)
            self.assertTrue(h.model.hold, order)
            self.assertIsNone(h.model.undo, order)
            self.assertIsNone(h.model.flight, order)
            self.assertFalse(h.model.admit_replay(offer, h.frame.at), order)
            count += 1
        self.assertEqual(count, 24)

    def test_fault_grid_no_offer_when_any_gate_missing(self):
        # 4*4*4*6*3*2*2 = 4608 configurations, one continuous run per input.
        total = 0
        for owner, local, phone, render, mode, gate, hold in product(
                Owner, Call, Call, Render, Mode, (False, True), (False, True)):
            h = Harness(hold=hold, owner=owner, mode=mode, gates=gate)
            ready = (owner is Owner.PHONE and local is Call.CLEAR
                     and phone is Call.CLEAR and render is Render.VERIFIED_MEDIA
                     and mode is Mode.AUTO and gate and not hold)
            self.assertIsNone(h.start(local_call=local, phone_call=phone, render=render))
            proposals = [h.step() for _ in range(10)]
            self.assertEqual(sum(p is not None for p in proposals), int(ready))
            total += 1
        self.assertEqual(total, 4*4*4*6*3*2*2)


if __name__ == "__main__":
    unittest.main()
