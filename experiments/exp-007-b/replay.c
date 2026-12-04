// SPDX-License-Identifier: GPL-3.0-only
#include "trial.h"
#include <stdio.h>
#include <stdlib.h>

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "line %d: %s\n", __LINE__, #expr); exit(1); } } while (0)

static const TrialRequest run = { 1, sizeof(TrialRequest) };
static const Completion ok = { .completed = 1, .brb_valid = 1, .bt_valid = 1 };
static const Completion negotiated = { .completed = 1, .brb_valid = 1, .bt_valid = 1,
                                       .mtu_in = 672, .mtu_out = 256 };
static const Completion refused = { .completed = 1, .brb_valid = 1, .refusal_valid = 1,
                                    .io_status = -1, .brb_status = -2, .refusal = 3 };

static enum Admission begin(Trial *t, uintptr_t file, uint64_t now)
{
    return trial_begin(t, file, true, &run, sizeof run, sizeof(TrialReply), now);
}

static void boundaries(void)
{
    Trial t = {0};
    TrialRequest bad = run;
    CHECK(begin(&t, 0, 0) == DENIED);
    CHECK(trial_begin(&t, 1, false, &run, 8, 64, 0) == DENIED);
    CHECK(trial_begin(&t, 1, true, NULL, 8, 64, 0) == BAD_REQUEST);
    for (size_t size = 0; size <= 65; ++size) {
        if (size != 8)
            CHECK(trial_begin(&t, 1, true, &run, size, 64, 0) == BAD_REQUEST);
        if (size != 64)
            CHECK(trial_begin(&t, 1, true, &run, 8, size, 0) == BAD_REQUEST);
    }
    bad.version++;
    CHECK(trial_begin(&t, 1, true, &bad, 8, 64, 0) == BAD_REQUEST);
    bad = run;
    bad.size--;
    CHECK(trial_begin(&t, 1, true, &bad, 8, 64, 0) == BAD_REQUEST);
    CHECK(t.generation == 0 && t.phase == IDLE);
    t.generation = UINT64_MAX;
    CHECK(begin(&t, 1, 0) == OFFLINE);
}

static void normal(void)
{
    Trial t = {0};
    CHECK(begin(&t, 1, 0) == ACCEPTED);
    CHECK(begin(&t, 1, 0) == BUSY && begin(&t, 2, 0) == BUSY);
    CHECK(trial_stop(&t, 1, CANCELLED, 2, 0) == NONE);
    CHECK(trial_stop(&t, 1, FILE_CLEANUP, 2, 0) == NONE);
    CHECK(trial_opened(&t, 1, negotiated, true, 1) == NONE);
    CHECK(trial_opened(&t, 1, negotiated, true, 2) == NONE);
    CHECK(trial_tick(&t, 1, HOLD_MS) == NONE);
    CHECK(trial_tick(&t, 1, HOLD_MS + 1) == CLOSE);
    CHECK(trial_closed(&t, 1, ok, HOLD_MS + 2) == FINISH);
    TrialReply r = trial_report(&t);
    CHECK(r.size == 64 && r.version == 1 && r.reserved == 0 && r.generation == 1);
    CHECK(r.reason == NORMAL && r.open.completed && r.close.completed);
    CHECK(r.open.mtu_in == 672 && r.open.mtu_out == 256);
    printf("SYNTHETIC generation=1 open_io=%d open_brb=%d mtu_in=%u mtu_out=%u close_io=%d close_brb=%d\n",
           (int)r.open.io_status, (int)r.open.brb_status, (unsigned)r.open.mtu_in,
           (unsigned)r.open.mtu_out, (int)r.close.io_status, (int)r.close.brb_status);
    CHECK(begin(&t, 2, 200) == ACCEPTED);
    CHECK(trial_closed(&t, 1, ok, 201) == NONE && trial_tick(&t, 1, 6000) == NONE);
    CHECK(trial_stop(&t, 1, DISCONNECT, 0, 202) == NONE && t.phase == OPENING);
    CHECK(trial_opened(&t, 2, refused, false, 203) == FINISH);
    CHECK(t.phase == IDLE && t.open.io_status == -1 && t.open.brb_status == -2);
    CHECK(t.open.refusal_valid && t.open.refusal == 3 && !t.open.mtu_in);
}

