/* SPDX-License-Identifier: GPL-3.0-only */
#include <winsock2.h>
#include <ws2bth.h>
#include <windows.h>
#include <stdio.h>
#include <wchar.h>

enum { psm = 0x1001, deadline_ms = 15000, hold_ms = 2000 };
static volatile LONG cancelled;

static BOOL WINAPI on_console_event(DWORD event)
{
    if (event != CTRL_C_EVENT && event != CTRL_BREAK_EVENT)
        return FALSE;
    InterlockedExchange(&cancelled, 1);
    return TRUE;
}

static int report_error(const char *operation, int error)
{
    printf("%s wsa_error=%d\n", operation, error);
    return 1;
}

static int parse_address(const wchar_t *text, BTH_ADDR *address)
{
    const wchar_t *hex = L"0123456789ABCDEF";
    if (wcslen(text) != 17)
        return 0;
    for (size_t i = 0; i < 17; ++i) {
        if (i % 3 == 2) {
            if (text[i] != L':')
                return 0;
            continue;
        }
        wchar_t digit = text[i];
        if (digit >= L'a' && digit <= L'f')
            digit = (wchar_t)(digit - L'a' + L'A');
        const wchar_t *value = wcschr(hex, digit);
        if (value == NULL)
            return 0;
        *address = (*address << 4) | (BTH_ADDR)(value - hex);
    }
    return *address != 0 && *address != 0xffffffffffffULL;
}

static int wait_for_connect(SOCKET socket_handle, WSAEVENT event, ULONGLONG start)
{
    for (;;) {
        if (InterlockedCompareExchange(&cancelled, 0, 0) != 0) {
            puts("connect_cancelled closing_socket");
            return 3;
        }
        ULONGLONG elapsed = GetTickCount64() - start;
        if (elapsed >= deadline_ms) {
            puts("connect_deadline_expired closing_socket");
            return 4;
        }
        DWORD remaining = (DWORD)(deadline_ms - elapsed);
        DWORD wait = WSAWaitForMultipleEvents(1, &event, FALSE,
                                             remaining < 100 ? remaining : 100, FALSE);
        if (wait == WSA_WAIT_TIMEOUT)
            continue;
        if (wait != WSA_WAIT_EVENT_0)
            return report_error("wait_failed", WSAGetLastError());
        WSANETWORKEVENTS events;
        if (WSAEnumNetworkEvents(socket_handle, event, &events) == SOCKET_ERROR)
            return report_error("enumerate_events_failed", WSAGetLastError());
        if ((events.lNetworkEvents & FD_CONNECT) != 0) {
            int error = events.iErrorCode[FD_CONNECT_BIT];
            printf("FD_CONNECT wsa_error=%d elapsed_ms=%llu\n",
                   error, GetTickCount64() - start);
            return error == 0 ? 0 : 1;
        }
    }
}

static int trial(SOCKET socket_handle, WSAEVENT event, const SOCKADDR_BTH *peer)
{
    WSAPROTOCOL_INFOW info = {0};
    int size = sizeof(info);
    if (getsockopt(socket_handle, SOL_SOCKET, SO_PROTOCOL_INFOW, (char *)&info, &size) == SOCKET_ERROR)
        return report_error("SO_PROTOCOL_INFOW_failed", WSAGetLastError());
    if (size != sizeof(info)) {
        puts("unexpected_provider_info_size");
        return 1;
    }
    printf("provider=\"%ls\" catalog_id=%lu family=%d type=%d protocol=%d\n",
           info.szProtocol, info.dwCatalogEntryId, info.iAddressFamily,
           info.iSocketType, info.iProtocol);
    if (info.iAddressFamily != AF_BTH || info.iSocketType != SOCK_STREAM ||
        info.iProtocol != BTHPROTO_L2CAP) {
        puts("unexpected_protocol");
        return 1;
    }
    if (WSAEventSelect(socket_handle, event, FD_CONNECT) == SOCKET_ERROR)
        return report_error("WSAEventSelect_failed", WSAGetLastError());
    if (InterlockedCompareExchange(&cancelled, 0, 0) != 0) {
        puts("cancelled_before_connect");
        return 3;
    }

    puts("connect_start psm=0x1001 explicit_bind=0 deadline_ms=15000");
    ULONGLONG start = GetTickCount64();
    int result = connect(socket_handle, (const SOCKADDR *)peer, sizeof(*peer));
    int error = result == SOCKET_ERROR ? WSAGetLastError() : 0;
    printf("connect_return rc=%d wsa_error=%d elapsed_ms=%llu\n",
           result, error, GetTickCount64() - start);
    if (error == WSAEWOULDBLOCK) {
        int completion = wait_for_connect(socket_handle, event, start);
        if (completion != 0)
            return completion;
    } else if (result == SOCKET_ERROR) {
        return 1;
    }

    puts("connect_complete holding_for_peer");
    ULONGLONG hold_start = GetTickCount64();
    while (GetTickCount64() - hold_start < hold_ms) {
        if (InterlockedCompareExchange(&cancelled, 0, 0) != 0) {
            puts("hold_cancelled closing_socket");
            return 3;
        }
        Sleep(25);
    }
    return 0;
}

int wmain(int argc, wchar_t **argv)
{
    SOCKADDR_BTH peer = {0};
    BTH_ADDR address = 0;
    if (argc != 2 || !parse_address(argv[1], &address)) {
        fputs("Usage: exp-007-classic-connect.exe APPROVED_LINUX_PEER_BDADDR\n", stderr);
        return 2;
    }
    setvbuf(stdout, NULL, _IONBF, 0);
    peer.addressFamily = AF_BTH;
    peer.btAddr = address;
    peer.port = psm;
    if (!SetConsoleCtrlHandler(on_console_event, TRUE)) {
        printf("SetConsoleCtrlHandler win32_error=%lu\n", GetLastError());
        return 1;
    }
    WSADATA data;
    int error = WSAStartup(MAKEWORD(2, 2), &data);
    if (error != 0)
        return report_error("WSAStartup_failed", error);

    SOCKET socket_handle = socket(AF_BTH, SOCK_STREAM, BTHPROTO_L2CAP);
    int result;
    if (socket_handle == INVALID_SOCKET) {
        result = report_error("socket_failed", WSAGetLastError());
    } else {
        WSAEVENT event = WSACreateEvent();
        if (event == WSA_INVALID_EVENT)
            result = report_error("WSACreateEvent_failed", WSAGetLastError());
        else
            result = trial(socket_handle, event, &peer);

        if (closesocket(socket_handle) == SOCKET_ERROR)
            result = report_error("closesocket_failed", WSAGetLastError());
        else
            puts("socket_closed");
        if (event != WSA_INVALID_EVENT && !WSACloseEvent(event))
            result = report_error("WSACloseEvent_failed", WSAGetLastError());
    }
    if (WSACleanup() == SOCKET_ERROR)
        result = report_error("WSACleanup_failed", WSAGetLastError());
    puts("application_bytes_sent=0");
    return result;
}
