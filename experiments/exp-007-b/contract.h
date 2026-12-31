// SPDX-License-Identifier: GPL-3.0-only
#ifndef CONTINUUM_GATE_B_CONTRACT_H
#define CONTINUUM_GATE_B_CONTRACT_H

#include <stdint.h>

#define GATE_RUN_IOCTL CTL_CODE(0x8001u, 0x800u, METHOD_BUFFERED, (FILE_READ_DATA | FILE_WRITE_DATA))
#define GATE_INTERFACE_GUID {0xa418bfc9, 0x9125, 0x4afe, {0xbd,0x68,0x97,0xeb,0xf6,0xc0,0x43,0x5d}}

typedef struct { uint32_t version, size; } TrialRequest;

typedef struct {
    uint8_t completed, brb_valid, bt_valid, refusal_valid;
    int32_t io_status, brb_status;
    uint16_t bt_status, refusal, mtu_in, mtu_out; // zero MTU means unavailable
} Completion;

enum Reason { NORMAL, CANCELLED, FILE_CLEANUP, DISCONNECT, SUSPEND, REMOVAL, DEADLINE, LOWER_FAILURE };
typedef struct {
    uint32_t version, size;
    uint64_t generation;
    uint32_t reason, reserved;
    Completion open, close;
} TrialReply;

_Static_assert(sizeof(TrialRequest) == 8, "Unexpected input ABI");
_Static_assert(sizeof(Completion) == 20 && sizeof(TrialReply) == 64, "Unexpected output ABI");
#endif
