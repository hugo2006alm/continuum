// SPDX-License-Identifier: GPL-3.0-only
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winioctl.h>
#include <cfgmgr32.h>
#include <stdio.h>
#include <wchar.h>
#include "contract.h"

// Keep I/O storage alive through process exit, including a failed cancel/drain.
static OVERLAPPED operation;
static TrialRequest request = { 1, sizeof(TrialRequest) };
static TrialReply reply;
static GUID interface_id = GATE_INTERFACE_GUID;

static void print_completion(const char *label, Completion c)
{
    printf("%s completed=%u", label, (unsigned)c.completed);
    if (c.completed)
        printf(" io=0x%08lx", (unsigned long)(uint32_t)c.io_status);
    if (c.brb_valid)
        printf(" brb=0x%08lx", (unsigned long)(uint32_t)c.brb_status);
    if (c.bt_valid)
        printf(" bt=0x%x", (unsigned)c.bt_status);
    if (c.refusal_valid)
        printf(" refusal=0x%x", (unsigned)c.refusal);
    if (c.mtu_in)
        printf(" mtu_in=%u", (unsigned)c.mtu_in);
    if (c.mtu_out)
        printf(" mtu_out=%u", (unsigned)c.mtu_out);
    puts("");
}

int wmain(int argc, wchar_t **argv)
{
    if (argc != 2 || wcscmp(argv[1], L"--approved-trial") != 0) {
        puts("Gate B diagnostic. An approved physical trial requires --approved-trial.");
        return argc == 1 ? 0 : 2;
    }

    // CM returns a double-NUL-terminated list. Reject absence, ambiguity and overflow.
    WCHAR paths[2048] = {0};
    CONFIGRET cr = CM_Get_Device_Interface_ListW(&interface_id, NULL, paths,
                         ARRAYSIZE(paths), CM_GET_DEVICE_INTERFACE_LIST_PRESENT);
    if (cr != CR_SUCCESS || !paths[0] || paths[wcslen(paths) + 1] != L'\0') {
        fprintf(stderr, "Expected one present Gate B interface (CM=%lu).\n", cr);
        return 1;
    }
    HANDLE device = CreateFileW(paths, GENERIC_READ | GENERIC_WRITE, 0, NULL,
                                OPEN_EXISTING, FILE_FLAG_OVERLAPPED, NULL);
    if (device == INVALID_HANDLE_VALUE) {
        fprintf(stderr, "CreateFile error=%lu\n", GetLastError());
        return 1;
    }
    operation.hEvent = CreateEventW(NULL, TRUE, FALSE, NULL);
    if (!operation.hEvent) {
        CloseHandle(device);
        return 1;
    }
    DWORD bytes = 0;
    BOOL done = DeviceIoControl(device, GATE_RUN_IOCTL, &request, sizeof request,
                                &reply, sizeof reply, &bytes, &operation);
    DWORD error = done ? ERROR_SUCCESS : GetLastError();
    BOOL expired = FALSE;
    if (error == ERROR_IO_PENDING) {
        done = GetOverlappedResultEx(device, &operation, &bytes, 8000, FALSE);
        error = done ? ERROR_SUCCESS : GetLastError();
        if (error == WAIT_TIMEOUT) {
            expired = TRUE;
            if (!CancelIoEx(device, &operation)) {
                DWORD cancel_error = GetLastError();
                if (cancel_error != ERROR_NOT_FOUND)
                    fprintf(stderr, "CancelIoEx error=%lu\n", cancel_error);
            }
            done = GetOverlappedResultEx(device, &operation, &bytes, 2000, FALSE);
            error = done ? ERROR_SUCCESS : GetLastError();
            if (error == WAIT_TIMEOUT) {
                fputs("Cancel did not drain. Abort trial and retain evidence.\n", stderr);
                return 1; // Process teardown owns the outstanding handles and static storage.
            }
        }
    }
    CloseHandle(device);
    CloseHandle(operation.hEvent);
    if (error || bytes != sizeof reply || reply.version != 1 || reply.size != sizeof reply ||
        reply.reserved || !reply.generation || reply.reason > LOWER_FAILURE) {
        fprintf(stderr, "Missing or invalid reply (Win32=%lu, bytes=%lu).\n", error, bytes);
        return 1;
    }
    printf("generation=%llu reason=%lu client_deadline=%d\n",
           (unsigned long long)reply.generation, (unsigned long)reply.reason, (int)expired);
    print_completion("open", reply.open);
    print_completion("close", reply.close);
    return expired || reply.reason != NORMAL || !reply.open.completed || !reply.close.completed ||
           !reply.open.brb_valid || !reply.close.brb_valid || reply.open.io_status ||
           reply.close.io_status || reply.open.brb_status || reply.close.brb_status ||
           (reply.open.bt_valid && reply.open.bt_status) || (reply.close.bt_valid && reply.close.bt_status);
}
