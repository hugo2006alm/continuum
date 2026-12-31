// SPDX-License-Identifier: GPL-3.0-only
#include <winsock2.h>
#include <ws2bth.h>
#include <stdio.h>

// Inspect the local provider only. No addresses, discovery or connection calls.
static int try_socket(int type, int protocol)
{
    SOCKET endpoint = socket(AF_BTH, type, protocol);
    if (endpoint == INVALID_SOCKET)
        return WSAGetLastError();
    if (closesocket(endpoint) == SOCKET_ERROR)
        return WSAGetLastError();
    return 0;
}

int main(void)
{
    WSADATA data;
    static WSAPROTOCOL_INFOW providers[256];
    DWORD bytes = sizeof providers;
    int status = WSAStartup(MAKEWORD(2, 2), &data);
    if (status != 0) {
        fprintf(stderr, "WSAStartup error=%d\n", status);
        return 1;
    }

    int count = WSAEnumProtocolsW(NULL, providers, &bytes);
    if (count == SOCKET_ERROR) {
        fprintf(stderr, "WSAEnumProtocols error=%d bytes=%lu\n", WSAGetLastError(), bytes);
        WSACleanup();
        return 1;
    }
    for (int i = 0; i < count; ++i) {
        if (providers[i].iAddressFamily == AF_BTH)
            printf("AF_BTH catalog type=%d protocol=%d protocol_max_offset=%d\n",
                   providers[i].iSocketType, providers[i].iProtocol, providers[i].iProtocolMaxOffset);
    }
    int control = try_socket(SOCK_STREAM, BTHPROTO_RFCOMM);
    printf("RFCOMM stream error=%d\n", control);
    printf("L2CAP stream error=%d\n", try_socket(SOCK_STREAM, BTHPROTO_L2CAP));
    printf("L2CAP seqpacket error=%d\n", try_socket(SOCK_SEQPACKET, BTHPROTO_L2CAP));
    WSACleanup();
    return control == 0 ? 0 : 1;
}