// Inject stop on either side of open completion and close submission. Verify
// exactly one upper completion and one close even if the stop is repeated.
static void stop_orderings(void)
{
    const enum Reason stops[] = { CANCELLED, FILE_CLEANUP, DISCONNECT, SUSPEND, REMOVAL };
    for (size_t i = 0; i < sizeof stops / sizeof stops[0]; ++i) {
        for (int position = 0; position < 3; ++position) {
            Trial t = {0};
            CHECK(begin(&t, 1, 0) == ACCEPTED);
            if (position >= 1)
                CHECK(trial_opened(&t, 1, negotiated, true, 1) == NONE);
            if (position == 2)
                CHECK(trial_tick(&t, 1, 101) == CLOSE);
            unsigned action = trial_stop(&t, 1, stops[i], 1, 102);
            unsigned teardown = position == 0 ? CANCEL_OPEN : (position == 1 ? CLOSE : NONE);
            CHECK(action == (FINISH | teardown));
            CHECK(trial_stop(&t, 1, stops[i], 1, 103) == NONE);
            CHECK(t.reason == stops[i] && begin(&t, 2, 104) != ACCEPTED);
            if (position == 0)
                CHECK(trial_opened(&t, 1, negotiated, true, 105) == CLOSE);
            CHECK(trial_closed(&t, 1, ok, 106) == NONE);
            CHECK(trial_closed(&t, 1, ok, 107) == NONE);
            if (stops[i] == SUSPEND)
                CHECK(begin(&t, 2, 108) == OFFLINE);
            trial_resume(&t);
            CHECK(begin(&t, 2, 109) == (stops[i] == REMOVAL ? OFFLINE : ACCEPTED));
        }
    }
}

static void deadlines_and_failure(void)
{
    Trial t = {0};
    CHECK(begin(&t, 1, 0) == ACCEPTED);
    CHECK(trial_tick(&t, 1, OPEN_MS - 1) == NONE);
    CHECK(trial_tick(&t, 1, OPEN_MS) == (FINISH | CANCEL_OPEN));
    CHECK(trial_tick(&t, 1, OPEN_MS + 50000) == NONE && t.phase == OPENING);
    CHECK(t.reason == DEADLINE && !trial_report(&t).open.completed && begin(&t, 2, 56000) == BUSY);
    CHECK(trial_opened(&t, 1, negotiated, true, 57000) == CLOSE);
    CHECK(trial_closed(&t, 1, refused, 57001) == NONE);
    trial_resume(&t);
    CHECK(t.phase == QUARANTINED && begin(&t, 1, 58000) == OFFLINE);

    Trial late = {0};
    CHECK(begin(&late, 1, 0) == ACCEPTED);
    CHECK(trial_opened(&late, 1, negotiated, true, OPEN_MS) == (FINISH | CLOSE));
    CHECK(trial_closed(&late, 1, ok, OPEN_MS + 1) == NONE);
    CHECK(begin(&late, 2, 6000) == ACCEPTED);
    CHECK(trial_opened(&late, 2, negotiated, true, 6001) == NONE);
    CHECK(trial_tick(&late, 2, 6101) == CLOSE);
    CHECK(trial_tick(&late, 2, 6101 + CLOSE_MS) == FINISH);
    CHECK(begin(&late, 2, 9000) == BUSY && !late.close.completed);
    CHECK(trial_closed(&late, 2, ok, 9001) == NONE && late.reason == DEADLINE);
    CHECK(begin(&late, 2, 9002) == ACCEPTED);
    CHECK(trial_opened(&late, 3, ok, false, 9003) == FINISH && late.phase == QUARANTINED);

    Trial power = {0};
    CHECK(trial_stop(&power, 0, SUSPEND, 0, 0) == NONE && begin(&power, 1, 0) == OFFLINE);
    CHECK(trial_stop(&power, 0, REMOVAL, 0, 0) == NONE);
    trial_resume(&power);
    CHECK(begin(&power, 1, 0) == OFFLINE);
}

int main(void)
{
    boundaries();
    normal();
    stop_orderings();
    deadlines_and_failure();
    puts("PASS: synthetic boundaries, ownership, 15 stop orderings, deadlines and recovery");
    return 0;
}
