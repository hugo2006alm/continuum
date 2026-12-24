// SPDX-License-Identifier: GPL-3.0-only
#include "trial.h"
#include <string.h>

static bool succeeded(Completion c)
{
    return c.completed && c.io_status == 0 && c.brb_valid && c.brb_status == 0
        && (!c.bt_valid || c.bt_status == 0);
}

static unsigned finish(Trial *t)
{
    if (t->finished)
        return NONE;
    t->finished = true;
    return FINISH;
}

static unsigned close_channel(Trial *t, uint64_t now)
{
    t->phase = CLOSING;
    t->since_ms = now;
    return CLOSE;
}

enum Admission trial_begin(Trial *t, uintptr_t owner, bool authorized,
                           const void *input, size_t length, size_t output_length, uint64_t now)
{
    TrialRequest request;
    if (!authorized || !owner)
        return DENIED;
    if (!input || length != sizeof request || output_length != sizeof(TrialReply))
        return BAD_REQUEST;
    memcpy(&request, input, sizeof request);
    if (request.version != 1 || request.size != sizeof request)
        return BAD_REQUEST;
    if (t->removed || t->suspended || t->phase == QUARANTINED || t->generation == UINT64_MAX)
        return OFFLINE;
    if (t->phase != IDLE)
        return BUSY;
    *t = (Trial){ .phase = OPENING, .owner = owner, .generation = t->generation + 1,
                  .since_ms = now };
    return ACCEPTED; // Dispatch exactly one OPEN using this generation.
}

unsigned trial_stop(Trial *t, uint64_t generation, enum Reason why, uintptr_t caller, uint64_t now)
{
    // Power and removal notifications belong to the device, even between runs.
    if (why == REMOVAL)
        t->removed = true;
    if (why == SUSPEND)
        t->suspended = true;
    if (why != REMOVAL && why != SUSPEND && generation != t->generation)
        return NONE;
    if ((why == CANCELLED || why == FILE_CLEANUP) && caller != t->owner)
        return NONE;
    if (t->phase == IDLE || t->phase == QUARANTINED)
        return NONE;
    if (t->reason == NORMAL)
        t->reason = why;

    // Detach the upper request once. The lower operation keeps its own storage.
    unsigned actions = finish(t);
    if (t->phase == OPENING && !t->cancel_sent) {
        t->cancel_sent = true;
        actions |= CANCEL_OPEN;
    } else if (t->phase == HOLDING) {
        actions |= close_channel(t, now);
    }
    return actions;
}

unsigned trial_tick(Trial *t, uint64_t generation, uint64_t now)
{
    if (generation != t->generation)
        return NONE;
    uint64_t elapsed = now - t->since_ms; // Monotonic time in serial dispatch order.
    if (t->phase == HOLDING && elapsed >= HOLD_MS)
        return close_channel(t, now);
    if ((t->phase == OPENING && elapsed >= OPEN_MS) ||
        (t->phase == CLOSING && elapsed >= CLOSE_MS))
        return trial_stop(t, generation, DEADLINE, 0, now);
    return NONE;
}

unsigned trial_opened(Trial *t, uint64_t generation, Completion c, bool has_handle, uint64_t now)
{
    if (generation != t->generation || t->phase != OPENING || !c.completed)
        return NONE;
    unsigned actions = trial_tick(t, generation, now) & FINISH; // Open has already returned.
    t->open = c;
    if (!succeeded(c) || !has_handle) {
        t->open.mtu_in = t->open.mtu_out = 0;
        if (t->reason == NORMAL)
            t->reason = LOWER_FAILURE;
    }
    if (!has_handle) {
        t->phase = succeeded(c) ? QUARANTINED : IDLE;
        return actions | finish(t);
    }
    if (t->reason != NORMAL)
        return actions | close_channel(t, now);
    t->phase = HOLDING;
    t->since_ms = now;
    return NONE;
}

unsigned trial_closed(Trial *t, uint64_t generation, Completion c, uint64_t now)
{
    if (generation != t->generation || t->phase != CLOSING || !c.completed)
        return NONE;
    unsigned actions = trial_tick(t, generation, now);
    t->close = c;
    if (succeeded(c)) {
        t->phase = IDLE;
    } else {
        t->phase = QUARANTINED; // Ownership unresolved. Never retry a guessed handle.
        if (t->reason == NORMAL)
            t->reason = LOWER_FAILURE;
    }
    return actions | finish(t);
}

void trial_resume(Trial *t)
{
    t->suspended = false; // Removal, quarantine and outstanding work still bar admission.
}

TrialReply trial_report(const Trial *t)
{
    return (TrialReply){ .version = 1, .size = sizeof(TrialReply), .generation = t->generation,
                         .reason = (uint32_t)t->reason, .open = t->open, .close = t->close };
}
