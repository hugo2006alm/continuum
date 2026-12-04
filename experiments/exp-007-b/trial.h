// SPDX-License-Identifier: GPL-3.0-only
#ifndef CONTINUUM_GATE_B_TRIAL_H
#define CONTINUUM_GATE_B_TRIAL_H

#include <stdbool.h>
#include <stddef.h>
#include "contract.h"

enum Phase { IDLE, OPENING, HOLDING, CLOSING, QUARANTINED };
enum Action { NONE = 0, OPEN = 1, CANCEL_OPEN = 2, CLOSE = 4, FINISH = 8 };
enum Admission { ACCEPTED, BAD_REQUEST, DENIED, BUSY, OFFLINE };
enum { OPEN_MS = 5000, HOLD_MS = 100, CLOSE_MS = 2000 };

// One zero-initialized object per service child. The adapter serializes events.
typedef struct {
    enum Phase phase;
    enum Reason reason;
    uintptr_t owner;
    uint64_t generation, since_ms;
    bool suspended, removed, finished, cancel_sent;
    Completion open, close;
} Trial;

enum Admission trial_begin(Trial *, uintptr_t owner, bool authorized,
                           const void *input, size_t length, size_t output_length, uint64_t now);
unsigned trial_stop(Trial *, uint64_t generation, enum Reason, uintptr_t caller, uint64_t now);
unsigned trial_tick(Trial *, uint64_t generation, uint64_t now);
unsigned trial_opened(Trial *, uint64_t generation, Completion, bool has_handle, uint64_t now);
unsigned trial_closed(Trial *, uint64_t generation, Completion, uint64_t now);
void trial_resume(Trial *);
TrialReply trial_report(const Trial *);

#endif
